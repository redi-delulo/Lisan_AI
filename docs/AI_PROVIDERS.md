# AI providers and children: what the terms say

> **Decision (2026-12-29): Gemini, adults only.** Lisan uses Gemini for now. The code never chooses Gemini for an under-18 account (`NO_MINORS_BY_TERMS` in `app/ai/registry.py`), and Admin → AI providers cannot switch it on for them. Children see the "not available yet for students under 18" message on AI features; all other features work. To open AI to children later, add a provider whose terms allow it and switch on "serve students under 18" for it.

Lisan is for Grades 1–12, so most of its users are under 18. Before you turn on a provider, check what its terms allow.
This is a summary to help you decide. It is not legal advice, and terms change, so read the current version yourself.

Checked: 2026-12-14.

| Provider | Apps used by under-18s | Data use | What Lisan should do |
|---|---|---|---|
| Gemini (Google AI Studio / Gemini API), terms effective 2026-03-23 | **Not allowed.** You must not use it in an app "directed towards or likely to be accessed by" under-18s. | Free (unpaid) use: Google may use prompts and answers to improve its products, and human reviewers may read them. | **Do not use for Lisan**, not even for adult accounts, because the app as a whole is for school students. |
| Groq (GroqCloud Services Agreement, effective 2025-10-15) | Allowed, but you are **solely responsible** for following the laws on minors and on collecting their personal data. The account holder must be 18+. Not for consumer use (fine: Lisan is the business customer). | Groq may not train on your inputs or outputs. | Possible choice. Turn on "serve students under 18" only after you are satisfied that Lisan's parent consent and data handling meet the law where your users live. |
| OpenAI (API under-18 guidance) | Allowed with extra safeguards. For children **under 13** (or the local age of digital consent), zero data retention must be in place first. | Depends on your account settings and agreement. | Possible choice. Ask OpenAI for zero data retention before serving under-13s. |
| OpenRouter | Depends on the model and the company behind it; OpenRouter passes your requests to that company. | Depends on the model's provider; free models may log prompts. | Only after checking the terms of the specific model you pick. |

## How Lisan protects children today

- A provider serves under-18 accounts only if an administrator switches on "Allow this provider to serve students under 18" **and** ticks the box confirming they checked its terms (Admin → AI providers). It is off for every provider by default.
- If no allowed provider exists, children see "not available" instead of being sent to a provider that doesn't allow them.
- Children's accounts need an active parent or guardian link before they can use the AI tutor.

## Getting the keys (when you are ready to deploy)

Put each key only in Railway's backend variables. Never put a key in the code, in GitHub, or in a chat.

- **Groq:** create an API key in the GroqCloud console → `GROQ_API_KEY`.
- **OpenAI:** create an API key in the OpenAI platform → `OPENAI_API_KEY` (and `OPENAI_MODEL`).
- **Email (Resend):** verify your sending domain, create an API key → `RESEND_API_KEY`, `EMAIL_FROM`. Needed so sign-up emails arrive.
- **Payments (Chapa):** in the Chapa dashboard, Settings → API, copy the **test** secret key first (it starts with `CHASECK_TEST-`) → `CHAPA_SECRET_KEY`, and set a webhook secret → `CHAPA_WEBHOOK_SECRET`. Switch to live keys only after a test payment works.

Sources: Gemini API Additional Terms (aistudio.google.com/docs/terms); Groq Services Agreement (console.groq.com/docs/legal/services-agreement); OpenAI Under-18 API Guidance (developers.openai.com/api/docs/guides/safety-checks/under-18-api-guidance); Chapa test vs live mode (developer.chapa.co/docs/test-mode-vs-live-mode).
