"""Parent / guardian portal: child accounts, consent, controls and learning activity.

Every route needs `family:manage` AND an active link to the child in question
(resource-level authorisation). Sensitive changes also need a recent password
check (`require_recent_password`). All changes are audited.
"""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.ai import _conv_out, _msg_out
from app.api.auth import send_guardian_invite
from app.api.schemas import (
    ChildCreateIn, ChildOut, ChildPasswordIn, ControlsOut, ControlsUpdateIn, ConversationOut,
    GuardianInviteIn, InviteAcceptIn, MessageOut,
)
from app.core.config import get_settings
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.core.security import hash_password, hash_token, validate_password_strength
from app.models.ai import AIConversation, AIMessage
from app.models.base import as_utc, utcnow
from app.models.family import ParentChildLink, ParentControls, StudentProfile
from app.models.rbac import Role, UserRole
from app.models.user import Profile, User, UserSession
from app.rbac.deps import AuthContext, current_auth, require_permission, require_recent_password
from app.services import audit, family, photos
from app.i18n import say

router = APIRouter(prefix="/family", tags=["family"])


def _controls_out(c: ParentControls) -> ControlsOut:
    return ControlsOut(
        ai_chat_enabled=c.ai_chat_enabled, daily_ai_messages=c.daily_ai_messages,
        allowed_start=c.allowed_start, allowed_end=c.allowed_end,
        require_tutor_approval=c.require_tutor_approval, require_booking_approval=c.require_booking_approval,
    )


def _child_out(db: Session, link: ParentChildLink) -> ChildOut:
    child = db.get(User, link.child_user_id)
    assert child is not None
    sp = db.scalar(select(StudentProfile).where(StudentProfile.user_id == child.id))
    week_ago = utcnow() - timedelta(days=7)
    msgs = db.scalar(
        select(func.count(AIMessage.id)).join(AIConversation, AIConversation.id == AIMessage.conversation_id)
        .where(AIConversation.user_id == child.id, AIMessage.role == "user", AIMessage.created_at >= week_ago)
    ) or 0
    convs = db.scalar(select(func.count(AIConversation.id)).where(AIConversation.user_id == child.id)) or 0
    return ChildOut(
        id=child.id,
        full_name=child.profile.full_name,
        username=child.username,
        email=child.email,
        age=family.age_of(sp.date_of_birth) if sp else 0,
        grade_level=sp.grade_level if sp else None,
        link_status=link.status,
        consent_method=link.consent_method,
        controls=_controls_out(family.controls_for(db, child.id)),
        ai_messages_last_7_days=msgs,
        conversations=convs,
        photo_url=photos.photo_url(child),
    )


def _parent(ctx: AuthContext = Depends(require_permission("family:manage"))) -> AuthContext:
    if ctx.user.email_verified_at is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please verify your email before managing child accounts.")
    return ctx


@router.get("/children", response_model=list[ChildOut])
def list_children(ctx: AuthContext = Depends(_parent), db: Session = Depends(get_db)) -> list[ChildOut]:
    links = db.scalars(
        select(ParentChildLink).where(ParentChildLink.parent_user_id == ctx.user.id, ParentChildLink.status == "active")
        .order_by(ParentChildLink.created_at)
    )
    out = [_child_out(db, link) for link in links]
    db.commit()  # controls_for may have created default rows
    return out


