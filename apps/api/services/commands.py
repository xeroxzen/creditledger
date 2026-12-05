import re
import time
from decimal import Decimal

from i18n import LANGUAGES, t

COMMAND_ALIASES: dict[str, set[str]] = {
    "undo": {"undo", "dzosa", "buyisela", "cancel last"},
    "today": {"today", "nhasi", "lamuhla"},
    "week": {"week", "vhiki", "iviki", "weekly"},
    "statement": {"statement", "gwaro", "isitatimende", "pdf", "monthly statement"},
    "delete": {"delete my data", "dzima data rangu", "sula idatha yami", "delete data"},
    "help": {"help", "rubatsiro", "usizo", "menu", "?"},
    "opt_in": {"yes", "ehe", "yebo", "agree", "start", "ok"},
}

# Confirming a permanent delete takes an unambiguous yes; "ok" or "start" are not enough.
CONFIRM_WORDS = frozenset({"yes", "ehe", "yebo"})
DECLINE_WORDS = frozenset({"no", "cancel", "aiwa", "kwete", "hatshi", "cha"})

LANGUAGE_KEYWORDS = frozenset({"language", "lang", "mutauro", "ulimi"})
LANGUAGE_NAMES: dict[str, str] = {
    "en": "en",
    "english": "en",
    "chirungu": "en",
    "isingisi": "en",
    "sn": "sn",
    "shona": "sn",
    "chishona": "sn",
    "isishona": "sn",
    "nd": "nd",
    "ndebele": "nd",
    "isindebele": "nd",
    "chindebele": "nd",
}

# Words that show a message was written in English. Words every trader is told to use
# whatever their language ("undo", "statement", "pdf", "ok") are left out on purpose.
ENGLISH_WORDS = frozenset(
    "today week weekly help sold sell sale bought buy paid pay received borrowed lent "
    "gave got my the and for from with to of is was it delete data please".split()
)


def message_language(text: str, detected: str) -> str | None:
    """The language this message was clearly written in, or None when it gives no sign.

    `detected` is the Shona/Ndebele detector's answer, which falls back to "en" when it
    finds nothing. A bare amount or "undo" is not evidence of English, so the trader's
    stored language should be kept for those.
    """
    if detected in ("sn", "nd"):
        return detected
    tokens = set(re.findall(r"[a-z]+", text.lower()))
    return "en" if tokens & ENGLISH_WORDS else None


def _normalise(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text.strip().lower())
    # Traders type commands with quotes, capitals and trailing punctuation ("Undo!", "today?").
    return cleaned.strip("'\"“”‘’ ").rstrip("!?.,").strip()


def parse_command(text: str) -> str | None:
    if text.strip() == "?":
        return "help"
    cleaned = _normalise(text)
    for cmd, aliases in COMMAND_ALIASES.items():
        if cleaned in aliases:
            return cmd
    return None


def parse_language_command(text: str) -> str | None:
    """For "language sn" and friends: the chosen code, "" when the code is missing or
    unknown (so the caller can show usage), or None when this is not a language command."""
    words = _normalise(text).split(" ")
    if not words or words[0] not in LANGUAGE_KEYWORDS:
        return None
    if len(words) != 2:
        return "" if len(words) == 1 else None
    return LANGUAGE_NAMES.get(words[1], "")


def is_confirmation(text: str) -> bool:
    return _normalise(text) in CONFIRM_WORDS


def is_decline(text: str) -> bool:
    return _normalise(text) in DECLINE_WORDS


