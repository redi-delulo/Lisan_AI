# Changelog

## 1.0.0-rc56 — Placement test, class notes, offline practice, quiz duels (2026-12-29)

- **Placement test:** learners pick a subject and their grade and answer up to 12 checked questions; two per grade, one grade up when both are right, down otherwise. It suggests a grade to start at and links to it. Answers are never shown (the questions stay in the bank). Website and app.
- **Class notes:** teachers post short notes to a class (no links, phone numbers or emails). Students get a notice and see the latest notes in Classes; guardians of students under 18 get a notice and see them in My Family. Website and app.
- **Offline practice (app):** save a chapter's practice set, answer it without internet, and send the answers later for marking (they go automatically when the phone is back online). Counts as a learning day.
- **Quiz duels:** when the teacher turns them on (off by default), classmates challenge each other to the same 5 checked questions from the class's subject, within 48 hours. More right answers wins, then the faster one. First names only, no chat; the one challenged can say no; 5 new duels a day. Website and app.
- Migration 0042. Help Center: 4 new questions in 3 languages. Privacy policy updated.
- Tests: backend 7 new; app 64/64; browser test `placement_duels.py`.

## 1.0.0-rc55 — Launch preparation, part 2 (2026-12-29)

- Privacy policy and terms name the company (MeliQ Tech) and support email (support@meliqtech.com); still marked as a draft until a lawyer reviews them.
- New docs/KEYS_SETUP.md: where to get each key (Gemini, Resend, Chapa test, LiveKit, Firebase) and which Railway variable it goes in.
- docs/STORE_SUBMISSION.md: store listing texts (name, short and full description, subtitle, keywords, URLs, screenshots).

## 1.0.0-rc54 — Weekly goals, easier reading, class board (2026-12-29)

- **Weekly learning goals:** learners pick a goal for the week (days of learning 1–7, words reviewed 5–500, or exercises done 1–100) on My progress; the week is Monday–Sunday in their time zone and progress is counted from what they actually did. A parent can set a child's goal in Family. One notice when the goal is reached, and one reminder on Thursday evening if less than half is done (part of the hourly study-reminder job). Website and app.
- **Streak freeze:** once a month, if yesterday was missed and the day before was a learning day, a learner can cover yesterday so the streak keeps going. The covered day is not counted as a learning day.
- **Easier to see and read:** three Profile settings saved on the account: High contrast (darker text and borders, clear focus outlines), Easy reading (more space between lines, words and letters) and Less motion (no animations; the website also follows the device setting). Website and app.
- **Class board:** a teacher can turn on a weekly board for a class (off by default). It shows first names and points (10 per learning day, 5 per exercise, 1 per word reviewed) to the teacher and the class's students. Students can take their name off; for a child, only a guardian can put it back. Website and app.
- Migration 0041. Help Center: 3 new questions in 3 languages. Privacy policy updated.
- Tests: backend 8 new; app 63/63; browser test `goals_board.py`.

## 1.0.0-rc53 — Word review, data saver, monthly tutor reports (2026-12-29)

- **Word review (spaced repetition):** learners save words ("Save for review" on AI vocabulary sets and reviewed Siltigna words) or add their own; each comes back when due (SM-2: Again / Hard / Good / Easy; 1 day, 3 days, then × ease). Learn shows how many are due. Website and app.
- **Data saver:** a Profile setting (on by default when the browser asks to save data). Video lessons start with the camera off and show others' cameras in low quality (shared screens stay sharp); intro videos don't preload. Shows about how much this browser (or the app, since it opened) downloaded from Lisan. Website and app.
- **Monthly tutor reports:** tutors write a short progress note per student for each month with finished lessons (this month or last); the student (or a child's parent) gets a notice and reads it in Lessons / Family. Contact details are refused. Tutors get one reminder on the 1st–3rd of the month (part of the 10-minute lesson reminder job). Website and app.
- Migration 0040. Help Center: 3 new questions in 3 languages. Privacy policy updated.
- Tests: backend 6 new; app 62/62; browser test `reviews_reports.py`.

## 1.0.0-rc52 — Launch preparation (2026-12-29)

- **AI is adults-only on Gemini:** Gemini's terms do not allow apps for under-18s, so the code never chooses it for a child's account, and Admin → AI providers cannot switch it on for them. Children see the "not available yet for students under 18" message on AI features; everything else works. Privacy policy updated.
- **Staging without keys:** with `DEPLOYMENT_STAGE=staging`, the backend may run with `EMAIL_BACKEND=console` (emails go to the log); the pre-launch check warns. Production still refuses it.
- **Store texts:** docs/STORE_SUBMISSION.md has the Google Play foreground-service declaration, Data safety table and App Store review notes.
- Launch checklist brought up to date.

## 1.0.0-rc51 — Tutor badges, certificates, private lesson notes, tutor promotions (2026-12-29)

- **Tutor badges:** tutor cards and pages show only what our team checked (ID, background check, each qualification with what it is) and 50+ lessons taught on Lisan. Tutors add the qualification's title when they upload it; staff have a "New documents" tab for live tutors. Years of teaching are shown as what the tutor says. Website and app.
- **Certificates:** passing a mock exam, or a learning streak of 30, 100 or 365 days, earns a certificate (Profile → Certificates). Open it to print or save as a PDF; anyone can check its code at /verify, which shows the first name only. Staff can take one back. Website; the app lists them and opens the printable page.
- **Private lesson notes:** students and parents keep their own note on each lesson ("Add a private note"). The tutor never sees it. Website and app.
- **Tutor promotions:** tutors can give new students a discount on the first lesson (10–50%) or a 30-minute trial lesson (low price or free) on the Teach page. Only the student's first lesson with that tutor; the tutor pays for it. Cards, pages and the lesson show it. Website and app.
- Migration 0039. Help Center: 4 new questions in 3 languages. Privacy policy and terms updated.
- Tests: backend 8 new; app 61/61; browser test `badges_notes.py`.

## 1.0.0-rc50 — Missed-lesson disputes, group waiting lists, homework reminders, gift lessons (2026-12-29)

- **Missed-lesson disputes:** when a student says the tutor didn't come, the tutor can dispute it within 72 hours ("I did come: dispute"). The refund waits; finance staff see both notes and the video-room records under Finance → Refunds and decide: refund the student, or pay the tutor (the lesson counts as taught). Both sides are told the reason. Website and app (tutors dispute in both; staff decide on the website).
- **Waiting lists for group lessons:** when a group is full, students join a waiting list and see their place. When a seat frees up, the first in line gets it automatically and is told (they pay before the lesson, or a parent approves first). Website and app.
- **Homework reminders:** a reminder the day before homework is due if it isn't handed in yet (to a child's parent for children), and homework in the parent's week page, app and weekly email.
- **Gift lessons:** buy a lesson gift (50–10,000 Birr) for someone on Profile → Gifts; they claim the code and it pays for lessons and packages for a year, fully or partly (Chapa takes the rest). Refunds put the gift money back. Website and app.
- Migration 0038. Help Center: 3 new questions in 3 languages. Privacy policy and terms updated.
- Tests: backend 8 new; app 60/60; browser test `gifts_waitlist.py`.

## 1.0.0-rc49 — Homework from tutors, moving lessons, earnings by month, study plans (2026-12-29)

- **Homework from tutors:** tutors set homework on a lesson or a group (title, what to do, due date). Students hand in text and a file or a photo, and can change it until it's marked; tutors mark it with a score and a comment. Parents see homework and marks in Family. "Homework to hand in" sits at the top of Lessons. Website and app.
- **Moving lessons and missed lessons:** each lesson shows its free cancellation time. Students (or parents) and tutors can ask to move a confirmed lesson to another time until then, twice at most; the other side accepts or keeps the old time. If a tutor never joins a video lesson, the student can say so after 15 minutes and gets a full refund. Website and app.
- **Earnings by month:** the Earnings page shows the last 12 months as a chart and a table, and downloads a yearly CSV statement. The app shows the months list.
- **Study plan:** students set an exam date, subjects, time a day and study days. Each day's practice tasks come from their own results (weak chapters first, then new, then reviews; a mock exam each week near the exam). The daily reminder counts the tasks left. Parents see the plan in Family. Website (Exams → My study plan) and app.
- Migration 0037. Help Center: 4 new questions in 3 languages. Privacy policy and terms updated.
- Tests: backend 10 new; app 59/59; browser test `homework_plan.py`.

## 1.0.0-rc48 — Tutor tools in the app, invite rewards, lesson files, extra free times (2026-12-29)

