# Eval results

Generated 2026-12-05 20:53 UTC by `evals/score.py --no-audio --write-results`.
Extract model `gemini-3.6-flash`, fallback `gemini-3.5-flash-lite`, prompt `extract_transactions_v1`. One run, n=30. Text only: voice notes are not in this run.

| Metric | Result |
| :--- | :--- |
| Text accuracy, all cases | 28/30 (93.3%) |
| Text accuracy, cases with a transaction | 25/27 (92.6%) |
| Clarification precision | 100.0% (model asked 3 times) |
| Clarification recall | 100.0% (3 ambiguous cases) |
| Latency per message, median | 3611 ms |
| Latency per message, p90 | 4518 ms |

## By language

| Language | Passed |
| :--- | :--- |
| code-switched | 3/4 |
| english | 14/15 |
| ndebele | 4/4 |
| shona | 7/7 |

## Tokens and cost

- Prompt tokens: 41268 (1376 per message)
- Completion tokens, reasoning included: 15530 (518 per message)
- Served models: `gemini-3.6-flash` x30
- Cost for this run: $0.0892, $0.002973 per message, at CAIMEx `/v1/models` list prices
- Per trader per month: $0.3865, assuming 130 logged messages a month (an assumption, not a measurement)
- Moderation (`omni-moderation-latest`) is listed at $0 and is excluded. Commands such as `undo` and `today` make no extraction call.

## Failures

- `eval-08` (code-switched): item mismatch: expected stock, got goods
- `eval-12` (english): item mismatch: expected hair braiding, got braided hair
