# Lisan AI Tutor — Flutter app (Phase 9)

This folder will hold the Flutter (Dart) app for iOS and Android. It isn't scaffolded yet: the Flutter SDK wasn't available when Phase 1 was built.

## How it will talk to the backend

- Sign in with `POST /api/v1/auth/login` and `{"client": "mobile"}`. Store the returned `access_token` in secure storage (Keychain or Keystore), never in plain preferences.
- Send `Authorization: Bearer <token>` on every request. Mobile clients don't need a CSRF header.
- Sign out with `POST /api/v1/auth/logout`, which revokes the token on the server.
- Use the same `/api/v1` endpoints as the web app ([API reference](../docs/API_REFERENCE.md)).

## Planned structure

Bottom navigation: Home · Learn · School · Chat · Profile, matching `docs/design/mobile-home.png`. Builds go through Codemagic (shared Apple developer team), like the other MeliQ Tech apps.
