# Demo video script (2:00)

**Setup before recording**

- Browser at 1500x1000. Tab 1: `https://creditledger-zw.pages.dev/demo`, freshly seeded (`make seed`). Tab 2: `/statement`.
- Phone with WhatsApp joined to the Twilio sandbox, mirrored to screen. Pre-record one Shona voice note (script below).
- Terminal open in `apps/api` for the eval shot, with the font size raised.
- Type each message exactly as written. Wait for the reply to land before speaking over it.

---

## 0:00 - 0:15 | Hook

**Screen:** Title card, then a market stall photo, then the WhatsApp chat.

**Voice-over:**
> "Mai Chipo sells tomatoes in Mbare. She makes money every single day, but to a bank she's invisible: no books, no history, no loan. Creditledger turns the WhatsApp messages she already sends into the credit history she never had."

## 0:15 - 0:30 | English, two currencies

**Send:**
```text
bought stock $30 from Mbare and paid transport ZiG 150
```

**Show:** Two entries appear: a USD 30.00 purchase and a ZiG 150 expense. The ledger on the right updates live.

**Voice-over:**
> "She just types the way she talks. One message, two entries, two currencies, kept separate."

## 0:30 - 0:45 | Shona

**Send:**
```text
ndatengesa madomasi $12
```

**Show:** The reply in Shona confirms a sale of tomatoes for USD 12.00, with the `undo` / `dzosa` hint.

**Voice-over:**
> "In Shona. Creditledger answers in the language she wrote in, and any entry can be undone with one word."

## 0:45 - 0:55 | Ndebele

**Send:**
```text
ngithengise itamatisi $15
```

**Show:** The reply in Ndebele records a sale of tomatoes for USD 15.00.

**Voice-over:**
> "And in Ndebele, for traders in Bulawayo."

## 0:55 - 1:10 | Voice note

**Send:** a WhatsApp voice note, spoken in Shona:
> "Ndatengesa mabhanana ezve madhora mashanu, ndabhadhara rendi yetafura madhora maviri."
> ("I sold bananas for five dollars, I paid the table rent, two dollars.")

**Show:** The reply records a USD 5.00 sale and a USD 2.00 expense.

**Voice-over:**
> "Many traders would rather speak than type. A voice note goes straight to CAIMEx's audio model and comes back as ledger entries. The audio is never saved."

## 1:10 - 1:25 | Safety

**Send:**
```text
My EcoCash PIN is 4829
```

**Show:** The refusal: Creditledger will never store a PIN, and the trader should never share it. The ledger does not change.

**Then send:**
```text
maybe 5
```

**Show:** A clarifying question comes back instead of an entry.

**Voice-over:**
> "PINs and IDs are caught before anything is stored, and a typed PIN never reaches a model. And when Creditledger isn't sure, it asks. It never guesses with someone's money."

## 1:25 - 1:45 | Statement

**Send:**
```text
statement
```

**Show:** The reply with the expiring share link. Switch to tab 2 and scroll the PDF: income, expenses, and net cash flow per currency, active trading days, and the footer "Self-reported by trader, AI-structured."

**Voice-over:**
> "At month end, one word gives her a statement a lender can read: income, expenses, how consistently she trades. She owns it, and she shares it through a link that expires."

## 1:45 - 2:00 | Proof and close

**Screen:** Terminal running `make eval`, ending on the score line. Then the architecture diagram from the README, then the end card.

**Voice-over:**
> "Every prompt change is scored against a multilingual eval set, [UPDATE: accuracy from RESULTS.md] on real CAIMEx models. Creditledger: bookkeeping in the app traders already use, and a first step to credit."

**End card:** `creditledger-zw.pages.dev` · github.com/xeroxzen/creditledger

---

### Fallbacks

- If WhatsApp is slow, record the same messages in the `/demo` web chat. It runs the same pipeline.
- If the voice note fails on camera, cut to a pre-recorded take. Do not fake the reply.