@router.post("/children", response_model=ChildOut, status_code=status.HTTP_201_CREATED)
def create_child(body: ChildCreateIn, request: Request, ctx: AuthContext = Depends(_parent), db: Session = Depends(get_db)) -> ChildOut:
    """A guardian creates their child's account. Creating it is the guardian's consent."""
    if not limiter.hit(f"child-create:{ctx.user.id}", 10, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many accounts created. Please wait and try again.")
    age = family.age_of(body.date_of_birth)
    if age < 3 or age >= get_settings().adult_age:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Child accounts are for children aged 3 to 17.")
    problem = validate_password_strength(body.password)
    if problem:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, problem)
    if db.scalar(select(User.id).where(User.username == body.username)):
        raise HTTPException(status.HTTP_409_CONFLICT, "This username is taken. Please choose another one.")

    now = utcnow()
    child = User(username=body.username, password_hash=hash_password(body.password), email_verified_at=None)
    child.profile = Profile(
        full_name=body.full_name, preferred_language=body.preferred_language,
        learning_language=body.learning_language, time_zone=ctx.user.profile.time_zone,
    )
    db.add(child)
    db.flush()
    db.add(StudentProfile(user_id=child.id, date_of_birth=body.date_of_birth, grade_level=body.grade_level))
    role = db.scalar(select(Role).where(Role.key == "child_student"))
    assert role is not None
    db.add(UserRole(user_id=child.id, role_id=role.id, granted_by=ctx.user.id))
    link = ParentChildLink(parent_user_id=ctx.user.id, child_user_id=child.id, status="active", consent_method="parent_created", consented_at=now)
    db.add(link)
    db.add(ParentControls(child_user_id=child.id, updated_by=ctx.user.id))
    db.flush()
    audit.record(db, "family.child_created", actor_user_id=ctx.user.id, target_type="user", target_id=child.id, request=request)
    out = _child_out(db, link)
    db.commit()
    return out


@router.post("/invites/accept", response_model=ChildOut)
def accept_invite(body: InviteAcceptIn, request: Request, ctx: AuthContext = Depends(_parent), db: Session = Depends(get_db)) -> ChildOut:
    """A guardian approves a teen's self-created account from the emailed link.

    The signed-in parent's verified email must match the address the invite was sent to.
    """
    link = db.scalar(select(ParentChildLink).where(ParentChildLink.invite_token_hash == hash_token(body.token)))
    if link is None or link.status != "pending" or link.invite_expires_at is None or as_utc(link.invite_expires_at) <= utcnow():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This invitation is invalid or has expired. Ask the student to send a new one.")
    if (ctx.user.email or "").lower() != (link.invite_email or ""):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This invitation was sent to a different email address. Sign in with that address.")
    existing = db.scalar(select(ParentChildLink).where(ParentChildLink.parent_user_id == ctx.user.id, ParentChildLink.child_user_id == link.child_user_id))
    if existing is not None and existing.id != link.id:
        existing.status, existing.consented_at, existing.revoked_at = "active", utcnow(), None
        link.status, link.invite_token_hash = "revoked", None
        link = existing
    else:
        link.parent_user_id = ctx.user.id
        link.status = "active"
        link.consented_at = utcnow()
        link.invite_token_hash = None
    family.controls_for(db, link.child_user_id)
    audit.record(db, "family.guardian_consent_given", actor_user_id=ctx.user.id, target_type="user", target_id=link.child_user_id, request=request)
    db.flush()
    out = _child_out(db, link)
    db.commit()
    return out


@router.get("/children/{child_id}", response_model=ChildOut)
def get_child(child_id: str, ctx: AuthContext = Depends(_parent), db: Session = Depends(get_db)) -> ChildOut:
    link = family.active_link(db, ctx.user.id, child_id)
    out = _child_out(db, link)
    db.commit()
    return out


@router.patch("/children/{child_id}/controls", response_model=ControlsOut)
def update_controls(
    child_id: str,
    body: ControlsUpdateIn,
    request: Request,
    ctx: AuthContext = Depends(_parent),
    _recent: AuthContext = Depends(require_recent_password),
    db: Session = Depends(get_db),
) -> ControlsOut:
    family.active_link(db, ctx.user.id, child_id)
    controls = family.controls_for(db, child_id)
    changes = body.model_dump(exclude_unset=True, exclude={"clear_hours"})
    if (changes.get("allowed_start") is None) != (changes.get("allowed_end") is None) and ("allowed_start" in changes or "allowed_end" in changes):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Set both a start time and an end time.")
    for key, value in changes.items():
        if value is not None:
            setattr(controls, key, value)
    if body.clear_hours:
        controls.allowed_start = controls.allowed_end = None
    controls.updated_by = ctx.user.id
    audit.record(db, "family.controls_updated", actor_user_id=ctx.user.id, target_type="user", target_id=child_id, request=request,
                 details={"fields": sorted(changes) + (["allowed_hours_cleared"] if body.clear_hours else [])})
    db.commit()
    return _controls_out(controls)


