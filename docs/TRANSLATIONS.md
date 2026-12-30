# Interface translations (English, Amharic, Arabic)

The website's menus and screens can be shown in English, Amharic (አማርኛ) or Arabic (العربية).
Arabic pages are laid out right-to-left.

## How the language is chosen

1. The language switcher (globe icon in the top bar) — remembered in the `lisan_lang` cookie for a year.
2. Otherwise, a signed-in person's "I speak" language from sign-up or Profile.
3. Otherwise English.

The server reads the cookie, so an Arabic page is sent already right-to-left, without a flash of English layout.
On the sign-up form, "I speak" starts as the language the visitor is browsing in.

## How it works for developers

- All text lives in `lib/i18n.ts`. The **English text is the key**: `t("Learn a Language")`.
- A missing translation shows the English text, so nothing breaks while translation is in progress.
- Placeholders: `t("Grade {n}", { n: 7 })`.
- Use logical spacing classes (`ps-`, `pe-`, `start-`, `text-start`) and `rtl:rotate-180` on arrows, so layouts work both ways.
- The shared form parts (`Field`, `SelectField`, `SubmitButton`) translate their labels, hints and button text.

## Checking coverage

`npm run i18n:check` lists every `t("…")` text that has no Amharic or Arabic translation. For screens listed as
translated in the script, it also checks English passed to shared components (`title=`, `text=`, `message=`, `label=` …). It runs in CI, so a new screen
text without both translations fails the build.

## Translated so far

| Area | Status |
|---|---|
| Menus, top bar, bottom bar, loading/error/sign-in states | Done |
| Welcome, Home, Learn | Done |
| Sign in, sign up, verify email, forgot password | Done (form labels on other pages are translated where the same wording is used) |
| AI tutor chat (setup, messages, feedback, safety tips), Practice (vocabulary, grammar quiz, listening), microphone and read-aloud | Done (stage 2) |
| Shared error / success / empty messages | Translated; messages from the server are translated by the server (see below) |
| Ethio School (grades, textbooks, chapters, "Ask the AI") and Exams (list, timer warning, taking, results) | Done (stage 3). Subject names follow the curriculum table's Amharic names |
| Reset / change password pages | Done (stage 3) |
| Find tutors, tutor profiles, My lessons (requests, approval, payment), report button | Done (stage 4) |
| Profile (photo, settings, weekly email, your data, delete account), Family (children, rules, approvals), streaks and badges, progress report | Done (stage 4). Admin parts of the account page are still English |
| Competitions (list, registering, results), Siltigna (guide, dictionary, word cards, proverbs, quiz, suggest a word), Help Center, Pricing and plans, Reading settings, 2-step verification | Done (stage 5) |
| Help Center content | Kept as data in `lib/help-content.ts`, `help-content-am.ts`, `help-content-ar.ts`. `npm run i18n:check` fails if the three do not have the same sections, blocks and items. Practice example sentences stay in the language being practised |
| Plan names, descriptions and features | Come from the database. The default texts are translated; texts an administrator changes show in English until they are added to the dictionary |
| Siltigna sounds guide | Served by the backend in English, Amharic or Arabic (`/siltigna/guide?lang=am`). Ethiopic examples and transcriptions are never translated. Same CC BY-SA 4.0 attribution |
| Tutor tools: Teach (application, documents, weekly times) and Earnings (payout account, payouts) | Done (stage 6) |
| Staff: Siltigna review (queue, suggestions, sources and licences) and Tutor verification | Done (stage 6) |
| Admin portal (overview, safety reports, users, AI providers and usage, competitions, audit log), Content (curriculum, textbooks, chapters, lessons), exam writing (questions, AI drafts, exams), Finance (totals, payouts, refunds, plans) | Done (stage 7). Role keys (e.g. `platform_admin`), audit action names and texts typed by staff stay as they are |
| Privacy and Terms | English. They need a lawyer-checked translation |
| Mobile app: language choice (globe on the welcome screen, "App language" on Profile), tabs, welcome, sign in, sign up, Home, AI tutor list and chat (microphone, feedback, report), Profile, Family list, delete account | Done (mobile stage 1). Arabic is right to left |
| Mobile app: School (grades, subjects, textbooks, chapters, Ask the AI, chapter practice), exams (list, timer, taking, results), tutors and lessons (booking, paying, status), progress (report, streak, badges), competitions, Siltigna (guide in the app language, dictionary, proverbs, word cards, suggestions), listening, profile photo | Done (mobile stage 2) |

### Mobile app

