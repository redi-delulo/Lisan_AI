"""Account data export and account deletion (app-store and privacy requirement).

Deletion anonymises rather than removes the user row: payment, payout and booking records must be
kept for accounting and for the other person in a lesson, and they point at the user row. Everything
personal is removed or cleared:

- sign-in: email, username, password, 2-step secrets, sessions and email tokens
- profile: name becomes "Deleted user"; country and learning settings cleared
- learning data: AI conversations and messages, practice items, quiz attempts
- family: student profile, parent links and controls
- tutor: profile text, identity/qualification documents (files deleted from storage), availability, payout account
- roles
"""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.models.achievement import OfflineStudyDay, UserBadge
from app.models.notice import Notice
from app.models.classroom import ClassMember, Classroom, Homework
from app.services.notices import notice_out
from app.models.ai import AIConversation, AIMessage, AIPracticeItem, AIUsageRecord
from app.models.base import as_utc, utcnow
from app.models.exams import Attempt, AttemptAnswer
from app.models.family import ParentChildLink, ParentControls, StudentProfile
from app.models.reviews import ReviewCard
from app.models.goals import LearningGoal, StreakFreeze
from app.models.placement import PlacementTest
from app.models.classroom import Duel, DuelTurn
from app.models.marketplace import AvailabilityExtra, AvailabilitySlot, LessonHomework, LessonHomeworkSubmission, StudyPlan, GroupWaitlist, LessonNote, Certificate, TutorMonthlyReport, Booking, CalendarFeed, GroupLesson, MessageThread, Referral, ReferralCode, TutorDocument, TutorMessage, TutorProfile, TutorReview
from app.models.membership import Subscription
from app.models.moderation import Report
from app.models.payments import GiftCard, Payment, Payout, PayoutAccount
from app.models.rbac import Role, UserRole
from app.models.school import StoredFile
from app.services import photos
from app.models.user import AuthToken, User, UserSession
from app.payments.service import earnings
from app.services.storage import get_storage
from app.i18n import join_texts, tx

DELETED_NAME = "Deleted user"


def _iso(v: Any) -> Any:
    return as_utc(v).isoformat() if hasattr(v, "tzinfo") and v is not None else v


