# Extraction eval results (LIVE CAIMEx)

- Run: 2026-12-05 21:50 UTC, one run
- Base URL `https://api.caimex.ai/v1`, fallback `gemini-3.5-flash-lite`
- Dataset: 51 cases (`evals/dataset.json`); prompt `extract_transactions_v2`

| Pipeline | Models | Passed | p50 | p90 | Cost/msg | Errors | Notes |
|---|---|---|---|---|---|---|---|
| text | `gemini-3.6-flash` | 51/51 (100.0%) | 3331 ms | 3915 ms | $0.00316 | 0 | inputs=text; served by: gemini-3.6-flash x51 |
| audio_direct | `gemini-3.6-flash` | 40/45 (88.9%) | 4589 ms | 6358 ms | $0.00355 | 0 | inputs=tts; served by: gemini-3.6-flash x45 |
| stt_languages_lab | `languages-lab-stt-large-1.3 -> gemini-3.6-flash` | 22/45 (48.9%) | 4790 ms | 11758 ms | $0.00381 | 9 | inputs=tts; served by: gemini-3.6-flash x36 |
| stt_gpt4o | `gpt-4o-transcribe -> gemini-3.6-flash` | 0/45 (0.0%) | - | - | $0.00000 | 45 | inputs=tts; served by: n/a |

Errors (timeouts, invalid JSON) count as failures. Latency is over completed calls.

## Audio pipeline winner

`audio_direct`

## Text: clarification

- Clarification precision: 100.0% (asked 8 times)
- Clarification recall: 100.0% (8 cases need a question)

## By language

| Language | text | audio_direct | stt_languages_lab | stt_gpt4o |
|---|---|---|---|---|
| code-switched | 6/6 | 6/6 | 2/6 | 0/6 |
| english | 26/26 | 22/23 | 13/23 | 0/23 |
| ndebele | 7/7 | 3/6 | 3/6 | 0/6 |
| shona | 12/12 | 9/10 | 4/10 | 0/10 |

## Tokens and cost

- Text tokens per message: 1943 prompt, 454 completion (reasoning included)
- Text cost: $0.003161 per message at CAIMEx `/v1/models` list prices
- Per trader per month: $0.4109, assuming 130 logged messages a month (an assumption, not a measurement)
- Audio pipeline cost per message in the table above counts chat tokens only; STT is billed per audio minute and is not included.

## Failure examples

### audio_direct

- `eval-07` (ndebele): item: expected tomatoes, got dresses
- `eval-15` (english): unexpected clarification: 'Did you sell or buy the pegs for $10?'
- `eval-22` (ndebele): type: expected sale, got purchase
- `hard-12` (ndebele): type: expected purchase, got sale
- `hard-14` (shona): type: expected loan_in, got sale

### stt_languages_lab

- `eval-03` (english): counterparty: expected Mbare, got bhear | transcript: 'Boss stock $30 from bhear'
- `eval-05` (shona): type: expected expense, got sale | transcript: 'Ndabhadharwa kombi $2'
- `eval-06` (english): currency: expected ZiG, got USD | transcript: 'Pay table vizegi $120'
- `eval-08` (code-switched): unexpected clarification: 'Kanti uNgitsan Dzvipala uthengile, ubhadale chikwereti, kumbe uthelekele i-$40?' | transcript: 'Ngitsan Dzvipala $40 from Bulawayo.'
- `eval-10` (code-switched): unexpected clarification: 'Maita basa. Mungatsanangurawo zvakanaka kuti makatenga kana kutengesa muriwo, uye C6 dollars inorevei?' | transcript: 'Ndatunji sohanai ane C6 dollars and muriwo 5 dollars.'
- `eval-14` (shona): counterparty: expected Mbare, got None | transcript: 'Ndatenga shuka $14 kumber'
- `eval-15` (english): unexpected clarification: 'Mabhadhara Dziso $10 yezvinhu zvekutengesa (stock), chikwereti, kana imwe expense?' | transcript: 'Pay dziso $10'
- `eval-16` (english): unexpected clarification: 'Hello! Did you buy or sell plastic bags? Please specify the amount and currency.' | transcript: 'Boss, plastic bags, CG here?'