@router.post("/children/{child_id}/password", status_code=status.HTTP_204_NO_CONTENT)
def reset_child_password(
    child_id: str,
    body: ChildPasswordIn,
    request: Request,
    ctx: AuthContext = Depends(_parent),
    _recent: AuthContext = Depends(require_recent_password),
    db: Session = Depends(get_db),
) -> Response:
    """Only for accounts the guardian created (those children usually have no email to reset with)."""
    link = family.active_link(db, ctx.user.id, child_id)
    if link.consent_method != "parent_created":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This student manages their own password. They can use Forgot password.")
    problem = validate_password_strength(body.new_password)
    if problem:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, problem)
    child = db.get(User, child_id)
    assert child is not None
    child.password_hash = hash_password(body.new_password)
    for s in db.scalars(select(UserSession).where(UserSession.user_id == child_id, UserSession.revoked_at.is_(None))):
        s.revoked_at = utcnow()
    audit.record(db, "family.child_password_reset", actor_user_id=ctx.user.id, target_type="user", target_id=child_id, request=request)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/children/{child_id}/unlink", status_code=status.HTTP_204_NO_CONTENT)
def unlink_child(
    child_id: str,
    request: Request,
    ctx: AuthContext = Depends(_parent),
    _recent: AuthContext = Depends(require_recent_password),
    db: Session = Depends(get_db),
) -> Response:
    link = family.active_link(db, ctx.user.id, child_id)
    if link.consent_method == "parent_created":
        others = db.scalar(select(func.count(ParentChildLink.id)).where(
            ParentChildLink.child_user_id == child_id, ParentChildLink.status == "active", ParentChildLink.id != link.id))
        if not others:
            raise HTTPException(status.HTTP_409_CONFLICT, "You created this account and are its only guardian, so it cannot be unlinked. Contact support to close it.")
    link.status, link.revoked_at = "revoked", utcnow()
    audit.record(db, "family.child_unlinked", actor_user_id=ctx.user.id, target_type="user", target_id=child_id, request=request)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/children/{child_id}/conversations", response_model=list[ConversationOut])
def child_conversations(child_id: str, ctx: AuthContext = Depends(_parent), db: Session = Depends(get_db)) -> list[ConversationOut]:
    family.active_link(db, ctx.user.id, child_id)
    rows = db.scalars(select(AIConversation).where(AIConversation.user_id == child_id).order_by(AIConversation.updated_at.desc()).limit(50))
    return [_conv_out(c) for c in rows]


@router.get("/children/{child_id}/conversations/{conversation_id}/messages", response_model=list[MessageOut])
def child_messages(child_id: str, conversation_id: str, request: Request, ctx: AuthContext = Depends(_parent), db: Session = Depends(get_db)) -> list[MessageOut]:
    family.active_link(db, ctx.user.id, child_id)
    conv = db.get(AIConversation, conversation_id)
    if conv is None or conv.user_id != child_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found.")
    audit.record(db, "family.child_conversation_viewed", actor_user_id=ctx.user.id, target_type="ai_conversation", target_id=conv.id, request=request)
    db.commit()
    rows = db.scalars(select(AIMessage).where(AIMessage.conversation_id == conv.id).order_by(AIMessage.created_at, AIMessage.id))
    return [_msg_out(m) for m in rows]


