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

## Planned (Phase 3)

- Admin screen to enable or disable providers, choose models by workload, set budgets, and view usage, cost and latency (`ai_providers`, `ai_model_settings` tables)
- Multilingual evaluation suite (English correction, Arabic grammar, Amharic explanations, hallucination checks)
- Live integration tests against real providers (kept separate from the mocked unit tests)
