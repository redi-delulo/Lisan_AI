# Adding the service keys (staging first)

Each key goes into Railway, never into the code or a chat. Where to type them:

**Railway → project "Lisan AI Tutor" → environment "staging" → service `backend` → Variables → New variable.**

Railway redeploys the backend after you save. Then sign in as super admin, open **Admin → System**
and look at the pre-launch check: every line for the key you added should turn from WARN/FAIL to OK.

Do one service at a time, and use **test** keys on staging.

## 1. AI tutor: Gemini

1. Go to Google AI Studio (aistudio.google.com) → **Get API key** → **Create API key** (pick or create a Google
   Cloud project).
2. In Railway, add `GEMINI_API_KEY` = the key.
3. Optional: `GEMINI_MODEL` (default `gemini-3.5-flash-lite`).

Gemini is used for adults only (its terms do not allow apps for under-18s). Children see "not available yet".
For children's AI later you need a provider whose terms allow it (see AI_PROVIDERS.md); add its key the same way
(`GROQ_API_KEY`, `OPENROUTER_API_KEY` or `OPENAI_API_KEY`) and allow it for minors in Admin → AI providers.

## 2. Email: Resend

1. Sign up at resend.com → **Domains → Add domain** → `meliqtech.com` (or a subdomain like `mail.meliqtech.com`).
2. Add the DNS records Resend shows (SPF/TXT, DKIM, and the MX for bounces) where your domain's DNS is managed.
   Wait until Resend shows **Verified**.
3. **API Keys → Create API key** with "Sending access" for that domain.
4. In Railway, add:
   - `EMAIL_BACKEND` = `resend`
   - `RESEND_API_KEY` = the key
   - `EMAIL_FROM` = `Lisan AI Tutor <no-reply@meliqtech.com>` (must use the verified domain)

Until this is done, staging writes emails (with their links) to the backend log instead of sending them.

## 3. Payments: Chapa (test mode on staging)

1. Sign in at dashboard.chapa.co → switch to **Test mode** → **Settings → API** → copy the **Secret key**
   (starts with `CHASECK_TEST-`).
2. **Settings → Webhooks**: set the URL to
   `https://web-staging-3c9572f5.up.railway.app/api/v1/payments/chapa/webhook`
   and choose a long random **secret hash**. Save it somewhere safe; you need it in the next step.
3. In Railway, add:
   - `CHAPA_SECRET_KEY` = the test secret key
   - `CHAPA_WEBHOOK_SECRET` = the secret hash you chose

The pre-launch check refuses a live Chapa key on staging. Use the live key only on production.

## 4. Video lessons: LiveKit

Use the MeliQ call server (self-hosted LiveKit), with LiveKit Cloud as an optional backup.

1. On the call server, the API key and secret are in its LiveKit config (`keys:` section). Make a separate key
   pair for Lisan if you can.
2. In Railway, add:
   - `CALLS_URL` = `wss://call.meliqtech.com` (the server's wss:// address)
   - `CALLS_API_KEY` = the key
   - `CALLS_API_SECRET` = the secret
3. Optional backup (LiveKit Cloud → project → Settings → Keys):
   `CALLS_BACKUP_URL`, `CALLS_BACKUP_API_KEY`, `CALLS_BACKUP_API_SECRET`.
4. On the **web** service, set `CALLS_HOSTS` to the host names, comma-separated, e.g.
   `call.meliqtech.com,*.livekit.cloud`, so the website's security rules allow the video connection.

## 5. Phone notifications: Firebase (when the app goes to testers)

1. Firebase console → your project → **Project settings → Service accounts → Generate new private key**.
2. In Railway, add `FCM_SERVICE_ACCOUNT_JSON` = the whole JSON file's contents.

## After each key

- Run the pre-launch check (Admin → System).
- Try the feature on staging: ask the AI tutor something (adult account), reset a password (email arrives),
  pay for a lesson with a Chapa test card, join a video lesson from two devices.
