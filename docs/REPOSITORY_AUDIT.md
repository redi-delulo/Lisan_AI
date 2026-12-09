# Lisan AI Tutor — Initial Repository Audit

- **Repository:** `redi-delulo/Lisan_AI` (branch `main`, commit `6a6425e`, one commit: "Add files via upload")
- **Audit date:** 2026-12-09
- **Scope:** Section 2 of the Master Development Prompt v2.0 ("Existing Repository First")

---

## 1. Summary

The repository is a **single-page Next.js 14 front-end prototype** with **one server API route** that calls Groq.
It has no backend service, no database, no real authentication, no tests, and no CI.
Most screens are static mockups that show invented data (tutors, statistics, bookings, chat history).

The build and type check pass. The live AI chat works when a valid `GROQ_API_KEY` is set.
Almost everything else in the master prompt still needs to be built.

| Area | Status |
| --- | --- |
| Builds (`next build`) | ✅ Passes |
| Type check (`tsc --noEmit`) | ✅ Passes |
| Automated tests | ❌ None exist |
| CI (GitHub Actions) | ❌ None |
| Backend service | ❌ None (one Next.js API route only) |
| Database / migrations | ❌ None |
| Authentication | ❌ Fake (`localStorage` flag, any input "logs in") |
| RBAC | ❌ None |
| AI tutor chat | ⚠️ Works via Groq, single-turn, no history, no persistence |
| Dependency security | ❌ 14 production advisories (3 critical, 8 high) |

---

## 2. Stack and versions found

