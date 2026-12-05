"""User-facing strings for every channel, in English (en), Shona (sn) and Ndebele (nd).

Strings live in ``{lang}.json``. Placeholders use ``str.format`` names, e.g. ``{count}``.
English is the fallback for an unknown language code.
"""

import json
from functools import cache
from pathlib import Path

LANGUAGES = ("en", "sn", "nd")
DEFAULT_LANGUAGE = "en"

_DIR = Path(__file__).parent


@cache
def catalog(lang: str) -> dict[str, str]:
    assert lang in LANGUAGES, f"unknown language {lang!r}"
    with (_DIR / f"{lang}.json").open(encoding="utf-8") as fh:
        data = json.load(fh)
    assert isinstance(data, dict), f"{lang}.json must hold an object"
    return data


def t(key: str, lang: str = DEFAULT_LANGUAGE, **values: object) -> str:
    """The string ``key`` in ``lang``, with ``values`` filled in."""
    strings = catalog(lang if lang in LANGUAGES else DEFAULT_LANGUAGE)
    template = strings[key]
    return template.format(**values) if values else template
