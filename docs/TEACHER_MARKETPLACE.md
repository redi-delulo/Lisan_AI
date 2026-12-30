# Teacher marketplace (Phase 7)

## Becoming a tutor

Any adult with a verified email can open **Teach on Lisan** (`/teach`):

1. Public profile — headline, bio, subjects, teaching languages, grades, price per hour (Birr), time zone. Date of birth is private and must show 18+.
2. Private documents (PDF, JPG, PNG; 10 MB): identity document (required), qualification (recommended), police clearance / background check (required to teach under-18s).
3. Weekly availability in the tutor's own time zone (15-minute steps, no overlaps).
4. Send for checking.

Verifiers (`tutors:verify`, staff 2-step verification required) open each document (every view is audit-logged), accept or reject it, then **approve**, **ask for changes** (message required) or later **suspend** (reason required; open lessons are cancelled and students emailed).
Approval needs an accepted ID document. "Cleared to teach under-18s" needs an accepted background check. Nobody can verify their own profile.
Approval grants the `teacher` role (`tutor:teach`). Editing a live profile hides it until it is checked again.

## Finding and booking

- `/tutors` lists approved tutors only (works signed out). Children only see tutors cleared for under-18s.
- Open times: every 30 minutes inside the tutor's weekly windows, at least 2 hours ahead (`BOOKING_MIN_NOTICE_HOURS`), up to 60 days (`BOOKING_MAX_DAYS_AHEAD`), without clashes. Shown in the viewer's device time zone.
- Lessons are 30, 60, 90 or 120 minutes; the subject must be one of the tutor's. Price is fixed on the booking (rate × length).
- Limits: 5 requests waiting at once per student, 10 requests per hour, no double-booking for tutor or student.

## Group lessons and messages

- **Group lessons:** the tutor picks a time (not on time off, not over other lessons), 2–6 seats and a price per seat (at most the one-to-one price; 0 = free). A seat is a booking with `group_id`, accepted at once (no tutor answer); a child's seat waits for the parent when the family's controls ask for approval, then is accepted if a seat is still free. Children's and adults' groups never mix. Endpoints: `GET /groups`, `GET /tutors/{id}/groups`, `POST /groups/{id}/join`, `GET|POST /tutors/me/groups`, `POST /tutors/me/groups/{id}/cancel|complete`, `PUT /tutors/me/groups/{id}/report`. Seats don't appear in the tutor's `/bookings` list; the group shows them.
- **Messages:** `POST /tutors/{id}/messages` (start or continue), `GET /messages`, `GET|POST /messages/{id}`, `/block`, `/unblock`, `/report`; staff: `GET /admin/messages/reported`, `GET /admin/messages/{id}` (reported only, audit-logged), `POST /admin/messages/{id}` (close / reopen). Children can't use messages; tutors can't start a conversation; contact details are refused; 30 messages an hour and 10 new conversations a day per person.
- **Calendar:** `GET|POST|DELETE /calendar/feed`, the feed `GET /calendar/{token}.ics` (no sign-in; the token is the key), and `GET /bookings/{id}/calendar.ics`.

## Monthly tutor reports

`app/api/monthly_reports.py`: `GET /tutors/me/monthly-reports?month=YYYY-MM` lists the tutor's students with completed lessons that month (UTC) and any report; `PUT /tutors/me/monthly-reports` writes or changes one (this month or last month only; at least one completed lesson with that student that month; 20–2000 characters; no links, phone numbers or emails). The first save notifies the adult student (`tutor_report.new`) or each linked parent of a child (`tutor_report.child_new`). Students read them at `GET /bookings/monthly-reports`, parents at `GET /family/children/{id}/monthly-reports`. `remind_tutors` (run by `app.ops.lesson_reminders`) sends one `tutor_report.reminder` per tutor on the 1st–3rd of a month for unwritten reports (`tutor_profiles.report_reminded_month`).

## Badges, promotions, lesson notes and certificates

- **Badges** (`app/marketplace/badges.py`): tutor cards and pages show `badges` built only from documents our team accepted (`id_checked`, `background_checked`, each accepted `qualification` with its `title`) and from Lisan's records (`lessons_taught` at 50+ completed lessons). A qualification upload needs a title (`POST /tutors/me/documents` with `title`). Staff see live tutors with documents to check at `GET /admin/tutors?status=documents`. `years_experience` is the tutor's own statement, shown as "Says: …".
- **Promotions:** `PUT /tutors/me/promotion` with `kind` `none`, `first_discount` (`percent` 10–50 in steps of 5) or `trial` (`trial_price` below the normal 30-minute price; 0 = free). Only a new student's first booking with the tutor gets it (no earlier requested, accepted or completed lesson; not packages, not groups; in a weekly series only the first lesson). The booking's `price_amount` already includes it and `promo` says which; the tutor's share comes from that lower price. Cards show `promo`.
- **Private lesson notes** (`lesson_notes`): `GET|PUT /bookings/{id}/my-note` for the student or a linked parent; each person has their own note; an empty text deletes it. Lessons show `my_note` (always null for the tutor).
- **Certificates** (`app/reports/certificates.py`, `app/api/certificates.py`): earned from a passed mock exam (a submitted attempt at or above the pass mark) or a longest streak of 30, 100 or 365 days; recorded when the learner (or a parent: `GET /family/children/{id}/certificates`) opens `GET /certificates/me`. Each has a random code; `GET /certificates/check/{code}` (public, rate-limited) shows the first name, title, detail, date and whether it is still valid. Staff revoke with `POST /admin/certificates/{code}/revoke` (users:update, audit-logged). The website prints them (`/certificates?code=…`) and checks them (`/verify?code=…`).

