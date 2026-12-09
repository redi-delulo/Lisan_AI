# Lisan AI Tutor — Flutter app

iOS and Android app for learners and parents. Teacher, reviewer, finance and admin tools stay on the website.

## What's in the app

| Tab | What you can do |
|---|---|
| Home | Greeting, plan and today's AI usage, shortcuts |
| AI Tutor | Start a practice chat (English / Arabic / Amharic; explanations in any of them), corrections and tips, **Listen** (on-device speech), report an answer |
| School | Grades 1–12 → textbooks → chapters: ask the AI (textbook facts with page numbers kept apart from the AI explanation), lessons, read passages, chapter practice; **Exams**: quizzes and timed mock exams with auto-save and results |
| Tutors | Verified tutors, profile, open times, request a lesson, report; **My lessons**: pay (opens Chapa checkout), join link, cancel |
| Profile | Plan, progress report, my lessons, **Family** for parents (child weekly report, approve or decline lesson requests, pay), sign out |

Not in the app (on purpose; links open the website): buying a membership plan, creating child accounts, teaching tools, forgot password.

## Security

- Signs in with `{"client": "mobile"}`. The access token is stored only in Keychain / Android Keystore (`flutter_secure_storage`) and sent as `Authorization: Bearer …`. A `401` deletes it. Sign-out revokes it on the server.
- No API keys in the app. Payments open Chapa's own checkout page in the browser; the app never sees card or Telebirr details.

## Run

```bash
cd mobile
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000          # Android emulator → local API
flutter run --dart-define=API_BASE_URL=https://api.example.com --dart-define=WEB_BASE_URL=https://example.com
flutter analyze && flutter test
```

For a browser preview, add the preview origin to the API's `CORS_ORIGINS` and build with `flutter build web --no-web-resources-cdn`.

## Release (Codemagic)

See `../codemagic.yaml`. Push a tag such as `mobile-v1.0.0`:
- `ios-release` → TestFlight (bundle ID `com.meliqtech.lisanAi`)
- `android-release` → Play internal testing (application ID `com.meliqtech.lisan_ai`)

Fill in the App Store Connect integration name and the environment groups described at the top of that file first.

## Fonts

Amharic and Siltigna use the phone's built-in Ethiopic fonts (Noto Sans Ethiopic on Android, Kefa on iOS), and Arabic uses the system Arabic font. Unlike the website, the app has no font picker yet.
