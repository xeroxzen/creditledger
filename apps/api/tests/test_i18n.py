import string
from pathlib import Path

import pytest

from i18n import LANGUAGES, catalog, t
from i18n.build_review import _quote


def _placeholders(template: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(template) if name}


@pytest.mark.parametrize("lang", ["sn", "nd"])
def test_every_language_has_every_key_with_the_same_placeholders(lang: str) -> None:
    en, other = catalog("en"), catalog(lang)
    assert list(other) == list(en)
    for key, template in en.items():
        assert other[key].strip(), f"{lang}:{key} is empty"
        assert _placeholders(other[key]) == _placeholders(template), f"{lang}:{key}"


def test_unknown_language_falls_back_to_english() -> None:
    assert t("today_header", "fr", count=2) == "Today (2 entries)"
    assert LANGUAGES == ("en", "sn", "nd")


@pytest.mark.parametrize("lang", ["sn", "nd"])
def test_review_file_lists_every_string(lang: str) -> None:
    review = (Path(__file__).parent.parent / "i18n" / "REVIEW.md").read_text(encoding="utf-8")
    for key, text in catalog(lang).items():
        assert _quote(text) in review, f"{lang}:{key} missing: uv run python -m i18n.build_review"
