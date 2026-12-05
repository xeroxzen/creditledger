# Handoff from feat/submission

These are changes outside my files that the submission docs depend on.

## Blocking for the demo

1. **creditledger.pages.dev is not our app.** Every path returns a 469-byte SPA titled `credit-card-tracker`. The in-progress `deploy-web.yml` deploys `--project-name creditledger`. If another account already owns `creditledger.pages.dev`, Cloudflare gives the project a suffixed subdomain (`creditledger-xxx.pages.dev`), so check the URL after the first deploy. Until it serves `apps/web/out`, the README live links and `docs/screenshots.ts` fail. If the name is taken, tell me the real URL and I will update README, devpost, video script, and screenshots.
2. **There is no `/statement` route in `apps/web`.** The brief asks for a `/statement` screenshot, and the README and video script link to it. Either add `apps/web/src/app/statement/page.tsx` (a rendered sample statement for the seeded trader), or tell me where the statement lives and I will repoint the links.
3. **Model IDs in `.env.example` and `apps/api/config.py` defaults are not in the verified `/v1/models` list:** `caimex/auto`, `google/gemini-2.5-flash`, `auto-stt` (also the hard-coded `"auto-stt"` fallback in `apps/api/llm/caimex.py:65`). The README documents the verified IDs a working `.env` uses:
   - `CAIMEX_EXTRACT_MODEL=gemini-3.6-flash`
   - `CAIMEX_AUDIO_MODEL=gemini-3.6-flash`
   - `CAIMEX_STT_MODEL=languages-lab-stt-large-1.3`
   - `CAIMEX_FALLBACK_MODELS=gemini-3.5-flash-lite,qwen3-omni-30b-a3b-instruct`

## Accuracy

4. **SAFETY.md overstates the PIN gate for voice notes.** It says that when a PIN is detected, "no external LLM API is called". For voice notes, `services/ledger.py` sends the audio to CAIMEx first (`extract_audio`) and checks the transcript afterwards. Either reword SAFETY.md ("for voice notes, the transcript is checked before anything is stored") or reorder the pipeline: transcribe, run the local gate, then extract. The README and devpost already use the accurate wording.
5. **The moderation block reply is English only** (`services/ledger.py`, the `mod.flagged` branch), while every other reply is localized.
6. **The project is still named Bhuku in places:** the `@bhuku/web` package, Postgres user and database, the `bhuku-api` health name, the FastAPI title, and SAFETY.md. The submission docs say Creditledger throughout.

## Needed from Agent 1

7. **`apps/api/evals/RESULTS.md`** fills the `[UPDATE]` placeholders in `submission/devpost.md` (evaluation table), `submission/video-script.md` (1:45), and `submission/pitch.md` (Q4, cost per trader). Q4 needs measured tokens or cost per message, not just accuracy.
