"""Teacher marketplace (master prompt modules 7, 8, 12): verified tutor profiles, weekly
availability, booking requests with guardian approval for children, and reviews.

Rules:
- Only approved (verified) tutors are listed or bookable.
- Students under 18 can only book tutors an administrator has cleared to teach minors.
- Identity and background documents are private: only the tutor and verifiers see them.
- Reviews come only from completed bookings, one per booking: from the student, or from the parent for a child.
- Payments are not part of this phase; prices are stored as a snapshot on each booking.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.expression import false as sa_false

from app.models.base import Base, IdMixin, TimestampMixin, utcnow

OPEN_BOOKING_STATUSES = ("pending_guardian", "requested", "accepted")


class TutorProfile(IdMixin, TimestampMixin, Base):
    __tablename__ = "tutor_profiles"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    headline: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    bio: Mapped[str] = mapped_column(Text, default="", nullable=False)
    subjects: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    languages: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    grades: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)
    hourly_rate: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # whole units of `currency`
    currency: Mapped[str] = mapped_column(String(3), default="ETB", nullable=False)
    time_zone: Mapped[str] = mapped_column(String(64), default="Africa/Addis_Ababa", nullable=False)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    wants_to_teach_minors: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    minors_cleared: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="draft", nullable=False)  # draft | submitted | approved | rejected | suspended
    review_comment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Lesson packages (5 or 10 lessons paid at once): the tutor's discount in percent; 0 = no packages.
    package_discount: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    # A short intro video, shown on the tutor's page only after our team approved it.
    video_file_id: Mapped[str | None] = mapped_column(ForeignKey("files.id", ondelete="SET NULL"))
    video_status: Mapped[str] = mapped_column(String(16), default="none", server_default="none", nullable=False)  # none | pending | approved | rejected
    video_note: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    # When people who saved this tutor were last told about new free times (at most once a day).
    times_announced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The month (YYYY-MM) the tutor was last reminded to write monthly reports for, so it happens once.
    report_reminded_month: Mapped[str | None] = mapped_column(String(7))
    # Years of teaching the tutor says they have (shown as "says", not as a checked badge).
    years_experience: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    # A promotion for new students: none | first_discount (promo_percent off the first lesson) | trial (a 30-minute first lesson for trial_price).
    promo_kind: Mapped[str] = mapped_column(String(16), default="none", server_default="none", nullable=False)
    promo_percent: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    trial_price: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)


class TutorTimeOff(IdMixin, Base):
    """Whole days the tutor can't teach (holidays, exams), in the tutor's own time zone, first and last day included."""

    __tablename__ = "tutor_time_off"

    tutor_profile_id: Mapped[str] = mapped_column(ForeignKey("tutor_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    first_day: Mapped[date] = mapped_column(Date, nullable=False)
    last_day: Mapped[date] = mapped_column(Date, nullable=False)
    note: Mapped[str] = mapped_column(String(200), default="", server_default="", nullable=False)  # private to the tutor
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FavouriteTutor(IdMixin, Base):
    __tablename__ = "favourite_tutors"
    __table_args__ = (UniqueConstraint("user_id", "tutor_profile_id", name="uq_favourite_tutor"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    tutor_profile_id: Mapped[str] = mapped_column(ForeignKey("tutor_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class LessonPackage(IdMixin, TimestampMixin, Base):
    """5 or 10 lessons with one tutor, one length and one subject, paid at once. Lessons booked from it need no payment.
    A lesson cancelled in time goes back into the package; unused lessons can be refunded."""

    __tablename__ = "lesson_packages"

    student_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    payer_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))  # the student, or a child's parent
    tutor_profile_id: Mapped[str] = mapped_column(ForeignKey("tutor_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)  # 5 | 10
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    subject: Mapped[str] = mapped_column(String(60), nullable=False)
    discount_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    price_amount: Mapped[int] = mapped_column(Integer, nullable=False)  # whole units, for all the lessons
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    # awaiting_payment | active | refund_pending | refunded | cancelled (never paid)
    status: Mapped[str] = mapped_column(String(20), default="awaiting_payment", nullable=False)
    refunded_lessons: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)


class GroupLesson(IdMixin, TimestampMixin, Base):
    """One lesson for 2 to 6 students at once, at a time the tutor chose. Each student who joins gets a booking of their own
    (group_id set), paid, cancelled and reviewed on its own. Children's groups are only for children, adults' only for adults."""

    __tablename__ = "group_lessons"
    __table_args__ = (Index("ix_group_lessons_tutor_start", "tutor_profile_id", "start_at"),)

    tutor_profile_id: Mapped[str] = mapped_column(ForeignKey("tutor_profiles.id", ondelete="CASCADE"), nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    subject: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    seats: Mapped[int] = mapped_column(Integer, nullable=False)  # 2-6
    price_amount: Mapped[int] = mapped_column(Integer, nullable=False)  # whole units, for one seat
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    audience: Mapped[str] = mapped_column(String(10), nullable=False)  # adults | children
    status: Mapped[str] = mapped_column(String(12), default="open", server_default="open", nullable=False)  # open | cancelled | completed
    status_reason: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)


class MessageThread(IdMixin, Base):
    """Questions to a tutor before (or between) lessons. An adult writes for themselves; a parent may write about a child.
    Children can't message tutors. Tutors answer but can't start a thread. Contact details are not allowed."""

    __tablename__ = "message_threads"
    __table_args__ = (Index("ix_message_threads_user", "user_id", "last_message_at"), Index("ix_message_threads_tutor", "tutor_profile_id", "last_message_at"))

    tutor_profile_id: Mapped[str] = mapped_column(ForeignKey("tutor_profiles.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)  # the adult student or the parent
    child_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))  # when a parent writes about a child
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_message_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    user_read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    tutor_read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    blocked_by: Mapped[str | None] = mapped_column(String(8))  # user | tutor | admin
    reported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reported_by: Mapped[str | None] = mapped_column(String(8))  # user | tutor
    report_reason: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)


class TutorMessage(IdMixin, Base):
    __tablename__ = "tutor_messages"
    __table_args__ = (Index("ix_tutor_messages_thread", "thread_id", "created_at"),)

    thread_id: Mapped[str] = mapped_column(ForeignKey("message_threads.id", ondelete="CASCADE"), nullable=False)
    sender: Mapped[str] = mapped_column(String(8), nullable=False)  # user | tutor
    sender_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class CalendarFeed(IdMixin, Base):
    """A private link that calendar apps read to show someone's confirmed lessons. Only a hash of the secret is kept."""

    __tablename__ = "calendar_feeds"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AvailabilityExtra(IdMixin, Base):
    """A one-off extra free time (UTC), on top of the weekly hours: for example one Saturday morning."""

    __tablename__ = "availability_extras"
    __table_args__ = (Index("ix_availability_extras_tutor_start", "tutor_profile_id", "start_at"),)

    tutor_profile_id: Mapped[str] = mapped_column(ForeignKey("tutor_profiles.id", ondelete="CASCADE"), nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class LessonFile(IdMixin, Base):
    """A worksheet or other file a tutor shares with one lesson, or with a whole group lesson."""

    __tablename__ = "lesson_files"

    booking_id: Mapped[str | None] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), index=True)
    group_id: Mapped[str | None] = mapped_column(ForeignKey("group_lessons.id", ondelete="CASCADE"), index=True)
    file_id: Mapped[str] = mapped_column(ForeignKey("files.id", ondelete="RESTRICT"), nullable=False)
    uploaded_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ReferralCode(IdMixin, Base):
    """A person's own invite code (adults only)."""

    __tablename__ = "referral_codes"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Referral(IdMixin, Base):
    """Someone signed up with a friend's invite code. Both get a reward code after the new person's first paid lesson is done."""

    __tablename__ = "referrals"

    referrer_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    referred_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    rewarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LessonHomework(IdMixin, Base):
    """Homework a tutor sets after a lesson, for one lesson or a whole group lesson."""

    __tablename__ = "lesson_homework"

    tutor_profile_id: Mapped[str] = mapped_column(ForeignKey("tutor_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    booking_id: Mapped[str | None] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), index=True)
    group_id: Mapped[str | None] = mapped_column(ForeignKey("group_lessons.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    instructions: Mapped[str] = mapped_column(Text, default="", nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    # When the "due tomorrow" reminder went out to students who hadn't handed it in.
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LessonHomeworkSubmission(IdMixin, Base):
    """A student's answer to homework: some text and, if they like, one file. The tutor marks it once."""

    __tablename__ = "lesson_homework_submissions"
    __table_args__ = (UniqueConstraint("homework_id", "student_user_id", name="uq_lesson_homework_submissions_student"),)

    homework_id: Mapped[str] = mapped_column(ForeignKey("lesson_homework.id", ondelete="CASCADE"), index=True, nullable=False)
    student_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    file_id: Mapped[str | None] = mapped_column(ForeignKey("files.id", ondelete="SET NULL"))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    score: Mapped[int | None] = mapped_column(Integer)  # 0–100, optional
    feedback: Mapped[str] = mapped_column(Text, default="", nullable=False)
    marked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RescheduleRequest(IdMixin, Base):
    """A request to move a confirmed lesson to another time. The other side accepts or declines."""

    __tablename__ = "reschedule_requests"

    booking_id: Mapped[str] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), index=True, nullable=False)
    proposed_by: Mapped[str] = mapped_column(String(16), nullable=False)  # student | tutor
    by_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)  # pending | accepted | declined | withdrawn | expired
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StudyPlan(IdMixin, Base):
    """A student's own study plan towards an exam date: which subjects, how long a day and on which days.
    The tasks are worked out each day from real practice results; nothing is stored about them."""

    __tablename__ = "study_plans"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    exam_name: Mapped[str] = mapped_column(String(80), nullable=False)
    exam_date: Mapped[date] = mapped_column(Date, nullable=False)
    grade_subject_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    minutes_per_day: Mapped[int] = mapped_column(Integer, nullable=False)
    days: Mapped[str] = mapped_column(String(7), nullable=False)  # weekdays to study, Monday = "0" … Sunday = "6"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class LessonDispute(IdMixin, Base):
    """A tutor says they did come to a lesson the student marked as missed. The refund waits until staff decide."""

    __tablename__ = "lesson_disputes"

    booking_id: Mapped[str] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), unique=True, nullable=False)
    tutor_note: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="open", nullable=False)  # open | refunded | tutor_paid
    decision_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    decided_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class GroupWaitlist(IdMixin, Base):
    """Someone waiting for a seat in a full group lesson. When a seat frees up, the first in line gets it."""

    __tablename__ = "group_waitlist"
    __table_args__ = (UniqueConstraint("group_id", "user_id", name="uq_group_waitlist_pair"),)

    group_id: Mapped[str] = mapped_column(ForeignKey("group_lessons.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="waiting", nullable=False)  # waiting | seated | left | skipped
    booking_id: Mapped[str | None] = mapped_column(ForeignKey("bookings.id", ondelete="SET NULL"))
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)  # why a turn was skipped
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TutorMonthlyReport(IdMixin, Base):
    """A tutor's short monthly progress report on one student, for the student or (for a child) the parent."""

    __tablename__ = "tutor_monthly_reports"
    __table_args__ = (UniqueConstraint("tutor_profile_id", "student_user_id", "month", name="uq_tutor_monthly_reports_once"),)

    tutor_profile_id: Mapped[str] = mapped_column(ForeignKey("tutor_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    student_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    month: Mapped[str] = mapped_column(String(7), nullable=False)  # YYYY-MM, in UTC
    lessons: Mapped[int] = mapped_column(Integer, nullable=False)  # completed lessons that month, when it was written
    progress: Mapped[str] = mapped_column(Text, nullable=False)
    next_steps: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class LessonNote(IdMixin, Base):
    """A private note on a lesson: only the person who wrote it (the student, or a parent) sees it. Never the tutor."""

    __tablename__ = "lesson_notes"
    __table_args__ = (UniqueConstraint("booking_id", "user_id", name="uq_lesson_notes_pair"),)

    booking_id: Mapped[str] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Certificate(IdMixin, Base):
    """A certificate a learner earned from real results. Anyone with the code can check it on the website."""

    __tablename__ = "certificates"
    __table_args__ = (UniqueConstraint("user_id", "kind", "subject_key", name="uq_certificates_once"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)  # mock_exam | subject_practice | streak
    subject_key: Mapped[str] = mapped_column(String(64), nullable=False)  # what it is for: an exam id, a grade subject id, "30"
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    detail: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    holder_name: Mapped[str] = mapped_column(String(150), nullable=False)  # as printed (a child's first name only)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TutorDocument(IdMixin, Base):
    __tablename__ = "tutor_documents"

    tutor_profile_id: Mapped[str] = mapped_column(ForeignKey("tutor_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)  # id_document | qualification | background_check
    # For a qualification: what it is, e.g. "BEd Mathematics, Addis Ababa University". Shown on the badge once accepted.
    title: Mapped[str] = mapped_column(String(120), default="", server_default="", nullable=False)
    file_id: Mapped[str] = mapped_column(ForeignKey("files.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)  # pending | accepted | rejected
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AvailabilitySlot(IdMixin, Base):
    """A weekly window in the tutor's own time zone. weekday: 0 = Monday."""

    __tablename__ = "availability_slots"

    tutor_profile_id: Mapped[str] = mapped_column(ForeignKey("tutor_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    weekday: Mapped[int] = mapped_column(Integer, nullable=False)
    start_minute: Mapped[int] = mapped_column(Integer, nullable=False)
    end_minute: Mapped[int] = mapped_column(Integer, nullable=False)


class Booking(IdMixin, TimestampMixin, Base):
    __tablename__ = "bookings"
    __table_args__ = (
        Index("ix_bookings_tutor_start", "tutor_profile_id", "start_at"),
        Index("ix_bookings_student_start", "student_user_id", "start_at"),
    )

    student_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    tutor_profile_id: Mapped[str] = mapped_column(ForeignKey("tutor_profiles.id", ondelete="CASCADE"), nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    subject: Mapped[str] = mapped_column(String(60), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # pending_guardian | requested | accepted | declined | cancelled | completed | expired
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    status_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    guardian_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    guardian_decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    price_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    meeting_url: Mapped[str | None] = mapped_column(String(500))
    cancelled_by: Mapped[str | None] = mapped_column(String(16))  # student | tutor | guardian
    # not_required (free) | awaiting_payment | paid | refund_pending | refunded | not_refunded (late cancel)
    payment_status: Mapped[str] = mapped_column(String(20), default="not_required", server_default="not_required", nullable=False)
    # When the video room was closed on the call server after the lesson (app/ops/close_rooms.py).
    call_room_closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Lessons booked together as "every week" share one series id. Each lesson is still paid and cancelled on its own.
    series_id: Mapped[str | None] = mapped_column(String(36), index=True)
    # When the "starts soon" reminder went out (app/ops/lesson_reminders.py), so each lesson gets one.
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Booked from a lesson package (no payment of its own).
    package_id: Mapped[str | None] = mapped_column(ForeignKey("lesson_packages.id", ondelete="SET NULL"), index=True)
    # A seat in a group lesson.
    group_id: Mapped[str | None] = mapped_column(ForeignKey("group_lessons.id", ondelete="SET NULL"), index=True)
    # How many times the lesson was moved to another time (at most 2).
    reschedule_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    # When the student (or parent) said the tutor didn't come (see app/api/lesson_moves.py).
    no_show_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # A tutor promotion used for this lesson: first_discount | trial (the price above already includes it).
    promo: Mapped[str | None] = mapped_column(String(16))


class LessonReport(IdMixin, Base):
    """The tutor's short report after a lesson: what was covered, homework and how it went.
    The student and their parent or guardian see it with the lesson."""

    __tablename__ = "lesson_reports"

    booking_id: Mapped[str] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), unique=True, nullable=False)
    tutor_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    covered: Mapped[str] = mapped_column(Text, nullable=False)
    homework: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    how_it_went: Mapped[str | None] = mapped_column(String(20))  # needs_practice | doing_well | excellent
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class LessonJoin(IdMixin, Base):
    """One row each time someone is given a pass into a lesson's video room. Shows who came, for the lesson
    record and for payout questions. No audio, video or chat is ever stored."""

    __tablename__ = "lesson_joins"
    __table_args__ = (Index("ix_lesson_joins_booking", "booking_id", "role"),)

    booking_id: Mapped[str] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)  # student | tutor | guardian
    server: Mapped[str] = mapped_column(String(16), nullable=False)  # primary | backup
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class TutorReview(IdMixin, Base):
    __tablename__ = "tutor_reviews"
    __table_args__ = (UniqueConstraint("booking_id", name="uq_tutor_reviews_booking"),)

    booking_id: Mapped[str] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False)
    tutor_profile_id: Mapped[str] = mapped_column(ForeignKey("tutor_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    student_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # For a child's lesson the parent or guardian writes the review; the child is never named on the tutor's page.
    by_guardian: Mapped[bool] = mapped_column(Boolean, default=False, server_default=sa_false(), nullable=False)
    # The tutor may answer a review once, shown under it on the tutor's page.
    reply: Mapped[str | None] = mapped_column(Text)
    reply_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
