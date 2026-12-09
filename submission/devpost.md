# Creditledger: the WhatsApp bookkeeper that builds a credit history

## Inspiration

Walk through Mbare Musika and every stall is a business: tomatoes, airtime, second-hand clothes, transport. These traders handle money every day in USD and ZiG. When one of them asks a bank for a loan to buy more stock, the answer is the same: show us your records. They have none, because nobody keeps books on a market table.

What they do have is WhatsApp. They already send voice notes to suppliers and texts to customers all day, in Shona, Ndebele, English, and every mix in between. We asked whether those messages could become the record.

## What it does

Creditledger is a bookkeeper that lives in WhatsApp.

- **Record by text or voice.** `ndatengesa madomasi $12`, `bought stock $30 from Mbare and paid transport ZiG 150`, `ngithengise itamatisi $15`, or a voice note saying the same thing. Creditledger extracts typed entries (sale, purchase, expense, amount, currency, item, counterparty) and confirms each one.
- **Ask when unsure.** If confidence is below 0.7, it asks a clarifying question instead of guessing. `undo` reverses the last message.
- **Summaries.** `today` and `week` return totals per currency plus three practical insights.
- **A statement the trader owns.** `statement` produces a monthly PDF covering income, expenses, net cash flow, and trading-day consistency, labelled "Self-reported by trader, AI-structured." It is shared only through a link that expires.
- **Commands in three languages.** `dzosa` / `buyisela`, `nhasi` / `lamuhla`, `gwaro` / `isitatimende`, and so on.
- **A web dashboard** for the trader and a live judge demo at `/demo`.

## How we built it

- **Backend:** FastAPI, async SQLAlchemy, Alembic, PostgreSQL 16. Channel adapters for Twilio WhatsApp and a web chat share one pipeline: safety guard, then moderation, then extraction, then the ledger.
- **AI on CAIMEx:** the official `openai` Python SDK pointed at `https://api.caimex.ai/v1`.
  - `gemini-3.6-flash` on `/v1/chat/completions` in JSON mode for extraction and weekly insights. The schema travels in the prompt, because CAIMEx's Gemini models reject `json_schema`, and Pydantic validates every reply.
  - `gemini-3.6-flash` with `input_audio` for voice notes, in one call.
  - `languages-lab-stt-large-1.3` on `/v1/audio/transcriptions` as the fallback for voice notes.
  - `gemini-3.5-flash-lite` as the fallback model.
  - `/v1/moderations` on every inbound message.
- **Prompts** are versioned files (`extract_transactions_v2.md`, `weekly_insight_v1.md`), and every model output is validated with Pydantic before it reaches the database.
- **Evals:** a multilingual extraction set (English, Shona, Ndebele, code-switched, ambiguous cases) scored by `make eval`. CI runs it on every PR with a mock provider.
- **Frontend:** Next.js static export on Cloudflare Pages, with Tailwind and Recharts.
- **PDF:** generated server-side and covered by content tests.

### Evaluation results

| Metric | Value |
| :--- | :--- |
| Extraction accuracy, text (CAIMEx) | 51/51 on `gemini-3.6-flash`, one run |
| Extraction accuracy, voice notes | 40/45 (89%) sending audio straight to `gemini-3.6-flash`, on synthetic speech clips. Transcribe-then-extract with `languages-lab-stt-large-1.3` scored 22/45 |
| Clarification on ambiguous inputs | Asked in all 8 cases that need a question, and in none of the others |
| Median latency per message | 3.3 s text (p90 3.9 s), 4.6 s voice (p90 6.4 s), extraction call only |
| Eval cases (languages) | 51: 26 English, 12 Shona, 7 Ndebele, 6 code-switched |

Full breakdown and failures: [`apps/api/evals/RESULTS.md`](../apps/api/evals/RESULTS.md). The set is small and one run, so read these as a sanity check rather than a benchmark. The voice clips are text-to-speech; 14 human voice notes are in the repo and still to be scored.

## Safety

- **PINs, passwords, card numbers, and national IDs are blocked locally.** A typed message is never stored and never sent to a model. A voice-note transcript is checked the same way before anything is stored. The trader is warned in their own language.
- **Explicit opt-in** (`YES` / `EHE` / `YEBO`) before anything is recorded.
- **Moderation** on every message before processing.
- **Prompt-injection defence:** trader text is fenced as data, and outputs are validated against a schema.
- **Data minimisation:** phone numbers are stored as salted HMAC hashes, and voice notes stay in memory and are never written to disk.
- **Trader ownership:** lenders see only what the trader shares, through expiring links. `delete my data` is a hard cascading delete.
- **Honest disclosure:** every statement says it is self-reported and AI-structured. We do not produce credit scores or make lending decisions.

Full details are in [SAFETY.md](../SAFETY.md).

## Challenges we ran into

- **Code-switching.** Real messages mix languages in one sentence ("ndatengesa 3 crates tomatoes $24"). Keyword rules fail on these, so the model has to do the work. We also had to stop the bot replying in English to a Shona message just because it contained "$12" or "undo".
- **Two currencies in one message.** USD and ZiG often appear together, so totals, summaries, and the PDF all report each currency separately and never add them up.
- **PIN detection without false positives.** "Sold 4 for $12" must be recorded, while "pin yangu ndi 48 29" must be blocked. The rules were rewritten several times against test cases.
- **Voice latency.** Transcribing and then extracting took two round trips. Sending the audio directly to an audio-capable model takes one, and we kept STT as a fallback.
- **Structured output on CAIMEx.** The Gemini models rejected `response_format: json_schema` with a 400, and the fallback model answered in prose. We moved to `json_object` mode with the schema in the prompt, and kept strict Pydantic validation on every reply.
- **The eval caught a silent regression.** Our first live run scored 16/30: the schema was sent as a second system message, and CAIMEx's Gemini then ignored the main prompt, so "madomasi" was stored as "madomasi" instead of "tomatoes". Nothing errored. Folding the schema into the one system message brought it to 28/30, and later prompt work to 51/51 on a larger set.
- **Budget limits.** We map CAIMEx `402` and `429` errors to a clear message for the trader instead of a crash.

## Accomplishments that we're proud of

- A trader can go from a Shona voice note to a lender-ready PDF without filling in a single form.
- Safety is enforced in code, not left to the prompt. A typed PIN never reaches a model or the database.
- The whole stack runs offline with a mock provider, so the demo cannot be taken down by a network failure.
- Every model ID we use was checked against CAIMEx's live `/v1/models` list.

## What we learned

- Traders already keep records in their heads and their chats. The product's job is to capture what they already say, not to teach them accounting.
- Asking a clarifying question builds more trust than a confident wrong answer, for the trader and for the lender reading the statement.
- Evals are what made prompt changes safe to ship. Without a score we would have been guessing.
- Lenders don't need an AI credit score. They need consistent, inspectable evidence and an honest label on where it came from.

## What's next

- **EcoCash integration:** with the trader's consent, reconcile mobile-money receipts against ledger entries, so a statement mixes self-reported and verified transactions and says which is which.
- **Lender pilots** with one microfinance institution and one savings group (mukando), to learn which statement fields actually move a lending decision.
- **WhatsApp Business API** in place of the Twilio sandbox, with a proper number and message templates.
- **More languages and dialects** (Tonga, Venda, Kalanga), driven by eval coverage.
- **Stock and credit tracking:** who owes the trader money and what is running low.
