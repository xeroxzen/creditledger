"""Extraction evals: text plus three voice-note pipelines, scored on evals/dataset.json.

Live:  LLM_PROVIDER=caimex CAIMEX_API_KEY=... uv run python -m evals.score --write-results
Mock:  uv run python -m evals.score   (labelled MOCK; never written to RESULTS.md)
"""

import argparse
import asyncio
import json
import statistics
import sys
import time
from collections import Counter
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from openai import APIError, APIStatusError

from config import get_settings
from llm import get_llm_provider
from llm.base import LLMProvider, LLMProviderError
from llm.caimex import CaimexProvider, CallUsage
from llm.mock import MockProvider
from schemas import ExtractionResult

EVALS_DIR = Path(__file__).parent
DATASET_PATH = EVALS_DIR / "dataset.json"
RESULTS_PATH = EVALS_DIR / "RESULTS.md"
AUDIO_DIR = EVALS_DIR / "audio"
TTS_DIR = AUDIO_DIR / "tts"
AUDIO_EXTS = {
    ".ogg": "audio/ogg",
    ".opus": "audio/ogg",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".webm": "audio/webm",
}
STT_LANGUAGES_LAB = "languages-lab-stt-large-1.3"
STT_GPT4O = "gpt-4o-transcribe"
CLARIFY_CONFIDENCE = 0.7


@dataclass
class CaseOutcome:
    case_id: str
    language: str
    ok: bool
    detail: str
    latency_ms: float | None
    expect_clarification: bool = False
    asked_clarification: bool = False
    audio_source: str = ""
    calls: list[CallUsage] = field(default_factory=list)


@dataclass
class PipelineReport:
    name: str
    models: str
    outcomes: list[CaseOutcome] = field(default_factory=list)
    blocked: str | None = None

    @property
    def passed(self) -> int:
        return sum(1 for o in self.outcomes if o.ok)

    @property
    def errors(self) -> int:
        return sum(1 for o in self.outcomes if o.latency_ms is None)

    @property
    def accuracy(self) -> float | None:
        return self.passed / len(self.outcomes) if self.outcomes else None

    def latency_ms(self, quantile: float) -> float | None:
        lat = sorted(o.latency_ms for o in self.outcomes if o.latency_ms is not None)
        if not lat:
            return None
        if quantile == 0.5:
            return statistics.median(lat)
        return lat[min(len(lat) - 1, int(quantile * len(lat)))]

    @property
    def served_models(self) -> Counter[str]:
        return Counter(c.model for o in self.outcomes for c in o.calls)


Runner = Callable[[dict[str, Any], bytes, str], Awaitable[tuple[ExtractionResult, str]]]


def asked_clarification(result: ExtractionResult) -> bool:
    return bool(
        result.clarifying_question
        or not result.transactions
        or any(tx.confidence < CLARIFY_CONFIDENCE for tx in result.transactions)
    )


def _tx_mismatch(exp: dict[str, Any], got: Any) -> str | None:
    if got.type != exp["type"]:
        return f"type: expected {exp['type']}, got {got.type}"
    if abs(float(got.amount) - float(exp["amount"])) > 0.01:
        return f"amount: expected {exp['amount']}, got {got.amount}"
    if got.currency != exp["currency"]:
        return f"currency: expected {exp['currency']}, got {got.currency}"
    e_item, g_item = exp["item"].lower(), got.item.lower()
    if e_item not in g_item and g_item not in e_item:
        return f"item: expected {exp['item']}, got {got.item}"
    if "quantity" in exp and (got.quantity is None or abs(got.quantity - exp["quantity"]) > 0.01):
        return f"quantity: expected {exp['quantity']}, got {got.quantity}"
    if "counterparty" in exp and (got.counterparty or "").lower() != exp["counterparty"].lower():
        return f"counterparty: expected {exp['counterparty']}, got {got.counterparty}"
    return None