def export_data(db: Session, user: User) -> dict[str, Any]:
    """Everything we hold about this person, in a readable JSON shape."""
    p = user.profile
    convs = []
    for c in db.scalars(select(AIConversation).where(AIConversation.user_id == user.id).order_by(AIConversation.created_at)):
        msgs = db.scalars(select(AIMessage).where(AIMessage.conversation_id == c.id).order_by(AIMessage.created_at))
        convs.append({"title": c.title, "learning_language": c.learning_language, "created_at": _iso(c.created_at),
                      "messages": [{"role": m.role, "content": m.content, "feedback": m.feedback, "at": _iso(m.created_at)} for m in msgs]})
    attempts = []
    for a in db.scalars(select(Attempt).where(Attempt.user_id == user.id).order_by(Attempt.started_at)):
        answers = db.scalars(select(AttemptAnswer).where(AttemptAnswer.attempt_id == a.id))
        attempts.append({"title": a.title, "status": a.status, "score": a.score, "max_score": a.max_score, "started_at": _iso(a.started_at),
                         "answers": [{"response": x.response, "correct": x.is_correct} for x in answers]})
    tutor = db.scalar(select(TutorProfile).where(TutorProfile.user_id == user.id))
    roles = [r for r, in db.execute(select(Role.key).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == user.id))]
    student = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
    threads = []
    th_cond = [MessageThread.user_id == user.id] + ([MessageThread.tutor_profile_id == tutor.id] if tutor else [])
    for th in db.scalars(select(MessageThread).where(or_(*th_cond)).order_by(MessageThread.created_at)):
        side = "user" if th.user_id == user.id else "tutor"
        threads.append({"you_are": "student or parent" if side == "user" else "tutor", "started_at": _iso(th.created_at),
                        "messages": [{"from": "you" if m.sender == side else "them", "text": m.body, "at": _iso(m.created_at)}
                                     for m in db.scalars(select(TutorMessage).where(TutorMessage.thread_id == th.id).order_by(TutorMessage.created_at))]})
    return {
        "exported_at": utcnow().isoformat(),
        "account": {"email": user.email, "username": user.username, "created_at": _iso(user.created_at), "email_verified": user.email_verified_at is not None,
                    "two_step_verification": user.mfa_enabled_at is not None, "roles": roles},
        "profile": {"full_name": p.full_name, "preferred_language": p.preferred_language, "learning_language": p.learning_language,
                    "proficiency_level": p.proficiency_level, "country": p.country, "time_zone": p.time_zone,
                    "date_of_birth": student.date_of_birth.isoformat() if student else None, "grade_level": student.grade_level if student else None},
        "ai_conversations": convs,
        "practice": [{"kind": x.kind, "language": x.language, "your_answer": x.student_answer, "correct": x.is_correct, "at": _iso(x.created_at)}
                     for x in db.scalars(select(AIPracticeItem).where(AIPracticeItem.user_id == user.id))],
        "quiz_attempts": attempts,
        "badges": [{"badge": b.badge_key, "earned_at": _iso(b.earned_at)} for b in db.scalars(select(UserBadge).where(UserBadge.user_id == user.id))],
        "offline_study_days": [d.isoformat() for d in db.scalars(select(OfflineStudyDay.day).where(OfflineStudyDay.user_id == user.id))],
        "notices": [notice_out(n) for n in db.scalars(select(Notice).where(Notice.user_id == user.id).order_by(Notice.created_at))],
        "classes_joined": [{"class": (db.get(Classroom, m.class_id).name if db.get(Classroom, m.class_id) else None), "status": m.status,
                            "joined_at": _iso(m.joined_at)} for m in db.scalars(select(ClassMember).where(ClassMember.student_id == user.id))],
        "classes_teaching": [{"name": c.name, "status": c.status, "created_at": _iso(c.created_at)}
                             for c in db.scalars(select(Classroom).where(Classroom.teacher_id == user.id))],
        "lessons_as_student": [{"subject": b.subject, "start_at": _iso(b.start_at), "status": b.status, "price": b.price_amount, "note": b.note}
                               for b in db.scalars(select(Booking).where(Booking.student_user_id == user.id))],
        "payments": [{"purpose": x.purpose, "amount": x.amount_cents / 100, "currency": x.currency, "status": x.status, "at": _iso(x.created_at)}
                     for x in db.scalars(select(Payment).where(Payment.payer_user_id == user.id))],
        "memberships": [{"plan": s.plan_name, "starts_at": _iso(s.starts_at), "ends_at": _iso(s.ends_at), "status": s.status}
                        for s in db.scalars(select(Subscription).where(Subscription.user_id == user.id))],
        "reviews_written": [{"rating": r.rating, "comment": r.comment} for r in db.scalars(select(TutorReview).where(TutorReview.student_user_id == user.id))],
        "reports_made": [{"about": r.target_type, "reason": r.reason, "details": r.details, "status": r.status} for r in db.scalars(select(Report).where(Report.reporter_user_id == user.id))],
        "tutor_profile": None if tutor is None else {
            "status": tutor.status, "headline": tutor.headline, "bio": tutor.bio, "subjects": tutor.subjects, "hourly_rate": tutor.hourly_rate,
            "documents": [d.kind for d in db.scalars(select(TutorDocument).where(TutorDocument.tutor_profile_id == tutor.id))],
        },
        "messages_with_tutors": threads,
        "group_lessons_taught": [] if tutor is None else [
            {"title": g.title, "subject": g.subject, "start_at": _iso(g.start_at), "seats": g.seats, "price": g.price_amount, "status": g.status}
            for g in db.scalars(select(GroupLesson).where(GroupLesson.tutor_profile_id == tutor.id).order_by(GroupLesson.start_at))],
        "calendar_link_on": db.scalar(select(CalendarFeed.id).where(CalendarFeed.user_id == user.id)) is not None,
        "invite_code": db.scalar(select(ReferralCode.code).where(ReferralCode.user_id == user.id)),
        "friends_invited": len(db.scalars(select(Referral.id).where(Referral.referrer_user_id == user.id)).all()),
        "invited_by_a_friend": db.scalar(select(Referral.id).where(Referral.referred_user_id == user.id)) is not None,
        "gifts_bought": [{"amount_cents": g.amount_cents, "recipient_name": g.recipient_name, "status": g.status, "created_at": _iso(g.created_at)}
                         for g in db.scalars(select(GiftCard).where(GiftCard.buyer_user_id == user.id))],
        "gifts_received": [{"amount_cents": g.amount_cents, "claimed_at": _iso(g.claimed_at) if g.claimed_at else None, "expires_at": _iso(g.expires_at) if g.expires_at else None}
                           for g in db.scalars(select(GiftCard).where(GiftCard.owner_user_id == user.id))],
        "group_waiting_lists": len(db.scalars(select(GroupWaitlist.id).where(GroupWaitlist.user_id == user.id, GroupWaitlist.status == "waiting")).all()),
        "weekly_goal": [{"kind": g.kind, "target": g.target} for g in db.scalars(select(LearningGoal).where(LearningGoal.user_id == user.id))],
        "streak_freezes": [f.day.isoformat() for f in db.scalars(select(StreakFreeze).where(StreakFreeze.user_id == user.id))],
        "placement_tests": [{"subject_id": t.subject_id, "start_grade": t.start_grade, "result_grade": t.result_grade, "status": t.status,
                             "started_at": t.started_at.isoformat()} for t in db.scalars(select(PlacementTest).where(PlacementTest.user_id == user.id))],
        "quiz_duels": [{"class_id": d.class_id, "status": d.status, "won": d.winner_id == user.id, "created_at": d.created_at.isoformat()}
                       for d in db.scalars(select(Duel).where((Duel.challenger_id == user.id) | (Duel.opponent_id == user.id)))],
        "word_cards": [{"language": c.language, "front": c.front, "back": c.back, "example": c.example, "due_at": c.due_at.isoformat()}
                       for c in db.scalars(select(ReviewCard).where(ReviewCard.user_id == user.id))],
        "monthly_reports_about_me": [{"month": r.month, "progress": r.progress, "next_steps": r.next_steps}
                                     for r in db.scalars(select(TutorMonthlyReport).where(TutorMonthlyReport.student_user_id == user.id))],
        "lesson_notes": [{"booking_id": n.booking_id, "text": n.text} for n in db.scalars(select(LessonNote).where(LessonNote.user_id == user.id))],
        "certificates": [{"code": c.code, "title": c.title, "detail": c.detail, "issued_at": c.issued_at.isoformat(), "revoked": c.revoked_at is not None}
                         for c in db.scalars(select(Certificate).where(Certificate.user_id == user.id))],
        "study_plan": next(({"exam_name": p.exam_name, "exam_date": p.exam_date.isoformat(), "minutes_per_day": p.minutes_per_day, "days": p.days}
                            for p in db.scalars(select(StudyPlan).where(StudyPlan.user_id == user.id))), None),
        "homework_handed_in": [{"homework": h.title, "text": hs.text, "submitted_at": _iso(hs.submitted_at), "score": hs.score, "feedback": hs.feedback}
                               for hs, h in db.execute(select(LessonHomeworkSubmission, LessonHomework).join(LessonHomework, LessonHomework.id == LessonHomeworkSubmission.homework_id)
                                                       .where(LessonHomeworkSubmission.student_user_id == user.id))],
        "children": [{"child_user_id": link.child_user_id, "status": link.status}
                     for link in db.scalars(select(ParentChildLink).where(ParentChildLink.parent_user_id == user.id))],
    }


