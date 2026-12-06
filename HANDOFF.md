# Handoff from feat/submission

These are changes outside my files that the submission docs depend on.

## Blocking for the demo

1. **Live site is creditledger-zw.pages.dev** (`creditledger.pages.dev` belongs to someone else). README, video script, and `docs/screenshots.ts` point there. `/`, `/demo`, and `/statement` all serve, and the API answers with CORS for the Pages origin. Production holds the seeded demo trader, and the web pages now open on it even after newer traders message the service. Screenshots are in `submission/screenshots/`.
2. ~~No `/statement` route~~ Added in this branch (`apps/web/src/app/statement/`). It works out the figures in the browser from the trader's transactions, using the same 30-day window as the PDF, and the Download PDF button calls the existing statement endpoint.
3. ~~Model IDs in `.env.example` and `apps/api/config.py` defaults are not in the verified `/v1/models` list.~~ Done in fix/model-ids: defaults are now `gemini-3.6-flash` (extract and audio), `languages-lab-stt-large-1.3` (STT) and `gemini-3.5-flash-lite` (fallback). Original note: `caimex/auto`, `google/gemini-2.5-flash`, `auto-stt` (also the hard-coded `"auto-stt"` fallback in `apps/api/llm/caimex.py:65`). The README documents the verified IDs a working `.env` uses:
   - `CAIMEX_EXTRACT_MODEL=gemini-3.6-flash`
   - `CAIMEX_AUDIO_MODEL=gemini-3.6-flash`
   - `CAIMEX_STT_MODEL=languages-lab-stt-large-1.3`
   - `CAIMEX_FALLBACK_MODELS=gemini-3.5-flash-lite,qwen3-omni-30b-a3b-instruct`

## Accuracy

4. ~~SAFETY.md overstates the PIN gate for voice notes.~~ SAFETY.md reworded in feat/messaging (section 1). Original note: It says that when a PIN is detected, "no external LLM API is called". For voice notes, `services/ledger.py` sends the audio to CAIMEx first (`extract_audio`) and checks the transcript afterwards. Either reword SAFETY.md ("for voice notes, the transcript is checked before anything is stored") or reorder the pipeline: transcribe, run the local gate, then extract. The README and devpost already use the accurate wording.
5. ~~The moderation block reply is English only~~ Done in fix/localize-moderation: it now uses the verified `moderation_blocked` string. Original note: (`services/ledger.py`, the `mod.flagged` branch), while every other reply is localized.
6. **Done: project renamed to Creditledger** in chore/rename-creditledger: package `@creditledger/web`, Postgres defaults, health name, FastAPI title, loggers and docs now say Creditledger. Production keeps the database as `bhuku`/`bhuku`: Coolify now sets `POSTGRES_USER` and `POSTGRES_DB` explicitly (they were empty, which briefly took production down on 2026-12-05 when the default changed), and `docker-compose.prod.yml` now refuses to deploy without them.

## Needed from Agent 1

7. ~~`apps/api/evals/RESULTS.md`~~ Done in feat/eval-results (text only; voice notes still need recorded clips in `apps/api/evals/audio/`). Original note: it fills the `[UPDATE]` placeholders in `submission/devpost.md` (evaluation table), `submission/video-script.md` (1:45), and `submission/pitch.md` (Q4, cost per trader). Q4 needs measured tokens or cost per message, not just accuracy.

# Handoff from feat/deploy

Changes needed outside this branch's ownership.

## Web agent

- No server-only features found. `/` and `/demo` are both `"use client"` and fetch from `NEXT_PUBLIC_API_URL`; `demo/layout.tsx` only exports static `metadata`, which works with `output: "export"`. Static export builds cleanly. Keep it that way: no route handlers (`app/**/route.ts`), `cookies()`/`headers()`, server actions, middleware, or dynamic routes without `generateStaticParams`.
- `apps/web/Dockerfile` runs `pnpm --filter @creditledger/web start`. `next start` does not work with `output: "export"`, so the `start` script now serves `out/` with `pnpm dlx serve@14` (fetched at container start). Simpler long-term: make the web Dockerfile copy `apps/web/out` into an nginx/caddy image, or drop the `web` service from `docker-compose.yml` now that Pages hosts the web app.

