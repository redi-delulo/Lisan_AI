# Store submission notes (Google Play and App Store)

Texts to paste into the store forms. Check each one against the app you upload: if a feature changes, change the
answer. Company name and support email are still to be filled in (`<…>`).

## Google Play: foreground service declaration

Play Console → App content → Foreground service permissions. The app asks for these (see
`mobile/android/app/src/main/AndroidManifest.xml`):

| Permission | Type | Why |
| --- | --- | --- |
| `FOREGROUND_SERVICE_MICROPHONE` | Microphone | A live video lesson keeps its sound going when the learner switches to another app |
| `FOREGROUND_SERVICE_CAMERA` | Camera | The learner's camera stays on in the lesson while the app is in the background |
| `FOREGROUND_SERVICE_MEDIA_PROJECTION` | Media projection | Only while the learner chose "Share screen" in a lesson |

**Description to paste:**

> Lisan AI Tutor has live video lessons between a student and a verified tutor. When a user joins a lesson, the app
> starts a foreground service with a visible "Lesson in progress" notification so the lesson's sound and camera keep
> working if the user briefly opens another app (for example to look at a textbook). The service starts only after
> the user taps "Join video lesson" and stops as soon as they leave the lesson or the lesson ends. Screen sharing
> (media projection) runs only after the user taps "Share screen" and accepts Android's screen-capture prompt, and it
> stops when they tap "Stop sharing" or leave. The app does not start on boot and does not ask to ignore battery
> optimisation.

**Video:** Play asks for a short screen recording. Record: open Lessons → Join video lesson → the notification
appears → switch to another app (sound continues) → come back → Leave → the notification goes.

## Google Play: content rating and target audience

- Target age groups include under 13 (Grades 1–12). That makes the app subject to Google Play's Families policy:
  children's accounts are created by a parent (under 13) or need a parent's approval (13–17), there are no ads, and
  no third-party ad or analytics SDKs are in the app.
- **AI features:** the AI tutor is for adults only for now (Gemini's terms do not allow apps for under-18s; see
  AI_PROVIDERS.md). Children's accounts see a "not available yet for students under 18" message.
- User-to-user contact: tutor messages and video lessons. Under-18s cannot message tutors; a parent approves each
  lesson, can join at any time, and links, phone numbers and emails are blocked in children's lessons.

## Google Play: Data safety (what the code does; confirm before submitting)

| Data | Collected | Why | Shared |
| --- | --- | --- | --- |
| Name, email, username | Yes | Account | No |
| Messages (AI chats, tutor messages) | Yes | App features; AI messages are sent to the AI provider to make answers | AI provider processes adult AI chats |
| Photos and files (homework, lesson files, tutor documents) | Yes, when the user uploads | App features | No |
| Audio (speaking practice) | Speech to text runs in the phone's or browser's own service; Lisan does not receive the audio | — | — |
| Purchase history | Yes | Payments through Chapa | Chapa processes the payment |
| App activity (practice, results, streaks) | Yes | Progress, reports to parents | No |
| Device push token | Yes, if notifications are on | Notifications (Firebase Cloud Messaging) | Google (delivery only) |

Data is encrypted in transit (HTTPS). Users can download and delete their data (Profile → Your data).

## App Store

- Age rating: answer the questionnaire for user-generated content and unrestricted messaging = "infrequent" only
  if you agree; tutor messages are moderated by reporting, not pre-screened.
- Kids Category: do **not** put the app in the Kids Category. It has payments and messaging with adults (tutors),
  which that category does not allow; parental controls are built in instead.
- Sign in with Apple is not needed: the app has no third-party sign-in.
- iPhone screen sharing: only in builds with `IOS_SCREEN_SHARE=true` after the Apple setup in VIDEO_LESSONS.md
  (App Group and the ScreenShare extension's bundle ID). It has not been tested on a real iPhone yet.
- Background audio (`UIBackgroundModes: audio`) is used only during video lessons; say so in the review notes.

**Review notes to paste:**

> Demo accounts: adult student `<email>` / `<password>`, parent `<email>` / `<password>`, tutor `<email>` /
> `<password>`. Video lessons need a booked lesson: the tutor account has one with the student account at any time
> you review. Background audio keeps a live lesson's sound when the user switches apps. The AI tutor is for adults
> only; the parent's child account shows the message that it is not available for under-18s.
