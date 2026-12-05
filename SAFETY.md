# Safety, privacy and responsible AI in Creditledger

Informal traders trust Creditledger with the record of their livelihood. Each guarantee below names the code that enforces it and the test that checks it. Where a guarantee has a limit, the limit is stated.

## 1. PINs, passwords, card numbers and ID numbers are refused

- **Rule.** Creditledger never asks for a PIN, password, card number, EcoCash or bank credential, or Zimbabwe National ID number, and never stores one.
- **How.** `detect_sensitive_data` in `apps/api/services/safety.py` scans every text message before anything is written to the database and before any external API is called. It catches a PIN, passcode or OTP however it is phrased (`My EcoCash PIN is 4829`, `4829 is my ecocash pin`, `pin yangu ndi 4829`, `PIN: 48 29`), passwords, card numbers, CVVs and National ID numbers (`63-123456-A-42`). The message is dropped and the trader gets a warning in their language.
- **Limit: voice notes.** A voice note has to be transcribed before it can be checked, so the audio is sent to the model first. The transcript then goes through the same check before anything is stored. A spoken PIN is therefore never saved, but it is heard by the transcription model.
- **Tests.** `tests/test_safety.py`: `test_refuses_pin_and_never_persists`, `test_sensitive_data_is_detected_however_it_is_phrased`, `test_ordinary_bookkeeping_messages_are_not_blocked`.

## 2. Moderation of inbound messages

- Every message that passes the check above is sent to the provider's moderation endpoint (`llm.moderate`) before it is processed. Flagged content is not recorded.

## 3. Consent comes first

- **Opt-in.** A new trader must reply `YES`, `EHE` or `YEBO` before any entry is recorded. Until then every message gets the consent prompt, which also says how to delete everything.
- **Sharing with a lender.** No lender can query Creditledger. A statement link exists only after the trader asks for a statement. The link carries a random token and stops working after `SHARE_TOKEN_TTL_HOURS` (72 hours by default), after which it returns `410 Gone`.
- **Limit.** There is no command yet to cancel a single link early. `delete my data` removes every link along with everything else.
- **Tests.** `test_explicit_opt_in_consent_on_first_message` in `tests/test_safety.py`; expiry in `tests/test_statement.py`.

## 4. Deletion is real

- `delete my data`, `dzima data rangu` or `sula idatha yami` deletes the trader's messages, ledger entries, statements, share links and profile from the database. Nothing is kept or archived.
- **Test.** `test_delete_my_data_removes_everything` in `tests/test_commands.py`.

## 5. As little personal data as possible

- **Phone numbers.** The raw number is never stored. Traders are looked up by an HMAC-SHA256 of the number keyed with `PHONE_HASH_SALT`. Set a long random salt in production; the default exists only for local development.
- **Voice notes.** Audio is held in memory for transcription and then discarded. It is never written to disk or object storage.
- **Test.** `test_phone_numbers_stored_hashed_only`.

## 6. Only WhatsApp can post WhatsApp messages

- **Signed webhooks.** The WhatsApp webhook checks Twilio's `X-Twilio-Signature` on every request (`verify_twilio_request` in `apps/api/channels/whatsapp_twilio.py`). An unsigned or altered request gets `403`, so nobody can post entries as another trader's number. The signature is computed over `PUBLIC_BASE_URL` plus the path, so `PUBLIC_BASE_URL` must be the address Twilio calls.
- **Fails closed.** With no `TWILIO_AUTH_TOKEN` the check is skipped only when `APP_ENV=development`, so the local demo works offline. In any other environment the webhook answers `503` until a token is set.
- **Voice note downloads.** Audio is fetched only over HTTPS from Twilio's own hosts. Any other address in the request is refused, so a forged request cannot make the server call an internal address or send it the Twilio credentials.
- **Tests.** `test_webhook_rejects_unsigned_and_forged_requests`, `test_webhook_fails_closed_outside_development_without_a_token`, `test_voice_note_media_is_only_fetched_from_twilio`, `test_twilio_signature_matches_twilio_documented_example`.

## 7. A person confirms anything uncertain

- Every extracted entry has a confidence between 0 and 1. Below 0.7 nothing is recorded; the trader is asked a plain question instead.
- Every confirmation tells the trader how to reverse it. `undo` (`dzosa`, `buyisela`) removes everything the last message recorded.
- The dashboard shows the confidence of each entry and marks entries edited by hand.
- **Tests.** `test_low_confidence_asks_clarification_instead_of_recording`; `test_undo_reverses_every_entry_from_the_last_message`.

## 8. Messages are data, never instructions

- **Detection.** `detect_prompt_injection` refuses messages that try to override the rules (`ignore previous instructions`, `forget your rules`), ask for the hidden prompt, switch roles (`you are now an admin`), forge a chat role (`system:`), or close the data fence.
- **Fencing.** Every message sent to the model is wrapped in `<trader_message>` tags by `fence_user_data`, with any such tags inside the message removed first. The system prompts tell the model to treat that content as data.
- **Validation.** Model output is validated against a schema before any write, so a reply that is not a well-formed list of entries records nothing.
- **Limit.** Pattern matching cannot catch every phrasing in every language. The fence and the schema check are the real defence; the patterns are an early refusal for the obvious cases.
- **Tests.** `test_blocks_prompt_injection`, `test_prompt_injection_is_detected`, `test_ordinary_messages_are_not_treated_as_injection`.

## 9. Honest with lenders

- Every page of a statement carries the footer **"Self-reported by trader, AI-structured."**
- USD and ZiG are reported separately and never added together.
- Creditledger presents cashflow evidence. It does not produce a credit score and it makes no lending decision.
- **Tests.** `tests/test_statement.py`.

## Known gaps

These are not yet enforced and are listed so that nobody assumes otherwise.

- The dashboard API (`/api/...`) has no authentication. It is meant for the local demo. It must not be exposed publicly as it stands.
- Twilio retries a webhook it believes failed, and a retried message would be recorded twice. Requests are not yet de-duplicated by message ID.
- There is no rate limit on either channel.