### stt_gpt4o

- `eval-01` (shona): error: LLMQuotaExhaustedError: Error code: 402 - Budget limit reached (too many concurrent requests)
- `eval-02` (shona): error: LLMQuotaExhaustedError: Error code: 402 - Budget limit reached (too many concurrent requests)
- `eval-03` (english): error: LLMQuotaExhaustedError: Error code: 402 - Budget limit reached (too many concurrent requests)
- `eval-04` (english): error: LLMQuotaExhaustedError: Error code: 402 - Budget limit reached (too many concurrent requests)
- `eval-05` (shona): error: LLMQuotaExhaustedError: Error code: 402 - Budget limit reached (too many concurrent requests)
- `eval-06` (english): error: LLMQuotaExhaustedError: Error code: 402 - Budget limit reached (too many concurrent requests)
- `eval-07` (ndebele): error: LLMQuotaExhaustedError: Error code: 402 - Budget limit reached (too many concurrent requests)
- `eval-08` (code-switched): error: LLMQuotaExhaustedError: Error code: 402 - Budget limit reached (too many concurrent requests)

## Notes (hand-written; regenerating this file replaces them)

**The two STT rows above are not valid measurements.** The CAIMEx account hit its budget
limit (HTTP 402) partway through `stt_languages_lab`: its 9 errors and all 45 `stt_gpt4o`
errors are billing refusals, not model failures. The eval now stops a pipeline at the first
402 and marks it BLOCKED instead of counting failures. The `text` and `audio_direct` rows
completed before the limit with no errors.

The last clean measurement of all four pipelines (2026-12-05, same prompt v2, same 45
synthetic clips, before this branch was rebased onto #38) was:

| Pipeline | Accuracy | p50 |
|---|---|---|
| text, gemini-3.6-flash | 100% (51/51) | 3647 ms |
| audio_direct, gemini-3.6-flash | 84.4% (38/45) | 4760 ms |
| gpt-4o-transcribe -> extract | 73.3% (33/45) | 6213 ms |
| languages-lab-stt-large-1.3 -> extract | 60.0% (27/45) | 5532 ms |

Both runs agree: **`audio_direct` is the most accurate and fastest voice pipeline**, and it is
the default (`CAIMEX_AUDIO_PIPELINE=audio_direct`).

**The audio inputs are synthetic.** No real WhatsApp recordings exist yet. All audio cases
are macOS `say` clips in an English voice (`evals/audio/tts/`), so Shona and Ndebele are
badly pronounced. Use the audio numbers to compare pipelines, not as real-world accuracy. The
English voice probably favours `gpt-4o-transcribe`, so the STT fallback stays
`languages-lab-stt-large-1.3` until real recordings are tested. Real files at
`evals/audio/<case-id>.ogg` replace the TTS clips automatically.

**Prompt history (text, live):** `extract_transactions_v1` scored 88.9% (40/45) on
`caimex/auto` (deepseek-v4-flash) and 28/30 on `gemini-3.6-flash` (#38). `v2` scores 100%
on both models. No expected output was changed to make a case pass. The 6 `holdout-*` cases
were written after v2 and never used for tuning; 6 cases are a sanity check, not proof.

**Cost:** v2 costs more per message than v1 (about 1,940 vs 1,380 prompt tokens), because
it carries the labelling rules: $0.0032 vs about $0.003 per text message.

**Reproduce:** `cd apps/api && LLM_PROVIDER=caimex CAIMEX_API_KEY=... uv run python -m evals.score --write-results`
(about 20 minutes; about $0.70 of chat tokens plus STT audio minutes).