@router.post("/children/{child_id}/delete", status_code=204)
def delete_child_account(child_id: str, body: dict, request: Request, ctx: AuthContext = Depends(_parent), db: Session = Depends(get_db)) -> None:
    """A guardian permanently deletes a linked child's account (anonymised like a self-deletion)."""
    from app.core.security import verify_password
    from app.models.user import User as _User
    from app.services import account

    link = family.active_link(db, ctx.user.id, child_id)
    if str(body.get("confirm", "")) != "DELETE":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Type DELETE to confirm.")
    if not verify_password(str(body.get("password", ""))[:256], ctx.user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "That password is not correct.")
    child = db.get(_User, child_id)
    if child is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Child not found.")
    others = db.scalar(select(ParentChildLink.id).where(ParentChildLink.child_user_id == child_id, ParentChildLink.status == "active",
                                                        ParentChildLink.id != link.id).limit(1))
    if others:
        raise HTTPException(status.HTTP_409_CONFLICT, "Another guardian is also linked to this child. Both guardians must agree; please contact support.")
    account.require_no_blockers(db, child)
    audit.record(db, "account.deleted_by_guardian", actor_user_id=ctx.user.id, target_type="user", target_id=child_id, request=request)
    account.delete_account(db, child)
    db.commit()


@router.get("/children/{child_id}/report")
def child_report(child_id: str, days: int = 7, ctx: AuthContext = Depends(_parent), db: Session = Depends(get_db)) -> dict:
    from app.reports.learner import learner_report

    family.active_link(db, ctx.user.id, child_id)
    return learner_report(db, child_id, 30 if days == 30 else 7).model_dump(mode="json")


@router.get("/children/{child_id}/achievements")
def child_achievements(child_id: str, ctx: AuthContext = Depends(_parent), db: Session = Depends(get_db)) -> dict:
    from app.reports.achievements import achievements

    family.active_link(db, ctx.user.id, child_id)
    result = achievements(db, child_id).model_dump(mode="json")
    db.commit()
    return result


@router.get("/children/{child_id}/bookings")
def child_bookings(child_id: str, ctx: AuthContext = Depends(_parent), db: Session = Depends(get_db)) -> list:
    from app.api.marketplace import guardian_bookings

    return [b.model_dump(mode="json") for b in guardian_bookings(db, ctx.user.id, child_id)]


@router.get("/children/{child_id}/homework")
def child_homework(child_id: str, ctx: AuthContext = Depends(_parent), db: Session = Depends(get_db)) -> list:
    """A linked child's homework from tutors: what was set, the hand-in and the mark."""
    from app.api.homework import child_homework as homework_of

    family.active_link(db, ctx.user.id, child_id)
    return [h.model_dump(mode="json") for h in homework_of(db, child_id)]


class ChildReviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=1000)


@router.post("/bookings/{booking_id}/review", status_code=status.HTTP_201_CREATED)
def review_child_booking(booking_id: str, body: ChildReviewIn, ctx: AuthContext = Depends(_parent), db: Session = Depends(get_db)) -> dict:
    from app.api.marketplace import guardian_review

    return guardian_review(db, ctx.user, booking_id, body.rating, body.comment).model_dump(mode="json")


@router.get("/children/{child_id}/exams")
def child_exams(child_id: str, ctx: AuthContext = Depends(_parent), db: Session = Depends(get_db)) -> dict:
    """A linked child's real exam and practice results (no answers, just scores)."""
    from app.api.exams import attempt_summaries, progress_for

    from app.api.study_plan import child_plan

    family.active_link(db, ctx.user.id, child_id)
    out = {"progress": progress_for(db, child_id).model_dump(), "attempts": [a.model_dump(mode="json") for a in attempt_summaries(db, child_id, 30)],
           "plan": child_plan(db, child_id)}
    db.commit()
    return out


