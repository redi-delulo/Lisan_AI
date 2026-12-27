# Phone notifications

Every notice (lessons, homework, class requests, payments, Siltigna reviews, study reminders) can also arrive as a
phone notification through Firebase Cloud Messaging (FCM). Until Firebase is set up, phone notifications are **off**:
the app shows "Phone notifications are not available yet." and notices still show in the bell and in Notices.

## What a phone notification shows

Only the notice title in the phone's language (for example "Lesson update") and "Open Lisan to see it." Names, times,
amounts and class names stay inside the app, so nothing personal shows on a lock screen. Many users are children,
so this is on purpose.

Tapping it opens Notices. When the app is open, the bell updates and the title shows at the bottom of the screen.

## Who gets them

- Off until the person turns them on: Profile → Phone notifications. The phone then asks for permission once.
- A phone gets pushes only while the sign-in that turned them on is active. Signing out, "sign out everywhere", a
  password reset or an expired sign-in stops them; that phone is removed at the next send.
- At most 5 phones per account. A phone that signs in to another account moves to that account.
- Phones FCM reports as gone (app removed) are deleted.

## How it is built

- Server: `app/services/push.py` (FCM HTTP v1 with a service account; access token cached and renewed; retries on
  429/5xx; nothing is sent if the change is rolled back; sending runs in a small background pool after the commit).
  Endpoints: `GET /push/status`, `POST /push/devices`, `POST /push/devices/remove`. Table `push_devices` (migration 0025).
- Push texts: `backend/app/services/push_texts.json`, written by `node scripts/export-i18n-dart.mjs` from the same
  dictionaries as the website and the app. CI fails if it is out of date or a notice title has no translation.
- App: `mobile/lib/push.dart` (firebase_core, firebase_messaging); screen `PhoneNoticesScreen` in `screens/notices.dart`.

## Turning it on (when you are ready)

Do these in order. None of these values go in the repository.

1. **Firebase project.** At console.firebase.google.com create a project (for example "Lisan AI"). Add an Android app
   with the package name in `mobile/android/app/build.gradle.kts` (`applicationId`) and an iOS app with the bundle ID
   used on App Store Connect.
2. **Server key.** Firebase → Project settings → Service accounts → Generate new private key. Put the whole JSON file
   into the backend variable `FCM_SERVICE_ACCOUNT_JSON` (Railway or Azure variables; never in chat, never in git).
   The server checks it at start in production and refuses a broken one.
3. **App settings.** From Project settings → General, copy into Codemagic environment variables (group used by the
   builds): `FIREBASE_API_KEY`, `FIREBASE_PROJECT_ID`, `FIREBASE_SENDER_ID` (the "Project number"),
   `FIREBASE_APP_ID_ANDROID`, `FIREBASE_APP_ID_IOS`. These identify the app and are not secret, but keep them out of
   git anyway. `codemagic.yaml` already passes them to the builds; without them the app shows "not available yet".
4. **iPhone only (Apple).**
   - Apple Developer → Keys → create an APNs key, then upload it in Firebase → Project settings → Cloud Messaging.
   - Apple Developer → Identifiers → the app → turn on **Push Notifications**.
   - In Xcode (mobile/ios/Runner): Signing & Capabilities → add **Push Notifications** and **Background Modes →
     Remote notifications**. This adds `Runner.entitlements`.
   This step is not done yet on purpose: adding the capability before the App ID has it would break Codemagic signing.
5. **Check.** Sign in on a phone, Profile → Phone notifications → on. Then trigger a notice (for example a study
   reminder) and see it arrive. Turn it off and check it stops.

## Not done yet

- The website does not use browser push (it has the bell).
- No per-type choice (for example "only lessons"); it is all notices or none.
- Sending happens in the API process: if the process stops right after a change, that push is lost (the notice is
  still in Lisan).