- **App for tutors:** make group lessons in the app (Teaching → Group lessons → New group lesson), share a photo of a worksheet on a lesson or group, extra free times next to time off, and an unread count on the Messages icon (Find Tutors, My lessons, Teaching).
- **Invite friends:** Profile → Invite friends (website and app): your code and link, how many joined and had a lesson, and your reward codes. Sign-up accepts `?ref=`. After an invited friend's first paid lesson is marked done, both get a personal 10% lesson code for 90 days (only the owner can use it). Children can't invite. docs/PAYMENTS.md.
- **Lesson files:** tutors share PDF, Word, JPG or PNG files (10 MB) with a lesson or a whole group; students and parents download them from the lesson (website) or open them in the app (images in the app, other files with the phone's viewer). Readable until 30 days after the lesson. One notice per lesson per hour.
- **Extra free times:** one-off windows on a single day (Teach page and app); students book them like weekly times; people who saved the tutor hear about new times.
- Migration 0036. Help Center: 3 new questions in 3 languages. Privacy policy and terms updated.
- Tests: backend 5 new (extra times, lesson files, group files, invite rewards, children); app 56/56; browser test `invites_files.py`.

## 1.0.0-rc47 — Group lessons, messages with tutors, calendar export, discount codes (2026-12-29)

- **Group lessons:** tutors offer one lesson for 2 to 6 students at a time they choose, at a price per seat no higher than their one-to-one price (Teach page). Students find them under Find Tutors → Group lessons and on the tutor's page, join a seat and pay in Lessons. Each seat is a booking of its own (paid, cancelled and rated on its own); everyone meets in one video room; the tutor marks the group done and writes one report for all, and can cancel it (full refunds). Children's groups are only for under-18s from cleared tutors, with the parent approving and paying each seat; adults' groups only for adults. Group times count as busy for one-to-one bookings; the tutor gets one reminder per group. App: join groups, see seats, and Teaching → Group lessons (open the room, mark done, cancel). Migration 0035.
- **Messages with tutors:** Message on a tutor's page starts a conversation; Messages page on the website and in the app. Children can't message tutors (a parent writes about a child, only to tutors cleared for children); tutors answer but can't start one. Links, phone numbers and email addresses are refused. One notice per batch of new messages. Close, reopen, or report a conversation; staff with `moderation:manage` read reported conversations only (Tutor verification → Reported messages), each read audit-logged. Included in "Download my data"; removed when the account is deleted.
- **Calendar export:** a private calendar link (iCalendar feed) for confirmed lessons as student, tutor or parent, with Google, Apple/phone and copy buttons (website Lessons and Teach pages, app Lessons). Only a hash of the link is stored; a new link stops the old one. Single lessons download as .ics ("Add to my calendar"). Events hold the subject, time, names (students by first name) and a link to Lisan, never meeting links, notes or prices.
- **Discount codes:** Finance → Discount codes (add, switch off, uses and total given). "Have a discount code?" next to every Pay button (lessons, packages, plans; website and app). Lesson codes take at most 25% off and come out of Lisan's share; membership codes up to 90%; once per person. docs/PAYMENTS.md.
- Also: one-lesson lookup `GET /bookings/{id}` (used by the lesson room for group seats); Help Center (4 new questions in 3 languages); privacy policy and terms updated.
- Tests: backend 8 new (groups, children's groups and parent approval, messages, parent messages, calendar link, .ics format, discount codes); app 54/54; browser test `groups_messages.py`.

## 1.0.0-rc46 — Tutor time off, lesson packages, saved tutors, intro videos (2026-12-29)

- **Time off:** tutors add whole days off (holidays, exams) in their own time zone, up to 90 days at a time and a year ahead (`/tutors/me/time-off`, `tutor_time_off`). Those days have no open times and can't be booked (weekly series too). Waiting requests and confirmed lessons on them are counted when the time off is added, and flagged for the tutor on each lesson. Website (Teach page) and app (Teaching → Time off).
- **Lesson packages:** tutors choose a discount (5–30%, Teach page). Students buy 5 or 10 lessons of one length and subject and pay once with Chapa; parents buy for a child, who then books from it with the usual approval. Booking from a package needs no payment; lessons cancelled in time go back in; unused lessons can be refunded at any time as a part refund through the finance flow (`payments.refund_cents`); the tutor earns each lesson's share as it is taught (earnings and lines include them). Lessons page lists packages with Pay, Cancel and Refund unused lessons. Website and app. Migration 0034. docs/PAYMENTS.md.
- **Saved tutors:** Save on a tutor's page; Saved tutors on Find Tutors (website and app); when a saved tutor adds at least 30 minutes of weekly time, adults who saved them get one notice (at most once a day per tutor).
- **Intro videos:** tutors upload an MP4 or WebM (50 MB at most) on the Teach page; it plays on their page only after the verification team approves it (new "Intro videos" tab, approve or ask for a new one with a note). Served with byte ranges so phones can play it; the app loads it only when tapped (`video_player`).
- Help Center: packages and saved tutors. Privacy policy: days off, intro video, packages, saved tutors.
- Tests: backend 5 new (time off, favourites, video, packages, parent packages); app 50/50.

## 1.0.0-rc45 — Tutor answers to ratings, lesson reminders, Book again, tutor search filters (2026-12-28)

- **Answers to ratings:** a tutor can answer each rating once (`PUT /tutors/me/reviews/{id}/reply`), shown under it on their page; contact details are refused when the student is under 18; the student, or for a child the parent, gets a notice. Tutors see their ratings on the Teach page and in the app (Teaching → Ratings). Administrators get a Ratings tab in Tutor checking: all, shown or hidden ratings, how often each was reported, Hide and Show again (`GET /admin/tutors/reviews`, `POST …/show`). Hidden ratings can't be answered.
- **Lesson reminders:** new job `python -m app.ops.lesson_reminders` every 10 minutes: about an hour before each confirmed (paid or free) lesson, the tutor and the adult student (for a child, the parent) get a "starts soon" notice by email, in Lisan and on their phones; once per lesson (`bookings.reminded_at`, migration 0033). Admin → System and preflight show it; preflight no longer breaks on the lesson-room job when video lessons are on.
- **Book again:** after a completed lesson, Book again opens the tutor with the same length and subject, and picks the same weekday and time the next time it is free (website and app).
- **Tutor search:** filter by price, rating (4 or 4.5 stars and up) and "free in the next 7 days" (shows each tutor's next free time); sort by Recommended (rating weighted by how many reviews), Best rated, Lowest or Highest price. Website and app. The list now counts ratings and lessons in two queries instead of two per tutor.
- Help Center: a reminders question; the rating answer says tutors can answer.
- Tests: backend 6 new; app 48/48.

## 1.0.0-rc44 — Weekly lessons, lesson ratings from parents, reports in the parent's week, iPhone screen sharing (2026-12-28)

- **Weekly lessons:** when booking a tutor, choose "Every week for 2–8 weeks". Every week must be free (the request fails with the week number otherwise), and the last lesson must fall inside the booking window. Same local time in the tutor's time zone. One notice for the whole series. The tutor can accept or decline all waiting lessons at once (`POST /bookings/{id}/accept-series`, `/decline-series`); lessons that clash with one already accepted stay waiting. A parent can approve or decline a child's whole series at once (`series: true`). Each lesson is still paid and cancelled on its own. A series counts as one request in the 5-open-requests limit. Website and app (`bookings.series_id`, migration 0032).
- **Lesson ratings:** adults rate their own completed lessons; for a child's lesson the parent rates it from Family (`POST /family/bookings/{id}/review`), the child can't. Ratings are open for 30 days after the lesson. Children are never named on the tutor's page ("A parent"; older reviews by children show no name either). The tutor gets a notice. The app now has the rating form too.
- **Parent's week:** Family → This week (website and app) and the weekly email list the child's tutor lessons of the week with the tutor's report (covered, homework, how it went) and the rating, or a reminder that it can be rated.
- **iPhone screen sharing:** a broadcast upload extension (`mobile/ios/ScreenShare`, from the LiveKit example, Apache 2.0) and `ios/scripts/add_screen_share.rb`, which adds it to the Xcode project in Codemagic only when `IOS_SCREEN_SHARE=true`. The Share screen button shows on iPhone only in those builds. Needs an App Group and a second app ID first (docs/VIDEO_LESSONS.md). Not built or tried here (no Mac).
- Tests: backend 7 new; app 45/45.

## 1.0.0-rc43 — Help Center for video lessons, screen sharing from Android, lesson reports (2026-12-28)

- **Help Center** (English, Amharic, Arabic): booking a tutor now ends in Lisan's own video room; new answers "How do video lessons work?" and "What can I do in a video lesson?" (chat, whiteboard, screen sharing, camera off); safety answer covers no recording, contact details with under-18s and parents joining.
- **Screen sharing from the Android app:** Share screen asks Android's own question, then the "Lesson in progress" service also covers screen capture (Android 14 order: consent, then service, then capture), and goes back to microphone and camera when sharing stops. iPhone: view only (needs a broadcast extension). Play Console declaration now includes media projection.
- **Lesson reports:** after a lesson the tutor writes what was covered, homework and how it went (Needs more practice, Doing well, Excellent), for 7 days after the lesson (`PUT /bookings/{id}/report`, `lesson_reports`, migration 0031). The student and parent see it on the lesson, on the website and in the app (Teaching → Write a lesson report). One notice when it first arrives (adults; for children their parent). Contact details are refused in reports for under-18s. Privacy policy updated.
- Fixed in the app: the shared list loader's reload gave setState a Future (an error in debug builds only).
- Tests: backend 3 new (reports); app 41/41.

## 1.0.0-rc42 — Help Center review, Android lessons in the background, lesson whiteboard (2026-12-28)

- **Help Center review:** a "Help Center" tab in the review Sheet with all 113 parts of the articles (titles, steps, questions, answers) in Amharic and Arabic. `scripts/help-review.mjs` imports corrections by part and rebuilds `lib/help-content-{am,ar}.ts` in the same layout (CI checks the rebuild changes nothing).
- **Android: lessons keep going in the background.** A "Lesson in progress" notification (foreground service, microphone and camera types, `flutter_foreground_task`) starts after you join and stops when you leave; tap it to go back. No battery-optimisation exemption and no start on boot (that permission is removed). Google Play needs a foreground-service declaration (launch checklist).
- **Lesson whiteboard** on the website and in the app: pen in four colours, eraser, text, Undo mine, Clear board (tutor only); late joiners get the tutor's board; never saved; contact-detail rule for under-18s. Same message format on both sides, tested (website 7, app 2).
- Tests: app 39/39; whiteboard 7; backend unchanged.

## 1.0.0-rc41 — Translation review sheet, screen sharing (2026-12-28)

- **Translation review sheet** for native speakers: the Sheet "Lisan translation review" holds all 1,869 interface texts (website, app and server messages) with Amharic and Arabic, a correction column for each, where each text is used, and reviewer notes; a "How to review" tab explains it. `scripts/review-sheet.mjs` exports the list and imports corrections (from the Sheet's CSV download, or Claude reads the Sheet directly), writing each one to every place that text is translated and refusing corrections that lose or invent a `{value}`. docs/TRANSLATIONS.md.
- **Screen sharing in lessons:** Share screen on a computer for the tutor and the student; the shared screen shows large for everyone, in the app too. Parents' passes allow camera and microphone only (`canPublishSources`). Sharing from the phone app is not built yet (needs native Android and iPhone work).
- Tests: backend lesson-pass checks for who may share; website and app builds, translations; real screen sharing still to try on the call server.

## 1.0.0-rc40 — Server messages translated, tutor tools in the app, stronger lesson rooms (2026-12-28)

- **Server messages in Amharic and Arabic.** All 334 error and status messages from the server ("Please sign in.", "That time was just taken…") now arrive in the user's language, on the website and in the app. The language comes from the app's `X-Lisan-Lang` header, then the website's `lisan_lang` cookie, then the browser. Messages with values are templates (`tx("You can request up to {amount} Birr.", amount=...)`) so each language puts the value where it belongs. Translations: `backend/app/i18n/server_texts.json`. A scanner (`python -m app.i18n.extract`) and `tests/test_server_texts.py` fail if a message has no translation, a translation's values don't match, or a message is built with an f-string. Text people type stays as written. Waiting for native-speaker review, like the rest.
- **Tutor tools in the app.** Profile → Teaching (for verified tutors): new requests with Accept and Decline (with a reason), upcoming lessons with the video room, a meeting link (optional when video lessons are on) and Cancel lesson, Mark as completed after the end; Earnings with the four balances, each paid lesson's share, payout history and Request payout. The payout account itself is still set on the website, which asks for the password again. My lessons now shows only the lessons you take.
- **Stronger lesson rooms.**
  - The call server closes each room when the room time is over, which also disconnects anyone still in it: new job `python -m app.ops.close_rooms`, every 5 minutes (`bookings.call_room_closed_at`, migration 0030). Admin → System warns if it stops running while video lessons are on.
  - Text chat in the room (website and app), never saved. In lessons with a student under 18, links, phone numbers and email addresses are not sent. Terms: tutors may not share contact details with under-18s.
  - iPhone: the sound keeps going when you switch apps during a lesson (background audio).
- Also: CORS for the app in a browser allows PUT and the language header.
- Tests: backend 240 (SQLite) / 242 (PostgreSQL + Redis), new: server texts (6), room closing (3); app 36/36 (new: Teaching, language header, chat filter); app in a browser 5/5 (Arabic server message, tutor accepts a request, Earnings).

## 1.0.0-rc39 — Video lessons (2026-12-28)

- "Join video lesson" on confirmed, paid lessons (website: Lessons and My Family; app: My lessons and Family). Built on LiveKit: the MeliQ call server, with LiveKit Cloud as an optional backup that the website and app switch to if the main server can't be reached. Hidden until the call settings are set (docs/VIDEO_LESSONS.md).
- Only the tutor, the student and the student's linked parent can join, from 10 minutes before the start until 10 minutes after the end, and only while the tutor is approved. Everyone in the room sees the student's first name; a parent shows with a "Parent" label. Lessons are never recorded: the pass has no recording or admin rights.
- The backend makes the pass (signed with the server's secret, which never leaves the backend) and records who came (`lesson_joins`, migration 0029). Lessons show "The tutor came to the video room" or "The student has not come to the video room" after the start.
- Low-bandwidth friendly: 360p with simulcast, and "join with the camera off" for sound-only lessons.
- Website security: the camera is now allowed for the site itself (it was blocked on every page), and the security policy lets the browser reach only the listed call servers (`CALLS_HOSTS`).
- App: tutors also see the lessons they teach under My lessons. Android: camera, audio and network permissions for calls; iPhone: camera and microphone explanations mention video lessons.
- Privacy policy and terms: video lessons, the call servers, no recording, parents may join.
- Phone build fixes: iOS Podfile with iOS 15 (Firebase), Android 13 notification permission, and Android release builds on Codemagic stop if the upload key is missing.
- CI fixes on pull request #27: the restore drill works with a newer `pg_dump` than the database; photo uploads open only as JPEG, PNG or WebP; the audit skips one Pillow advisory with no fix yet (not used by Lisan).
- Tests: backend 231 (SQLite) / 233 (PostgreSQL + Redis), including 9 new video lesson tests; app 33/33; website browser test 18/18 and app-in-browser test 7/7 against stand-in call servers. Real sound and video not tested yet: no LiveKit server can run in this workspace.

## 1.0.0-rc38 — Teacher tools in the app (2026-12-28)

- Teachers (classes:teach) see "Classes I teach" at the top of Classes in the app, with "New class" (name, optional grade and subject). Someone who only teaches sees just their classes.
- Each class: the join code (copy, or make a new one), "This week" (studied this week, homework done, average score; "Needs help" with the reasons and details), homework with done / missed / average and remove, students with remove, and "Set homework" (quiz or chapter practice, instructions, due date and time).
- Uses the same server endpoints as the website; shared texts reuse the website's Amharic and Arabic.
- Tests: app 32/32 (new: teacher flow with set and remove homework); app in a browser against the real server 4/4; earlier app browser tests pass.

## 1.0.0-rc37 — Students and guardians control sharing (2026-12-28)

- Each class has a "Share my week with {teacher}" switch (website and app): days studied and practice in the class's subject; never what was asked of the AI. Students turn it on or off; a child can turn it off, and only their parent or guardian can turn it on.
- Guardians see their children's classes on My Family (website) and Family → This week (app), each with the switch. Older memberships that never agreed show the switch off, so they can agree here.
- The teacher's report follows the switch straight away.
- New: `PUT /classes/memberships/{id}/sharing`, `GET /classes/guardian-classes`.
- Tests: backend 222 (SQLite) / 224 (PostgreSQL + Redis); app 31/31; new browser test 10/10 (student and guardian switches, teacher's report follows, child can't turn it on, accessible, phone width).

## 1.0.0-rc36 — Teacher reports (2026-12-28)

- Class teachers get "This week" on each class (website): students, how many studied this week, homework done and average score; "Needs help" with the reasons in words (missed homework, low homework scores, not studied this week), most reasons first; each homework's done / missed / late / average; and a spreadsheet download.
- Privacy kept as promised: the week numbers (days studied, last studied, practice in the class's subject) are shown only when the student (adults, by joining) or the guardian (children, by allowing) agreed. The join form and the guardian's allow message now say exactly what the teacher sees; memberships from before show homework only (`class_members.shares_week`, migration 0028). Never what was asked of the AI, never other classes or subjects.
- Built in batches: the report takes the same number of database queries for 2 or 200 students (tested).
- The spreadsheet makes names that look like formulas harmless and reads Amharic and Arabic correctly.
- Fixed: "Quiz or mock exam" in the homework form had no Amharic or Arabic.
- Tests: backend 219 (SQLite) / 223 (PostgreSQL + Redis); new browser test 10/10 (report, reasons, order, accessibility, spreadsheet, Amharic, phone width).

## 1.0.0-rc35 — The website without internet (2026-12-28)

- Pages opened before (Home, School, Learn, Siltigna, Progress) and their learning data open offline from copies saved on the device; a banner says so. Other pages show a short offline page in English, Amharic and Arabic.
- "Save for offline" on textbook chapters (text, lessons and page kept until sign-out), listed on School under "Saved for offline".
- Days studied offline count for the streak: remembered on the device and sent when the internet is back (sent once).
- Private by design: only learning content is kept, never payments, tutors, AI chats, notices, family or admin; nothing while signed out; everything saved is deleted on sign-out or when another person signs in.
- `public/sw.js`, `components/offline.tsx`, `public/offline.html`; turn off with `NEXT_PUBLIC_OFFLINE=off`. Guide: docs/OFFLINE_WEBSITE.md.
- Tests: browser test 16/16 (saving, chapter readable offline, pages and saved list offline, offline page, streak day sent once, nothing private kept, sign-out clears, another person sees nothing, banner accessible).

## 1.0.0-rc34 — Faster signed-in pages (2026-12-28)

- The website's server checks who is signed in while it makes the page (`lib/server-session.ts`, 2-second limit, falls back to the browser's check), so signed-in pages arrive ready and make one request fewer. Pages with personal data are private and never cached.
- No language chosen yet: a signed-in person gets the language they speak from the first paint (no switch from English).
- Amharic and Arabic dictionaries are separate files kept by the browser for a year (`scripts/export-i18n-web.mjs`, runs before every build and is checked in CI). Amharic page HTML: 44 kB → 5 kB.
- Returning visits: Family, AI Tutor and Progress ready 0.3–0.8 s sooner; Amharic pages download 10–23 kB instead of 48–64 kB. First visits about the same. Numbers in docs/PERFORMANCE.md.
- Tests: new browser test 10/10 (signed-in page from the server, private, Amharic from the kept file, switching languages, speaker's language, no errors); the site still works when the backend is down.

## 1.0.0-rc33 — Faster on slow mobile networks (2026-12-27)

- Measured on a slow 3G-like connection with a slower phone CPU (`scripts/measure_slow_network.py`; method and full numbers in docs/PERFORMANCE.md).
- Amharic pages download about 130 kB less (468 → 340 kB on the welcome page) and fully load in about 7.5 s instead of 10 s. English pages about 40 kB less; first paint about 0.15 s sooner; Family, AI Tutor and Progress ready about 0.8–1 s sooner.
- Smaller fonts (weights 400–900, everyday and extended letters split; `scripts/build_fonts.py`, checked in CI); optional reading fonts load only when chosen; right-sized logo and WebP pictures (same look); pictures cached for a week; page code starts with the page instead of after the sign-in check; one shared small request for the notice bells.
- App: tabs load the first time they are opened. Sign-in to Home: 7 → 3 requests, 1.7 → 1.0 s.
- Tests: all website browser tests pass (including a new check that a chosen reading font loads on another page); app 30/30 (new: unopened tabs load nothing); app browser tests pass.

## 1.0.0-rc32 — Admin system status page (2026-12-27)

- Admin → System (new tab, permission `system:read` for platform admins and super admins): the pre-launch check on the live server, problems first, each marked with an icon and a word (To fix / Warning / Fine), the database and code versions, and a table of background jobs (state, last run, last success, how many were sent). "Check again" re-runs it. In English, Amharic and Arabic.
- The pre-launch check's names and texts are now fixed templates with values (like notices), so they can be translated; a test checks the website lists every one. `DEPLOYMENT_STAGE` (staging | production) sets which rules apply; `--stage` still overrides on the command line.
- When the database is behind the code, the check stops after saying so instead of failing on missing tables.
- Migration 0027 adds the permission. Tests: backend 218 (SQLite) / 220 (PostgreSQL + Redis); browser test 9/9 (no accessibility problems, Amharic, refused for other users).

## 1.0.0-rc31 — Parent week on the website (2026-12-27)

- The website's My Family page now opens with "This week", like the app: per child, a chart of things done each day (with a table view and keyboard read-out), streak, days active, AI tutor messages, practice sets and quizzes finished with the change from last week (read out in words for screen readers), average quiz score, a subject that needs practice, class homework and lesson approvals waiting. Allowing a class request updates it at once.
- Shared texts for this summary moved to `lib/i18n-stage10.ts`, used by both the website and the app.
- Tests: browser test 10/10 (desktop, phone width, Amharic, Arabic right-to-left, no accessibility problems, no console errors).

## 1.0.0-rc30 — Launch readiness (2026-12-27)

- Pre-launch check: `python -m app.ops.preflight --stage staging|production` lists what is fine, what needs a decision and what must be fixed (production settings, https addresses, email sender, Chapa test key on staging only, phone notifications, Redis, uploads volume, ffmpeg, malware scan, visitor addresses, PostgreSQL and its version, a super admin with 2-step, AI providers for adults and children, background jobs). Changes nothing, prints no secrets.
- Monitoring: one log line per request with a request ID (also in the `X-Request-ID` header and in "Unhandled error" lines); 5xx and slow requests are warnings; no query strings or bodies are logged; health checks are not logged.
- Background jobs (study reminders, weekly reports) record each run (`job_runs`, migration 0026); a late or failing job is reported.
- Backups: `ops/backup_db.sh` (checked dump, checksum, owner-only, keeps the newest 14), `ops/backup_uploads.sh`, and `ops/restore_drill.sh` (restores into an empty scratch database only; refuses the live one).
- New guides: docs/OPERATIONS.md (staging, monitoring, backups, restore, rollback, incidents). docs/LAUNCH_CHECKLIST.md rewritten as the go-live checklist; DEPLOYMENT.md updated.
- Tests: backend 216 (SQLite) / 218 (PostgreSQL + Redis, including a real backup and restore).

## 1.0.0-rc29 — Phone notifications (2026-12-27)

- Every notice can also come as a phone notification (Firebase Cloud Messaging). Off until the person turns it on in Profile → Phone notifications, and off for everyone until Firebase is set up: the app then says "not available yet". Setup steps: docs/PUSH_NOTIFICATIONS.md.
- Private by design: a push shows only the translated notice title and "Open Lisan to see it." No names, times or amounts on the lock screen.
- A phone gets pushes only while its sign-in is active (sign-out stops them); at most 5 phones per account; phones FCM reports as gone are removed. Nothing is sent if a change is rolled back; sending never slows a request.
- Tapping a push opens Notices; a push while the app is open updates the bell and shows the title.
- New: `push_devices` table (migration 0025), `/push/*` endpoints, `FCM_SERVICE_ACCOUNT_JSON` setting (checked at start in production), push texts generated from the shared translations.
- Fixed: a language change could keep old screens when the app holds a navigator key; each language now has its own.
- Tests: backend 209 (SQLite) / 210 (PostgreSQL + Redis), app 29/29, app browser tests pass (phone notifications screen 3/3). Phone builds still need checking on Codemagic (new Firebase packages).

## 1.0.0-rc28 — Parent weekly report in the app (2026-12-20)

- Family in the app now starts with "This week": for each child, a 7-day activity strip, streak, and days active, AI tutor messages, practice sets and quizzes finished, each with the change from the week before (up/down arrows; read out as "2 more than last week"). Average quiz score, a subject that needs practice, class homework with status, and lesson approvals waiting.
- Class requests can be allowed or declined right there (before this, only on the website).
- New endpoint `GET /family/weekly` (parents, own linked children only). Reports can now cover an earlier week (`before_days`).
- Tests: backend 201 passed, app 27/27, app-in-browser weekly test 4/4 (real backend), earlier app browser tests pass.

## 1.0.0-rc27 — Stricter website security (2026-12-20)

- Content Security Policy with a fresh random nonce for every page (middleware.ts). Inline scripts run only with the page's nonce; script files only from this site. Tested in a browser: an injected inline script and an injected event-handler script do not run; no page or lazily loaded screen is blocked.
- Optional shared rate limits in Redis (`RATE_LIMIT_REDIS_URL`): an atomic sliding window in one Lua script using Redis's clock, keys expire on their own, falls back to per-server memory if Redis is down. Tested: exactly 5 of 20 simultaneous sign-ins from two servers pass a limit of 5.
- CI runs the PostgreSQL tests with rate limits in Redis.
- Browser tests: updated two tests that reused a 2-step code within 30 seconds (rc26 makes each code work once).
- Tests: backend 200 passed (memory and Redis), all browser tests pass.

## 1.0.0-rc26 — Security review (2026-12-20)

Full report: docs/SECURITY_REVIEW.md. Fixed:
- 2-step codes now work once (no replay on another device). Migration 0024.
- Row locks so simultaneous requests cannot double-book a tutor, settle a payment twice, pass the payout balance check twice, or start a competition twice. Double booking was reproduced with real parallel requests on PostgreSQL before the fix and never after.
- Downloads with Amharic or Arabic file names no longer fail; file names can never add headers.
- Reviewers cannot approve their own Siltigna suggestions; only the author or a reviewer can change a draft exam.
- Too-large request bodies are refused before they are read (1 MB for JSON, upload limit + 1 MB for files).
- Scanners clean (bandit, pip-audit, npm audit); no secrets or private files in the repository or its history.
- Tests: backend 196 passed (SQLite) and 197 (PostgreSQL, including the parallel test); all browser tests that use 2-step sign-in pass.

## 1.0.0-rc25 — Admin dashboard charts (2026-12-20)

- Admin overview (7, 30 or 90 days) now has trend charts: new accounts, active learners, AI tutor messages, AI cost, and payments received (finance staff only). Each chart has a hover and keyboard read-out (arrow keys, Home, End) and a table view with every day's number.
- Content review progress: Siltigna words and proverbs, Siltigna suggestions and answers, exam questions, textbook chapters and lessons, split into approved / waiting / needs changes / rejected, with a legend, counts in text and a table view.
- New tiles: open classes and homework set.
- Faster counting: daily numbers are counted by the database, grouped by UTC day, instead of loading every event into the server. Each table is scanned once (totals come from the daily numbers; active learners come from one de-duplicated list of person-days). New indexes on the time columns the reports filter by (migration 0023). Measured on PostgreSQL with 300,000 AI messages over 90 days: the whole overview takes 0.94 s; the previous way took 1.99 s for two of the charts alone.
- Days are UTC days on both SQLite and PostgreSQL, whatever the database server's time zone (tested).
- Tests: backend 190 passed (SQLite and PostgreSQL), overview browser test 11/11 (charts, keyboard read-out, table totals, English/Amharic/Arabic, phone width, 0 accessibility violations).

## 1.0.0-rc24 — Teacher classrooms (2026-12-20)

- Teachers (school teachers and verified tutors; new permission `classes:teach`) create classes, optionally for a grade and subject. Each class has a 6-letter join code (no look-alike letters); a new code stops the old one.
- Students join with the code (website and app). Children (under 18) wait until a linked parent or guardian allows it on My Family; the guardian is told what the teacher will see.
- Homework: a published quiz or mock exam, or practice on a published chapter that has checked questions, with an optional due date and note. Students get a notice and see their status (not yet / done with best score / late).
- Teachers see a results table: student names and results on this class's homework only — no emails, chats or other activity. They can remove students, archive or reopen classes, and delete homework.
- Joining is limited to 10 tries an hour (codes cannot be guessed). Classes are in "Download my data" and removed with the account. Migration 0022.
- Fixed: scrolling tables could make pages wider than a phone screen (a hidden label escaped the scroll area). Teachers now show as "Teacher" in the top menu.
- Teachers run classes on the website; the app has the student side.
- Tests: backend 189 passed (SQLite and PostgreSQL), app 26/26, new browser test 7/7, 0 accessibility violations on Classes in 3 languages; earlier browser tests pass.

## 1.0.0-rc23 — Siltigna pronunciation (2026-12-20)

- Reviewers (native speakers) record how a word is said, up to 10 seconds, from the review queue (microphone) or upload a recording. Any format phones and browsers make (WebM, Ogg, MP4/M4A, WAV, MP3) is accepted, checked by its content and converted on the server to MP3, which plays on iPhone, Android and every browser. Metadata is removed.
- Learners hear it with a listen button on dictionary entries and word cards (website and app). Only approved, published entries play; a reviewer can replace or remove a recording, and each change is in the entry's history.
- The app's player uses a link that works for 15 minutes (players cannot send the sign-in).
- Needs ffmpeg on the server: `backend/railpack.json` installs it on Railway (fallback: service variable `RAILPACK_DEPLOY_APT_PACKAGES=ffmpeg`). Without it, recording says "not available" and nothing else breaks. CI installs it too.
- App: adds the just_audio package (check the next Codemagic build).
- Migration 0021. Tests: backend 184 passed (SQLite and PostgreSQL), app 25/25, website recording test 9/9 (real microphone recording with a test microphone), app playback in a browser 2/2, 0 accessibility violations.

## 1.0.0-rc22 — Help build Siltigna (2026-12-20)

- Phrase requests: 61 everyday words and sentences (greetings, family, numbers, food, market, time, school, body, home) shown in Amharic and English. Native speakers give the Siltigna; it goes to the suggestion queue and is shown to students only after a reviewer accepts and approves it. Nothing in Siltigna was written by Lisan.
- Each request shows "needed", "waiting for a reviewer" or "done". Speakers must agree to the licence before sending. Children cannot send (same rule as suggestions).
- Contributors get a notice when a reviewer accepts or does not use their answer.
- Topics: entries can have a topic (reviewers set it; answers to requests get it automatically). Word cards can be filtered by topic on the website and in the app.
- Searched online for openly licensed Siltigna word lists (Wiktionary, ASJP, Kaikki): none usable today, so community answers are the way to grow content without the licensed dictionary.
- Migration 0020. Tests: backend 182 passed (SQLite and PostgreSQL), app 25/25, new browser test 9/9, 0 accessibility violations on the Siltigna page in 3 languages.
- Please ask a native speaker to check the Amharic of the requests (backend/app/siltigna/prompts.py).

## 1.0.0-rc21 — Notices and daily study reminders (2026-12-20)

- Notices: lesson requests, approvals, cancellations, payments, refunds, payouts and tutor-application decisions are now saved in Lisan as well as emailed. A bell with the number of new notices sits in the top menu (website) and on Home (app); the Notices page lists them newest first and marks them read.
- Notices show in English, Amharic or Arabic, with lesson times in the reader's own time zone. A tutor's reason or an admin's comment is shown as written. A test checks every notice text is translated on the website and in the app.
- Daily study reminder (off by default): learners choose the hour; on days they have not learned yet they get one notice, and an email if they ask for it. Run `python -m app.reports.reminders` every hour (see DEPLOYMENT.md).
- An email that fails to send no longer turns the action into an error: the notice is still saved and the failure is logged.
- Notices are in "Download my data" and are deleted with the account. Migration 0019.
- Accessibility: logo and profile links name themselves from their text (WCAG 2.5.3); 0 axe violations on the new pages in 3 languages and 2 sizes.
- Not yet: phone push notifications (need a Firebase project and keys). Reminders reach the phone through Notices and email for now.
- Tests: backend 180 passed (SQLite and PostgreSQL), app 23/23, website notices browser test 10/10, all earlier browser tests pass.

## 1.0.0-rc20 — Offline learning in the app (2026-12-19)

- The app keeps a copy of learning pages it has opened: grades, subjects, textbooks, chapters, Siltigna guide, word cards and proverbs, reports, streak and badges, plan, competitions. Without internet these open from the saved copy; pages never opened say there is no internet. Payments, tutors, chat and admin are never saved.
- "Save for offline" on a chapter keeps it even when old copies are tidied (up to 150 others are kept). Saved chapters are listed on the School tab.
- An offline banner shows on every screen while the phone cannot reach Lisan (read out by screen readers).
- Days studied offline are sent when the phone is online again (`POST /activity/offline-days`, last 14 days only, once per day) and count for the learning streak only, not other badges or reports. Included in "Download my data" and removed when an account is deleted.
- Saved copies are private: removed on sign-out, or when another person signs in on the phone.
- The website stays online-only.
- Tests: backend 176 passed (SQLite and PostgreSQL), app 20/20, app-in-browser offline test 5/5.

## 1.0.0-rc19 — Quality pass: accessibility, speed, security (2026-12-15)

- Accessibility: 0 axe violations (WCAG 2.1 AA) on 21 pages in 3 languages and 2 screen sizes, and on all admin pages. Darker text colours for contrast, skip-to-content link, stronger focus outline, keyboard-reachable wide tables, labelled streak dots.
- Speed: first-page JavaScript 286 → 131 kB; English home 777 → 255 kB; full load on a slow phone 4.4 → 1.6 s. Screens load as separate chunks, only the current language's dictionary is sent, system fonts for short script samples, gzip on the API.
- Security: safe Word-file parsing (defusedxml, zip-bomb limit); open-redirect gap after sign-in closed; forms never send passwords in the address before the page is ready; rate-limiter memory pruned; store app builds refuse non-HTTPS servers. Dependency audits clean.
- See docs/QUALITY.md for the full results.

## 1.0.0-rc18 — Amharic and Arabic, stage 7: admin and staff tools (2026-12-15)

- Translated the Admin portal (overview, safety reports, users, AI providers, AI usage, competitions, audit log), Content (curriculum, textbooks, versions, chapters, lessons), exam writing (questions, AI drafts, exams) and Finance (totals, payouts, refunds, plan editor). Statuses, report reasons, question types and difficulty show in the chosen language.
- Every screen of the website is now available in Amharic and Arabic, except Privacy and Terms (need a lawyer-checked translation).
- Small fixes: the admin page heading is "Admin portal" (matches the Profile link); the textbook licence note is one sentence; amounts on admin pages use ብር / بِر.
- Coverage check: 985 texts, 0 missing.
- Tests: browser 9/9 (stage 7: Arabic admin, Amharic finance team); older tests still pass (content 14/14, exams 15/15, finance 13/13 and 9/9, admin 11/11, competitions 9/9 and 4/4, tutors 18/18, account 7/7, AI tutor 11/11, main 14/14).

## 1.0.0-rc17 — Amharic and Arabic, stage 6: tutor tools and review screens (2026-12-15)

- Translated Teach on Lisan (application, private documents, weekly times with Amharic and Arabic weekday names), Earnings (amounts in ብር / بِر, payout account, payouts, statuses), Siltigna review (queue, statuses, edit fields, suggestions, sources and licences) and Tutor verification.
- Top menu: on screens narrower than 1280 px the language picker becomes a globe button; in Amharic and Arabic the menu shows the logo mark without the name, so the longer labels never overlap or wrap. Sign-in and sign-up buttons no longer wrap.
- Coverage check: 718 texts, 0 missing.
- Tests: browser 8/8 (stage 6: Amharic tutor on a phone, Arabic reviewer and admin); older tests still pass (Siltigna 12/12, tutors 18/18, lessons 13/13, pricing 9/9, account 7/7, Ethio School 14/14, exams 15/15, main 14/14, translations 10/10, 12/12, 16/16).

## 1.0.0-rc16 — Mobile app in Amharic and Arabic, stage 2: the whole app (2026-12-15)

- Translated the rest of the app: School (grades, subjects with the curriculum's Amharic names, textbooks, chapters, Ask the AI, chapter practice), exams (list, timer, taking, results and explanations), tutors and lessons (profile, booking, status, paying), progress (report, streak, badges), competitions, Siltigna, listening and profile photos.
- The Siltigna guide comes in the app language (`?lang=`), and listening explanations follow the app language.
- Badge names and school subjects from the server are translated.
- Fixes: Arabic text on buttons showed as empty boxes (button styles did not get the bundled fonts); competition dates use the app's date format; lesson length chips read "60 دقيقة · 400 بِر" instead of mixing English.
- One Amharic spelling for "Arabic" everywhere: ዐረብኛ.
- Tests: app 15/15 (2 new); app in a browser: Arabic school and tutors 3/3, languages 8/8, English 6/6.

## 1.0.0-rc15 — Mobile app in Amharic and Arabic, stage 1 (2026-12-15)

- New in the app: choose English, አማርኛ or العربية (globe on the welcome screen, "App language" card on Profile). The choice is kept on the phone; without a choice the app follows the account's "I speak" language. Arabic is right to left.
- Translated: bottom tabs, welcome, sign in, sign up (with its age checks), Home, AI tutor list, new practice, chat (microphone notices and errors, feedback labels, read aloud, report), Profile, Family list, delete account.
- One set of translations: the app uses the website dictionaries through a generated file (`mobile/lib/i18n_data.dart`). CI checks that every app text has Amharic and Arabic and that the file is up to date.
- Bundled Noto Sans Ethiopic and Noto Sans Arabic fonts (SIL OFL) so Amharic, Siltigna and Arabic letters never show as empty boxes.
- Dates in the app follow the chosen language. iOS now lists English, Amharic and Arabic as app languages.
- Amharic wording fix (website too): "AI used today" now reads «ከ20 ውስጥ 3».
- Tests: app 13/13 (3 new), app in a browser 8/8 (Arabic and Amharic) and 6/6 (English, real backend).

## 1.0.0-rc14 — Amharic and Arabic, stage 5: competitions, Siltigna, Help and plans (2026-12-15)

- Translated Competitions (list, registering, start, results table), the Siltigna page (dictionary, word cards, proverbs, quiz, suggest a word), Pricing (plans, prices in Birr, buying for a child, payment messages), Reading settings and 2-step verification.
- The whole Student Help Center is now in Amharic and Arabic. Practice example sentences stay in English or Arabic on purpose. A new check keeps the three versions in step.
- The Siltigna sounds and spelling guide now comes from the backend in Amharic and Arabic too (`?lang=am|ar`), with the same CC BY-SA 4.0 attribution.
- Default plan names and texts (for example "AI tutor: 100 messages or practice sets a day") are translated.
- Fixed in Help: "Is Lisan free?" still said "Paid plans will come later". It now explains the plans. New answer: how to use the website in Amharic or Arabic.
- RTL: Help arrows, list indents, results table and search icon follow the reading direction.
- Coverage check: 590 texts, 0 missing; Help: 9 sections in step.
- Tests: browser 16/16 (stage 5); backend 171 passed; older tests still pass (Siltigna 12/12, guide 3/3, competitions 9/9, pricing 9/9, account 7/7, main 14/14, translations 10/10 and 12/12).

## 1.0.0-rc13 — Amharic and Arabic, stage 4: tutors, lessons, Profile and Family (2026-12-15)

- Translated Find tutors, tutor profiles and booking, My lessons (status and payment labels, parent approval, paying, cancelling), the report button, Profile (photo, settings, weekly email, download your data, delete account), Family (adding children, rules, approvals), streaks and badges, and the progress report.
- Dates on these screens follow the chosen language.
- Clearer: Family's approval rule now says "you pay for the lessons you approve" (it still said "payments open soon"). The invite sentence is now one sentence, so it translates properly.
- Coverage check: 482 texts, 0 missing.
- Tests: browser 12/12 (stage 4, Arabic and Amharic). Older English tests still pass: tutors 18/18, lessons 13/13, pricing 9/9 (now 300 Birr Platinum), account 7/7, streaks 6/6, photos 8/8, Siltigna review 12/12 (its dropdown is now picked by its options, not its position).

## 1.0.0-rc12 — Amharic and Arabic, stage 3: Ethio School and exams (2026-12-15)

- Translated Ethio School (grades, subjects, textbooks, chapters, lessons, "Ask the AI" with its textbook / AI labels) and exams (list, filters, timer warning, taking an exam, saving, submitting, results and progress).
- Subject names use the curriculum's own Amharic names; in Amharic the subject is no longer shown twice.
- Also translated the reset / change password pages and the logo's screen-reader label (missed in stage 1).
- Coverage check now also checks English given to shared components on translated screens: 287 texts, 0 missing.
- Clearer: "No practice questions for this chapter yet." (was "Practice questions coming soon").
- Tests: browser 9/9 (stage 3, real published exam, Arabic and Amharic); older English tests still pass (Ethio School 14/14, exams 15/15, competitions 9/9).

## 1.0.0-rc11 — Amharic and Arabic, stage 2: AI tutor and Practice (2026-12-14)

- Translated the AI tutor chat (new conversation, header, hints, feedback, safety tips), Practice (vocabulary, grammar quiz, listening), the microphone (including its privacy notice and error messages) and read-aloud.
- Shared error, success and empty messages translate their text when it is in the dictionary.
- RTL: chat bubbles, feedback border, tips and popovers use start/end spacing.
- New `npm run i18n:check` (also in CI): fails when any `t("…")` text has no Amharic or Arabic translation. Now: 163 texts, 0 missing.
- Arabic wording fix: "explanations in …" uses «باللغة …».
- Tests: browser 7/7 (stage 2), 10/10 (stage 1), and the English microphone and listening tests still pass.

## 1.0.0-rc10 — Website in Amharic and Arabic, stage 1 (2026-12-14)

- New: interface languages English, አማርኛ and العربية, with a language switcher in the top bar (a compact globe icon on phones). Arabic is right-to-left, decided on the server so there is no flash.
- Without a choice, a signed-in person sees their "I speak" language. On sign-up, "I speak" starts as the language they are browsing in.
- Translated: menus, shared states, Welcome, Home, Learn, sign in / sign up / verify email / forgot password. Untranslated screens stay in English (see docs/TRANSLATIONS.md).
- Translations still need native-speaker review before launch.
- Fixes: Home's "Live Tutors — Coming soon" card is now "Human Tutors" → Find a tutor (booking has worked since Phase 7); the sign-up note "Teachers can apply when the tutor marketplace opens" now says how to apply.
- Tests: browser 10/10 (translations) and 14/14 (main suite).

## 1.0.0-rc9 — Platinum price and AI provider terms (2026-12-14)

- Platinum plan: 300 Birr per 30 days (confirmed by the owner). Migration 0016 changes the price only if it still has the old seeded 3,000, so a price set by an admin is kept.
- Admin → AI providers now shows what Groq's and OpenAI's terms say about apps used by under-18s (migration 0017; fills only empty notes). Gemini's note was already there.
- New `docs/AI_PROVIDERS.md`: Gemini does not allow apps likely used by under-18s; Groq allows it with the customer fully responsible for the law; OpenAI allows it with safeguards and zero data retention for under-13s. Plus where to get each key. Not legal advice.
- Tests: backend 170 passed / 4 skipped (SQLite and PostgreSQL).

## 1.0.0-rc8 — Competitions (2026-12-10)

- Competitions in maths, science, English and coding, run by Lisan on the exam engine. Staff (new permission `competitions:manage`, needs 2-step) make a "Competition paper" in Content, then create a competition in Admin → Competitions: title, subject, grades, open and close times, rules. Draft → publish → (after it ends) publish results; can be cancelled.
- Learners (website Learn → Competitions; app Home → Competitions) register, then take the paper once while it is open. The timer never runs past the closing time. Competition papers can't be started as normal quizzes.
- Fairness: correct answers and per-question marks stay hidden until the competition ends (only the total shows), so early finishers can't pass answers on.
- Results: ranked by score, then time taken (ties share a place). Adults choose whether their name shows ("Sara A."); children are never named ("Grade 7 participant"). Children need an active guardian link; the grade range is enforced when the grade is known.
- No invented competitions or leaderboards: the list is empty until staff create one.
- API: `/competitions`, `/competitions/{id}/register|start|results`, `/admin/competitions` (+ `publish`, `cancel`, `publish-results`). Migration 0015.
- Help: removed the out-of-date "Coming soon" list (streaks and badges also shipped). Home shows "Competitions".
- Tests: backend 170 passed / 4 skipped (SQLite and PostgreSQL); Flutter 10 passed; browser 9/9 learner + 4/4 admin.

## 1.0.0-rc7 — Listening practice (2026-12-10)

- Listening lab on the website (Practice → Listening; Learn → Listening lab) and in the app (Home → Listening): the AI writes a short story or dialogue at the learner's level (30–70, 60–120 or 100–170 words) with 3 questions; the device reads it aloud; answers are checked on the server and the right answers are hidden until then. The text appears after answering, or earlier with "Can't hear it? Show the text" (for devices without a voice, common for Amharic).
- AI output is validated (exactly 3 questions, each with exactly one correct option); a bad answer from one provider falls back to the next. Counts toward plan limits, practice reports, streaks and badges.
- API: `POST /ai/practice/listening`, `POST /ai/practice/{id}/listening-answer`; `/ai/practice/summary` adds listening counts.
- Learn page: "Speaking practice" now opens the tutor with the microphone (pronunciation scoring is not available, and says so); "Listening lab" is open. Help updated.
- Tests: backend 163 passed / 4 skipped (SQLite and PostgreSQL); Flutter 9 passed; browser 7/7.

## 1.0.0-rc6 — Profile photos (2026-12-10)

- Profile photos on the website (Profile → Add/Change/Remove photo; shown in the header) and in the app (tap your picture: take a photo, choose from gallery, or remove). Parents can set or remove their child's photo (website Family page; app children list).
- Privacy: every upload is decoded and saved again as a 512×512 JPEG, so hidden data such as GPS location and camera details is removed. Only JPG, PNG and WebP; 64 px to about 40 megapixels; under 5 MB; 20 changes per hour. Photos are private: only the person, a linked parent, and staff with user access and 2-step verification can open them. Never on public pages. Deleting an account deletes the photo.
- API: `PUT/DELETE /me/photo`, `PUT/DELETE /family/children/{id}/photo`, `GET /users/{id}/photo`; `photo_url` in the profile and child data. Migration 0014. New packages: Pillow (backend), image_picker (app); iOS camera and photo-library usage texts.
- Privacy policy draft and Help updated; "Profile photos" removed from Coming soon.
- Tests: backend 160 passed / 4 skipped (SQLite and PostgreSQL); Flutter 8 passed; browser 8/8.

## 1.0.0-rc5 — Streaks and badges (2026-12-10)

- Learning streak: days in a row with a tutor message, practice set, finished exam or completed tutor lesson, counted in the learner's own time zone. The streak stays alive until the end of the next day. Longest streak and the last 7 days are shown.
- 11 badges (first words, 50 messages, 10 practice sets, 25 right answers, first exam, 80%+ exam, 3/7/30-day streaks, first tutor lesson, Siltigna helper). Each is dated the day the learner actually did it and kept once earned (new table `user_badges`, migration 0013). Unearned badges show real progress, e.g. "3 of 50".
- `GET /achievements/me`; parents: `GET /family/children/{id}/achievements`.
- Website: streak and badges on My progress and in Family → child report; Home shows the streak and week instead of the old "streaks will appear" note. App: same on My progress and in a parent's child report.
- Honesty fix: "school learning on the way" text replaced (school, tutors and exams are built).
- Tests: backend 154 passed / 4 skipped (SQLite and PostgreSQL); Flutter 7 passed; browser 6/6.

## 1.0.0-rc4 — Speak to the tutor (2026-12-10)

- Microphone in the AI tutor chat, on the website and in the app: speak in English, Arabic or Amharic instead of typing. Words appear in the box for the learner to check; nothing is sent automatically. Uses the browser's or phone's own speech service; Lisan never receives audio. A short notice explains this on first use. Browsers without speech-to-text, and Siltigna (no recognizer exists), get a disabled button that says why.
- App permissions: microphone and speech recognition (iOS usage texts, Android RECORD_AUDIO and RecognitionService query). New package: speech_to_text.
- Privacy policy draft: speaking and read-aloud explained.
- Honesty fix: Help and Home no longer call exam preparation, tutor lessons, progress reports and parent accounts "coming soon" — they are built. Still coming: competitions, listening lessons, streaks and badges, profile photos.
- Tests: Flutter analyze clean, 6 passed; browser microphone 7/7; help page re-checked.

## 1.0.0-rc3 — Siltigna sounds & spelling, Siltigna in the app (2026-12-10)

- New "Sounds & spelling" guide (`GET /siltigna/guide`), adapted from Wikipedia (CC BY-SA 4.0, attributed): where Siltigna is spoken, the script, 10 vowels vs 7 letter forms, with example words. Shown on the website even before any dictionary data is published.
- The AI tutor now gets Siltigna sound and spelling rules. It still may not give any Siltigna word that reviewers have not approved.
- App: new Siltigna section (guide, dictionary search, proverbs, word cards, suggest a word or correction with the contributor's permission). Home tiles for Siltigna and Plans.
- Fix: dates from PostgreSQL servers not set to UTC were counted on the wrong day (progress reports, exam times). `as_utc` now converts.
- docs/SILTIGNA_SOURCES.md: every Siltigna source found, its licence, and the next step.
- Tests: backend 147 passed / 4 skipped (SQLite and PostgreSQL); Flutter 6 passed; browser 3/3.

## 1.0.0-rc2 — Your data and legal pages (2026-12-09)

- Download my data (JSON) and Delete my account on the website and in the app (required by Apple and Google). Deletion anonymises the account: sign-in, name, chats, practice, results, tutor documents (files deleted), roles and sessions are removed; payment records stay without the name. Blocks with clear reasons when a child is linked, a paid lesson is coming, tutor earnings are unpaid, or a refund is pending.
- Parents can delete a linked child's account (Family → Account). Children with a guardian can't delete themselves.
- Privacy policy and terms of use drafts (/privacy, /terms) written from how the software works; linked from sign-up, About, Help and the app. Marked as drafts until a lawyer reviews them.
- Migration 0012. Tests: backend 144 passed / 4 skipped; Flutter 5 passed; browser 7/7.

## 1.0.0-rc1 — Phase 10: Mobile app and launch readiness (2026-12-09)

- Flutter app (`mobile/`) for learners and parents: secure token sign-in, home with plan usage, AI tutor chat with corrections, listen and report, Ethio School (ask, lessons, read, chapter practice), timed exams with results, verified tutors and lesson requests, payments via Chapa checkout, join links, progress report, Family (child report, approve lessons, pay). App icons, release names, Android permissions, release signing, Codemagic workflows (TestFlight, Play internal).
- Web: Content-Security-Policy and HSTS in production. API: `/api/v1/health/ready` (database check, used by Railway), `TRUSTED_PROXY_HOPS` for real visitor IPs behind proxies.
- CI: mobile analyze/test and dependency audit jobs. Audits: 0 known vulnerabilities (npm, pip).
- Launch checklist (docs/LAUNCH_CHECKLIST.md). Tests: backend 140 passed / 4 skipped; Flutter 5 passed; browser re-runs 49/49 with the new headers; app preview 6/6.

## 0.11.0 — Phase 9: Admin console and reports (2026-12-09)

- Admin Overview: real counts for 7/30/90 days (people, learning, tutors, money with finance access, items needing attention), new-accounts chart.
- Safety reports: anyone (children too) can report a tutor, review or AI answer; moderation queue with hide review / handled / no action, notes and audit log; support agents can moderate.
- Learner progress report (/progress) and Family → Weekly report; weekly parent email command (once per week per parent, opt-out on Profile).
- Migration 0011. Tests: 138 passed, 4 skipped. E2E: 11/11.

## 0.10.0 — Membership plans (2026-12-09)

- Free (0), Standard (100), Premium (200), Platinum (3,000 Birr) for 30 days, paid with Chapa; renewals extend; parents buy for children.
- Daily AI limit per plan (20 / 100 / 300 / 1,000) for tutor chat, practice and textbook questions; clear limit message pointing to Plans.
- Pricing page with current plan, today's usage and buy/renew; plan editor for administrators (prices, limits, texts), audit-logged.
- Payments generalised (`purpose` lesson | membership). Migration 0010. Tests: 134 passed, 4 skipped. E2E: 9/9.

## 0.9.0 — Phase 8: Payments (2026-12-09)

- Chapa checkout for accepted lessons; payment confirmed only by Chapa's verify API with exact amount and currency; signed webhooks; idempotent.
- 25 % platform / 75 % tutor split stored per payment (santim precision).
- Parents pay for children's lessons; meeting links appear only after payment; unpaid lessons expire.
- Refund rules (24 h), refund queue for finance; late payments and duplicates go to refunds automatically.
- Tutor earnings page, encrypted payout accounts (password re-check, change emails), payout requests.
- Finance dashboard: totals, payouts to send (reveal account, audit-logged), refunds to send, all payments.
- Migration 0009. Tests: 128 passed, 4 skipped. E2E: 13/13 (Phase 7 re-run 18/18).

## 0.8.0 — Phase 7: Teacher marketplace (2026-12-09)

- Tutor applications (18+), private ID / qualification / background-check documents (PDF, JPG, PNG), weekly availability in the tutor's time zone.
- Verification by staff: document checks (views audit-logged), approve / needs changes / suspend, clearance for under-18 students; approval grants the teacher role.
- Public tutor listing with filters, profile, open times, ratings from completed lessons only.
- Booking requests with clash, notice and availability checks; guardian approval before a child's request reaches the tutor; accept, decline, cancel, https meeting links, completion, reviews.
- Family: Tutor lessons tab. Email notifications. No payments yet (shown clearly).
- Uploads accept JPG/PNG for tutor documents. Migration 0008. Tests: 119 passed, 4 skipped. E2E: 17/17.

## 0.7.0 — Phase 6: Exam preparation (2026-12-09)

- Question bank (multiple choice, true/false, short answer) with draft → review by someone else → approved; edits reset review; used questions lock; retire.
- AI question drafts from an approved chapter of a licensed textbook; invented page labels and broken answers rejected; drafts need review.
- Quizzes and mock exams: time limit, pass mark, points per question, publish only when every question is approved; archive.
- Student exam screens: timer from the server clock, auto-save, results with explanations and textbook pages, chapter practice, real progress.
- Parents: Exam results tab for linked children. New permission `exams:take` for learner roles.
- Fix: exam times are sent with a UTC offset (SQLite returned them without one).
- Migration 0007. Tests: 111 passed, 4 skipped. E2E: 15/15 (plus Phase 5 14/14 re-run).

## 0.6.0 — Phase 5: Ethio School curriculum and textbooks (2026-12-09)

- Curriculum tree: Grades 1–12 and subjects; administrators link subjects to grades (nothing linked automatically).
- Textbook upload (PDF/DOCX/TXT) with file-signature, active-content and macro checks, optional ClamAV scan, random storage keys.
- Background text extraction, chapter proposals from headings (English and Amharic), page-tagged passages.
- Chapter review, licence gate, publish/archive versions; lessons with submit/review (no self-review).
- Student School pages: grades → books → chapters; read passages; "Ask the AI" with page-labelled textbook facts kept apart from the AI explanation.
- Reading preferences: Amharic/Siltigna fonts (Noto Sans Ethiopic, Noto Serif Ethiopic, Abyssinica SIL, Menbere), Arabic fonts (Noto Sans Arabic, Noto Naskh Arabic) and text size, saved to the profile and self-hosted (no Google Fonts calls).
- Migration 0006. Tests: 96 passed, 4 skipped (live provider tests). E2E: 14/14.

## 0.5.0 — Phase 4: Siltigna (2026-12-09)

### Added
- **Parsers** for the Amharic–Silt'e Dictionary (8,574 headwords and 13,285 records found; the book states 8,582) and *Silt'e Proverbs* (3,080 proverbs, matching the book).
- **Importer CLI** (`python -m app.siltigna.importer lexicon|proverbs <pdf>`): idempotent; everything is imported unreviewed with the source pending permission.
- **Publish gate**: learners and the AI only see entries that are reviewer-approved **and** from a licensed source.
- **Licence recording** (admins, 2-step + password, audited, permission reference required).
- **Review workspace** (`/review`): queue with filters, approve/edit/needs changes/reject, versioned history, sources and licences, suggestions.
- **Native-speaker suggestions** with contributor consent; child accounts excluded.
- **Siltigna page** (`/siltigna`): dictionary search (Ethiopic homophone-aware), word cards, proverbs, quiz; honest "being prepared" state.
- **RAG for the AI tutor**: Siltigna questions get only approved, licensed entries; replies cite them (invalid citations dropped); with no match the tutor must say it doesn't know. `sil` conversations open once content is published.
- Permissions `content:license` (admin, 2-step) and `content:suggest`; migration `0005`.

### Changed
- Tests: 71 → 81.

## 0.4.0 — Phase 3: AI tutor platform (2026-12-09)

### Added
- **AI provider administration** (Admin → AI providers): enable/disable, priority (fallback order), chat and practice models, **allow under-18s** switch (off by default; needs terms confirmation), daily request limits, monthly token budgets, prices for cost estimates, and a one-click test message. Keys stay in env only.
- **AI usage report** (Admin → AI usage): requests, errors by type, tokens, latency and estimated cost per provider, model and workload.
- **Child-safe routing**: students under 18 only reach providers approved for minors; otherwise they get a clear message.
- **Practice**: vocabulary builder (5 words, meanings, examples, flashcards) and grammar quiz (answers kept on the server and checked deterministically), labelled AI-generated; counts toward daily and parental limits.
- **Read-aloud** ("Listen") for corrections and vocabulary using on-device text-to-speech (nothing sent to a server).
- **Multilingual evaluation suite** (`python -m app.eval.run`) with 12 cases and a JSON report; opt-in live provider tests.
- `OPENAI_BASE_URL` for OpenAI-compatible endpoints.
- Migration `0004`: `ai_providers`, `ai_practice_items`, cost column.

### Changed
- Provider selection moved from env-only to database settings combined with env keys.
- Tests: 54 → 71 (+4 live tests, skipped by default).

## 0.3.0 — Phase 2: Students, guardians and 2-step verification (2026-12-09)

### Added
- **Age-aware sign-up**: date of birth required; under 13 → a parent must create the account; 13–17 → guardian email required, `child_student` role, AI tutor locked until the guardian approves; parents must be 18+.
- **Guardian consent by email**: one-time, 7-day invite link; the guardian's verified email must match; the student can resend (the old link stops working).
- **Parent-created child accounts** that sign in with a **username** (no email needed).
- **My Family portal** (`/family`): children list with 7-day activity, add a child, controls, read AI conversations (audited), reset a child's password, remove an invited teen.
- **Parental controls enforced on the backend**: AI on/off, daily AI message limit, allowed hours (child's time zone, can cross midnight), tutor and booking approval flags (used from Phases 7 and 8).
- **Re-authentication** (`/auth/reauth`) for sensitive parent changes.
- **2-step verification (TOTP)** with QR setup and recovery codes; sign-in asks for the code; **required for all staff permissions**.
- `student_profiles`, `parent_child_links`, `parent_controls` tables (migration `0003`).
- `docs/PARENTAL_CONTROLS.md`; Help Center updated for under-18s, parents and 2-step verification.

### Changed
- Login accepts email **or** username (`login` field instead of `email`).
- `SECRET_KEY` is now required in production.
- Tests: 31 → 54 (SQLite and PostgreSQL).

## 0.2.1 — Student Help Center (2026-12-09)

### Added
- **Student Help Center** (`/help`), in simple English, with 9 topics: getting started, using the AI tutor (with example messages), learning well, AI mistakes, staying safe and private, honest use of AI, account safety, what is ready or coming, and FAQ. Content lives in `lib/help-content.ts` so it can be translated later.
- **"Before you start" card** in the AI chat with four safety and study rules; it stays closed once dismissed.
- Help links: an icon in the desktop navbar and the mobile top bar, a card on Home, a button on Profile, and a link on Welcome.
- `GET /api/v1/ai/status`. The chat now says "not set up yet" before the student types, if no AI provider is configured.
- Documentation for using free AI tiers (Gemini, Groq, OpenRouter `:free`), including the Gemini under-18 restriction.

## 0.2.0 — Phase 1: Foundation (2026-12-09)

### Added
- **FastAPI backend** (`backend/`): SQLAlchemy 2, Alembic migrations (SQLite locally, PostgreSQL in production), typed settings, production safety checks.
- **Real authentication**: signup, login and logout with Argon2id passwords and server-side sessions (HTTP-only cookies); CSRF protection; email verification; forgot, reset and change password; Bearer tokens for mobile.
- **Central RBAC**: all 12 roles from the master prompt, deny by default, permission dependencies, protection against self-escalation.
- **Audit log** for authentication, profile and administrative actions.
- **Admin portal**: users (search, roles, enable/disable) and audit log, all permission-checked.
- **AI tutor v2**: saved conversations and history; structured feedback; Gemini → Groq → OpenRouter → OpenAI fallback; output validation; usage records; per-minute and per-day limits; email verification required.
- **Web app redesign** after the supplied designs: new desktop and mobile navigation, home screen, Learn, Ethio School, Find Tutors, Pricing, About, Profile and Admin; loading, empty, error, success and "Coming soon" states.
- Self-hosted Inter, Noto Sans Ethiopic and Noto Sans Arabic fonts; RTL handling for Arabic.
- CI (GitHub Actions): backend tests, PostgreSQL migration check, web typecheck and build, npm audit.
- Railway config for the backend and web services.
- Documentation in `docs/`.

### Changed
- Next.js 14.2.14 → **15.5.29**, React 18 → **19**, plus Radix, lucide and PostCSS upgrades. `npm audit`: 14 advisories (3 critical) → **0**.
- `pub/` is now the single source for brand assets; `public/` copies are generated at build.
- Unknown URLs now return a real 404 instead of the welcome screen.

### Removed
- **Fake data**: invented tutors, ratings, lesson counts, streaks, bookings, admin statistics and the hard-coded demo chat.
- **Fake AI fallback**: canned replies and grammar questions shown as if the AI had written them.
- **`pages/api/language-tutor.ts`**: an unauthenticated, rate-unlimited Groq endpoint. Chat moved to the authenticated backend. Its vocabulary and grammar generators (never used by the UI) will return in the backend in Phase 3.
- Unused packages: `axios`, `groq`, `groq-sdk`, `framer-motion`.
- Duplicate asset copies (`public/pub/`, tracked `public/*`) and the unused Geist fonts.