# --- Student side ------------------------------------------------------------------
@router.post("/guardian-invite", status_code=status.HTTP_202_ACCEPTED)
def resend_guardian_invite(body: GuardianInviteIn, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict[str, str]:
    """An under-18 student (re)sends the consent request to a guardian."""
    if not family.is_minor(db, ctx.user.id):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only students under 18 need a guardian.")
    if family.guardian_status(db, ctx.user.id) == "active":
        raise HTTPException(status.HTTP_409_CONFLICT, "Your guardian has already approved your account.")
    if (ctx.user.email or "").lower() == body.guardian_email.lower():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please use your parent or guardian's own email address.")
    if not limiter.hit(f"guardian-invite:{ctx.user.id}", 3, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Please wait an hour before sending another invitation.")
    user = db.get(User, ctx.user.id)
    assert user is not None
    send_guardian_invite(db, user, body.guardian_email)
    audit.record(db, "family.guardian_invite_sent", actor_user_id=user.id, target_type="user", target_id=user.id, request=request)
    db.commit()
    return {"message": say("We sent the invitation. Ask your parent or guardian to check their email.")}


# --- This week (parents' weekly report in the app) ---------------------------------------------------
@router.get("/weekly")
def weekly(ctx: AuthContext = Depends(_parent), db: Session = Depends(get_db)) -> dict:
    """Each linked child's last 7 days next to the 7 days before, their streak, class homework,
    and anything waiting for the parent (class requests, lesson approvals)."""
    from app.api.classes import _homework, _result
    from app.models.classroom import ClassMember, Classroom
    from app.models.marketplace import Booking
    from app.reports.achievements import achievements
    from app.reports.learner import learner_report
    from app.reports.tutor_lessons import week_homework, week_lessons

    children = []
    links = db.scalars(select(ParentChildLink).where(ParentChildLink.parent_user_id == ctx.user.id, ParentChildLink.status == "active"))
    for link in links:
        child = db.get(User, link.child_user_id)
        if child is None or not child.is_active:
            continue
        now, before = learner_report(db, child.id, 7), learner_report(db, child.id, 7, before_days=7)
        a = achievements(db, child.id)

        def nums(r):  # noqa: ANN001, ANN202
            return {"days_active": r.days_active, "ai_messages": r.ai_messages, "practice_sets": r.practice_sets,
                    "exams_finished": r.exams_finished, "exam_average_percent": r.exam_average_percent, "lessons_completed": r.lessons_completed}

        homework = []
        for m in db.scalars(select(ClassMember).where(ClassMember.student_id == child.id, ClassMember.status == "active")):
            c = db.get(Classroom, m.class_id)
            if c is None or c.status != "active":
                continue
            for h in _homework(db, c.id)[:10]:
                r = _result(db, h, child.id)
                homework.append({"class_name": c.name, "title": h.title, "due_at": as_utc(h.due_at).isoformat() if h.due_at else None,
                                 "status": r["status"], "best_percent": r["best_percent"], "late": r["late"]})
        waiting_classes = db.scalars(select(ClassMember.id).where(ClassMember.student_id == child.id, ClassMember.status == "pending_guardian")).all()
        waiting_lessons = db.scalars(select(Booking.id).where(Booking.student_user_id == child.id, Booking.status == "pending_guardian")).all()
        children.append({
            "id": child.id, "name": child.profile.full_name if child.profile else "",
            "period_start": now.period_start.isoformat(), "period_end": now.period_end.isoformat(),
            "this_week": nums(now), "last_week": nums(before), "activity": [d.model_dump(mode="json") for d in now.activity],
            "streak": a.current_streak, "active_today": a.active_today,
            "strongest": now.strongest, "needs_practice": now.needs_practice,
            "homework": homework, "waiting": {"class_requests": len(waiting_classes), "lesson_approvals": len(waiting_lessons)},
            "tutor_lessons": week_lessons(db, child.id, now.period_start, now.period_end),
            "tutor_homework": week_homework(db, child.id, now.period_start, now.period_end),
        })
    db.commit()  # badges seen for the first time are recorded
    return {"children": children}


@router.post("/bookings/{booking_id}/{decision}")
def decide_child_booking(booking_id: str, decision: str, request: Request, body: dict | None = None,
                         ctx: AuthContext = Depends(_parent), db: Session = Depends(get_db)) -> dict:
    from app.api.marketplace import guardian_decide

    if decision not in ("approve", "decline"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found.")
    reason = str((body or {}).get("reason", ""))[:500]
    series = (body or {}).get("series") is True
    return guardian_decide(db, ctx.user, booking_id, decision == "approve", reason, request, series=series).model_dump(mode="json")
