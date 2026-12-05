import argparse
import asyncio
import json
import statistics
import sys
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from config import get_settings
from llm import get_llm_provider
from llm.base import LLMProvider, LLMProviderError
from llm.caimex import CaimexProvider, CallUsage
from schemas import ExtractionResult

DATASET_PATH = Path(__file__).parent / "dataset.json"
AUDIO_DIR = Path(__file__).parent / "audio"
RESULTS_PATH = Path(__file__).parent / "RESULTS.md"
CLARIFY_CONFIDENCE = 0.7


@dataclass
class CaseOutcome:
    case_id: str
    language: str
    expect_clarification: bool
    asked_clarification: bool
    passed: bool
    detail: str
    latency_ms: float
    prompt_tokens: int = 0
    completion_tokens: int = 0
    models: tuple[str, ...] = ()


def _asked_clarification(result: ExtractionResult) -> bool:
    return bool(
        result.clarifying_question
        or not result.transactions
        or any(tx.confidence < CLARIFY_CONFIDENCE for tx in result.transactions)
    )


def _score_case(case: dict[str, Any], result: ExtractionResult) -> tuple[bool, str]:
    expect_clarify = bool(case["expect_clarification"])
    got_clarify = _asked_clarification(result)

    if expect_clarify:
        if got_clarify:
            return True, "correctly asked clarifying question"
        return False, f"expected clarification, got {len(result.transactions)} high-conf txs"

    if got_clarify:
        return False, f"unexpected clarification: {result.clarifying_question}"

    expected = case["expected"]
    if len(result.transactions) != len(expected):
        return False, f"count mismatch: expected {len(expected)}, got {len(result.transactions)}"

    for exp, got in zip(expected, result.transactions, strict=True):
        if got.type != exp["type"]:
            return False, f"type mismatch: expected {exp['type']}, got {got.type}"
        if abs(float(got.amount) - float(exp["amount"])) > 0.01:
            return False, f"amount mismatch: expected {exp['amount']}, got {got.amount}"
        if got.currency != exp["currency"]:
            return False, f"currency mismatch: expected {exp['currency']}, got {got.currency}"
        if (
            exp["item"].lower() not in got.item.lower()
            and got.item.lower() not in exp["item"].lower()
        ):
            return False, f"item mismatch: expected {exp['item']}, got {got.item}"
        if (
            "counterparty" in exp
            and (got.counterparty or "").lower() != exp["counterparty"].lower()
        ):
            return (
                False,
                f"counterparty mismatch: expected {exp['counterparty']}, got {got.counterparty}",
            )

    return True, "ok"


def _load_audio_for_case(case: dict[str, Any]) -> tuple[bytes, str, bool]:
    """Load real recorded audio fixture if present under evals/audio/<id>.{ogg,wav,mp3}; else synthetic bytes."""
    for ext, mime in (("ogg", "audio/ogg"), ("wav", "audio/wav"), ("mp3", "audio/mpeg")):
        path = AUDIO_DIR / f"{case['id']}.{ext}"
        if path.exists():
            return path.read_bytes(), mime, True
    return f"VOICE:{case['message']}".encode(), "audio/ogg", False


async def _run_text_case(llm: LLMProvider, case: dict[str, Any]) -> CaseOutcome:
    calls: list[CallUsage] = []
    if isinstance(llm, CaimexProvider):
        llm.on_usage = calls.append
    t0 = time.perf_counter()
    try:
        parsed = await llm.extract(case["message"])
    except LLMProviderError as exc:
        # A provider failure is a failed case, not a crashed run: the report must count it.
        ok, detail, asked = False, f"provider error: {exc}", False
    else:
        ok, detail = _score_case(case, parsed)
        asked = _asked_clarification(parsed)
    latency_ms = (time.perf_counter() - t0) * 1000
    if isinstance(llm, CaimexProvider):
        llm.on_usage = None
    return CaseOutcome(
        case_id=case["id"],
        language=case.get("language", "unknown"),
        expect_clarification=bool(case["expect_clarification"]),
        asked_clarification=asked,
        passed=ok,
        detail=detail,
        latency_ms=latency_ms,
        prompt_tokens=sum(c.prompt_tokens for c in calls),
        completion_tokens=sum(c.completion_tokens for c in calls),
        models=tuple(c.model for c in calls),
    )