| Item | Found |
| --- | --- |
| Framework | Next.js **14.2.14** (App Router for pages, Pages Router for the API route) |
| UI | React 18.3, Tailwind CSS 3.4, shadcn/ui-style components (Radix), lucide-react icons |
| Language | TypeScript 5 (`strict: true`) |
| AI SDK | `groq-sdk` 0.7.0, default model `llama-3.3-70b-versatile` |
| Unused deps | `axios`, `groq` (Sanity's GROQ query language — unrelated to Groq AI), `framer-motion`, Radix progress/select/tabs (imported nowhere in screens) |
| Fonts | Geist (local). **Inter, Noto Sans Ethiopic and Noto Sans Arabic are not loaded** — only named in the CSS fallback list. |
| Hosting hints | README refers to Vercel |
| Mobile | **No Flutter app exists** in this repository |
| Python / FastAPI | **None** |

### Files (85 total, 2.4 MB)

```
app/
  layout.tsx            Root layout, metadata, Geist fonts
  page.tsx              Renders LanguageTutorComponent
  [page]/page.tsx       Catch-all: every URL renders the same component
  globals.css           Brand colour tokens (match the prompt), button styles
components/
  language-tutor.tsx    631 lines — ALL screens in one client component
  ui/                   button, card, input, progress, select, tabs
pages/api/
  language-tutor.ts     Groq-backed API: conversation, vocabulary, grammar
scripts/check-env.mjs   Fails dev/start if GROQ_API_KEY is missing
lib/utils.ts            cn() helper
pub/                    Asset pack (logo, icons, illustrations, images)
public/                 Same asset pack (served by Next.js)
public/pub/             Third copy of the same asset pack
```

---

## 3. What works today

1. **Groq chat endpoint** — `POST /api/language-tutor` with `action: "conversation"` returns a short tutor reply. Key stays server-side. Skill level is validated against an allow-list.
2. **Health endpoint** — `GET /api/language-tutor` reports whether Groq is configured and which model is active, without leaking the key.
3. **Deprecated-model guard** — `mixtral-8x7b-32768` is remapped and the env check refuses it.
4. **Vocabulary and grammar generators** — exist on the API but **no screen calls them**.
5. **Brand tokens** — CSS variables in `globals.css` match the colours in the master prompt exactly.
6. **Responsive shell** — desktop top navbar, mobile bottom navigation with safe-area padding, `overflow-x: hidden`.
7. **Screens (visual only)** — welcome, sign up, sign in, home, AI chat, learn, tutors, tutor detail, booking, dashboard, profile, admin, pricing, about, forgot/change password.

---

## 4. Problems that break the master prompt's rules

These must be fixed early because section 28 forbids them.

| # | Problem | Where | Rule broken |
| --- | --- | --- | --- |
| P1 | Sign-in and sign-up accept anything and set `localStorage["lisan-authenticated"]="true"`. No password check, no server session. | `language-tutor.tsx` `signIn()` | §5, §22 |
| P2 | `/admin` is open to anyone and shows invented user, teacher and booking counts. | `AdminScreen` | §5, §21, rule 3 |
| P3 | Four invented tutors (names, ratings, "640+ lessons") are shown as real. Avatars are reused feature illustrations. | `tutors` array | Rule 3 |
| P4 | New users see "120 Lessons Completed", "7 Day Streak", "18 conversations", "2 upcoming bookings". | Home, Dashboard | §19, rule 3 |
| P5 | Every chat opens with a hard-coded fake conversation, a fake audio clip and fixed "9:43 AM" timestamps. | `ChatScreen`, `AiBubble`, `UserBubble` | Rule 4 |
| P6 | When Groq fails, the API returns a canned sentence that looks like an AI answer, and grammar falls back to fixed questions without saying so. | `createDefaultAIResponse`, `createDefaultExercise` | §9 ("no fake local AI responses") |
| P7 | Booking form shows a toast "Your lesson is booked." without creating anything; price is a fixed "$18". | `BookingScreen` | Rules 9, 16 |
| P8 | Profile "Save Changes", password reset, pricing "Get Started", chat tool buttons, mic buttons, notification bell (fake "3"), tutor search and filters do nothing. | Several screens | Rule 16 |
| P9 | Chat sends only the latest message — no conversation history, nothing saved. | `handleConversationSubmit` | §8 |
| P10 | `console.log` of raw AI output on every vocabulary/grammar request. | `language-tutor.ts` | §22 (logging hygiene) |
| P11 | No rate limit or auth on the AI endpoint — anyone can spend the Groq budget. | `language-tutor.ts` | §22 "AI cost abuse" |
| P12 | Mobile bottom nav is Home / Learn / **Tutors** / Chat / Profile; prompt requires Home / Learn / **School** / Chat / Profile. Desktop nav is missing Learn and Ethio School. | `bottomNavItems`, `desktopNavItems` | §4 |
| P13 | Unknown URLs silently show the welcome screen instead of a 404. | `getRouteFromPath` | UX / correctness |
| P14 | README tells users to clone a different repository (`alidiamond1/AI-Language-Tutor`) and describes features that don't exist. | `README.md` | §27 |

---

## 5. Assets (`pub/` vs `public/`)

- Next.js serves static files **only from `public/`**. A root-level `pub/` folder is **not** served.
- The same 18 PNGs exist three times: `pub/`, `public/`, and `public/pub/` (identical checksums).
- The code references `/logo/...`, `/icons/...`, `/illustrations/...`, `/images/...`, which resolve to `public/`.

**Verified asset files** (present in all three copies):

| Folder | Files |
| --- | --- |
| `logo/` | `lisan-ai-logo.png` |
| `icons/` | `favicon.png`, `badge-grammar.png`, `badge-premium.png`, `badge-speaking.png`, `badge-streak.png` |
| `illustrations/` | `ai-chat-graphic.png`, `ai-robot-tutor.png`, `dashboard-analytics.png`, `empty-state.png`, `english-conversation.png`, `grammar-coach.png`, `listening-lab.png`, `premium-upgrade.png`, `progress-achievement.png`, `speaking-coach.png`, `vocabulary-builder.png` |
| `images/` | `lisan-saas-hero.png` |

**Recommendation:** keep `pub/` as the single source of truth (as the prompt says) and serve it explicitly — either a build step that copies `pub/` → `public/`, or a symlink — then delete the duplicate `public/pub/`. No school-subject, parent, Siltigna or Ethiopian-curriculum artwork exists yet.

---

## 6. Inputs the prompt refers to that are not available

| Input | Status |
| --- | --- |
| Mobile and desktop screenshots | **Not supplied** in this session or in the repo |
| Siltigna AI Integration Package (CSV/JSONL, dictionary, licensing, scripts) | **Not supplied** |
| Ethiopian textbooks / curriculum content | **Not supplied** (and must be licensed before publishing) |
| Existing Flutter app | **Not in this repo** |
| Provider credentials (Gemini, OpenRouter, Groq, OpenAI, Stripe, storage, email) | Only Groq is referenced |

Per rules 3 and 7, no Siltigna words, textbook content or tutors will be invented to fill these gaps.

---

## 7. Dependency security

`npm audit --omit=dev`: **14 advisories — 3 critical, 8 high, 3 moderate**, including `next` 14.2.14 (critical), `axios` (high), `form-data` (critical), `cross-spawn` (critical).
`axios` and `groq` are unused and can simply be removed. `next` needs an upgrade (at minimum the latest 14.2.x patch; Next 15/16 is a larger migration).

---

## 8. Gap against the 17 modules

| Module | Present? |
| --- | --- |
| 1 AI Language Tutor | Partial — English-only single-turn chat |
| 2 Ethiopian School Learning | ❌ |
| 3 Textbook-based learning | ❌ |
| 4 Exam preparation | ❌ |
| 5 Interactive learning modules | ❌ (cards link to chat only) |
| 6 AI voice conversation | ❌ (mic buttons are inert) |
| 7 Live human tutors | ❌ (mock UI) |
| 8 Teacher marketplace | ❌ (mock UI) |
| 9 Parent dashboard and controls | ❌ |
| 10 Progress and achievements | ❌ (fake numbers) |
| 11 Membership and subscriptions | ❌ (pricing cards only) |
| 12 Booking and hourly payments | ❌ (mock form) |
| 13 AI model management | ❌ (single env var) |
| 14 Siltigna learning | ❌ |
| 15 Content management | ❌ |
| 16 Admin / Super Admin portal | ❌ (open mock page) |
| 17 Marketing / public website | Partial — welcome, about, pricing screens |

---

## 9. Proposed Phase 1 plan (pending decisions in §10)

1. **Stop the rule violations** — remove fake stats, fake tutors, fake chat history, fake AI fallback; show honest empty and "coming soon" states; lock `/admin`.
2. **Security baseline** — remove unused deps, upgrade Next.js, clear critical/high advisories, add rate limiting to AI calls, remove raw-output logging.
3. **Backend foundation** — service skeleton, PostgreSQL (SQLite locally), migrations, config and secrets handling.
4. **Real authentication** — email/password with hashed passwords, secure HTTP-only session cookies, CSRF protection, email verification, password reset.
5. **Centralized RBAC** — roles, permissions, user_roles tables; deny-by-default checks; audit log table.
6. **Assets** — serve from `pub/`, remove the duplicate copies, load Inter / Noto Sans Ethiopic / Noto Sans Arabic.
7. **Tests and CI** — unit + API tests including unauthorized-access cases; GitHub Actions running type check, lint, tests and build.
8. **Docs** — rewrite README; start `docs/ARCHITECTURE.md`, `DEVELOPMENT_SETUP.md`, `RBAC_PERMISSION_MATRIX.md`, `SECURITY.md`, `CHANGELOG.md`.

## 10. Decisions needed before Phase 1 code

1. **Backend stack** — the prompt recommends Python FastAPI + PostgreSQL + SQLAlchemy/Alembic, but this repo is Next.js-only. Options: (a) add a FastAPI service in `backend/` and keep Next.js as the web front end, or (b) stay all-TypeScript (Next.js route handlers + Prisma/Drizzle + PostgreSQL).
2. **Hosting** — Vercel (as the README says) or Railway.
3. **Missing inputs** — screenshots and the Siltigna package need to be attached or added to the repo.
4. **Mobile** — is there an existing Flutter repository, or should one be created (in this repo under `mobile/` or separately)?

---

## 11. Decisions taken and what Phase 1 resolved

**Decisions (2026-12-09):**
- Backend: FastAPI with PostgreSQL.
- Hosting: Railway.
- Mobile: Flutter, in `mobile/` in this repository.
- Screenshots: supplied (`docs/design/`).
- Siltigna sources: the lexicon and proverbs PDFs were supplied but are copyrighted, so they are kept out of the repo. See `SILTIGNA_DATA_INTEGRATION.md`.

| Problem | Status |
| --- | --- |
| P1 fake auth | ✅ Real sessions, Argon2id, CSRF |
| P2 open admin | ✅ Permission-checked admin API and UI |
| P3 invented tutors | ✅ Removed; honest "opening soon" state |
| P4 fake statistics | ✅ Removed |
| P5 fake chat history | ✅ Removed; real saved conversations |
| P6 fake AI fallback | ✅ Removed; honest 503 |
| P7 fake booking | ✅ Removed (marketplace in Phase 7) |
| P8 dead buttons | ✅ Wired up or visibly disabled "Coming soon" |
| P9 single-turn chat | ✅ History and persistence |
| P10 raw output logging | ✅ Old route removed |
| P11 unprotected AI endpoint | ✅ Auth + verified email + rate and daily limits |
| P12 navigation | ✅ Matches the designs |
| P13 unknown URLs | ✅ Real 404 |
| P14 README | ✅ Rewritten |
| Dependency advisories (14) | ✅ 0 after upgrading to Next 15.5 / React 19 |
| Assets in three places | ✅ `pub/` is the source, copied at build |
