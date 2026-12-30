# UI Design System

Reference designs: `docs/design/desktop-home.png` and `docs/design/mobile-home.png`.

## Tokens (`app/globals.css`)

| Token | Value |
| --- | --- |
| `--navy` / `--deep-navy` | `#082B5F` / `#031B3F` |
| `--orange` / `--orange-light` / `--orange-dark` | `#FF6B00` / `#FF8A00` / `#FF4D00` |
| `--green` / `--green-dark` | `#27B83F` / `#159B2F` |
| `--soft-blue`, `--border`, `--text-secondary` | `#F4F8FF`, `#E5ECF5`, `#5F6F89` |
| Radii | 6 / 12 / 16 / 24 px (controls → major panels) |

## Fonts

Self-hosted with `@fontsource`, so no third-party requests: **Inter** (Latin), **Noto Sans Ethiopic** (Amharic, Siltigna), **Noto Sans Arabic**.
Use the `font-arabic` or `font-ethiopic` utility classes for script-specific text. Arabic text gets `dir="rtl"`, or `dir="auto"` for mixed or user-written text, so English inside Arabic isn't reversed.

## Navigation

- Desktop: Home · Learn · AI Tutor · Ethio School · Find Tutors · Pricing · About · Login/Profile
- Mobile bottom bar: Home · Learn · School · Chat · Profile (with safe-area padding)

## States (`components/shell.tsx`)

`LoadingState`, `EmptyState`, `ErrorState`, `SuccessState`, `SoonBadge`, `RequireSignIn`.
Every button either works or is visibly disabled with a "Coming soon" label (master prompt rule 16). No invented statistics are ever shown.

## Assets

`pub/` is the source of truth. `npm run sync:assets` copies it into `public/`, which is the folder Next.js serves.

**Asset issues found:**
- `pub/logo/lisan-ai-logo.png` shows boxes (□) where the Ethiopic text should be.
- All illustrations in `pub/illustrations/` have placeholder titles printed on them (e.g. "Ai Robot Tutor — Lisan AI Tutor branded learning asset").
- The robot-and-student hero artwork from the reference designs is not in the repo.

Until final artwork is supplied, screens use the icon mark (`pub/icons/favicon.png`) and line icons.

## Reading fonts (Phase 5)

Fonts are self-hosted with `@fontsource`. `<html>` carries `data-ethiopic-font`, `data-arabic-font` and `data-text-size`;
CSS variables `--font-ethiopic` and `--font-arabic` switch with them. Use the `font-ethiopic` class for Amharic/Siltigna text and `font-arabic` for Arabic.

| Setting | Options |
|---|---|
| Amharic / Siltigna | `noto-sans` (default), `noto-serif`, `abyssinica`, `menbere` |
| Arabic | `noto-sans` (default), `naskh` |
| Text size | `normal`, `large`, `xlarge` |

Choices are saved on the profile (`ethiopic_font`, `arabic_font`, `text_size`) and applied on every device after sign-in.
