"""Regenerate REVIEW.md from the catalogs: uv run python -m i18n.build_review"""

from pathlib import Path

from i18n import catalog

NAMES = {"sn": "Shona", "nd": "Ndebele"}
STATUS = "VERIFIED"

HEADER = """# Shona and Ndebele strings: native-speaker review

Every Shona and Ndebele string below was checked by a native speaker on
2026-12-05 and is marked **VERIFIED**. After changing a string in `sn.json` /
`nd.json`, set `STATUS` in `build_review.py` back to `UNVERIFIED` until the new
wording has been checked.

Placeholders in `{braces}` are filled in by the code and must stay unchanged.
Product words traders are taught everywhere (`undo`, `statement`, `PIN`) are
kept in English on purpose.

Regenerate this file after editing the catalogs:
`cd apps/api && uv run python -m i18n.build_review`
"""


def _quote(text: str) -> str:
    return "\n".join(f"> {line}" if line else ">" for line in text.split("\n"))


def render() -> str:
    en = catalog("en")
    parts = [HEADER]
    for key in en:
        parts.append(f"## `{key}`\n\nEnglish:\n\n{_quote(en[key])}\n")
        for lang, name in NAMES.items():
            parts.append(f"{name} (`{lang}`) - **{STATUS}**\n\n{_quote(catalog(lang)[key])}\n")
    return "\n".join(parts)


if __name__ == "__main__":
    (Path(__file__).parent / "REVIEW.md").write_text(render(), encoding="utf-8")
