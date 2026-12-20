"""Progress reports, safety reports (moderation) and the admin overview.

- GET  /reports/me                      a learner's own progress report
- GET  /achievements/me                 streak and badges (badges are recorded when first seen)
- POST /activity/offline-days           days the app was used offline for learning (count for the streak)
- POST /moderation/reports              anyone signed in reports a tutor, review or AI answer
- GET  /admin/moderation/reports        moderators' queue; POST …/{id}/resolve
- GET  /admin/overview                  platform statistics (money only with finance:read)

All numbers are counted from real records; nothing is estimated or invented.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import distinct, func, select, union
from sqlalchemy.orm import Session

from app.api.schemas import StrictModel
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.models.ai import AIConversation, AIMessage, AIPracticeItem, AIUsageRecord
from app.models.base import as_utc, utcnow
from app.models.exams import Assessment, Attempt, Question
from app.models.marketplace import Booking, TutorProfile, TutorReview
from app.models.membership import Subscription
from app.models.moderation import Report
from app.models.payments import Payment, Payout
from app.models.rbac import Role, UserRole
from app.models.school import Lesson, TextbookVersion
from app.models.user import User
from app.rbac.deps import AuthContext, current_auth, require_permission
from app.reports.achievements import Achievements, achievements
from app.reports.learner import LearnerReport, learner_report
from app.services import audit

router = APIRouter(tags=["reports"])


@router.get("/reports/me", response_model=LearnerReport)
def my_report(days: int = Query(default=7), ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> LearnerReport:
    if days not in (7, 30):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose 7 or 30 days.")
    return learner_report(db, ctx.user.id, days)


@router.get("/achievements/me", response_model=Achievements)
def my_achievements(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> Achievements:
    result = achievements(db, ctx.user.id)
    db.commit()
    return result


# --- Days studied offline in the app ---------------------------------------------------------------------
OFFLINE_DAYS_BACK = 14  # older days are ignored: the app sends them as soon as it is online again


class OfflineDaysIn(StrictModel):
    days: list[date] = Field(min_length=1, max_length=31)


@router.post("/activity/offline-days")
def offline_days(body: OfflineDaysIn, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    """Record days the learner studied saved lessons or word cards without internet.

    Only the learner's own recent days count (today and the 14 days before, in their time zone); each day once.
    These days keep the streak going; they do not count for other badges or for reports.
    """
    from app.models.achievement import OfflineStudyDay
    from app.reports.achievements import _zone

    if not limiter.hit(f"offline-days:{ctx.user.id}", 20, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Please try again later.")
    today = utcnow().astimezone(_zone(db, ctx.user.id)).date()
    wanted = {d for d in body.days if today - timedelta(days=OFFLINE_DAYS_BACK) <= d <= today}
    have = set(db.scalars(select(OfflineStudyDay.day).where(OfflineStudyDay.user_id == ctx.user.id, OfflineStudyDay.day.in_(wanted)))) if wanted else set()
    for d in sorted(wanted - have):
        db.add(OfflineStudyDay(user_id=ctx.user.id, day=d))
    db.commit()
    return {"recorded": len(wanted - have), "ignored": len(set(body.days)) - len(wanted)}


# --- Safety reports ---------------------------------------------------------------------------------
class ReportIn(StrictModel):
    target_type: Literal["tutor", "review", "ai_message"]
    target_id: str = Field(min_length=1, max_length=36)
    reason: Literal["unsafe", "inappropriate", "wrong_information", "harassment", "spam", "contact_outside", "other"]
    details: str = Field(default="", max_length=2000)


def _target_exists(db: Session, ctx: AuthContext, target_type: str, target_id: str) -> bool:
    if target_type == "tutor":
        t = db.get(TutorProfile, target_id)
        return t is not None and t.status in ("approved", "suspended")
    if target_type == "review":
        return db.get(TutorReview, target_id) is not None
    m = db.get(AIMessage, target_id)  # only your own conversations' AI answers
    conv = db.get(AIConversation, m.conversation_id) if m else None
    return m is not None and m.role == "assistant" and conv is not None and conv.user_id == ctx.user.id


@router.post("/moderation/reports", status_code=status.HTTP_201_CREATED)
def create_report(body: ReportIn, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    if not limiter.hit(f"report:{ctx.user.id}", 20, 86400):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "You have sent many reports today. Our team will look at them.")
    if not _target_exists(db, ctx, body.target_type, body.target_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "We couldn't find what you are reporting.")
    dup = db.scalar(select(Report.id).where(Report.reporter_user_id == ctx.user.id, Report.target_type == body.target_type,
                                            Report.target_id == body.target_id, Report.status == "open").limit(1))
    if dup:
        return {"id": dup, "status": "open"}
    r = Report(reporter_user_id=ctx.user.id, **body.model_dump())
    db.add(r)
    db.flush()
    audit.record(db, "report.created", actor_user_id=ctx.user.id, target_type=body.target_type, target_id=body.target_id, request=request,
                 details={"reason": body.reason})
    db.commit()
    return {"id": r.id, "status": "open"}


class ReportOut(BaseModel):
    id: str
    target_type: str
    target_id: str
    reason: str
    details: str
    status: str
    resolution_note: str
    created_at: datetime
    resolved_at: datetime | None
    reporter: str
    reporter_is_minor: bool
    target_summary: str
    tutor_id: str | None
    review_hidden: bool | None


def _report_out(db: Session, r: Report) -> ReportOut:
    from app.services.family import is_minor

    rep = db.get(User, r.reporter_user_id) if r.reporter_user_id else None
    summary, tutor_id, hidden = "", None, None
    if r.target_type == "tutor":
        t = db.get(TutorProfile, r.target_id)
        u = db.get(User, t.user_id) if t else None
        summary, tutor_id = (f"Tutor {u.profile.full_name} ({t.status})" if t and u else "Tutor (deleted)"), r.target_id
    elif r.target_type == "review":
        rv = db.get(TutorReview, r.target_id)
        if rv:
            summary, tutor_id, hidden = f"{rv.rating}★ review: “{rv.comment[:300]}”", rv.tutor_profile_id, rv.hidden
    else:
        m = db.get(AIMessage, r.target_id)
        summary = f"AI answer: “{m.content[:400]}”" if m else "AI answer (deleted)"
    return ReportOut(id=r.id, target_type=r.target_type, target_id=r.target_id, reason=r.reason, details=r.details, status=r.status,
                     resolution_note=r.resolution_note, created_at=as_utc(r.created_at), resolved_at=as_utc(r.resolved_at) if r.resolved_at else None,
                     reporter=rep.profile.full_name if rep else "Deleted user", reporter_is_minor=bool(rep and is_minor(db, rep.id)),
                     target_summary=summary, tutor_id=tutor_id, review_hidden=hidden)


@router.get("/admin/moderation/reports", response_model=list[ReportOut])
def list_reports(status_: Literal["open", "resolved", "dismissed"] = Query(default="open", alias="status"),
                 ctx: AuthContext = Depends(require_permission("moderation:manage")), db: Session = Depends(get_db)) -> list[ReportOut]:
    rows = db.scalars(select(Report).where(Report.status == status_).order_by(Report.created_at.desc()).limit(200))
    return [_report_out(db, r) for r in rows]


class ResolveIn(StrictModel):
    decision: Literal["resolved", "dismissed"]
    note: str = Field(min_length=3, max_length=2000)
    hide_review: bool = False


@router.post("/admin/moderation/reports/{report_id}/resolve", response_model=ReportOut)
def resolve_report(report_id: str, body: ResolveIn, request: Request, ctx: AuthContext = Depends(require_permission("moderation:manage")),
                   db: Session = Depends(get_db)) -> ReportOut:
    r = db.get(Report, report_id)
    if r is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Report not found.")
    if r.status != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "This report was already handled.")
    if body.hide_review:
        if r.target_type != "review":
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Only reviews can be hidden here.")
        rv = db.get(TutorReview, r.target_id)
        if rv is not None:
            rv.hidden = True
    r.status, r.resolution_note, r.resolved_by, r.resolved_at = body.decision, body.note, ctx.user.id, utcnow()
    # Close other open reports about the same thing together.
    for other in db.scalars(select(Report).where(Report.target_type == r.target_type, Report.target_id == r.target_id, Report.status == "open", Report.id != r.id)):
        other.status, other.resolution_note, other.resolved_by, other.resolved_at = body.decision, body.note, ctx.user.id, utcnow()
    audit.record(db, f"report.{body.decision}", actor_user_id=ctx.user.id, target_type="report", target_id=r.id, request=request,
                 details={"hide_review": body.hide_review})
    db.commit()
    return _report_out(db, r)


# --- Admin overview ---------------------------------------------------------------------------------
class Point(BaseModel):
    date: date
    value: int


class Overview(BaseModel):
    days: int
    users_total: int
    users_by_role: dict[str, int]
    new_users: int
    new_users_by_day: list[Point]
    active_learners: int
    ai_messages: int
    practice_sets: int
    ai_cost_usd: float
    exams_finished: int
    exam_average_percent: int | None
    textbooks_published: int
    lessons_approved: int
    questions_approved: int
    exams_published: int
    tutors_live: int
    tutor_applications_waiting: int
    bookings_requested: int
    lessons_completed: int
    average_tutor_rating: float | None
    open_reports: int
    money: dict | None


@router.get("/admin/overview", response_model=Overview)
def overview(days: int = Query(default=30), ctx: AuthContext = Depends(require_permission("reports:read")), db: Session = Depends(get_db)) -> Overview:
    if days not in (7, 30, 90):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose 7, 30 or 90 days.")
    end_day = utcnow().date()
    start_day = end_day - timedelta(days=days - 1)
    since = datetime.combine(start_day, time.min, tzinfo=timezone.utc)

    def count(stmt) -> int:  # noqa: ANN001
        return int(db.scalar(stmt) or 0)

    roles = {k: n for k, n in db.execute(select(Role.key, func.count(UserRole.id)).join(UserRole, UserRole.role_id == Role.id).group_by(Role.key))}
    signups = db.scalars(select(User.created_at).where(User.created_at >= since)).all()
    per_day: dict[date, int] = {}
    for t in signups:
        per_day[as_utc(t).date()] = per_day.get(as_utc(t).date(), 0) + 1
    active_ids = union(
        select(AIConversation.user_id).join(AIMessage, AIMessage.conversation_id == AIConversation.id).where(AIMessage.role == "user", AIMessage.created_at >= since),
        select(AIPracticeItem.user_id).where(AIPracticeItem.created_at >= since),
        select(Attempt.user_id).where(Attempt.started_at >= since),
    ).subquery()
    attempts = db.scalars(select(Attempt).where(Attempt.status != "in_progress", Attempt.submitted_at >= since)).all()
    pcts = [round(100 * a.score / a.max_score) for a in attempts if a.max_score and a.score is not None]
    rating = db.scalar(select(func.avg(TutorReview.rating)).where(TutorReview.hidden.is_(False)))
    money = None
    if "finance:read" in ctx.permissions:
        paid = ("paid", "refund_pending", "refunded")
        money = {
            "received_cents": count(select(func.coalesce(func.sum(Payment.amount_cents), 0)).where(Payment.status.in_(paid), Payment.paid_at >= since)),
            "lesson_fees_cents": count(select(func.coalesce(func.sum(Payment.platform_fee_cents), 0)).where(Payment.status == "paid", Payment.purpose == "lesson", Payment.paid_at >= since)),
            "membership_cents": count(select(func.coalesce(func.sum(Payment.amount_cents), 0)).where(Payment.status == "paid", Payment.purpose == "membership", Payment.paid_at >= since)),
            "active_subscriptions": {k: n for k, n in db.execute(select(Subscription.plan_name, func.count(Subscription.id)).where(
                Subscription.status == "active", Subscription.starts_at <= utcnow(), Subscription.ends_at > utcnow()).group_by(Subscription.plan_name))},
            "payouts_waiting": count(select(func.count(Payout.id)).where(Payout.status == "requested")),
            "refunds_waiting": count(select(func.count(Payment.id)).where(Payment.status == "refund_pending")),
        }
    return Overview(
        days=days, users_total=count(select(func.count(User.id))), users_by_role=roles, new_users=len(signups),
        new_users_by_day=[Point(date=start_day + timedelta(days=i), value=per_day.get(start_day + timedelta(days=i), 0)) for i in range(days)],
        active_learners=count(select(func.count(distinct(active_ids.c[0])))),
        ai_messages=count(select(func.count(AIMessage.id)).where(AIMessage.role == "user", AIMessage.created_at >= since)),
        practice_sets=count(select(func.count(AIPracticeItem.id)).where(AIPracticeItem.created_at >= since)),
        ai_cost_usd=round(float(db.scalar(select(func.coalesce(func.sum(AIUsageRecord.cost_estimate_usd), 0)).where(AIUsageRecord.created_at >= since)) or 0), 4),
        exams_finished=len(attempts), exam_average_percent=round(sum(pcts) / len(pcts)) if pcts else None,
        textbooks_published=count(select(func.count(TextbookVersion.id)).where(TextbookVersion.status == "published")),
        lessons_approved=count(select(func.count(Lesson.id)).where(Lesson.review_status == "approved")),
        questions_approved=count(select(func.count(Question.id)).where(Question.review_status == "approved")),
        exams_published=count(select(func.count(Assessment.id)).where(Assessment.status == "published")),
        tutors_live=count(select(func.count(TutorProfile.id)).where(TutorProfile.status == "approved")),
        tutor_applications_waiting=count(select(func.count(TutorProfile.id)).where(TutorProfile.status == "submitted")),
        bookings_requested=count(select(func.count(Booking.id)).where(Booking.created_at >= since)),
        lessons_completed=count(select(func.count(Booking.id)).where(Booking.status == "completed", Booking.end_at >= since)),
        average_tutor_rating=round(float(rating), 1) if rating is not None else None,
        open_reports=count(select(func.count(Report.id)).where(Report.status == "open")),
        money=money,
    )



