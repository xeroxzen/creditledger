# Safety, Privacy & Responsible AI - Creditledger

Informal traders trust Creditledger with their daily livelihood records. Each rule
below is enforced in code, and each has a test in `apps/api/tests/`.

## 1. Sensitive data never reaches a model or the database

- Creditledger **never** asks for, logs or stores PINs, OTPs, passwords, card numbers
  or Zimbabwe National ID numbers (`XX-XXXXXX-X-XX`).
- **Local gate first** (`services/safety.py`, called from `channels/flow.py`): every
  text message is checked before anything else happens: before the trader is
  created or updated, before a pending delete is confirmed, and before any LLM call.
  A match is not stored, no external API is called, and the trader gets a warning in
  their language:
  > Safety warning: Never share PINs, passwords, or National ID numbers with
  > Creditledger. This message was NOT saved.
- Voice notes must be transcribed before they can be checked, so the transcript is
  checked as soon as it exists and is discarded with the audio if it matches.
- **Moderation gate**: every remaining inbound message goes through
  `POST /v1/moderations` (`llm.moderate`) before extraction; flagged content is not
  recorded. Exact command keywords (`today`, `statement`, `help`, ...) carry no free
  text and skip this call, so they keep working if the model provider is down.

## 2. Scam warning on every statement

Statement replies carry the lender link and end with a fixed footer, in the trader's
language:
> Creditledger will never ask for your PIN.

A scammer posing as Creditledger is the most likely way a trader loses money through
this product, so the warning sits on the message most likely to be forwarded.

## 3. Rate limits per phone number

`services/safety.py` `RateLimiter`: at most **15 messages a minute** and **300 a day**
per (hashed) WhatsApp number. A blocked message is not stored and costs no LLM call.
Other traders are unaffected. The WebChat simulator is not limited: its phone number is
whatever the browser sends, and the public demo shares one number between all visitors.

## 4. WhatsApp webhook is authenticated

- Every Twilio webhook must carry a valid `X-Twilio-Signature` (HMAC-SHA1 of the public
  URL and form parameters, keyed with `TWILIO_AUTH_TOKEN`); anything else gets HTTP 403.
  In production a missing token refuses all webhooks rather than accepting unsigned ones.
- Voice notes are downloaded with Twilio credentials **only from `https://api.twilio.com`**,
  so a forged media URL cannot make the server leak credentials or fetch arbitrary hosts.
  Voice notes over 16 MB are refused.

## 5. Explicit opt-in consent & trader-controlled sharing

- New traders must opt in (`YES` / `EHE` / `YEBO`) before anything is recorded.
- No lender can query Creditledger. A trader asks for a statement and gets a
  cryptographically random, **expiring** share link (`SHARE_TOKEN_TTL_HOURS`, default 72h).

## 6. Real data deletion, with a confirmation step

- `delete my data` / `dzima data rangu` / `sula idatha yami` asks for confirmation first.
- Only `YES` / `EHE` / `YEBO` within **5 minutes** deletes; `no` cancels, and any other
  message cancels and is handled normally. A message holding a PIN never counts as a yes.
- Confirmed deletes are a hard delete of the trader's messages, transactions,
  statements, share tokens and profile.

## 7. Data minimisation

- Raw phone numbers are never stored: lookups use HMAC-SHA256 with `PHONE_HASH_SALT`.
- Voice-note audio is held in memory for transcription only, never written to disk.

## 8. Human in the loop for low confidence

- Every extracted transaction carries a `confidence` score. Below `0.7`, nothing is
  recorded; the trader gets a clarifying question in their language.
- Any recorded entry can be reversed with `undo` (`dzosa` / `buyisela`).

## 9. Prompt-injection defence

- Trader text is data, never instructions. Known injection phrasings are refused, and
  all trader text is fenced in `<trader_message>` delimiters inside versioned system
  prompts. LLM output is validated against Pydantic schemas before any database write.

## 10. Honest lender disclosures

- Every statement PDF carries the footer **"Self-reported by trader, AI-structured."**
- Creditledger produces cashflow evidence. It does not produce credit scores or make
  lending decisions.

## 11. Language

Replies follow the trader's language (English, Shona, Ndebele), detected from each
message or set with `language en|sn|nd`. All strings live in `apps/api/i18n/`; the
Shona and Ndebele ones were checked by a native speaker (see `apps/api/i18n/REVIEW.md`).
