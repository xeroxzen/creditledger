# Handoff from feat/web-polish

Changes needed outside `apps/web/src/**`. None of these block the web branch; the UI already
handles their absence.

## API (`apps/api`)

1. **Return the model and latency on every chat reply.** Add two optional fields to
   `WebChatResponse` in `channels/webchat.py` (both the text and `/voice` endpoints):
   - `model: str | None` — the model ID that produced the reply, e.g. `gemini-3.6-flash`.
     `None` for the mock provider.
   - `latency_ms: int | None` — server-side time spent in the LLM calls for this message.

   The demo badge reads these when present ("Model: gemini-3.6-flash via CAIMEx · 1.2s").
   Without them it shows "Via CAIMEx · 1.2s" using the browser round trip, and never guesses a
   model name.

2. **Accept browser recordings on `/channels/webchat/voice`.** The mic button now uploads real
   audio from `MediaRecorder`: `audio/webm;codecs=opus` (Chrome, Firefox) or `audio/mp4`
   (Safari), with the matching file extension. The mock provider accepts these (verified). The
   CAIMEx path should be checked with a real recording; convert to a supported format first if
   the audio models reject WebM.

3. **Model ID defaults in `config.py` are not on the verified list.** `caimex_extract_model`
   defaults to `caimex/auto` and `caimex_audio_model` to `google/gemini-2.5-flash`. Verified IDs
   are `gemini-3.6-flash`, `gemini-3.5-flash-lite`, `qwen3-omni-30b-a3b-instruct`,
   `languages-lab-stt-large-1.3`, `gpt-4o-transcribe`. Confirm the deployed env overrides them.

## Web config (`apps/web/next.config.ts`, owned by another branch)

4. **Static export.** The committed config still has `output: "standalone"`. All pages on this
   branch are static and client-fetched; `pnpm build` succeeds with
   `output: "export"`, `images: { unoptimized: true }`, `trailingSlash: true` (verified locally,
   config not committed). The navbar already handles trailing-slash paths.

## Docs

5. **Routes moved.** `/` is now the landing page. The trader dashboard moved to `/ledger`. New
   `/statement` page. README lines that call `http://localhost:3000` the dashboard should point to
   `/ledger`.

6. **ESLint should ignore `out/`.** After a static export build, `eslint .` lints the exported
   bundles and fails (13 errors). Add `"out/**"` to the ignores in `apps/web/eslint.config.mjs`.
