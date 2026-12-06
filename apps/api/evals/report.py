"""Markdown report for evals/score.py: accuracy, latency, clarification, languages, cost."""

from datetime import UTC, datetime

import httpx

from config import get_settings
from evals.score import PipelineReport

MAX_FAILURE_EXAMPLES = 8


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


def pipeline_cost(r: PipelineReport, prices: dict[str, tuple[float, float]]) -> float | None:
    """Chat-token cost of the run, or None if any served model has no published price."""
    total = 0.0
    for call in (c for o in r.outcomes for c in o.calls):
        price = prices.get(call.model)
        if price is None:
            return None
        total += call.prompt_tokens * price[0] + call.completion_tokens * price[1]
    return total


def _pct(num: int, den: int) -> str:
    return f"{num / den * 100:.1f}%" if den else "n/a"


def _ms(value: float | None) -> str:
    return f"{value:.0f} ms" if value is not None else "-"


def _summary_row(r: PipelineReport, prices: dict[str, tuple[float, float]]) -> str:
    if r.blocked and not r.outcomes:
        return f"| {r.name} | `{r.models}` | - | - | - | - | - | BLOCKED: {r.blocked} |"
    if not r.outcomes:
        return f"| {r.name} | `{r.models}` | 0 | - | - | - | - | no audio clips found |"
    n = len(r.outcomes)
    cost = pipeline_cost(r, prices) if prices else None
    per_msg = f"${cost / n:.5f}" if cost is not None else "n/a"
    sources = ",".join(sorted({o.audio_source for o in r.outcomes}))
    served = ", ".join(f"{m} x{c}" for m, c in r.served_models.most_common()) or "n/a"
    return (
        f"| {r.name} | `{r.models}` | {r.passed}/{n} ({_pct(r.passed, n)}) "
        f"| {_ms(r.latency_ms(0.5))} | {_ms(r.latency_ms(0.9))} | {per_msg} | {r.errors} "
        f"| inputs={sources}; served by: {served}"
        + (f"; STOPPED after {n} cases, {r.blocked}" if r.blocked else "")
        + " |"
    )


def _clarification_lines(r: PipelineReport) -> list[str]:
    asked = [o for o in r.outcomes if o.asked_clarification]
    expected = [o for o in r.outcomes if o.expect_clarification]
    true_pos = sum(1 for o in asked if o.expect_clarification)
    return [
        f"- Clarification precision: {_pct(true_pos, len(asked))} (asked {len(asked)} times)",
        f"- Clarification recall: {_pct(true_pos, len(expected))} "
        f"({len(expected)} cases need a question)",
    ]


def _language_table(reports: list[PipelineReport]) -> list[str]:
    scored = [r for r in reports if r.outcomes]
    langs = sorted({o.language for r in scored for o in r.outcomes})
    lines = [
        "| Language | " + " | ".join(r.name for r in scored) + " |",
        "|---|" + "---|" * len(scored),
    ]
    for lang in langs:
        cells = []
        for r in scored:
            group = [o for o in r.outcomes if o.language == lang]
            cells.append(f"{sum(o.ok for o in group)}/{len(group)}" if group else "-")
        lines.append(f"| {lang} | " + " | ".join(cells) + " |")
    return lines


def _cost_lines(
    text: PipelineReport | None, prices: dict[str, tuple[float, float]], per_month: int
) -> list[str]:
    if text is None or not text.outcomes:
        return ["Not measured (text pipeline not run)."]
    n = len(text.outcomes)
    prompt = sum(c.prompt_tokens for o in text.outcomes for c in o.calls)
    completion = sum(c.completion_tokens for o in text.outcomes for c in o.calls)
    lines = [
        f"- Text tokens per message: {prompt / n:.0f} prompt, {completion / n:.0f} completion "
        "(reasoning included)",
    ]
    cost = pipeline_cost(text, prices) if prices else None
    if cost is None:
        return [*lines, "- Cost: not computed (a served model has no published price)."]
    return [
        *lines,
        f"- Text cost: ${cost / n:.6f} per message at CAIMEx `/v1/models` list prices",
        f"- Per trader per month: ${cost / n * per_month:.4f}, assuming {per_month} logged "
        "messages a month (an assumption, not a measurement)",
        "- Audio pipeline cost per message in the table above counts chat tokens only; STT is "
        "billed per audio minute and is not included.",
    ]


def _failure_lines(reports: list[PipelineReport]) -> list[str]:
    lines: list[str] = []
    for r in reports:
        fails = [o for o in r.outcomes if not o.ok][:MAX_FAILURE_EXAMPLES]
        if fails:
            lines += ["", f"### {r.name}", ""]
            lines += [f"- `{o.case_id}` ({o.language}): {o.detail}" for o in fails]
    return lines or ["", "None."]


def pick_audio_winner(reports: list[PipelineReport]) -> PipelineReport | None:
    candidates = [r for r in reports if r.name != "text" and r.blocked is None and r.outcomes]
    if not candidates:
        return None
    return max(candidates, key=lambda r: (r.accuracy or 0.0, -(r.latency_ms(0.5) or float("inf"))))


def render_markdown(
    reports: list[PipelineReport],
    label: str,
    total: int,
    prices: dict[str, tuple[float, float]],
    per_month: int,
) -> str:
    from llm.caimex import EXTRACT_PROMPT_VERSION

    settings = get_settings()
    winner = None if label.startswith("MOCK") else pick_audio_winner(reports)
    text = next((r for r in reports if r.name == "text"), None)
    lines = [
        f"# Extraction eval results ({label})",
        "",
        f"- Run: {datetime.now(UTC):%Y-%m-%d %H:%M} UTC, one run",
        f"- Base URL `{settings.caimex_base_url}`, fallback "
        f"`{settings.caimex_fallback_models or 'none'}`",
        f"- Dataset: {total} cases (`evals/dataset.json`); prompt "
        f"`extract_transactions_{EXTRACT_PROMPT_VERSION}`",
        "",
        "| Pipeline | Models | Passed | p50 | p90 | Cost/msg | Errors | Notes |",
        "|---|---|---|---|---|---|---|---|",
        *[_summary_row(r, prices) for r in reports],
        "",
        "Errors (timeouts, invalid JSON) count as failures. Latency is over completed calls.",
        "",
        "## Audio pipeline winner",
        "",
        (
            f"`{winner.name}`"
            if winner
            else "None (mock run, or no audio pipeline produced live results)."
        ),
        "",
        "## Text: clarification",
        "",
        *(_clarification_lines(text) if text and text.outcomes else ["Not run."]),
        "",
        "## By language",
        "",
        *_language_table(reports),
        "",
        "## Tokens and cost",
        "",
        *_cost_lines(text, prices, per_month),
        "",
        "## Failure examples",
        *_failure_lines(reports),
    ]
    return "\n".join(lines) + "\n"
