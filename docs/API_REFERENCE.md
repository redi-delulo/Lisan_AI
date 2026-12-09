# API Reference (v1)

Base path: `/api/v1`. In development, interactive docs are at `http://127.0.0.1:8000/api/docs` (they are turned off in production).

**Authentication**
- Web: the `lisan_session` HTTP-only cookie. Every non-GET request must send `X-CSRF-Token` with the value of the `lisan_csrf` cookie.
- Mobile: sign in with `"client": "mobile"` and send `Authorization: Bearer <access_token>`. No CSRF header is needed.

**Errors** come back as `{"detail": "<plain-language message>"}`. Status codes: 401 not signed in, 403 not allowed, 404 not found (also used for other users' records), 409 conflict, 422 invalid input, 429 too many requests, 503 AI unavailable.

## Auth

| Method | Path | Body | Notes |
| --- | --- | --- | --- |
| POST | `/auth/signup` | `full_name, email, password, role (student\|parent), preferred_language, learning_language, time_zone` | 201. Starts a session and sends a verification email. Limited per IP. |
| POST | `/auth/login` | `email, password, client (web\|mobile)` | Same error for wrong email or wrong password. Limited per email and per IP. |
| POST | `/auth/logout` | — | Revokes the current session |
| GET | `/auth/me` | — | `{user, csrf_token}` |
| POST | `/auth/verify-email` | `token` | Single use, 48 h |
| POST | `/auth/resend-verification` | — | Max 3 per hour |
| POST | `/auth/forgot-password` | `email` | Always 202 with the same message |
| POST | `/auth/reset-password` | `token, new_password` | Single use, 1 h. Revokes all sessions. |
| POST | `/auth/change-password` | `current_password, new_password` | Revokes your other sessions |

## Account

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/me` | `profile:read_own` |
| PATCH | `/me/profile` | `profile:update_own`. Fields: `full_name, preferred_language, learning_language, proficiency_level, country, time_zone`. Unknown fields are rejected. |

## AI tutor

All routes need `ai:chat` and a verified email (for creating and sending).

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/ai/status` | `{"available": bool}`: whether any AI provider is configured. Reveals no names or keys. |
| POST | `/ai/conversations` | `learning_language, explanation_language (en\|ar\|am), level`. `sil` returns 409 until reviewed Siltigna content exists. |
| GET | `/ai/conversations` | Your conversations, newest first |
| GET | `/ai/conversations/{id}/messages` | Your conversation only, otherwise 404 |
| POST | `/ai/conversations/{id}/messages` | `content` (max 2,000 characters). Returns `[user_message, assistant_message]`; `assistant_message.feedback` holds `correction, explanation, tip, follow_up_question, language, feedback_type`. Limited per minute and per day. 503 if every provider fails. |

## Admin

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/admin/users?q=&limit=&offset=` | `users:read` |
| POST | `/admin/users/{id}/roles` `{role}` | `roles:assign`; administrative roles also need `roles:assign_admin`; not yourself |
| DELETE | `/admin/users/{id}/roles/{role}` | same as above |
| PATCH | `/admin/users/{id}/active` `{is_active}` | `users:update`; staff accounts need `roles:assign_admin`; not yourself |
| GET | `/admin/audit-logs?action=&limit=&offset=` | `audit:read` |

## Health

`GET /health` → `{"status": "ok"}`