def deletion_blockers(db: Session, user: User) -> list[str]:
    """Things the person must sort out first, in plain words. Empty list = can delete now."""
    problems = []
    kids = db.scalars(select(ParentChildLink).where(ParentChildLink.parent_user_id == user.id, ParentChildLink.status == "active")).all()
    if kids:
        problems.append(tx("You are the parent or guardian of a child account. Delete each child's account in Family first."))
    upcoming_paid = db.scalar(select(Booking.id).where(Booking.student_user_id == user.id, Booking.status == "accepted",
                                                       Booking.payment_status == "paid", Booking.start_at > utcnow()).limit(1))
    if upcoming_paid:
        problems.append(tx("You have a paid lesson coming up. Cancel it first (it is refunded if you cancel at least 24 hours before)."))
    tutor = db.scalar(select(TutorProfile).where(TutorProfile.user_id == user.id))
    if tutor is not None:
        if db.scalar(select(Booking.id).where(Booking.tutor_profile_id == tutor.id, Booking.status.in_(("requested", "accepted")), Booking.start_at > utcnow()).limit(1)):
            problems.append(tx("You have lessons with students coming up. Decline or cancel them first."))
        e = earnings(db, tutor.id)
        if e.pending_cents or e.available_cents or e.requested_cents:
            problems.append(tx("You still have tutor earnings. Request your payout and wait until it is paid, or contact support."))
    if db.scalar(select(Payment.id).where(Payment.payer_user_id == user.id, Payment.status == "refund_pending").limit(1)):
        problems.append(tx("A refund to you is still being sent. Please wait until you receive it."))
    return problems