def score_case(case: dict[str, Any], result: ExtractionResult) -> tuple[bool, str]:
    got_clarify = asked_clarification(result)
    if case["expect_clarification"]:
        if got_clarify:
            return True, "ok"
        return False, f"expected clarification, got {len(result.transactions)} confident txs"
    if got_clarify:
        return False, f"unexpected clarification: {result.clarifying_question!r}"

    expected = case["expected"]
    if len(result.transactions) != len(expected):
        return False, f"count: expected {len(expected)}, got {len(result.transactions)}"
    for exp, got in zip(expected, result.transactions, strict=True):
        mismatch = _tx_mismatch(exp, got)
        if mismatch:
            return False, mismatch
    return True, "ok"


def find_audio(
    case: dict[str, Any], mock: bool, real_only: bool = False
) -> tuple[bytes, str, str] | None:
    """Return (bytes, mime, source) with source "real" | "tts" | "mock"; None if no clip.

    With `real_only`, synthetic TTS clips are never used, so a voice score is not a blend
    of human recordings and machine speech.
    """
    if mock:
        # The mock cannot decode audio; it "hears" the tagged transcript instead.
        return f"VOICE:{case['message']}".encode(), "audio/ogg", "mock"
    sources = ((AUDIO_DIR, "real"),) if real_only else ((AUDIO_DIR, "real"), (TTS_DIR, "tts"))
    for directory, source in sources:
        for ext, mime in AUDIO_EXTS.items():
            path = directory / f"{case['id']}{ext}"
            if path.exists():
                return path.read_bytes(), mime, source
    return None


def _blocking_status(exc: BaseException) -> str | None:
    """Account-level refusals (401/402/403) mean the pipeline cannot be measured further.

    402 is an exhausted CAIMEx budget: counting those cases as model failures would be wrong.
    """
    cause: BaseException | None = exc
    for _ in range(3):
        if isinstance(cause, APIStatusError) and cause.status_code in (401, 402, 403):
            body = cause.body if isinstance(cause.body, dict) else {}
            reason = body.get("detail") or body.get("message") or cause.message
            return f"HTTP {cause.status_code}: {str(reason)[:140]}"
        if cause is None:
            break
        cause = cause.__cause__
    return None


async def _run_case(
    llm: LLMProvider, case: dict[str, Any], runner: Runner, clip: tuple[bytes, str, str]
) -> CaseOutcome | str:
    """Score one case; returns a blocking reason string if the pipeline is unavailable."""
    audio, mime, source = clip
    calls: list[CallUsage] = []
    if isinstance(llm, CaimexProvider):
        llm.on_usage = calls.append
    base: dict[str, Any] = {"case_id": case["id"], "language": case.get("language", "unknown")}
    base |= {"expect_clarification": bool(case["expect_clarification"]), "audio_source": source}
    t0 = time.perf_counter()
    try:
        result, note = await runner(case, audio, mime)
    except (LLMProviderError, APIError, ValueError) as exc:
        blocked = _blocking_status(exc)
        if blocked:
            return blocked
        detail = f"error: {type(exc).__name__}: {str(exc)[:160]}"
        return CaseOutcome(ok=False, detail=detail, latency_ms=None, calls=calls, **base)
    finally:
        if isinstance(llm, CaimexProvider):
            llm.on_usage = None
    latency = (time.perf_counter() - t0) * 1000
    ok, detail = score_case(case, result)
    if note and not ok:
        detail = f"{detail} | transcript: {note!r}"
    asked = asked_clarification(result)
    return CaseOutcome(
        ok=ok, detail=detail, latency_ms=latency, asked_clarification=asked, calls=calls, **base
    )


async def run_pipeline(
    llm: LLMProvider,
    report: PipelineReport,
    cases: list[dict[str, Any]],
    runner: Runner,
    needs_audio: bool,
    mock: bool,
    real_only: bool = False,
) -> None:
    for case in cases:
        clip = find_audio(case, mock, real_only) if needs_audio else (b"", "", "text")
        if clip is None:
            continue
        outcome = await _run_case(llm, case, runner, clip)
        if isinstance(outcome, str):
            report.blocked = outcome
            return
        report.outcomes.append(outcome)


