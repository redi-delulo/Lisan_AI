"""Tutor badges and promotions.

Badges only say what our team checked, or what Lisan's own records show:
- id_checked:          an identity document our team accepted
- background_checked:  a police clearance / background check our team accepted (needed to teach children)
- qualification:       each qualification document our team accepted, with what it is (e.g. "BEd Mathematics")
- lessons_taught:      50+ lessons marked as done on Lisan (the number is shown)
Years of experience are what the tutor says; they are shown as such, never as a checked badge.

Promotions are for new students only (no earlier lesson with this tutor that was booked, done or happening):
- first_discount: promo_percent (10–50 %, steps of 5) off their first lesson
- trial:          a 30-minute first lesson for trial_price (0 = free)
The tutor pays for the promotion: their share is worked out from the lower price, as for any lesson.
"""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.marketplace import OPEN_BOOKING_STATUSES, Booking, TutorDocument, TutorProfile

LESSONS_BADGE = 50
TRIAL_MINUTES = 30


def badges_for(docs: list[TutorDocument], lessons_done: int) -> list[dict]:
    """docs: the tutor's accepted documents."""
    out = []
    kinds = {d.kind for d in docs}
    if "id_document" in kinds:
        out.append({"key": "id_checked", "label": "ID checked", "detail": ""})
    if "background_check" in kinds:
        out.append({"key": "background_checked", "label": "Background checked", "detail": ""})
    for d in sorted((d for d in docs if d.kind == "qualification"), key=lambda d: d.created_at):
        out.append({"key": "qualification", "label": "Qualification checked", "detail": d.title})
    if lessons_done >= LESSONS_BADGE:
        out.append({"key": "lessons_taught", "label": "Experienced on Lisan", "detail": str(lessons_done)})
    return out


def accepted_docs(db: Session, tutor_ids: list[str]) -> dict[str, list[TutorDocument]]:
    out: dict[str, list[TutorDocument]] = {}
    if tutor_ids:
        for d in db.scalars(select(TutorDocument).where(TutorDocument.tutor_profile_id.in_(tutor_ids), TutorDocument.status == "accepted")):
            out.setdefault(d.tutor_profile_id, []).append(d)
    return out


def promo_info(t: TutorProfile) -> dict | None:
    if t.promo_kind == "first_discount" and t.promo_percent > 0:
        return {"kind": "first_discount", "percent": t.promo_percent}
    if t.promo_kind == "trial":
        return {"kind": "trial", "minutes": TRIAL_MINUTES, "price": t.trial_price}
    return None


def is_new_student(db: Session, t: TutorProfile, student_id: str) -> bool:
    return not db.scalar(select(func.count(Booking.id)).where(Booking.tutor_profile_id == t.id, Booking.student_user_id == student_id,
                                                             Booking.status.in_((*OPEN_BOOKING_STATUSES, "completed"))))


def first_lesson_price(db: Session, t: TutorProfile, student_id: str, duration: int, normal: int) -> tuple[int, str | None]:
    """(price, promotion used) for a new student's first lesson; (normal, None) otherwise."""
    p = promo_info(t)
    if p is None or not is_new_student(db, t, student_id):
        return normal, None
    if p["kind"] == "first_discount":
        return normal - (normal * p["percent"]) // 100, "first_discount"
    if duration == TRIAL_MINUTES:
        return min(normal, t.trial_price), "trial"
    return normal, None
