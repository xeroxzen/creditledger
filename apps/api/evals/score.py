import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from llm import get_llm_provider
from prompts import load_prompt
from schemas import ExtractionResult
from services.safety import fence_user_data

DATASET_PATH = Path(__file__).parent / "dataset.json"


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


async def run_evals(min_score: float = 0.0) -> float:
    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    llm = get_llm_provider()
    system_prompt = load_prompt("extract_transactions", "v1")
    schema = ExtractionResult.model_json_schema()

    passed = 0
    failures: list[str] = []

    for case in cases:
        raw = await llm.complete(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": fence_user_data(case["message"])},
            ],
            json_schema=schema,
        )
        parsed = ExtractionResult.model_validate(raw)
        ok, detail = _score_case(case, parsed)
        if ok:
            passed += 1
        else:
            failures.append(f"  [FAIL] {case['id']} ({case['message']!r}): {detail}")

    total = len(cases)
    score = passed / total if total else 0.0
    print(f"Bhuku Extraction Eval: {passed}/{total} passed ({score * 100:.1f}%)")
    if failures:
        print("\nFailures:")
        print("\n".join(failures))

    if score < min_score:
        print(f"\nScore {score:.2f} is below required threshold {min_score:.2f}")
        sys.exit(1)
    return score


def main() -> None:
    parser = argparse.ArgumentParser(description="Score Bhuku multilingual transaction extraction.")
    parser.add_argument("--min-score", type=float, default=0.0, help="Fail if accuracy < min-score")
    args = parser.parse_args()
    asyncio.run(run_evals(min_score=args.min_score))


if __name__ == "__main__":
    main()