def build_pipelines(llm: LLMProvider) -> list[tuple[PipelineReport, Runner, bool]]:
    settings = get_settings()

    async def text(case: dict[str, Any], _a: bytes, _m: str) -> tuple[ExtractionResult, str]:
        return await llm.extract(case["message"]), ""

    async def direct(_c: dict[str, Any], audio: bytes, mime: str) -> tuple[ExtractionResult, str]:
        return await llm.extract_audio_direct(audio, mime), ""

    def stt(model: str) -> Runner:
        async def run(_c: dict[str, Any], audio: bytes, mime: str) -> tuple[ExtractionResult, str]:
            transcript = await llm.transcribe(audio, mime, model=model)
            return await llm.extract(transcript), transcript

        return run

    extract_model = settings.caimex_extract_model
    return [
        (PipelineReport("text", extract_model), text, False),
        (PipelineReport("audio_direct", settings.caimex_audio_model), direct, True),
        (
            PipelineReport("stt_languages_lab", f"{STT_LANGUAGES_LAB} -> {extract_model}"),
            stt(STT_LANGUAGES_LAB),
            True,
        ),
        (
            PipelineReport("stt_gpt4o", f"{STT_GPT4O} -> {extract_model}"),
            stt(STT_GPT4O),
            True,
        ),
    ]


async def run_evals(args: argparse.Namespace) -> list[PipelineReport]:
    from evals.report import fetch_pricing, render_markdown

    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    if args.cases:
        cases = [c for c in cases if c["id"].startswith(args.cases)]
    llm = get_llm_provider()
    mock = isinstance(llm, MockProvider)
    if get_settings().llm_provider.lower() == "caimex" and mock:
        sys.exit(
            "LLM_PROVIDER=caimex but CAIMEX_API_KEY is empty; refusing to report mock as live."
        )
    if mock and args.write_results:
        sys.exit("Refusing to write RESULTS.md from the mock provider.")
    label = "MOCK (offline, not real model quality)" if mock else "LIVE CAIMEx"
    only = set(args.only.split(",")) if args.only else ({"text"} if args.no_audio else None)

    reports = []
    for report, runner, needs_audio in build_pipelines(llm):
        if only and report.name not in only:
            continue
        if mock:
            report.models = "MockProvider (regex stub)"
        print(f"[{label}] running {report.name} ({report.models}) ...", flush=True)
        await run_pipeline(llm, report, cases, runner, needs_audio, mock, args.real_audio_only)
        reports.append(report)

    served = {m for r in reports for m in r.served_models}
    prices = {} if mock or not served else fetch_pricing(served)
    md = render_markdown(reports, label, len(cases), prices, args.messages_per_month)
    print("\n" + md)
    target = args.out or (RESULTS_PATH if args.write_results else None)
    if target is not None:
        target.write_text(md, encoding="utf-8")
        print(f"wrote {target}")
    return reports


def main() -> None:
    parser = argparse.ArgumentParser(description="Score text and voice-note extraction pipelines.")
    parser.add_argument("--only", help="comma-separated pipeline names to run")
    parser.add_argument("--no-audio", action="store_true", help="text pipeline only")
    parser.add_argument(
        "--real-audio-only",
        action="store_true",
        help="voice pipelines score only human recordings in evals/audio/, never TTS clips",
    )
    parser.add_argument("--cases", help="only run case ids with this prefix, e.g. hard-")
    parser.add_argument("--write-results", action="store_true", help="write evals/RESULTS.md")
    parser.add_argument("--out", type=Path, help="write the markdown report to this path")
    parser.add_argument("--min-score", type=float, default=0.0, help="fail if text accuracy below")
    parser.add_argument(
        "--messages-per-month", type=int, default=130, help="assumed messages per trader per month"
    )
    args = parser.parse_args()
    reports = asyncio.run(run_evals(args))
    text = next((r for r in reports if r.name == "text"), None)
    if text and (text.accuracy or 0.0) < args.min_score:
        sys.exit(f"text accuracy {text.accuracy:.2f} below --min-score {args.min_score:.2f}")


if __name__ == "__main__":
    main()
