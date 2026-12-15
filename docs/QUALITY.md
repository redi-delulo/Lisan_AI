# Quality check before launch (rc19, 2026-12-15)

What was checked, what was found, what was fixed. Re-run these checks before each release.

## Accessibility (WCAG 2.1 AA)

Checked with axe-core 4.14 in a real browser: 21 pages × English, Amharic, Arabic × phone and laptop sizes
(signed out and signed in), plus every admin and staff page in English and Arabic.

| Found | Fixed |
|---|---|
| Text colours too light (516 places): orange, green, grey and red text on white or light backgrounds | New `--orange-text` (#C2410C) for orange text; darker green (#137A28), grey (#5F6F86) and red (#C62828). Selected chips and avatars use the darker orange with white text. All pass 4.5:1 |
| Streak day dots had a label but no role | `role="img"` |
| Wide tables that scroll sideways could not be reached by keyboard | They can be focused and have a name |
| No way to skip the menu | "Skip to main content" link (shows when Tab is pressed), in all three languages |
| Focus outline was faint | Solid 3 px outline in the darker orange |

Result after the fixes: **0 violations** on all pages checked.

## Speed on a slow phone

Measured with Chrome on a phone screen, network slowed to 1.6 Mbit/s with 150 ms delay, CPU 4× slower, nothing cached.

| | Before | After |
|---|---|---|
| JavaScript for the first page | 286 kB | 131 kB |
| Everything downloaded (English home) | 777 kB | 255 kB |
| Page fully loaded | 4.4 s | 1.6 s |
| Largest content shown (start page) | 3.5 s | 0.8 s |

How:
- Each screen is its own code chunk (sign-in and sign-up still load with the page, so typing is never lost).
- The server sends a page only the dictionary for its language; English needs none.
- The logo's small language line and the language names on Home use system fonts, so English readers no
  longer download the Arabic and Ethiopic web fonts (about 350 kB). Amharic and Arabic readers still get them.
- The API compresses larger answers (gzip).

## Security and privacy

| Check | Result |
|---|---|
| `npm audit --omit=dev` | 0 vulnerabilities |
| `pip-audit -r requirements.txt` | No known vulnerabilities |
| `bandit -r app` | 1 medium (fixed below); low ones are `assert` checks and `random` used only to shuffle quiz options |
| Word (.docx) textbook uploads | Now parsed with defusedxml (no entity-expansion or external-entity tricks) and refused if the text unpacks to more than 60 MB (zip bomb). Clear message for staff. Tests added |
| Sign-in redirect (`?next=`) | `/\evil.com` was treated like `//evil.com` by browsers (open redirect). Fixed: backslashes and spaces refused |
| Forms before the page is interactive | All forms use POST, and the sign-in/sign-up button waits until the page is ready, so a form can never be sent by the browser with the password in the address |
| Rate limiter memory | Keys idle for an hour are dropped, so many addresses cannot grow memory without limit |
| Mobile store builds | Refuse to talk to a server that is not HTTPS (a local test server is allowed) |
| Already in place (re-checked) | Argon2id passwords, HttpOnly + SameSite cookies (Secure in production), CSRF header, 2-step for staff, CSP / HSTS / X-Frame-Options / Referrer-Policy / Permissions-Policy, X-Forwarded-For read only from trusted hops, private files served with `nosniff` and sandbox CSP, no secrets or emails in logs, account deletion and data download |

Still to do outside the code: penetration test by an outside party before a public launch; set
`TRUSTED_PROXY_HOPS` to match Railway; Redis for the rate limiter if the API ever runs more than one instance.

## Tests run for rc19

Backend 174 passed, 4 skipped (SQLite and PostgreSQL); app 15/15; every browser test suite for the website, the app
in a browser, and all translation suites.
