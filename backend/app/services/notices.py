"""Send a notice: saved in Lisan (the bell on the website, Notices in the app) and, usually, emailed.

Every notice uses a template below. Titles and bodies are plain English with {placeholders}; the website and the
app translate them (the same texts are listed in components/screens/notices.tsx and mobile/lib/screens/notices.dart,
and a test checks they match). Params are filled in after translating:

- {when}: a lesson time, stored as an ISO time and shown in the reader's own time zone (UTC in emails)
- {date}: a date (YYYY-MM-DD)
- everything else: shown as given (names, subjects, amounts, plan names, references)

`note` is text someone else wrote (a tutor's reason, an admin's comment): shown as written, not translated.
"""
from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.notice import Notice
from app.models.user import User
from app.services import push
from app.services.mailer import send_email

log = logging.getLogger("lisan.notices")

# key: (kind, link, title, body)
TEMPLATES: dict[str, tuple[str, str | None, str, str]] = {
    # Lessons
    "lesson.guardian_approval": ("lesson", "family", "Please approve a tutor lesson",
                                 "{name} asked for a {subject} lesson on {when}. Open Family to approve or decline it."),
    "lesson.guardian_approval_series": ("lesson", "family", "Please approve weekly tutor lessons",
                                        "{name} asked for {n} weekly {subject} lessons, starting {when}. Open Family to approve or decline them."),
    "lesson.new_series": ("lesson", "bookings", "New weekly lesson request",
                          "You have a new request for {n} weekly {subject} lessons, starting {when}. Open Lessons to accept or decline them."),
    "lesson.new_series_approved": ("lesson", "bookings", "New weekly lesson request",
                                   "You have a new request for {n} weekly {subject} lessons, starting {when}, approved by the student's guardian."),
    "lesson.new_review": ("lesson", "bookings", "New rating", "You got {rating} out of 5 for the {subject} lesson on {when}."),
    "lesson.reminder": ("lesson", "bookings", "Your lesson starts soon", "Your {subject} lesson with {tutor} starts at {when}."),
    "lesson.child_reminder": ("lesson", "family", "Your child's lesson starts soon", "{name}'s {subject} lesson with {tutor} starts at {when}."),
    "lesson.tutor_reminder": ("lesson", "bookings", "Your lesson starts soon", "Your {subject} lesson with {student} starts at {when}."),
    "lesson.tutor_group_reminder": ("lesson", "teach", "Your group lesson starts soon", "Your group lesson “{title}” starts at {when}."),
    "lesson.review_reply": ("lesson", "bookings", "The tutor answered your rating", "{tutor} answered your rating of the {subject} lesson on {when}."),
    "lesson.child_review_reply": ("lesson", "family", "The tutor answered your rating", "{tutor} answered your rating of your child's {subject} lesson on {when}."),
    "payment.gift": ("payment", "profile", "Your gift is ready", "Your {amount} Birr gift for {name} is paid. The gift code is {code}: send it to them, or we emailed it if you gave their email."),
    "payment.package_received": ("payment", "bookings", "Package paid", "We received {amount} for {n} {subject} lessons with {tutor}. Book them from the tutor's page."),
    "payment.package_sold": ("payment", "bookings", "A package was bought", "{name} bought {n} {subject} lessons with you. Their bookings from it need no payment."),
    "lesson.guardian_approval_group": ("lesson", "family", "Please approve a group lesson",
                                       "{name} wants to join the group lesson “{title}” on {when}. Open Family to approve or decline it."),
    "group.waitlist_seat": ("lesson", "bookings", "A seat opened for you", "A seat in “{title}” on {when} opened and it's yours. Pay in Lessons before the lesson to keep it."),
    "group.waitlist_seat_free": ("lesson", "bookings", "A seat opened for you", "A seat in “{title}” on {when} opened and it's yours. See it in Lessons."),
    "group.child_waitlist_seat": ("lesson", "family", "A seat opened for your child", "A seat in “{title}” on {when} opened for {name}. Pay in Family before the lesson to keep it."),
    "group.joined": ("lesson", "teach", "A student joined your group lesson",
                     "{name} joined your group lesson “{title}” on {when}. {taken} of {seats} seats are taken."),
    "group.child_joined_pay": ("lesson", "family", "Please pay for a group lesson",
                               "{name} has a seat in the group lesson “{title}” on {when}. Please pay in Family to keep the seat."),
    "group.cancelled": ("lesson", "bookings", "Group lesson cancelled",
                        "The group lesson “{title}” on {when} was cancelled by the tutor. If you paid, you get a full refund."),
    "group.child_cancelled": ("lesson", "family", "Group lesson cancelled",
                              "Your child's group lesson “{title}” on {when} was cancelled by the tutor. If you paid, you get a full refund."),
    "message.to_tutor": ("message", "messages", "New message", "{name} sent you a message. Answer it in Messages."),
    "message.from_tutor": ("message", "messages", "New message", "{tutor} answered your message."),
    "referral.reward_new": ("payment", "bookings", "A thank-you gift",
                            "Thanks for your first lesson! Your code {code} takes {n}% off a lesson or package until {date}."),
    "referral.reward_inviter": ("payment", "bookings", "Your friend joined",
                                "{name} had their first lesson. Thank you for inviting them! Your code {code} takes {n}% off a lesson or package until {date}."),
    "lesson.files": ("lesson", "bookings", "New lesson file", "{tutor} shared a file for your {subject} lesson on {when}."),
    "lesson.child_files": ("lesson", "family", "New lesson file", "{tutor} shared a file for your child's {subject} lesson on {when}."),
    "tutor.new_times": ("lesson", "tutors", "New free times", "{tutor} added new free times. Book a lesson before they are taken."),
    "tutor.video_approved": ("account", "teach", "Your intro video is live", "Our team approved your intro video. It now shows on your page."),
    "tutor.video_rejected": ("account", "teach", "About your intro video", "Our team could not approve your intro video. See the note and upload a new one."),
    "lesson.new_request": ("lesson", "bookings", "New lesson request",
                           "You have a new {subject} lesson request for {when}. Open Lessons to accept or decline it."),
    "lesson.new_request_approved": ("lesson", "bookings", "New lesson request",
                                    "You have a new {subject} lesson request for {when}, approved by the student's guardian."),
    "lesson.accepted": ("lesson", "bookings", "Your lesson was accepted", "Your {subject} lesson on {when} was accepted."),
    "lesson.accepted_pay": ("lesson", "bookings", "Your lesson was accepted",
                            "Your {subject} lesson on {when} was accepted. Please pay in Lessons to confirm it."),
    "lesson.report": ("lesson", "bookings", "Lesson report", "{tutor} wrote a report on your {subject} lesson on {when}."),
    "lesson.child_report": ("lesson", "family", "Lesson report", "{tutor} wrote a report on your child's {subject} lesson on {when}."),
    "lesson.child_accepted": ("lesson", "family", "A tutor accepted your child's lesson", "The {subject} lesson on {when} was accepted."),
    "lesson.child_accepted_pay": ("lesson", "family", "A tutor accepted your child's lesson",
                                  "The {subject} lesson on {when} was accepted. Please pay in Family to confirm it."),
    "lesson.series_accepted": ("lesson", "bookings", "Your weekly lessons were accepted",
                               "{n} weekly {subject} lessons, starting {when}, were accepted."),
    "lesson.series_accepted_pay": ("lesson", "bookings", "Your weekly lessons were accepted",
                                   "{n} weekly {subject} lessons, starting {when}, were accepted. Pay for each lesson in Lessons to confirm it."),
    "lesson.child_series_accepted": ("lesson", "family", "A tutor accepted your child's weekly lessons",
                                     "{n} weekly {subject} lessons, starting {when}, were accepted."),
    "lesson.child_series_accepted_pay": ("lesson", "family", "A tutor accepted your child's weekly lessons",
                                         "{n} weekly {subject} lessons, starting {when}, were accepted. Pay for each lesson in Family to confirm it."),
    "lesson.series_declined": ("lesson", "bookings", "Lesson update", "Your request for {n} weekly {subject} lessons, starting {when}, was declined by the tutor."),
    "lesson.declined": ("lesson", "bookings", "Lesson update", "Your {subject} lesson request for {when} was declined by the tutor."),
    "lesson.cancelled_by_tutor": ("lesson", "bookings", "Lesson update", "Your {subject} lesson on {when} was cancelled by the tutor."),
    "lesson.cancelled_by_student": ("lesson", "bookings", "A lesson was cancelled", "The {subject} lesson on {when} was cancelled by the student."),
    "lesson.tutor_unavailable": ("lesson", "bookings", "Lesson cancelled",
                                 "Your {subject} lesson on {when} was cancelled because the tutor is no longer available."),
    # Tutor application
    "tutor.approved": ("account", "teach", "Your tutor application", "Your tutor profile is approved and now visible to students."),
    "tutor.changes": ("account", "teach", "Your tutor application", "Your tutor application needs changes."),
    "tutor.suspended": ("account", "teach", "Your tutor application", "Your tutor profile was suspended."),
    # Payments
    "payment.membership": ("payment", "pricing", "Membership active",
                           "Thank you! The {plan} plan is active until {date}. We received {amount}."),
    "payment.lesson_paid": ("payment", "bookings", "A lesson was paid",
                            "The {subject} lesson on {when} is paid. Please add the meeting link in Lessons."),
    "payment.received": ("payment", "bookings", "Payment received", "We received {amount} for the {subject} lesson on {when}. Thank you!"),
    "payment.refund": ("payment", "bookings", "Refund sent", "We refunded {amount} for a cancelled lesson. Reference: {reference}."),
    "payout.account_changed": ("account", "earnings", "Your payout account changed",
                               "Your payout account was set to {method} ending in {last4}. If this wasn't you, contact Lisan support now."),
    "payout.sent": ("payment", "earnings", "Payout sent", "We sent {amount} to your {method} account ending in {last4}. Reference: {reference}."),
    "payout.rejected": ("payment", "earnings", "Payout not sent",
                        "Your payout request of {amount} was not sent. The money is back in your available balance."),
    # Classes
    "class.guardian_approval": ("lesson", "family", "Please allow a class",
                                "{name} wants to join the class “{class_name}” by {teacher}. Open Family to allow or decline it."),
    "class.joined": ("lesson", "classes", "You joined a class", "You are now in the class “{class_name}” by {teacher}."),
    "class.announcement": ("lesson", "classes", "New class note", "{teacher} posted a note in “{class_name}”."),
    "class.announcement_child": ("lesson", "family", "New class note", "{teacher} posted a note in {name}’s class “{class_name}”."),
    "duel.invite": ("lesson", "classes", "Quiz duel", "{name} challenged you to a quiz duel in “{class_name}”. You have 48 hours to play."),
    "duel.result": ("lesson", "classes", "Quiz duel finished", "Your quiz duel with {name} in “{class_name}” is finished. Open Classes to see who won."),
    "class.declined": ("lesson", "classes", "Class not allowed", "Your guardian did not allow the class “{class_name}”."),
    "homework.new": ("lesson", "classes", "New homework", "{teacher} set “{title}” in {class_name}. Please finish it by {when}."),
    "homework.new_nodue": ("lesson", "classes", "New homework", "{teacher} set “{title}” in {class_name}."),
    # Siltigna contributions
    "siltigna.accepted": ("account", "siltigna", "Thank you for your Siltigna",
                          "A reviewer accepted your Siltigna “{siltigna}”. Students will see it after the final check."),
    "siltigna.not_used": ("account", "siltigna", "About your Siltigna suggestion",
                          "A reviewer did not use your Siltigna “{siltigna}” this time."),
    # Homework from tutors
    "goal.reached": ("reminder", "progress", "Weekly goal reached!", "You reached your learning goal for this week. Well done!"),
    "goal.nudge": ("reminder", "progress", "Your weekly goal", "You’re at {progress} of {target} this week. A little each day gets you there."),
    "tutor_report.new": ("homework", "bookings", "Monthly report from your tutor", "{tutor} wrote your progress report for {month}. Open Lessons to read it."),
    "tutor_report.child_new": ("homework", "family", "Monthly report from the tutor", "{tutor} wrote {name}'s progress report for {month}. Open Family to read it."),
    "tutor_report.reminder": ("homework", "teach", "Time for monthly reports", "Write the progress report for {n} student(s) you taught in {month}. They read it in Lisan."),
    "tutor_homework.new": ("homework", "bookings", "New homework", "{tutor} set homework for your {subject} lesson: “{title}”. Hand it in by {when}."),
    "tutor_homework.child_new": ("homework", "family", "New homework", "{tutor} set homework for {name}'s {subject} lesson: “{title}”. It's due {when}."),
    "tutor_homework.submitted": ("homework", "bookings", "Homework handed in", "{student} handed in “{title}”. Open Lessons to mark it."),
    "tutor_homework.marked": ("homework", "bookings", "Homework marked", "{tutor} marked your homework “{title}”."),
    "tutor_homework.due_soon": ("homework", "bookings", "Homework due soon", "“{title}” from {tutor} is due {when}. Hand it in in Lessons."),
    "tutor_homework.child_due_soon": ("homework", "family", "Homework due soon", "{name}'s homework “{title}” from {tutor} is due {when} and isn't handed in yet."),
    "tutor_homework.child_marked": ("homework", "family", "Homework marked", "{tutor} marked {name}'s homework “{title}”."),
    # Moving a lesson, and a tutor who didn't come
    "lesson.move_request": ("lesson", "bookings", "Request to move a lesson", "{who} asked to move the {subject} lesson to {when}. Open Lessons to accept or decline."),
    "lesson.child_move_request": ("lesson", "family", "Request to move a lesson", "{who} asked to move {name}'s {subject} lesson to {when}. Open Family to accept or decline."),
    "lesson.moved": ("lesson", "bookings", "Lesson moved", "The {subject} lesson is now on {when}."),
    "lesson.child_moved": ("lesson", "family", "Lesson moved", "{name}'s {subject} lesson is now on {when}."),
    "lesson.move_declined": ("lesson", "bookings", "Lesson time not changed", "The request to move the {subject} lesson to {when} was declined. The lesson keeps its time."),
    "lesson.child_move_declined": ("lesson", "family", "Lesson time not changed", "The request to move {name}'s {subject} lesson to {when} was declined. The lesson keeps its time."),
    "lesson.disputed": ("lesson", "bookings", "The tutor says they came",
                        "{tutor} says they came to the {subject} lesson on {when}. Our team checks the video-room records before the refund goes ahead."),
    "lesson.child_disputed": ("lesson", "family", "The tutor says they came",
                              "{tutor} says they came to {name}'s {subject} lesson on {when}. Our team checks the video-room records before the refund goes ahead."),
    "lesson.dispute_refund": ("lesson", "bookings", "Missed lesson: refund confirmed", "We checked the {subject} lesson on {when}: the student gets the refund."),
    "lesson.dispute_refund_student": ("lesson", "bookings", "Missed lesson: refund confirmed", "We checked the {subject} lesson on {when}: your refund goes ahead."),
    "lesson.child_dispute_refund_student": ("lesson", "family", "Missed lesson: refund confirmed", "We checked {name}'s {subject} lesson on {when}: your refund goes ahead."),
    "lesson.dispute_tutor_paid": ("lesson", "bookings", "Missed lesson: you are paid", "We checked the {subject} lesson on {when}: it counts as taught and you are paid for it."),
    "lesson.dispute_tutor_paid_student": ("lesson", "bookings", "Missed lesson: no refund",
                                          "We checked the {subject} lesson on {when}: the tutor was there, so the lesson counts as taught and isn't refunded."),
    "lesson.child_dispute_tutor_paid_student": ("lesson", "family", "Missed lesson: no refund",
                                                "We checked {name}'s {subject} lesson on {when}: the tutor was there, so the lesson counts as taught and isn't refunded."),
    "lesson.no_show": ("lesson", "bookings", "A lesson was marked as missed",
                       "{student} said you didn't come to the {subject} lesson on {when}. The money goes back to the student. If this is wrong, contact support."),
    # Study reminders
    "reminder.streak": ("reminder", "learn", "Time to learn", "A few minutes today keeps your {streak}-day streak going."),
    "reminder.start": ("reminder", "learn", "Time to learn", "A few minutes of learning today starts a new streak."),
    "reminder.plan": ("reminder", "study-plan", "Your study plan for today", "{n} practice tasks are waiting. {days} days until {exam}."),
}