## API agent

- ~~Unverified model ID defaults~~ Done in fix/model-ids. Original note: `apps/api/config.py` defaults use model IDs that are not in the verified list: `caimex/auto`, `google/gemini-2.5-flash`, `auto-stt` (also the fallback in `llm/caimex.py:65`). Prod is unaffected because `docker-compose.prod.yml` sets verified IDs, but local `.env`/`.env.example` and the defaults should be changed to `gemini-3.6-flash`, `qwen3-omni-30b-a3b-instruct`, `gpt-4o-transcribe` (or `languages-lab-stt-large-1.3`), fallback `gemini-3.5-flash-lite`.
- Add `apps/api/.dockerignore` with `.venv`, `__pycache__`, `.pytest_cache`, `.ruff_cache`, `.env`. The API build context is `apps/api`, so the root `.dockerignore` does not apply and a local `.venv` (and `.env`) gets copied into the image. The Dockerfile now puts the venv at `/opt/venv` so the copy no longer breaks startup, but it still bloats the context and can leak a local `.env`.
- **Blocking the live demo:** every message returns 500 on the deployed API with `LLM_PROVIDER=caimex`. `llm/caimex.py` `moderate()` re-raises `PermissionDeniedError: 403 - 'omni-moderation-latest' is not available on the free tier`, and `services/ledger.py` does not catch it. Either fail open (log it and treat the message as not flagged) or put the moderation call behind a setting. Adding CAIMEx credits also fixes it.
- **Fixed in PR #29 (fix/caimex-json-object).** Previously blocking the live demo after credits were added: every webchat message returns 500 in prod. I reproduced it directly against CAIMEx on 2026-12-05:
  - `gemini-3.6-flash` and `gemini-3.5-flash-lite` return 400 for any `response_format: {"type": "json_schema", ...}`, even a two-field schema, with `strict` true or false.
  - `response_format: {"type": "json_object"}` works on both.
  - Because of the 400, CAIMEx falls back through `CAIMEX_FALLBACK_MODELS` to `qwen3-omni-30b-a3b-instruct`. That model ignores the schema and replies in prose, so `json.loads` in `CaimexProvider.complete()` (`llm/caimex.py:110`) raises `JSONDecodeError`.
  - Fix: in `complete()`, send `{"type": "json_object"}` and put the JSON schema in the system prompt. `ExtractionResult.model_validate` already validates the shape. Also catch `JSONDecodeError` and raise or retry instead of returning a 500, and remove `qwen3-omni-30b-a3b-instruct` from the text fallback chain. Once this is merged, redeploy Coolify app `creditledger-api` and the demo should work.

# Handoff from feat/web-polish

- **Routes:** `/` is now the landing page; the dashboard moved to `/ledger`. `docs/screenshots.ts` (`path: "/"`, `name: "home"`) now captures the landing page; add `/ledger` if the dashboard shot is wanted. README line 109 can list `/ledger`.
- **API: return `model` and `latency_ms` on `WebChatResponse`** (text and `/voice`). The demo badge shows "Model: gemini-3.6-flash via CAIMEx · 1.2s" when they are present; until then it shows "Via CAIMEx · 1.2s" timed in the browser and never guesses a model name.
- **API: `/channels/webchat/voice` now receives real browser recordings**, `audio/webm;codecs=opus` (Chrome, Firefox) or `audio/mp4` (Safari). Verified with the mock provider only. Check the CAIMEx path with a WebM clip; the API image has ffmpeg if conversion is needed.
- **ESLint should ignore `out/`.** After a static export build, `eslint .` lints the exported bundles and fails. Add `"out/**"` to the ignores in `apps/web/eslint.config.mjs`.

# Handoff from feat/messaging

Changes this branch needs in files it does not own. None block the demo.

## apps/api/services/ledger.py

