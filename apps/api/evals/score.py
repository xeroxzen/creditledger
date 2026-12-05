import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any

from llm import get_llm_provider
from schemas import ExtractionResult

DATASET_PATH = Path(__file__).parent / "dataset.json"
AUDIO_DIR = Path(__file__).parent / "audio"


def _score_case(case: dict[str, Any], result: ExtractionResult) -> tuple[bool, str]:
    expect_clarify = bool(case["expect_clarification"])
    got_clarify = bool(
        result.clarifying_question
        or not result.transactions
        or any(tx.confidence < 0.7 for tx in result.transactions)
    )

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


async def run_evals(min_score: float = 0.0, compare_audio: bool = True) -> float:
    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    llm = get_llm_provider()
    total = len(cases)

    # 1. Text extraction benchmark
    text_passed = 0
    text_latencies: list[float] = []
    text_failures: list[str] = []

    for case in cases:
        t0 = time.perf_counter()
        parsed = await llm.extract(case["message"])
        text_latencies.append((time.perf_counter() - t0) * 1000)
        ok, detail = _score_case(case, parsed)
        if ok:
            text_passed += 1
        else:
            text_failures.append(f"  [FAIL] {case['id']} ({case['message']!r}): {detail}")

    text_score = text_passed / total if total else 0.0
    avg_text_ms = sum(text_latencies) / len(text_latencies) if text_latencies else 0.0

    # 2. Audio-direct vs STT -> extract comparison
    direct_passed = 0
    direct_latencies: list[float] = []
    direct_fallbacks = 0
    stt_passed = 0
    stt_latencies: list[float] = []
    real_audio_count = 0

    if compare_audio:
        for case in cases:
            audio_bytes, mime, is_real = _load_audio_for_case(case)
            if is_real:
                real_audio_count += 1

            # Path A: Audio-direct (CAIMEX_AUDIO_MODEL -> JSON, with fallback tracking)
            t0 = time.perf_counter()
            audio_res = await llm.extract_audio(audio_bytes, content_type=mime)
            direct_latencies.append((time.perf_counter() - t0) * 1000)
            if audio_res.path_used == "stt_fallback":
                direct_fallbacks += 1
            ok_d, _ = _score_case(case, audio_res.extraction)
            if ok_d:
                direct_passed += 1

            # Path B: STT (languages-lab-stt-large-1.3) -> Text extract
            t1 = time.perf_counter()
            transcript = await llm.transcribe(audio_bytes, content_type=mime)
            stt_extraction = await llm.extract(transcript)
            stt_latencies.append((time.perf_counter() - t1) * 1000)
            ok_s, _ = _score_case(case, stt_extraction)
            if ok_s:
                stt_passed += 1

    direct_score = direct_passed / total if total else 0.0
    stt_score = stt_passed / total if total else 0.0
    avg_direct_ms = sum(direct_latencies) / len(direct_latencies) if direct_latencies else 0.0
    avg_stt_ms = sum(stt_latencies) / len(stt_latencies) if stt_latencies else 0.0

    print("=== Creditledger Multilingual Extraction Eval ===")
    print(f"Provider: {type(llm).__name__} | Cases: {total} | Real audio files: {real_audio_count}")
    print("")
    print(f"{'Pipeline':<24} {'Passed':<10} {'Accuracy':<10} {'Avg Latency':<14} {'Notes'}")
    print("-" * 74)
    print(
        f"{'Text -> extract':<24} {text_passed}/{total:<8} {text_score * 100:>6.1f}%    {avg_text_ms:>7.2f} ms"
    )
    if compare_audio:
        print(
            f"{'Audio-direct':<24} {direct_passed}/{total:<8} {direct_score * 100:>6.1f}%    "
            f"{avg_direct_ms:>7.2f} ms     fallbacks={direct_fallbacks}"
        )
        print(
            f"{'STT -> extract':<24} {stt_passed}/{total:<8} {stt_score * 100:>6.1f}%    "
            f"{avg_stt_ms:>7.2f} ms"
        )

    if text_failures:
        print("\nText Extraction Failures:")
        print("\n".join(text_failures))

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
    args = parser.parse_args()
    asyncio.run(run_evals(min_score=args.min_score, compare_audio=not args.no_audio))


if __name__ == "__main__":
    main()