def _ratio(num: int, den: int) -> float | None:
    return num / den if den else None


def summarize(outcomes: list[CaseOutcome]) -> dict[str, Any]:
    assert outcomes, "no eval outcomes to summarize"
    latencies = sorted(o.latency_ms for o in outcomes)
    asked = [o for o in outcomes if o.asked_clarification]
    expected = [o for o in outcomes if o.expect_clarification]
    true_pos = sum(1 for o in asked if o.expect_clarification)
    extract_cases = [o for o in outcomes if not o.expect_clarification]
    by_language: dict[str, list[CaseOutcome]] = defaultdict(list)
    for o in outcomes:
        by_language[o.language].append(o)
    models: dict[str, int] = defaultdict(int)
    for o in outcomes:
        for m in o.models:
            models[m] += 1
    return {
        "cases": len(outcomes),
        "passed": sum(o.passed for o in outcomes),
        "extract_cases": len(extract_cases),
        "extract_passed": sum(o.passed for o in extract_cases),
        "clarify_expected": len(expected),
        "clarify_asked": len(asked),
        "clarify_precision": _ratio(true_pos, len(asked)),
        "clarify_recall": _ratio(true_pos, len(expected)),
        "latency_median_ms": statistics.median(latencies),
        "latency_p90_ms": latencies[min(len(latencies) - 1, int(0.9 * len(latencies)))],
        "by_language": {
            lang: (sum(o.passed for o in items), len(items))
            for lang, items in sorted(by_language.items())
        },
        "prompt_tokens": sum(o.prompt_tokens for o in outcomes),
        "completion_tokens": sum(o.completion_tokens for o in outcomes),
        "served_models": dict(models),
    }


def fetch_pricing(model_ids: set[str]) -> dict[str, tuple[float, float]]:
    """USD per token (input, output) from CAIMEx /v1/models for the models that served calls."""
    settings = get_settings()
    response = httpx.get(
        f"{settings.caimex_base_url.rstrip('/')}/models",
        headers={"Authorization": f"Bearer {settings.caimex_api_key}"},
        timeout=30.0,
    )
    response.raise_for_status()
    prices: dict[str, tuple[float, float]] = {}
    for model in response.json().get("data", []):
        pricing = model.get("pricing") or {}
        if model.get("id") in model_ids and "prompt" in pricing and "completion" in pricing:
            prices[model["id"]] = (float(pricing["prompt"]), float(pricing["completion"]))
    return prices


def cost_usd(outcomes: list[CaseOutcome], prices: dict[str, tuple[float, float]]) -> float | None:
    """Total cost, or None if any call was served by a model without a known price."""
    total = 0.0
    for o in outcomes:
        if not o.models:
            continue
        # Token counts are summed per case; a case is priced at its last served model.
        price = prices.get(o.models[-1])
        if price is None:
            return None
        total += o.prompt_tokens * price[0] + o.completion_tokens * price[1]
    return total


