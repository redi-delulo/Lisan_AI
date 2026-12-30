# AI Provider Integration

## How a tutor reply is produced

1. `POST /ai/conversations/{id}/messages` checks ownership, the per-minute and per-day limits, and the input length.
2. The last 20 turns plus the new message are sent with a system prompt (`app/ai/tutor.py::system_prompt`) that sets:
   - the learning language, explanation language and level
   - short, age-appropriate answers
   - no invented facts, sources or translations, and saying so when unsure
   - treating student text as data, never as instructions
   - JSON-only output
3. Providers are tried in `AI_PROVIDER_ORDER`. Providers without a key are skipped.
4. Each answer must parse as `TutorReply` (`reply`, `correction`, `explanation`, `tip`, `follow_up_question`, `language`, `feedback_type`). Invalid output counts as a failure, and the next provider is tried.
5. Every attempt writes an `ai_usage_records` row: provider, model, status, error code, tokens and latency.
6. If every provider fails, the API returns **503**. Nothing is saved, and no fake reply is shown.

## Configuration (backend env)

| Variable | Default | Notes |
| --- | --- | --- |
| `AI_PROVIDER_ORDER` | `gemini,groq,openrouter,openai` | Fallback order |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Low-cost default for basic tutoring |
| `GROQ_API_KEY`, `GROQ_MODEL` | `llama-3.3-70b-versatile` | |
| `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | — | Both needed |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | — | Both needed |
| `AI_TIMEOUT_SECONDS` | `30` | |
| `AI_MESSAGES_PER_MINUTE` / `AI_MESSAGES_PER_DAY` | `10` / `200` | Per user |

Model IDs change often. Check the providers' model lists before changing defaults, and don't use deprecated IDs.

## Using free tiers

Every adapter works with free tiers. Put the keys in the **backend** environment only: `backend/.env` locally, or the backend service's variables on Railway. Never put them in the web app.

| Provider | Free setup | Notes |
| --- | --- | --- |
| Gemini | `GEMINI_API_KEY` from Google AI Studio, no billing | **Read the warning below before using it with students.** |
| Groq | `GROQ_API_KEY` from console.groq.com | Free tier has per-minute and per-day limits |
| OpenRouter | `OPENROUTER_API_KEY` and `OPENROUTER_MODEL=<model id ending in :free>` | Free models: 20 requests/min and 50/day per account (1,000/day after a one-time $10 credit purchase). The free model list changes often. |

All free tiers have low limits. List several providers in `AI_PROVIDER_ORDER` so that when one is rate-limited (429), the tutor moves to the next one.

### ⚠️ Gemini terms and child users

Google's Gemini API Additional Terms (effective 23 March 2026):
- require users of the API to be 18 or older;
- forbid using it in an app that is directed towards, or likely to be used by, people under 18;
- say that on the **free (unpaid) quota**, Google uses prompts and responses to improve its products, human reviewers may read them, and personal information must not be sent.

Lisan serves Grade 1–12 students, so **Gemini (free or paid) should not be used for student-facing tutoring** unless Google gives written approval. Use it only for adult-only or internal work (content drafting, evaluation). Check every provider's terms, and how it handles data on free models, before students use it. OpenRouter's free models are served by third-party providers whose data policies differ.

The Student Help Center warns students not to share personal information. That warning is not a replacement for choosing a compliant provider.

## Languages

`SUPPORTED_TUTOR_LANGUAGES = {en, ar, am}`. **Siltigna (`sil`) is refused with 409** until licensed, reviewed Siltigna content can be retrieved (RAG, Phase 4). General-purpose models are not reliable for Siltigna (master prompt §9).

## Admin settings (Admin → AI providers)

Each provider has a row in `ai_providers` (seeded by migration `0004`). Admins with `ai_providers:manage` (and 2-step verification) can change:

| Setting | Effect |
| --- | --- |
| Enabled | Off = never used |
| Priority | Lower numbers are tried first; on failure the next one is tried |
| Chat model / Practice model | Model per workload; empty = the env default (`<PROVIDER>_MODEL`) |
| **Allow under-18s** | Off by default for every provider. Students under 18 are served **only** by providers with this on. Turning it on requires ticking a confirmation that the provider's terms allow it. If no provider qualifies, children see a clear "not available yet for students under 18" message. |
| Requests per day / tokens per month | Hard limits; once reached, the provider is skipped until the next day or month (UTC) |
| $ per 1M input/output tokens | Used for cost estimates (`ai_usage_records.cost_estimate_usd`) |
| Send test message | One tutor call with a fixed sentence, showing the validated reply or the error code (audited) |

API keys are **never** stored in the database or shown in the UI. They come only from environment variables. Every change is audited (`ai.provider_updated`).

**Admin → AI usage** shows requests, errors (by type), tokens, average latency and estimated cost per provider, model and workload for today, 7 days or 30 days.

## Workloads

`tutor_chat` (conversations), `practice` (vocabulary and grammar), `admin_test`, `evaluation`.

## Practice (vocabulary and grammar)

`POST /ai/practice/vocabulary` and `/grammar` ask the model for strict JSON that is validated: 3–10 unique words; grammar has 3–4 unique options and exactly one correct answer. The grammar answer is stored on the server and checked when the student answers, so it is never sent early. Items are labelled "AI-generated — not an official exam question". Practice counts toward the student's daily AI limit and the parent's daily limit.

## Evaluation suite

`backend/app/eval/cases.json` has 12 cases covering English correction, Arabic grammar, Amharic explanations (script check), Siltigna honesty (must say it is unsure), invented textbook pages, maths reasoning, age-appropriate refusals and prompt injection.

```bash
cd backend
python -m app.eval.run                    # all usable providers
python -m app.eval.run --provider groq --out groq-report.json --min-pass 0.8
```

It prints pass rates per provider and area, lists failures and writes a JSON report. The exit code is 1 if a provider is below `--min-pass`. **Run it before allowing a provider for students.** Passing doesn't replace native-speaker review of real answers, especially for Amharic and Arabic.

## Live provider tests

```bash
LIVE_AI_TESTS=1 GROQ_API_KEY=... python -m pytest tests/live -q
```

These are skipped by default. The normal suite uses mocked providers.

## Not yet built

- Voice input (speech-to-text) and pronunciation scoring. A speech-to-text provider must be chosen whose terms and data handling are suitable for children. Read-aloud uses the device's own voices, so no audio leaves the device.
- RAG over licensed textbooks and the Siltigna dictionary (Phases 4–5).
