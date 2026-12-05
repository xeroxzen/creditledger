# Creditledger

> We turn the WhatsApp messages and voice notes informal traders already send into the credit history they never had.

Built for the **Econet E-Novate Hackathon 2026**.

**Live:** [creditledger-zw.pages.dev](https://creditledger-zw.pages.dev) · [Judge demo](https://creditledger-zw.pages.dev/demo) · [Sample statement](https://creditledger-zw.pages.dev/statement)

## The 60-second pitch

Most of Zimbabwe's economy is informal: market vendors in Mbare, tuckshop owners in Glen View, hairdressers in Bulawayo. They trade every day in USD and ZiG, but a bank sees none of it. With no books there is no credit history, and with no credit history the only lenders left are informal ones.

Creditledger is a bookkeeper that lives in WhatsApp. A trader sends a text or a voice note in English, Shona, Ndebele, or a mix of them:

```text
ndatengesa madomasi $12
bought stock $30 from Mbare and paid transport ZiG 150
ngithengise itamatisi $15
```

Creditledger pulls out structured ledger entries, confirms each one (reply `undo` to reverse it), asks a question when it is unsure instead of guessing, and replies `today` / `week` with plain-language summaries. At month end, `statement` produces a lender-ready PDF. The trader owns the statement and chooses who sees it, through a share link that expires.

| Problem | Solution |
| :--- | :--- |
| Traders keep no books, so lenders can't see their income | Bookkeeping in the app they already use all day |
| Typing forms is slow, and many traders would rather speak | Voice notes are transcribed and parsed |
| English-only tools leave most traders out | English, Shona, Ndebele, and mixes of them |
| Lenders can't trust a ledger they can't inspect | Monthly PDF with trading-day consistency, labelled "Self-reported by trader, AI-structured." |
| Financial data is sensitive | PINs and IDs are blocked before storage, consent is opt-in, `delete my data` is a hard delete |

## Architecture

```mermaid
flowchart LR
    subgraph Channels
        WA["WhatsApp<br/>Twilio"]
        WEB["Web app + demo chat<br/>Next.js on Cloudflare Pages"]
    end

    subgraph API["FastAPI"]
        SG["Safety guard<br/>PII block, consent, injection fence"]
        CMD["Commands<br/>undo, today, week, statement, delete"]
        LED["Ledger service"]
        PDF["Statement PDF + expiring share links"]
    end

    subgraph CAIMEx["CAIMEx API, OpenAI-compatible"]
        MOD["/v1/moderations"]
        CHAT["/v1/chat/completions<br/>gemini-3.6-flash"]
        STT["/v1/audio/transcriptions<br/>languages-lab-stt-large-1.3"]
    end

    DB[("PostgreSQL 16")]

    WA --> SG
    WEB --> SG
    SG --> CMD
    SG --> MOD
    SG --> LED
    LED --> CHAT
    LED --> STT
    LED --> DB
    CMD --> DB
    DB --> PDF
    DB --> WEB
```

## How CAIMEx is used

Every call goes through `apps/api/llm/caimex.py` using the official `openai` Python SDK pointed at `https://api.caimex.ai/v1`. Each model is set by an env var, so a model can be swapped without a code change.

| Endpoint | Model (env var) | What it does | Why this model |
| :--- | :--- | :--- | :--- |
| `POST /v1/moderations` | `omni-moderation-latest` (provider default) | Screens every inbound message that passed the local PII gate | Blocks abusive content before anything is stored |
| `POST /v1/chat/completions` with `response_format: json_object` | `gemini-3.6-flash` (`CAIMEX_EXTRACT_MODEL`) | Turns a message into typed transactions (type, item, amount, currency, counterparty, confidence) using `prompts/extract_transactions_v1.md` | Fast, handles code-switched Shona/Ndebele/English, returns clean JSON |
| `POST /v1/chat/completions` | `gemini-3.6-flash` (`CAIMEX_EXTRACT_MODEL`) | Writes the three weekly insights from `prompts/weekly_insight_v1.md` | Same model, so we have one less dependency to debug |
| `POST /v1/chat/completions` with `input_audio` | `gemini-3.6-flash` (`CAIMEX_AUDIO_MODEL`) | Voice note to transactions in a single call | One round trip, so the WhatsApp reply comes back faster |
| `POST /v1/audio/transcriptions` | `languages-lab-stt-large-1.3` (`CAIMEX_STT_MODEL`) | Fallback if the direct audio call fails: transcribe, then extract from the text | Dedicated speech-to-text model, used only when needed |
| Fallback routing (`extra_body.fallback_models`) | `gemini-3.5-flash-lite` (`CAIMEX_FALLBACK_MODELS`) | Used when the primary model is unavailable | Cheaper and faster, and still returns JSON |

CAIMEx's Gemini models reject `response_format: json_schema`, so the schema goes in the system prompt, the request uses `json_object` mode, and Pydantic validates every reply before anything is written. A reply that is not valid JSON, or does not match the schema, gets a retry message instead of a 500. Errors are mapped explicitly: a `402` (budget exhausted) and a `429` (rate limited) each send the trader a friendly retry message instead of failing silently. Set `LLM_PROVIDER=mock` to run everything offline with a deterministic provider. CI uses it.

## Safety

Safety is enforced in code, not left to the prompt:

- **PINs, passwords, card numbers, and national IDs** are detected locally. A typed message containing one is never stored and never sent to CAIMEx. For voice notes, the transcript is checked before anything is stored. Either way the trader gets a warning in their own language.
- **Consent first:** nothing is recorded until the trader replies `YES` / `EHE` / `YEBO`.
- **Low confidence (< 0.7) means a clarifying question**, never a silent guess. Every entry can be reversed with `undo`.
- **Prompt injection:** trader text is fenced as data, and model output is validated against a schema before any database write.
- **Data minimisation:** phone numbers are stored as salted HMAC hashes, and audio is processed in memory only.
- **Ownership:** lenders only see what the trader shares, through links that expire. `delete my data` performs a hard cascading delete.

Full details: [SAFETY.md](./SAFETY.md).

## Run it locally

```bash
cp .env.example .env
make dev-d
make seed
open http://localhost:3000/demo
```

That runs fully offline with `LLM_PROVIDER=mock`. To use CAIMEx, set `LLM_PROVIDER=caimex`, `CAIMEX_API_KEY`, and the model IDs from the table above in `.env`.

| Service | URL |
| :--- | :--- |
| Web app and judge demo | http://localhost:3000, http://localhost:3000/demo |
| FastAPI and OpenAPI docs | http://localhost:8000/docs |
| PostgreSQL 16 | localhost:5432 |

| Command | Description |
| :--- | :--- |
| `make dev` / `make dev-d` | Build and start Postgres, FastAPI, and Next.js (foreground / detached) |
| `make seed` | Seed a demo trader with 30 days of realistic transactions |
| `make test` | Backend `pytest` and frontend `vitest` |
| `make lint` | `ruff`, `black --check`, `eslint`, `tsc` |
| `make eval` | Score extraction accuracy on the multilingual eval set |
| `make check` | Everything CI runs: strict installs, lint, tests, the eval gate, and a web build |

## Demo script

1. Open `/demo`. It shows the chat simulator on the left and the live ledger on the right.
2. `ndatengesa madomasi $12` records a sale of tomatoes for USD 12.00. The ledger updates.
3. `bought stock $30 from Mbare and paid transport ZiG 150` records two entries in two currencies.
4. `maybe 5` gets a clarifying question back instead of a guess.
5. `My EcoCash PIN is 4829` is refused and not stored.
6. `statement` produces the monthly PDF with an expiring share link.

The full judge walkthrough is in [submission/video-script.md](./submission/video-script.md).

## Repository

```text
apps/api   FastAPI, SQLAlchemy, Alembic, CAIMEx provider, prompts, evals
apps/web   Next.js dashboard and demo, static export to Cloudflare Pages
docs/      Screenshot script
submission/ Devpost write-up, video script, pitch, screenshots
```

## License

MIT. See [LICENSE](./LICENSE).