class PendingConfirmations:
    """Keys waiting on a yes, each for at most ``ttl_seconds``.

    Kept in process memory: the API runs as a single uvicorn process, and losing a
    pending delete on restart only means the trader is asked again.
    """

    def __init__(self, ttl_seconds: float, max_keys: int = 10_000) -> None:
        assert ttl_seconds > 0 and max_keys > 0
        self._ttl = ttl_seconds
        self._max_keys = max_keys
        self._expiry: dict[str, float] = {}

    def add(self, key: str, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        if len(self._expiry) >= self._max_keys:
            self._expiry = {k: exp for k, exp in self._expiry.items() if exp > now}
        if len(self._expiry) >= self._max_keys:
            # Still full of live entries: drop the one closest to expiring.
            del self._expiry[min(self._expiry, key=self._expiry.__getitem__)]
        self._expiry[key] = now + self._ttl

    def pop(self, key: str, now: float | None = None) -> bool:
        """True if ``key`` was pending and has not expired. Either way it is no longer pending."""
        now = time.monotonic() if now is None else now
        expiry = self._expiry.pop(key, None)
        return expiry is not None and expiry > now

    def clear(self) -> None:
        self._expiry.clear()


DELETE_CONFIRM_SECONDS = 5 * 60
pending_deletions = PendingConfirmations(DELETE_CONFIRM_SECONDS)


def consent_prompt(lang: str = "en") -> str:
    return t("consent_prompt", lang)


def help_message(lang: str = "en") -> str:
    return t("help", lang)


def format_money(amount: Decimal | float, currency: str) -> str:
    val = float(amount)
    sign = "-" if val < 0 else ""
    if currency == "ZiG":
        return f"{sign}ZiG {abs(val):,.2f}"
    return f"{sign}${abs(val):,.2f}"


def opted_in_message(lang: str = "en") -> str:
    return t("opted_in", lang)


# Transaction types as the trader reads them. English keeps the ledger's own words.
TX_TYPE_WORDS: dict[str, dict[str, str]] = {
    "sn": {
        "sale": "kutengesa",
        "purchase": "kutenga",
        "expense": "kubhadhara",
        "loan_in": "kukwereta",
        "loan_out": "kukweretesa",
    },
    "nd": {
        "sale": "ukuthengisa",
        "purchase": "ukuthenga",
        "expense": "ukubhadala",
        "loan_in": "ukuboleka",
        "loan_out": "ukubolekisa",
    },
}


def tx_type_word(lang: str, tx_type: str) -> str:
    return TX_TYPE_WORDS.get(lang, {}).get(tx_type, tx_type)


def confirmation_message(lang: str, entries: list[tuple[str, str, Decimal | float, str]]) -> str:
    """Confirm what was just recorded. Each entry is (type, item, amount, currency)."""
    joined = "; ".join(
        f"{tx_type_word(lang, tx_type)}, {item}, {format_money(amount, currency)}"
        for tx_type, item, amount, currency in entries
    )
    return _pick(
        lang,
        f"Recorded: {joined} ✅. Reply 'undo' to fix",
        f"Zvanyorwa: {joined} ✅. Pindura 'undo' kana 'dzosa' kuti ugadzire.",
        f"Kubhaliwe: {joined} ✅. Phendula 'undo' kumbe 'buyisela' ukulungisa.",
    )


def undo_message(lang: str, entries: list[str]) -> str:
    return t("undo_done", lang, entries="; ".join(entries))


def nothing_to_undo_message(lang: str = "en") -> str:
    return t("undo_nothing", lang)


def cashflow_lines(lang: str, totals: dict[str, tuple[Decimal, Decimal]]) -> list[str]:
    """One line per currency. USD always shows; ZiG shows only when it was used.

    USD and ZiG are never added together: there is no single honest exchange rate.
    """
    lines = []
    for currency in ("USD", "ZiG"):
        income, outflow = totals.get(currency, (Decimal("0.00"), Decimal("0.00")))
        if currency == "USD" or income or outflow:
            lines.append(
                t(
                    "cashflow_line",
                    lang,
                    currency=currency,
                    money_in=format_money(income, currency),
                    money_out=format_money(outflow, currency),
                    net=format_money(income - outflow, currency),
                )
            )
    return lines


def today_message(lang: str, entry_count: int, totals: dict[str, tuple[Decimal, Decimal]]) -> str:
    if entry_count == 0:
        return t("today_empty", lang)
    return "\n".join([t("today_header", lang, count=entry_count), *cashflow_lines(lang, totals)])


def weekly_header(lang: str = "en") -> str:
    return t("weekly_header", lang)


def statement_message(
    lang: str,
    totals: dict[str, tuple[Decimal, Decimal]],
    active_days: int,
    share_link: str,
    ttl_hours: int,
) -> str:
    return "\n".join(
        [
            t("statement_header", lang),
            *cashflow_lines(lang, totals),
            t("statement_days", lang, days=active_days),
            t("statement_link", lang, hours=ttl_hours, link=share_link),
            "",
            t("scam_footer", lang),
        ]
    )


def delete_confirm_message(lang: str = "en") -> str:
    return t("delete_confirm", lang)


def delete_demo_disabled_message(lang: str = "en") -> str:
    return t("delete_demo_disabled", lang)


def delete_cancelled_message(lang: str = "en") -> str:
    return t("delete_cancelled", lang)


def deleted_message(lang: str = "en") -> str:
    return t("deleted", lang)


def language_set_message(lang: str) -> str:
    assert lang in LANGUAGES
    return t("language_set", lang)


def language_usage_message(lang: str = "en") -> str:
    return t("language_usage", lang)


def rate_limited_message(lang: str = "en") -> str:
    return t("rate_limited", lang)


def processing_error_message(lang: str = "en") -> str:
    return t("processing_error", lang)
