"""Missed-lesson disputes: a tutor says they did come to a lesson the student marked as missed.

- The tutor can dispute within 72 hours of the student's report, while the money hasn't gone back yet.
- While a dispute is open, finance can't complete the refund.
- Finance staff (finance:manage, not the tutor themself) look at the video-room records (who was let into the room
  and when) and decide: refund the student (the refund goes ahead) or pay the tutor (the lesson counts as taught,
  the payment is kept and a package lesson is used).
- Everyone is told; every step is audited.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.lesson_moves import _tell_student_side, _tell_tutor
from app.api.marketplace import BookingOut, _booking_out
from app.api.schemas import StrictModel
from app.core.db import get_db
from app.i18n import tx
from app.models.base import as_utc, utcnow
from app.models.marketplace import Booking, LessonDispute, LessonJoin, TutorProfile
from app.models.payments import Payment
from app.models.user import User
from app.rbac.deps import AuthContext, require_permission
from app.services import audit
from app.services.notices import iso

router = APIRouter(tags=["disputes"])

DISPUTE_HOURS = 72


class DisputeIn(StrictModel):
    note: str = Field(min_length=10, max_length=1000)


class DecideIn(StrictModel):
    decision: Literal["refund", "pay_tutor"]
    note: str = Field(min_length=3, max_length=1000)


class DisputeOut(BaseModel):
    id: str
    booking_id: str
    status: str
    subject: str
    start_at: datetime
    end_at: datetime
    tutor_name: str
    student_name: str
    student_note: str          # what the student wrote when saying the tutor didn't come
    tutor_note: str
    reported_at: datetime | None
    created_at: datetime
    decision_note: str
    decided_at: datetime | None
    payment_status: str
    amount_cents: int
    joins: list[dict]          # [{role, joined_at, server}] — who was let into the video room, and when


def open_dispute(db: Session, booking_id: str) -> LessonDispute | None:
    return db.scalar(select(LessonDispute).where(LessonDispute.booking_id == booking_id, LessonDispute.status == "open"))


def dispute_info(db: Session, b: Booking, role: str) -> dict | None:
    """For the lesson card: whether the tutor can dispute, and an existing dispute's state."""
    d = db.scalar(select(LessonDispute).where(LessonDispute.booking_id == b.id))
    if d is not None:
        return {"status": d.status, "created_at": as_utc(d.created_at).isoformat(), "decision_note": d.decision_note if d.status != "open" else ""}
    if role == "tutor" and can_dispute(db, b):
        return {"status": "can_dispute", "until": (as_utc(b.no_show_at) + timedelta(hours=DISPUTE_HOURS)).isoformat()}  # type: ignore[arg-type]
    return None


def _money_back_pending(db: Session, b: Booking) -> bool:
    if b.package_id:
        return b.payment_status == "returned"
    if b.payment_status == "not_required":
        return True
    p = db.scalar(select(Payment).where(Payment.booking_id == b.id, Payment.status.in_(("refund_pending", "refunded"))).order_by(Payment.created_at.desc()))
    if p is None:
        return False
    # Waiting for finance, or paid only by a gift card (the gift went back at once and can be taken again).
    return p.status == "refund_pending" or p.amount_cents == 0


def can_dispute(db: Session, b: Booking) -> bool:
    if b.no_show_at is None or b.status != "cancelled" or utcnow() > as_utc(b.no_show_at) + timedelta(hours=DISPUTE_HOURS):
        return False
    return _money_back_pending(db, b)


def _out(db: Session, d: LessonDispute) -> DisputeOut:
    b = db.get(Booking, d.booking_id)
    t = db.get(TutorProfile, b.tutor_profile_id) if b else None
    tu = db.get(User, t.user_id) if t else None
    st = db.get(User, b.student_user_id) if b else None
    p = db.scalar(select(Payment).where(Payment.booking_id == d.booking_id).order_by(Payment.created_at.desc())) if b else None
    joins = [{"role": j.role, "joined_at": as_utc(j.joined_at).isoformat(), "server": j.server}
             for j in db.scalars(select(LessonJoin).where(LessonJoin.booking_id == d.booking_id).order_by(LessonJoin.joined_at))]
    return DisputeOut(id=d.id, booking_id=d.booking_id, status=d.status, subject=b.subject if b else "", start_at=as_utc(b.start_at) if b else as_utc(d.created_at),
                      end_at=as_utc(b.end_at) if b else as_utc(d.created_at), tutor_name=tu.profile.full_name if tu else "",
                      student_name=st.profile.full_name if st else "", student_note=b.status_reason if b else "", tutor_note=d.tutor_note,
                      reported_at=as_utc(b.no_show_at) if b and b.no_show_at else None, created_at=as_utc(d.created_at), decision_note=d.decision_note,
                      decided_at=as_utc(d.decided_at) if d.decided_at else None, payment_status=b.payment_status if b else "",
                      amount_cents=(p.amount_cents + p.gift_cents) if p else (b.price_amount * 100 if b else 0), joins=joins)


