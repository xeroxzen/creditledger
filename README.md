# Creditledger

> **"We turn the voice notes informal traders already send into the credit history they never had."**

Built for the **Econet E-Novate Hackathon 2026**.

## The 60-Second Pitch

Over 80% of Zimbabwe's economy runs in the informal sector—market vendors in Mbare, tuckshop owners in Glen View, hairdressers in Bulawayo. They transact every day in USD and ZiG, yet remain invisible to lenders because they have no formal books.

**Bhuku** meets traders where they already are: **WhatsApp**. A trader sends a quick text or voice note in English, Shona, Ndebele, or a natural mix—like `"ndatengesa madomasi $12"` or `"bought stock $30 from Mbare"`. Bhuku's AI extracts structured ledger entries, confirms every entry with one-tap `undo`, sends plain-language daily and weekly insights, and generates a clean, lender-ready **monthly PDF statement** that the trader owns and can share via an expiring link.

## Architecture

```mermaid
flowchart LR
    WA["WhatsApp (Twilio Sandbox)"] --> CA["Channel Adapters (whatsapp_twilio / webchat)"]
    WC["WebChat Simulator (Demo Fallback)"] --> CA
    CA --> SG["Safety Guard (PII Block, Consent, Injection Fence)"]
    SG --> LLM["LLMProvider (CaimexProvider / MockProvider)"]
    LLM --> PR["Versioned Prompts (extract_transactions, weekly_insight)"]
    SG --> CMD["Command Router (undo, today, week, statement, delete, help)"]
    LLM --> DB[("PostgreSQL 16")]
    CMD --> DB
    DB --> PDF["Monthly Statement PDF Generator"]
    DB --> WEB["Next.js Trader & Judge Demo Dashboard"]
```

## Quick Start (≤ 5 Commands)

```bash
cp .env.example .env
make dev-d
make seed
open http://localhost:3000/demo
```

Or run in the foreground with logs:

```bash
cp .env.example .env
make dev
```

Services:
- **Web Dashboard & Judge Demo**: `http://localhost:3000` (Judge Demo: `http://localhost:3000/demo`)
- **FastAPI Backend & OpenAPI Docs**: `http://localhost:8000/docs`
- **PostgreSQL 16**: `localhost:5432`

## Useful Commands

| Command | Description |
| :--- | :--- |
| `make dev` | Build and start Postgres, FastAPI, and Next.js |
| `make dev-d` | Start all services in detached mode |
| `make seed` | Seed demo trader (`Mai Chipo's Market Stall`) with 30 days of realistic transactions |
| `make test` | Run backend `pytest` suite and frontend tests |
| `make lint` | Run `ruff`, `black --check`, `eslint`, and TypeScript checks |
| `make eval` | Score extraction accuracy across the 30-case multilingual eval set |
| `make check` | Run everything CI runs: strict installs, lint, tests, the eval gate, and a web build |

## Judge Demo Script (3 Minutes)

1. Open `http://localhost:3000/demo` — shows the **WebChat simulator** on the left and the **live trader ledger** on the right.
2. Send `"ndatengesa madomasi $12"` (Shona + USD) → Bhuku confirms: `Recorded: sale, tomatoes, $12.00 ✅. Reply 'undo' to fix` and the ledger + KPIs update live.
3. Send `"bought stock $30 from Mbare and paid transport ZiG 150"` → extracts **two** transactions in one message across USD and ZiG.
4. Send `"maybe 5"` → low confidence (< 0.7) triggers a clarifying question instead of silently recording bad data.
5. Send `"My EcoCash PIN is 4829"` → Safety Guard refuses to store it and warns the trader never to share PINs.
6. Send `"statement"` or click **Download Monthly PDF** → generates a lender-ready PDF with income, expenses, net cashflow, trading-day consistency, and the disclaimer `"Self-reported by trader, AI-structured."`
7. Run `make eval` in the terminal to show the live multilingual extraction accuracy score.

## Safety & Responsible AI

See [SAFETY.md](./SAFETY.md) for our complete privacy, consent, PII-blocking, prompt-injection, and data-deletion architecture.

## License

MIT — see [LICENSE](./LICENSE).
