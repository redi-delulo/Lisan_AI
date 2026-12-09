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

## Languages

`SUPPORTED_TUTOR_LANGUAGES = {en, ar, am}`. **Siltigna (`sil`) is refused with 409** until licensed, reviewed Siltigna content can be retrieved (RAG, Phase 4). General-purpose models are not reliable for Siltigna (master prompt §9).

## Planned (Phase 3)

- Admin screen to enable or disable providers, choose models by workload, set budgets, and view usage, cost and latency (`ai_providers`, `ai_model_settings` tables)
- Multilingual evaluation suite (English correction, Arabic grammar, Amharic explanations, hallucination checks)
- Live integration tests against real providers (kept separate from the mocked unit tests)