1. **Use the catalogs for the last hard-coded strings.** The keys already exist in
   `apps/api/i18n/{en,sn,nd}.json`:
   - `_format_confirmation` -> `t("recorded", lang, entries=joined)`
   - the moderation notice -> `t("moderation_blocked", trader_language)` (today it is
     English-only, and `detected_lang` is available at that point)
   - the clarification fallback -> `t("clarify_general", lang)`
2. **Opt-in overwrites the chosen language.** On opt-in, `trader.language = detected_lang`.
   "EHE" and "YEBO" detect as `en`, so a trader who chose Shona (or wrote their first
   message in Shona) is switched to English on opt-in. Suggest
   `trader.language = message_language(text, detected_lang) or trader.language`.
3. **Make `_delete_all_trader_data` public** (`delete_all_trader_data`).
   `channels/flow.py` imports the private name so there is one delete path.
4. The `delete` branches in `_process_incoming_message_inner` are no longer reached from
   either channel (`channels/flow.py` handles delete with a YES step first). They can go.
5. The voice path calls `llm.extract_audio` before the PIN gate can run on the
   transcript. Unavoidable for audio-direct, but if STT-first is acceptable the gate could
   run on the transcript before extraction.

## apps/api/llm/mock.py

- `_clarify_text` duplicates `clarify_general` / `clarify_no_amount` from the catalogs;
  switch to `t(...)` so the strings exist once.

## apps/api/models.py (optional, post-hackathon)

- Pending delete confirmations and rate-limit counters live in process memory (the API
  runs one uvicorn process). With several workers they need a table or Redis.
- A `language_locked` flag would let `language sn` stick even when the trader later
  types English; today detection follows each message, as before.

## apps/web

- `delete my data` now answers with a confirmation prompt; the demo needs a second
  message `YES` to delete.
- ESLint `out/` ignore: same issue as noted under feat/web-polish above.

# Handoff from feat/ai-quality

Live results: `apps/api/evals/RESULTS.md`. Text 51/51 on `gemini-3.6-flash` with prompt v2;
`audio_direct` (the default) is the best voice pipeline in both full runs.

## Blocking for the demo

1. **The CAIMEx budget is exhausted (HTTP 402 on every call, 2026-12-05 ~21:50 UTC).** The
   deployed app replies with the "budget exhausted" message until credits are added.
2. **Redeploy `creditledger-api` after merging** to ship prompt v2 and audio normalisation.

## submission/ (feat/submission)

3. The docs quote #38's run (prompt v1, n=30): `devpost.md` line 38 "28/30 (93%)" and
   `pitch.md` line 23 "about $0.003 per logged message ... 1,376 prompt and 518 completion
   tokens". With v2 on 51 cases: text 51/51, $0.0032 per message (1,943 prompt, 454
   completion tokens), about $0.41 per trader per month at 130 messages. Voice: audio_direct
   88.9% on synthetic clips (84.4% in the earlier full run); say "synthetic" if quoted.

## apps/api/tests

4. Coverage for new code:
   - `llm.audio.to_wav_16k_mono` on `evals/audio/tts/eval-01.ogg`: mono, 16000 Hz, 16-bit;
     garbage raises `AudioNormalisationError`; `normalise_for_model` returns the original
     bytes on failure.
   - `caimex_audio_pipeline="stt"` transcribes then extracts and never sends `input_audio`;
     an invalid value raises `ValueError`.
   - `transcribe(..., model=...)` passes the override through.
   - an empty model reply raises `LLMProviderError` (it used to read as "no transactions").

## Demo / web

5. **Safari voice notes (`audio/mp4`).** `llm/audio.py` pipes audio through ffmpeg stdin.
   WebM/Opus and OGG decode from a pipe; MP4/M4A often do not. On failure the original bytes
   are sent with a logged warning. Check one Safari recording against the live API.
6. **Real voice notes.** Record a few Shona/Ndebele/English notes as
   `apps/api/evals/audio/<case-id>.ogg` and rerun the eval with `--write-results`.