def _fill(template: str, params: dict[str, str], *, email: bool) -> str:
    out = template
    for k, v in params.items():
        if k == "when" and email:
            try:
                v = datetime.fromisoformat(v).strftime("%Y-%m-%d %H:%M UTC")
            except ValueError:
                pass
        out = out.replace("{" + k + "}", str(v))
    return out


def iso(dt: datetime) -> str:
    """A lesson time for {when}: always stored in UTC."""
    from app.models.base import as_utc

    return as_utc(dt).isoformat()


def notify(db: Session, user: User | None, key: str, *, note: str | None = None, email: bool = True, commit: bool = True,
           **params: str) -> Notice | None:
    """Save a notice for `user` and email it (unless email=False or the account has no email).

    commit=False when the caller commits later (inside a bigger change). An email that fails is logged, not raised:
    the notice is still in Lisan.
    """
    if user is None or not user.is_active:
        return None
    kind, link, title, body = TEMPLATES[key]
    params = {k: str(v) for k, v in params.items()}
    missing = [p for p in params if "{" + p + "}" not in title + body]
    assert not missing, f"notice {key}: unknown params {missing}"
    n = Notice(user_id=user.id, kind=kind, key=key, params=params, note=(note or "").strip() or None, link=link)
    db.add(n)
    db.flush()
    push.queue(db, n)  # sent to the person's phones after the commit (app.services.push)
    if commit:
        db.commit()
    if email and user.email:
        text = _fill(body, params, email=True) + (f"\n\n{n.note}" if n.note else "")
        try:
            send_email(user.email, _fill(title, params, email=True), text + "\n\n— Lisan AI Tutor")
        except Exception:  # noqa: BLE001 — delivery problems must not undo the change the notice is about
            log.exception("Notice email failed (key=%s)", key)
    return n


def notice_out(n: Notice) -> dict:
    kind, link, title, body = TEMPLATES.get(n.key, (n.kind, n.link, "Notice", ""))
    from app.models.base import as_utc

    return {"id": n.id, "kind": n.kind, "key": n.key, "title": title, "body": body, "params": n.params or {}, "note": n.note,
            "link": n.link, "created_at": as_utc(n.created_at).isoformat(), "read": n.read_at is not None}