- The app uses the website dictionaries. `node scripts/export-i18n-dart.mjs` writes the texts the app uses into `mobile/lib/i18n_data.dart` (generated, do not edit). Texts only the app needs are in `lib/i18n-mobile.ts`.
- In Dart, write `tr('English text')` or `tr('Hello {name}', {'name': n})`. Never put `$` inside `tr()`. `H`, `Muted`, `Pill`, `Empty`, `ErrorBox` and `toast` translate the text they are given.
- Texts that come from the server in English (badge names, school subjects) are listed in a Dart `const i18nServerTexts = [...]` so they are exported too.
- CI runs the exporter with `--check`: it fails if a text has no Amharic or Arabic, or if `i18n_data.dart` is out of date.
- The choice is kept on the phone. Without a choice, the app follows the account's "I speak" language.
- Noto Sans Ethiopic and Noto Sans Arabic (SIL Open Font License) are bundled in `mobile/assets/fonts`, so letters show correctly without internet.

## Before launch: native-speaker review (required)

The Amharic and Arabic text was written for Lisan but **has not been checked by native speakers**.
Before launch, ask one Amharic and one Arabic speaker to read every line in `lib/i18n.ts` and the screens, especially:

- the slogans ("Learn Smarter. Practice More. Achieve More.");
- safety and legal sentences (age rules, parent approval, terms and privacy);
- school words (grade, subject names such as ሥነ ዜጋ / التربية المدنية);
- the Arabic name used for Siltigna (السلطية).

Content written by people (exam questions, textbooks, lessons) stays in the language it was written in.
The AI tutor's own answers are not affected: they follow the language chosen in each conversation.

## Offline texts (rc20)

The offline banner, "Save for offline" button, saved list and toasts are in `lib/i18n-mobile.ts` (am and ar). They still need native-speaker review like the rest.

## Notices (rc21)

Notice texts come from the server as English templates (`app/services/notices.py`). They are listed in `components/screens/notices.tsx` (`NOTICE_TEXTS`) and `mobile/lib/screens/notices.dart` (`i18nServerTexts`) and translated in `lib/i18n-stage8.ts`. `backend/tests/test_notices.py` fails if a template is added without listing it in both places. Amounts and plan names inside a notice stay as the server wrote them.

## Server messages (rc40)

Error and status messages from the API ("Please sign in.", "That time was just taken…") are translated **on the
server**, so the website and the app get them in the user's language without any work on their side.

- The language comes from the `X-Lisan-Lang` header (the app sends its language on every request), then the
  `lisan_lang` cookie (the website), then the browser's Accept-Language. Anything else is English. The answer has a
  `Content-Language` header.
- Translations are in `backend/app/i18n/server_texts.json` (`{"am": {...}, "ar": {...}}`, English text as the key).
- Write messages in English as before. A message with a value must be a template:
  `tx("You can request up to {amount} Birr.", amount=...)`, never an f-string, so the translation can put the value
  where its language needs it. For answers that are not errors, use `say("...")`. Use `message_of(error)` instead
  of `str(error)` when passing an exception's message on.
- `python -m app.i18n.extract` lists every message; `--problems` lists messages built so they can't be translated.
  `backend/tests/test_server_texts.py` fails if a message is missing a translation, if a translation's `{values}`
  don't match the English, if an entry is no longer used, or if a message is built with an f-string.
- Text people type themselves (a tutor's reason for declining, notes) is shown as written.
- These translations also need the native-speaker review below.

## Review by native speakers (rc41)

All interface texts (website, app and server messages: 1,869 at rc41) are in the Sheet **"Lisan translation
review"** in the owner's Claude artifacts, one row per English text, with columns English · Amharic · Amharic
correction · Arabic · Arabic correction · Used in · Reviewer notes. Reviewers write a whole corrected text in a
correction column and leave rows that are right empty. A second tab, **Help Center**, has the Help Center articles
(113 parts: titles, steps, questions and answers); the legal pages are English only and are not in it.

To bring corrections back:

1. Ask Claude to apply the corrections from the Sheet (it reads the Sheet directly), or download the "Texts" sheet as
   CSV from the Sheet's page and run `node scripts/review-sheet.mjs import <file>.csv`.
2. The script writes each correction to every place that text is translated (website and app dictionaries in `lib/`,
   and `backend/app/i18n/server_texts.json`), and refuses a correction that loses or invents a `{value}`.
3. Run `node scripts/export-i18n-web.mjs && node scripts/export-i18n-dart.mjs`, check, and commit.

`node scripts/review-sheet.mjs export review.json` lists the texts again (for a fresh Sheet after many new texts).

Help Center corrections: download the "Help Center" tab as CSV and run `node scripts/help-review.mjs import <file>.csv`
(columns Part, Amharic correction, Arabic correction), or ask Claude to apply them from the Sheet. It rebuilds
`lib/help-content-am.ts` and `lib/help-content-ar.ts` from their data in the same layout, so only corrected lines
change (`node scripts/help-review.mjs check` proves the rebuild changes nothing). Then run `node scripts/i18n-check.mjs`.