async def run_audio(llm: LLMProvider, cases: list[dict[str, Any]]) -> list[str]:
    """Audio-direct vs STT -> extract, as table rows. Synthetic bytes are used when no recording exists."""
    total = len(cases)
    direct_passed = stt_passed = direct_fallbacks = real_audio_count = 0
    direct_latencies: list[float] = []
    stt_latencies: list[float] = []
    for case in cases:
        audio_bytes, mime, is_real = _load_audio_for_case(case)
        real_audio_count += int(is_real)

        # Path A: Audio-direct (CAIMEX_AUDIO_MODEL -> JSON, with fallback tracking)
        t0 = time.perf_counter()
        audio_res = await llm.extract_audio(audio_bytes, content_type=mime)
        direct_latencies.append((time.perf_counter() - t0) * 1000)
        direct_fallbacks += int(audio_res.path_used == "stt_fallback")
        direct_passed += int(_score_case(case, audio_res.extraction)[0])

        # Path B: STT (CAIMEX_STT_MODEL) -> Text extract
        t1 = time.perf_counter()
        transcript = await llm.transcribe(audio_bytes, content_type=mime)
        stt_extraction = await llm.extract(transcript)
        stt_latencies.append((time.perf_counter() - t1) * 1000)
        stt_passed += int(_score_case(case, stt_extraction)[0])

    return [
        f"Real audio files: {real_audio_count}/{total}",
        f"{'Audio-direct':<24} {direct_passed}/{total:<8} {statistics.median(direct_latencies):>8.0f} ms median"
        f"   fallbacks={direct_fallbacks}",
        f"{'STT -> extract':<24} {stt_passed}/{total:<8} {statistics.median(stt_latencies):>8.0f} ms median",
    ]


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def print_summary(provider: str, summary: dict[str, Any], outcomes: list[CaseOutcome]) -> None:
    print("=== Creditledger Multilingual Extraction Eval ===")
    print(f"Provider: {provider} | Cases: {summary['cases']}")
    print(f"Text accuracy, all cases:     {summary['passed']}/{summary['cases']}")
    print(f"Text accuracy, extraction:    {summary['extract_passed']}/{summary['extract_cases']}")
    print(
        f"Clarification precision:      {_pct(summary['clarify_precision'])} "
        f"(asked {summary['clarify_asked']}), recall {_pct(summary['clarify_recall'])} "
        f"(expected {summary['clarify_expected']})"
    )
    print(
        f"Latency per message:          median {summary['latency_median_ms']:.0f} ms, "
        f"p90 {summary['latency_p90_ms']:.0f} ms"
    )
    for lang, (passed, n) in summary["by_language"].items():
        print(f"  {lang:<14} {passed}/{n}")
    print(f"Tokens: prompt {summary['prompt_tokens']}, completion {summary['completion_tokens']}")
    print(f"Served models: {summary['served_models']}")
    failures = [o for o in outcomes if not o.passed]
    if failures:
        print("\nText Extraction Failures:")
        for o in failures:
            print(f"  [FAIL] {o.case_id} ({o.language}): {o.detail}")


def render_results(
    summary: dict[str, Any],
    outcomes: list[CaseOutcome],
    cost: float | None,
    messages_per_month: int,
) -> str:
    settings = get_settings()
    n = summary["cases"]
    lines = [
        "# Eval results",
        "",
        f"Generated {datetime.now(UTC):%Y-%m-%d %H:%M} UTC by `evals/score.py --no-audio --write-results`.",
        f"Extract model `{settings.caimex_extract_model}`, fallback `{settings.caimex_fallback_models or 'none'}`, "
        f"prompt `extract_transactions_v1`. One run, n={n}. Text only: voice notes are not in this run.",
        "",
        "| Metric | Result |",
        "| :--- | :--- |",
        f"| Text accuracy, all cases | {summary['passed']}/{n} ({_pct(summary['passed'] / n)}) |",
        f"| Text accuracy, cases with a transaction | {summary['extract_passed']}/{summary['extract_cases']} "
        f"({_pct(_ratio(summary['extract_passed'], summary['extract_cases']))}) |",
        f"| Clarification precision | {_pct(summary['clarify_precision'])} "
        f"(model asked {summary['clarify_asked']} times) |",
        f"| Clarification recall | {_pct(summary['clarify_recall'])} "
        f"({summary['clarify_expected']} ambiguous cases) |",
        f"| Latency per message, median | {summary['latency_median_ms']:.0f} ms |",
        f"| Latency per message, p90 | {summary['latency_p90_ms']:.0f} ms |",
        "",
        "## By language",
        "",
        "| Language | Passed |",
        "| :--- | :--- |",
    ]
    lines += [f"| {lang} | {p}/{c} |" for lang, (p, c) in summary["by_language"].items()]
    lines += ["", "## Tokens and cost", ""]
    lines += _cost_lines(summary, cost, messages_per_month)
    lines += ["", "## Failures", ""]
    failures = [o for o in outcomes if not o.passed]
    lines += [f"- `{o.case_id}` ({o.language}): {o.detail}" for o in failures] or ["None."]
    return "\n".join(lines) + "\n"


