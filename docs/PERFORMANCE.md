# Speed on slow mobile networks

Many learners use Lisan on phones over slow mobile data. This page records how speed is measured, what was
changed in rc33 and the numbers before and after.

## How it is measured

`scripts/measure_slow_network.py` loads the main website pages in Chromium with the connection slowed to
400 kbit/s down, 200 kbit/s up and 400 ms delay, and the processor 4x slower (a cheaper phone). Each page opens in a
fresh browser with an empty cache. It records:

- **first paint**: when anything is first shown
- **ready**: when the page's heading is shown with no loading spinner (the page is usable)
- **full load**, **kB downloaded**, requests and API calls

The app was measured by its traffic to the server from sign-in to Home on the same connection (the app itself is
installed, so its code is not downloaded each time).

## What changed (rc33)

| Change | Why |
| --- | --- |
| Smaller fonts: Inter, Noto Sans Ethiopic and Noto Sans Arabic keep weights 400–900 only, and each alphabet is split into everyday letters and extended letters (`scripts/build_fonts.py`) | The Ethiopic font was 194 kB, the largest download on an Amharic page. Now 97 kB; the extended letters (44 kB) download only on a page that uses them. Arabic 162 → 63 kB, Latin 47 → 31 kB. The site never uses lighter weights. |
| Optional reading fonts (serif, Abyssinica SIL, Menbere, Naskh) load only when chosen (`lib/reading-prefs.ts`) | Their font rules were in every page's styles; the styles are now about 3 kB (compressed) smaller and arrive sooner, so the first paint comes sooner. |
| Right-sized pictures: the 512 px logo shown at 40–48 px is now a 3 kB image; illustrations and badges are WebP at the size shown | The logo alone was 28 kB on every first visit and competed with the page's styles. Pictures: 528 → 301 kB in total, same look. |
| Pictures are cached for a week | They were checked again on every visit. |
| Each page's screen code starts downloading with the page, alongside the sign-in check (`components/language-tutor.tsx`) | Before, signed-in pages waited for the sign-in check, then downloaded their code, then their data. |
| The two notice bells share one small request (one notice and the unread count) | It was two requests for 30 notices each. |
| App: a tab is built the first time it is opened (`mobile/lib/main.dart`) | At start, the app loaded the School, Tutors and Profile tabs' data even if never opened. |
| Not done: preloading fonts | Measured: on a slow link a font preload took bandwidth from the styles and made the first paint later. |

## Results (same connection, before → after)

Website, English:

| Page | Downloaded | First paint | Ready | Full load |
| --- | --- | --- | --- | --- |
| Welcome `/` | 235 → 204 kB | 1.92 → 1.90 s | — | 5.5 → 5.1 s |
| Home | 259 → 215 kB | 1.97 → 1.80 s | 1.80 → 1.66 s | 5.7 → 4.8 s |
| AI Tutor | 268 → 226 kB | 1.93 → 1.75 s | 7.5 → 6.6 s | 5.5 → 4.8 s |
| Family | 302 → 260 kB | 1.88 → 1.72 s | 8.3 → 7.3 s | 5.5 → 4.8 s |
| Progress | 249 → 207 kB | 1.94 → 1.76 s | 7.0 → 6.2 s | 5.5 → 4.8 s |
| Learn | 252 → 210 kB | 1.91 → 1.73 s | 1.80 → 1.95 s | 5.7 → 4.8 s |

Website, Amharic (signed-out pages; signed-in Amharic "before" numbers were not valid, see below):

| Page | Downloaded | First paint | Full load |
| --- | --- | --- | --- |
| Welcome `/` | 468 → 340 kB | 2.04 → 2.06 s | 10.1 → 7.5 s |
| Sign in | 467 → 335 kB | 2.02 → 1.96 s | 10.0 → 7.4 s |

After the change, signed-in Amharic pages download 343–396 kB and fully load in 7.5–8.5 s.

App, sign-in to Home: 7 requests, 5.0 kB, done in 1.7 s → 3 requests, 2.2 kB, done in 1.0 s.

Notes:
- "Ready" on Learn went from 1.80 to 1.95 s, within the run-to-run variation seen on that page.
- The "before" run for signed-in Amharic pages hit the sign-in rate limit (the measuring script signs in many
  times), so those pages measured a redirect; they are left out instead of compared.
- These are local measurements with simulated slowness, not field data from real phones in Ethiopia. Once the site
  is live, real-user numbers (for example from the browser's own timing in an analytics tool you choose) would
  tell more.

## What is still slow

Signed-in pages still wait for: the main scripts (about 137 kB, mostly React and Next.js) → the sign-in check → the
page's data. On this connection that chain takes about 5–7 s before Family or AI Tutor are ready. Bigger next steps:
- Check the sign-in on the server while the page is made, so the page arrives with the person's data (removes one
  round trip and the loading spinner).
- Each Amharic or Arabic page carries its whole dictionary in the HTML (about 38 kB). Serving it as a separate file
  the browser keeps would save that on every later visit.