@router.post("/bookings/{booking_id}/dispute", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def dispute(booking_id: str, body: DisputeIn, request: Request, ctx: AuthContext = Depends(require_permission("tutor:teach")),
            db: Session = Depends(get_db)) -> BookingOut:
    b = db.get(Booking, booking_id)
    t = db.get(TutorProfile, b.tutor_profile_id) if b else None
    if b is None or t is None or t.user_id != ctx.user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    if db.scalar(select(LessonDispute.id).where(LessonDispute.booking_id == b.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "You already disputed this lesson.")
    if not can_dispute(db, b):
        raise HTTPException(status.HTTP_409_CONFLICT, tx("A missed lesson can be disputed for {hours} hours, before the money goes back.", hours=DISPUTE_HOURS))
    d = LessonDispute(booking_id=b.id, tutor_note=body.note.strip())
    db.add(d)
    db.flush()
    audit.record(db, "booking.dispute_opened", actor_user_id=ctx.user.id, target_type="booking", target_id=b.id, request=request)
    db.commit()
    _tell_student_side(db, b, "lesson.disputed", tutor=ctx.user.profile.full_name, subject=b.subject, when=iso(b.start_at))
    return _booking_out(db, b, "tutor")


@router.get("/admin/disputes", response_model=list[DisputeOut])
def list_disputes(ctx: AuthContext = Depends(require_permission("finance:read")), db: Session = Depends(get_db)) -> list[DisputeOut]:
    rows = db.scalars(select(LessonDispute).order_by((LessonDispute.status == "open").desc(), LessonDispute.created_at.desc()).limit(100))
    return [_out(db, d) for d in rows]


@router.post("/admin/disputes/{dispute_id}/decide", response_model=DisputeOut)
def decide(dispute_id: str, body: DecideIn, request: Request, ctx: AuthContext = Depends(require_permission("finance:manage")),
           db: Session = Depends(get_db)) -> DisputeOut:
    d = db.get(LessonDispute, dispute_id)
    if d is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dispute not found.")
    if d.status != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "This dispute was already decided.")
    b = db.get(Booking, d.booking_id)
    t = db.get(TutorProfile, b.tutor_profile_id) if b else None
    if b is None or t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    if t.user_id == ctx.user.id or b.student_user_id == ctx.user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Someone else must decide a dispute about your own lesson.")
    d.status, d.decision_note, d.decided_by, d.decided_at = ("refunded" if body.decision == "refund" else "tutor_paid"), body.note.strip(), ctx.user.id, utcnow()
    if body.decision == "pay_tutor":
        # The lesson counts as taught: undo the refund that was waiting.
        b.status, b.cancelled_by, b.status_reason = "completed", None, ""
        if b.package_id:
            b.payment_status = "paid"
        else:
            p = db.scalar(select(Payment).where(Payment.booking_id == b.id, Payment.status.in_(("refund_pending", "refunded"))).order_by(Payment.created_at.desc()))
            if p is not None and (p.status == "refund_pending" or p.amount_cents == 0):
                p.status, p.refund_reason, p.gift_returned_cents, p.refunded_at = "paid", "", 0, None
                b.payment_status = "paid"
    audit.record(db, "booking.dispute_decided", actor_user_id=ctx.user.id, target_type="booking", target_id=b.id, request=request,
                 details={"decision": body.decision})
    db.commit()
    params = {"subject": b.subject, "when": iso(b.start_at), "note": d.decision_note}
    if body.decision == "refund":
        _tell_tutor(db, b, "lesson.dispute_refund", **params)
        _tell_student_side(db, b, "lesson.dispute_refund_student", **params)
    else:
        _tell_tutor(db, b, "lesson.dispute_tutor_paid", **params)
        _tell_student_side(db, b, "lesson.dispute_tutor_paid_student", **params)
    if body.decision == "pay_tutor":
        from app.services.referrals import reward_if_due

        reward_if_due(db, b)
    return _out(db, d)

