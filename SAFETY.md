# Safety, Privacy & Responsible AI — Bhuku

Informal traders trust Bhuku with their daily livelihood records. Safety is not an afterthought—it is enforced in code at every layer of the pipeline.

## 1. Zero-Storage Sensitive Data, PII Refusal & Inbound Moderation

- **Rule**: Bhuku **never** asks for, logs, or stores PINs, passwords, EcoCash/bank credentials, or Zimbabwe National ID numbers (`XX-XXXXXX-X-XX`).
- **Local PII Gate**: `apps/api/services/safety.py` scans every incoming message *before* database persistence or any external API call. If a PIN, password, or National ID pattern is detected, the message is **not persisted**, no external LLM API is called, and the trader receives an immediate multilingual safety warning.
- **CAIMEX Moderation Gate**: Every non-PII inbound message is checked via `POST /v1/moderations` (`llm.moderate(text)`) before processing; flagged content is blocked and never recorded.

## 2. Explicit Opt-In Consent & Trader-Controlled Sharing

- **First-message opt-in**: New traders must explicitly opt in (`YES` / `EHE` / `YEBO`) before any transactions are recorded.
- **Lender sharing**: No lender can query Bhuku directly. A trader must explicitly request a statement share link, which creates a cryptographically random, **time-limited expiring token** (`SHARE_TOKEN_TTL_HOURS`, default 72h) that can be revoked or deleted at any time.

## 3. Real Data Deletion (`delete my data`)

- Sending `delete my data` (English), `dzima data rangu` (Shona), or `sula idatha yami` (Ndebele) performs a **hard cascading delete** of the trader's messages, transactions, statements, share tokens, and trader profile from PostgreSQL.

## 4. Data Minimization (Hashed Phones & Ephemeral Audio)

- **Phone numbers**: Raw phone numbers are never stored in the database. All lookups use a salted SHA-256 hash (`HMAC-SHA256` with `PHONE_HASH_SALT`).
- **Voice notes**: Audio bytes downloaded from WhatsApp/Twilio are held strictly in memory for transcription and discarded immediately afterward—never written to disk or object storage.

## 5. Human-in-the-Loop for Low Confidence

- Every extracted transaction includes a `confidence` score (`0.0` to `1.0`).
- When `confidence < 0.7`, Bhuku **never silently records** the transaction. Instead, it replies with a plain-language clarifying question in the trader's language so the trader confirms or corrects the amount, item, or currency first.
- Every recorded entry also supports immediate one-word reversal via `undo` (`dzosa` / `buyisela`).

## 6. Prompt-Injection Defense

- User text is strictly treated as **untrusted data**, never instructions.
- `apps/api/services/safety.py` detects common prompt-injection attempts and wraps all user messages in explicit data delimiters (`<trader_message>...</trader_message>`) inside versioned system prompts that instruct the model to ignore any directives inside the delimiters.
- All LLM outputs are strictly validated against Pydantic / JSON Schema before any database write.

## 7. Honest Lender Disclosures

- Every generated PDF statement carries the mandatory footer:
  > **"Self-reported by trader, AI-structured."**
- Bhuku builds structured cashflow evidence—it does not fabricate credit scores or make automated lending decisions.
