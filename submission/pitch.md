# Pitch

## 30-second spoken pitch

> "Most of Zimbabwe's economy is informal traders who handle money every day but have no books, so banks can't lend to them. They do have WhatsApp. Creditledger is a bookkeeper inside WhatsApp. A trader types or speaks in Shona, Ndebele, or English, like 'ndatengesa madomasi twelve dollars', and we record it, confirm it, and send back weekly insights. At month end they get a statement a lender can read, which they own and share on their terms. PINs and IDs are blocked and never stored. Messages the traders already send become the credit history they never had."

## Likely judge questions

### 1. Who owns the data?

The trader. Lenders cannot query Creditledger. A trader sends `statement` and chooses whom to forward the link to, and the link expires after 72 hours. `delete my data` permanently erases every message, entry, and statement. We store a salted hash of the phone number, never the number itself, and voice notes are never written to disk.

### 2. Why would traders actually use it?

It costs them nothing they don't already do. There is no app to install, no form, and no accounting vocabulary. They send the same kind of message they would send a supplier, in their own language or as a voice note. They get value from day one, with `today` and `week` summaries showing whether they made money. The loan is the long-term pull. Knowing their own numbers is the daily one.

### 3. Why would a lender trust self-reported data?

We don't ask them to trust it blindly. The statement is honestly labelled "Self-reported by trader, AI-structured." What it adds is consistency evidence: months of daily, timestamped entries, active trading days, and income per currency. That is hard to fabricate after the fact and is what microlenders already ask for verbally. Next, EcoCash reconciliation will mark which entries are confirmed by mobile-money records. We do not produce a credit score. The lender makes the decision.

### 4. What does it cost per trader on CAIMEx?

About $0.003 per logged message on `gemini-3.6-flash` at CAIMEx list prices: 1,943 prompt and 454 completion tokens on average, measured over our 51-case eval. At an assumed 130 messages a month, about five a trading day, that is roughly $0.41 per trader per month. Cost is kept low by design. Commands like `undo`, `today`, and `statement` skip extraction and only pass through moderation. Typed messages with a PIN are blocked before any CAIMEx call. Extraction uses a flash-class model with a short versioned prompt, and voice notes go to the audio model in one call instead of two.

### 5. What is the path to EcoCash integration?

1. **Now:** traders already mention EcoCash in their messages, and those entries go into the ledger like any other.
2. **Next:** with explicit consent, the trader forwards or links EcoCash transaction notifications, and we match them to ledger entries by amount and time.
3. **Then:** a partner API with Econet, so verified mobile-money flows appear on the statement next to self-reported cash sales, each clearly labelled. That lifts the statement from "self-reported" to "partly verified", which is the step lenders need.