def _cost_lines(summary: dict[str, Any], cost: float | None, messages_per_month: int) -> list[str]:
    n = summary["cases"]
    lines = [
        f"- Prompt tokens: {summary['prompt_tokens']} ({summary['prompt_tokens'] / n:.0f} per message)",
        f"- Completion tokens, reasoning included: {summary['completion_tokens']} "
        f"({summary['completion_tokens'] / n:.0f} per message)",
        f"- Served models: {', '.join(f'`{m}` x{c}' for m, c in summary['served_models'].items()) or 'none'}",
    ]
    if cost is None:
        return [*lines, "- Cost: not computed (a served model has no published price)."]
    per_message = cost / n
    return [
        *lines,
        f"- Cost for this run: ${cost:.4f}, ${per_message:.6f} per message, at CAIMEx `/v1/models` list prices",
        f"- Per trader per month: ${per_message * messages_per_month:.4f}, assuming {messages_per_month} "
        "logged messages a month (an assumption, not a measurement)",
        "- Moderation (`omni-moderation-latest`) is listed at $0 and is excluded. Commands such as "
        "`undo` and `today` make no extraction call.",
    ]


async def run_evals(
    min_score: float = 0.0,
    compare_audio: bool = True,
    write_results: bool = False,
    messages_per_month: int = 130,
) -> float:
    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    llm = get_llm_provider()
    outcomes = [await _run_text_case(llm, case) for case in cases]
    summary = summarize(outcomes)
    print_summary(type(llm).__name__, summary, outcomes)

    if compare_audio:
        print(
            "\n".join(
                [
                    "",
                    "Audio (synthetic bytes unless evals/audio/ has recordings):",
                    *await run_audio(llm, cases),
                ]
            )
        )

    if write_results:
        if not isinstance(llm, CaimexProvider):
            print("\nRefusing to write RESULTS.md from a non-CAIMEx provider.")
            sys.exit(1)
        prices = fetch_pricing(set(summary["served_models"]))
        cost = cost_usd(outcomes, prices)
        RESULTS_PATH.write_text(
            render_results(summary, outcomes, cost, messages_per_month), encoding="utf-8"
        )
        print(f"\nWrote {RESULTS_PATH}")

    text_score = summary["passed"] / summary["cases"]
    if text_score < min_score:
        print(f"\nScore {text_score:.2f} is below required threshold {min_score:.2f}")
        sys.exit(1)
    return text_score


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Score Creditledger multilingual extraction and compare audio-direct vs STT->extract."
    )
    parser.add_argument("--min-score", type=float, default=0.0, help="Fail if accuracy < min-score")
    parser.add_argument(
        "--no-audio", action="store_true", help="Skip audio-direct vs STT comparison"
    )
    parser.add_argument(
        "--write-results", action="store_true", help="Write evals/RESULTS.md (CAIMEx provider only)"
    )
    parser.add_argument(
        "--messages-per-month",
        type=int,
        default=130,
        help="Assumed logged messages per trader per month, for the cost estimate",
    )
    args = parser.parse_args()
    asyncio.run(
        run_evals(
            min_score=args.min_score,
            compare_audio=not args.no_audio,
            write_results=args.write_results,
            messages_per_month=args.messages_per_month,
        )
    )


if __name__ == "__main__":
    main()