def delete_account(db: Session, user: User) -> None:
    """Anonymise the account. Callers check deletion_blockers() and permissions first."""
    storage = get_storage()
    # Learning data
    for conv_id, in db.execute(select(AIConversation.id).where(AIConversation.user_id == user.id)):
        db.execute(delete(AIMessage).where(AIMessage.conversation_id == conv_id))
    db.execute(delete(AIConversation).where(AIConversation.user_id == user.id))
    db.execute(delete(AIPracticeItem).where(AIPracticeItem.user_id == user.id))
    db.execute(delete(OfflineStudyDay).where(OfflineStudyDay.user_id == user.id))
    db.execute(delete(Notice).where(Notice.user_id == user.id))
    db.execute(delete(ClassMember).where(ClassMember.student_id == user.id))
    for cid in db.scalars(select(Classroom.id).where(Classroom.teacher_id == user.id)).all():
        db.execute(delete(Homework).where(Homework.class_id == cid))
        db.execute(delete(ClassMember).where(ClassMember.class_id == cid))
        db.execute(delete(Classroom).where(Classroom.id == cid))
    db.execute(delete(UserBadge).where(UserBadge.user_id == user.id))
    db.execute(delete(CalendarFeed).where(CalendarFeed.user_id == user.id))
    db.execute(delete(ReferralCode).where(ReferralCode.user_id == user.id))
    db.execute(delete(StudyPlan).where(StudyPlan.user_id == user.id))
    db.execute(delete(GroupWaitlist).where(GroupWaitlist.user_id == user.id))
    db.execute(delete(LessonNote).where(LessonNote.user_id == user.id))
    db.execute(delete(ReviewCard).where(ReviewCard.user_id == user.id))
    db.execute(delete(LearningGoal).where(LearningGoal.user_id == user.id))
    db.execute(delete(StreakFreeze).where(StreakFreeze.user_id == user.id))
    db.execute(delete(PlacementTest).where(PlacementTest.user_id == user.id))
    duel_ids = list(db.scalars(select(Duel.id).where((Duel.challenger_id == user.id) | (Duel.opponent_id == user.id))))
    if duel_ids:
        db.execute(delete(DuelTurn).where(DuelTurn.duel_id.in_(duel_ids)))
        db.execute(delete(Duel).where(Duel.id.in_(duel_ids)))
    db.execute(delete(TutorMonthlyReport).where(TutorMonthlyReport.student_user_id == user.id))
    db.execute(delete(Certificate).where(Certificate.user_id == user.id))  # a deleted account's certificates no longer check as valid
    # Gifts they bought keep their amounts for the books, without the receiver's email or the message.
    for g in db.scalars(select(GiftCard).where(GiftCard.buyer_user_id == user.id)):
        g.recipient_email, g.message = None, ""
    for hs in db.scalars(select(LessonHomeworkSubmission).where(LessonHomeworkSubmission.student_user_id == user.id)).all():
        f = db.get(StoredFile, hs.file_id) if hs.file_id else None
        db.delete(hs)
        if f is not None:
            try:
                storage.delete(f.storage_key)
            except OSError:
                pass
            db.delete(f)
    # Messages with tutors: the person's own conversations (and those about their children) go.
    th_ids = list(db.scalars(select(MessageThread.id).where(or_(MessageThread.user_id == user.id, MessageThread.child_user_id == user.id))))
    if th_ids:
        db.execute(delete(TutorMessage).where(TutorMessage.thread_id.in_(th_ids)))
        db.execute(delete(MessageThread).where(MessageThread.id.in_(th_ids)))
    # Cost records stay for provider billing, without the link to the person.
    db.query(AIUsageRecord).filter(AIUsageRecord.user_id == user.id).update({AIUsageRecord.user_id: None}, synchronize_session=False)
    for att_id, in db.execute(select(Attempt.id).where(Attempt.user_id == user.id)):
        db.execute(delete(AttemptAnswer).where(AttemptAnswer.attempt_id == att_id))
    db.execute(delete(Attempt).where(Attempt.user_id == user.id))
    # Lessons that haven't happened: cancel (unpaid only — blockers stop deletion with paid ones)
    for b in db.scalars(select(Booking).where(Booking.student_user_id == user.id, Booking.status.in_(("pending_guardian", "requested", "accepted")))):
        b.status, b.status_reason, b.cancelled_by = "cancelled", "The student deleted their account.", "student"
        if b.payment_status == "awaiting_payment":
            b.payment_status = "not_required"
        b.note = ""
    for r in db.scalars(select(TutorReview).where(TutorReview.student_user_id == user.id)):
        r.comment = ""
    # Family
    db.execute(delete(ParentControls).where(ParentControls.child_user_id == user.id))
    db.execute(delete(ParentChildLink).where(or_(ParentChildLink.child_user_id == user.id, ParentChildLink.parent_user_id == user.id)))
    db.execute(delete(StudentProfile).where(StudentProfile.user_id == user.id))
    # Tutor
    tutor = db.scalar(select(TutorProfile).where(TutorProfile.user_id == user.id))
    if tutor is not None:
        for d in db.scalars(select(TutorDocument).where(TutorDocument.tutor_profile_id == tutor.id)).all():
            f = db.get(StoredFile, d.file_id)
            db.delete(d)
            if f is not None:
                try:
                    storage.delete(f.storage_key)
                except OSError:
                    pass
                db.delete(f)
        db.execute(delete(AvailabilitySlot).where(AvailabilitySlot.tutor_profile_id == tutor.id))
        db.execute(delete(AvailabilityExtra).where(AvailabilityExtra.tutor_profile_id == tutor.id))
        for g in db.scalars(select(GroupLesson).where(GroupLesson.tutor_profile_id == tutor.id, GroupLesson.status == "open")):
            g.status, g.status_reason = "cancelled", "The tutor deleted their account."
        # A tutor's answers in conversations go; the other person keeps their own messages.
        tutor_threads = list(db.scalars(select(MessageThread.id).where(MessageThread.tutor_profile_id == tutor.id)))
        if tutor_threads:
            db.execute(delete(TutorMessage).where(TutorMessage.thread_id.in_(tutor_threads), TutorMessage.sender == "tutor"))
            db.query(MessageThread).filter(MessageThread.id.in_(tutor_threads)).update({MessageThread.blocked_by: "tutor"}, synchronize_session=False)
        db.execute(delete(PayoutAccount).where(PayoutAccount.tutor_profile_id == tutor.id))
        tutor.status, tutor.headline, tutor.bio, tutor.subjects, tutor.date_of_birth, tutor.minors_cleared = "deleted", "", "", [], None, False
    # Payout snapshots keep amounts and references; remove the encrypted account number.
    if tutor is not None:
        for po in db.scalars(select(Payout).where(Payout.tutor_profile_id == tutor.id)):
            po.account_number_enc, po.account_name = "", DELETED_NAME
    # Sign-in and identity
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    db.execute(delete(AuthToken).where(AuthToken.user_id == user.id))
    db.execute(delete(UserRole).where(UserRole.user_id == user.id))
    user.email = user.username = user.password_hash = user.mfa_secret_encrypted = None
    user.mfa_enabled_at, user.mfa_recovery_hashes, user.is_active, user.deleted_at = None, None, False, utcnow()
    p = user.profile
    photos.remove_photo(db, user)
    p.full_name, p.country, p.learning_language, p.proficiency_level, p.weekly_report_email = DELETED_NAME, None, None, None, False
    p.study_reminder, p.study_reminder_email = False, False


def require_no_blockers(db: Session, user: User) -> None:
    problems = deletion_blockers(db, user)
    if problems:
        raise HTTPException(status.HTTP_409_CONFLICT, join_texts(problems))