## Disputes, waiting lists and homework reminders

- **Missed-lesson disputes** (`app/api/disputes.py`): after a student's "tutor didn't come" report (`bookings.no_show_at`), the tutor can `POST /bookings/{id}/dispute` (a note of 10+ characters) within 72 hours, while the money hasn't gone back (`refund_pending`, a package lesson returned, or a gift-only payment). While a dispute is open `POST /finance/payments/{id}/refunded` is refused and finance lists show `disputed`. Finance staff see `GET /admin/disputes` (finance:read) with both notes and the `lesson_joins` records, and decide with `POST /admin/disputes/{id}/decide` (finance:manage; not the tutor or student themself): `refund` lets the refund go ahead; `pay_tutor` marks the lesson completed and puts the payment back to paid (a package lesson is used, a gift's money is taken again). Lessons show `dispute`.
- **Waiting lists** (`group_waitlist`): `POST|DELETE /groups/{id}/waitlist` when a group is full (same rules as joining; up to 20 waiting). When a seat frees up (a student cancels, a parent declines) the first in line gets a seat booking at once (`fill_from_waitlist`), as if they had joined: they pay before the lesson, or a parent approves first if their controls say so. Someone who can't take it any more (a clash, too late) is skipped. New joins wait behind the list. Cards show `waiting` and `my_waitlist_place`.
- **Homework reminders:** the lesson reminder job (`python -m app.ops.lesson_reminders`, every 10 minutes) also reminds students (or a child's parent) once about homework due in the next 24 hours that isn't handed in. The parent's week (`GET /family/weekly` → `tutor_homework`) and weekly email list homework that was due, handed in or marked that week.

## Homework, moving lessons and missed lessons

- **Homework:** `POST /bookings/{id}/homework` and `POST|GET /tutors/me/groups/{id}/homework` (tutor; title, what to do, due date up to 60 days ahead; 5 a lesson). `GET /bookings/{id}/homework` (everyone on the lesson), `GET /homework` (the student's last 60 days), `GET /family/children/{id}/homework` (parents). The student hands in with `PUT /homework/{id}/submission` (multipart: `text`, optional `file` — PDF, Word, JPG or PNG, 10 MB) and can change it until it is marked; late hand-ins are shown as late. The tutor marks once with `POST /homework/{id}/submissions/{sid}/mark` (score 0–100 and/or a comment). `GET /homework-submissions/{sid}/file` downloads a hand-in (student, parent, tutor). Homework that was handed in can't be removed. Notices go to adult students or to a child's parent.
- **Moving a lesson:** `POST /bookings/{id}/move` (`start_at`, `note`) by the student side (student or parent) or the tutor; the other side answers with `POST /bookings/{id}/move/{rid}/accept|decline`, the asker can `withdraw`. Only confirmed one-to-one lessons, only until the free cancellation time (`full_refund_hours` before the start), at most 2 moves, one open request; a student can only choose the tutor's open times, a tutor any time free for both and not on time off. Open requests expire when the free cancellation time passes. Lessons show `free_cancel_until`, `can_move`, `moves_left` and `move`.
- **The tutor didn't come:** `POST /bookings/{id}/no-show` (student side), for built-in video lessons without an outside link, if no tutor join was recorded, from 15 minutes after the start to 24 hours after the end. The lesson is cancelled as the tutor's with a full refund (a package lesson goes back into the package); the tutor gets a notice and it is audited (`booking.tutor_no_show`).

## Extra free times and lesson files

- **Extra free times:** `GET|POST /tutors/me/extra-times`, `DELETE /tutors/me/extra-times/{id}`. A one-off window (UTC, quarter hours, 30 min to 8 h, up to 60 days ahead, not on time off, no overlaps, at most 40). Open times include it in 30-minute steps; a booking (or each week of a series) must sit inside the weekly hours or an extra time. Removing one keeps lessons already booked.
- **Lesson files:** `GET|POST /bookings/{id}/files`, `GET|POST /tutors/me/groups/{id}/files`, `GET|DELETE /lesson-files/{id}`. PDF, Word, JPG or PNG up to 10 MB (the usual upload checks and virus scan), 10 a lesson; shared once the lesson is confirmed and readable until 30 days after it, by the student, their parent and the tutor (group: every confirmed seat). Downloads are attachments with a sandbox CSP. One notice per lesson per hour.

## Children and guardians

- A minor needs an active guardian link to book.
- If the guardian's controls say "approve tutors" or "approve bookings" (both on by default), the request is `pending_guardian`: the tutor can't see it until the guardian approves in Family → child → Tutor lessons.
- Tutors see only the student's first name and an "under 18" flag.

## Lesson life-cycle

`pending_guardian → requested → accepted → completed`, or `declined`, `cancelled`, `expired` (no answer before the start time).
After accepting, the tutor adds an `https://` meeting link (Jitsi, Google Meet, Zoom…); only https links are accepted and they open with `rel="noopener noreferrer nofollow"`.
The tutor marks the lesson completed after it ends. The student can then leave one review (1–5 stars + comment). Reviews only come from completed lessons and show the student's first name; verifiers can hide a review.

Emails: tutor on new request; student on accept/decline/cancel; guardian when approval is needed and when the tutor accepts.

## Payments

Not in this phase. Each booking stores the price and `payment_status: not_available_yet`; the UI says no money is taken. Phase 8 adds payment, the 25 % / 75 % split and payouts.

## Not included yet

In-app messaging, video calls inside Lisan, tutor payouts, rescheduling (cancel and book again), guardian allowed-hours applied to lesson times, automatic reminders.
