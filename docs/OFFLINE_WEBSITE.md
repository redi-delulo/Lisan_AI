# The website without internet

The website works like the phone app when the connection drops (see `mobile/lib/offline.dart` for the app).

## What works offline

- **Pages opened before** on this device: Home, School, Learn, Siltigna and Progress open from the copy saved
  the last time they loaded. A banner says "You are offline".
- **Learning data** shown on those pages: grades, subjects, textbooks, chapters, Siltigna guide, word cards and
  proverbs, the learner's report and achievements, membership and the competitions list. The page shows "Showing
  what was saved on this device" when it uses a saved copy.
- **Saved chapters**: "Save for offline" on a textbook chapter keeps its text, lessons and page on this device
  until sign-out. School lists them under "Saved for offline".
- **The streak**: days studied offline are remembered and sent when the internet is back (same endpoint as the app,
  `POST /activity/offline-days`, which only accepts the last 14 days).
- Any other page shows a short offline page (`public/offline.html`) in English, Amharic and Arabic.

Things that need the server (asking the AI, practice and exams, payments, booking tutors, messages) say they can't
be reached, as before.

## What is never kept

Only answers that are learning content are saved: never payments, tutors, AI chats, notices, family, admin or
anything that is not a plain read. Nothing is saved while nobody is signed in.

Saved pages and data belong to one person. The page tells the offline helper who is signed in; when that person
signs out, or someone else signs in on the same browser, everything saved is deleted (pages, data, saved chapters,
the waiting offline days). A family sharing one phone never sees another person's saved lessons.

## How it works

- `public/sw.js` (service worker): site files are kept once downloaded (their names change when they change);
  learning pages and data are fetched from the network first and saved, and the saved copy is used only when the
  network fails or the server can't be reached (502–504, or no answer within 10 seconds). Limits: 300 site files,
  40 pages, 150 data answers (oldest go first); saved chapters are not counted.
- `components/offline.tsx`: registers the helper in production builds, tells it who is signed in, shows the banner,
  "Save for offline", the saved list and the offline-days outbox.

## Turning it off

Set `NEXT_PUBLIC_OFFLINE=off` when building the website. The next visit removes the helper from browsers that have
it. Useful if a problem with saved copies ever appears after a release.

## Limits

- Pages saved before a new release keep working offline as long as the files they use are still kept; after many
  releases the oldest saved pages may need to be opened online once more.
- The website keeps its saved copies in the browser. Clearing browser data removes them.
