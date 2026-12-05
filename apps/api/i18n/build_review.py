"""Regenerate REVIEW.md from the catalogs: uv run python -m i18n.build_review"""

from pathlib import Path

from i18n import catalog

NAMES = {"sn": "Shona", "nd": "Ndebele"}

HEADER = """# Shona and Ndebele strings for native-speaker review

Every string below was written without a native-speaker check and is marked
**UNVERIFIED**. Please read each one against the English, fix the wording in
`sn.json` / `nd.json`, then change its status here to `VERIFIED by <name>`.

Placeholders in `{braces}` are filled in by the code and must stay unchanged.
Product words traders are taught everywhere (`undo`, `statement`, `PIN`) are
kept in English on purpose.

Regenerate this file after editing the catalogs:
`cd apps/api && uv run python -m i18n.build_review` (it resets every status to
UNVERIFIED, so copy any VERIFIED marks across).
"""


def _quote(text: str) -> str:
    return "\n".join(f"> {line}" if line else ">" for line in text.split("\n"))


def render() -> str:
    en = catalog("en")
    parts = [HEADER]
    for key in en:
        parts.append(f"## `{key}`\n\nEnglish:\n\n{_quote(en[key])}\n")
        for lang, name in NAMES.items():
            parts.append(f"{name} (`{lang}`) - **UNVERIFIED**\n\n{_quote(catalog(lang)[key])}\n")
    return "\n".join(parts)


if __name__ == "__main__":
    (Path(__file__).parent / "REVIEW.md").write_text(render(), encoding="utf-8")
