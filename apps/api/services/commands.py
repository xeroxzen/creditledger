import re
from decimal import Decimal

COMMAND_ALIASES: dict[str, set[str]] = {
    "undo": {"undo", "dzosa", "buyisela", "cancel last"},
    "today": {"today", "nhasi", "lamuhla"},
    "week": {"week", "vhiki", "iviki", "weekly"},
    "statement": {"statement", "gwaro", "isitatimende", "pdf", "monthly statement"},
    "delete": {"delete my data", "dzima data rangu", "sula idatha yami", "delete data"},
    "help": {"help", "rubatsiro", "usizo", "menu", "?"},
    "opt_in": {"yes", "ehe", "yebo", "agree", "start", "ok"},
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


def parse_command(text: str) -> str | None:
    cleaned = re.sub(r"\s+", " ", text.strip().lower())
    if cleaned == "?":
        return "help"
    # Traders type commands with quotes, capitals and trailing punctuation ("Undo!", "today?").
    cleaned = cleaned.strip("'\"“”‘’ ").rstrip("!?.,").strip()
    for cmd, aliases in COMMAND_ALIASES.items():
        if cleaned in aliases:
            return cmd
    return None


def consent_prompt(lang: str = "en") -> str:
    if lang == "sn":
        return (
            "Mauya kuCreditledger! Tinokubatsira kunyora bhuku rebhizimusi rako kubva kumameseji ako. "
            "Hatimbofa takakumbira PIN kana ID yako, uye unogona kudzima data rako chero nguva nekunyora 'dzima data rangu'. "
            "Pindura 'EHE' kuti utange."
        )
    if lang == "nd":
        return (
            "Siyakwamukela kuCreditledger! Sikusiza ukubhala ibhuku lebhizimusi lakho ngemilayezo yakho. "
            "Asisoze sicele i-PIN kumbe i-ID yakho, njalo ungasula idatha yakho nganoma yisiphi isikhathi ngokubhala 'sula idatha yami'. "
            "Phendula ngokuthi 'YEBO' ukuze uqale."
        )
    return (
        "Welcome to Creditledger! We turn your daily sales & expense messages into a clear business ledger "
        "and monthly statement you control. We NEVER ask for PINs or IDs, and you can erase everything "
        "anytime by replying 'delete my data'. Reply 'YES' (or 'EHE' / 'YEBO') to opt in."
    )


def help_message(lang: str = "en") -> str:
    if lang == "sn":
        return (
            "Creditledger Rubatsiro:\n"
            "- Tumira kutengesa/kutenga: 'ndatengesa madomasi $12'\n"
            "- 'dzosa' / 'undo': bvisa rekodhi yekupedzisira\n"
            "- 'nhasi' / 'today': pfupiso yanhasi\n"
            "- 'vhiki' / 'week': pfupiso yevhiki nezano\n"
            "- 'gwaro' / 'statement': gadzira monthly PDF statement\n"
            "- 'dzima data rangu': bvisa data rako rese"
        )
    if lang == "nd":
        return (
            "Creditledger Usizo:\n"
            "- Thumela okuthengisile/okuthengile: 'ngithengise itamatisi $12'\n"
            "- 'buyisela' / 'undo': susa okubhalwe ekugcineni\n"
            "- 'lamuhla' / 'today': isifinyezo salamuhla\n"
            "- 'iviki' / 'week': isifinyezo seviki lezeluleko\n"
            "- 'isitatimende' / 'statement': yakha i-PDF statement yenyanga\n"
            "- 'sula idatha yami': susa yonke idatha yakho"
        )
    return (
        "Creditledger Help:\n"
        "- Log entries naturally: 'ndatengesa madomasi $12' or 'bought stock $30 from Mbare'\n"
        "- 'undo' (dzosa / buyisela): remove your last recorded entry\n"
        "- 'today' (nhasi / lamuhla): today's summary\n"
        "- 'week' (vhiki / iviki): 7-day summary + 3 insights\n"
        "- 'statement' (gwaro / isitatimende): generate a monthly PDF & expiring share link\n"
        "- 'delete my data' (dzima data rangu / sula idatha yami): permanently delete your data"
    )


def _pick(lang: str, en: str, sn: str, nd: str) -> str:
    return {"sn": sn, "nd": nd}.get(lang, en)


def format_money(amount: Decimal | float, currency: str) -> str:
    val = float(amount)
    sign = "-" if val < 0 else ""
    if currency == "ZiG":
        return f"{sign}ZiG {abs(val):,.2f}"
    return f"{sign}${abs(val):,.2f}"


def opted_in_message(lang: str = "en") -> str:
    return _pick(
        lang,
        "Thank you! You are opted in to Creditledger ✅. Send your first sale or expense, "
        "e.g. 'sold tomatoes $12', or type 'help'.",
        "Tatenda! Wapinda muCreditledger ✅. Tumira chawatengesa kana chawashandisa, "
        "semuenzaniso 'ndatengesa madomasi $12', kana nyora 'rubatsiro'.",
        "Siyabonga! Usungenile kuCreditledger ✅. Thumela okuthengisileyo kumbe okusebenzisileyo, "
        "isibonelo 'ngithengise itamatisi $12', kumbe ubhale 'usizo'.",
    )


def undo_message(lang: str, entries: list[str]) -> str:
    label = _pick(lang, "Undone", "Zvadzoswa", "Kubuyiselwe")
    return f"{label}: {'; '.join(entries)} ↩️"


def nothing_to_undo_message(lang: str = "en") -> str:
    return _pick(
        lang,
        "No recent transaction found to undo.",
        "Hapana chekudzosa.",
        "Akulalutho lokubuyisela.",
    )


def _cashflow_line(lang: str, currency: str, income: Decimal, outflow: Decimal) -> str:
    money_in, money_out, net = (
        format_money(income, currency),
        format_money(outflow, currency),
        format_money(income - outflow, currency),
    )
    return _pick(
        lang,
        f"{currency}: in {money_in}, out {money_out}, net {net}",
        f"{currency}: yapinda {money_in}, yabuda {money_out}, yasara {net}",
        f"{currency}: okungenileyo {money_in}, okuphumileyo {money_out}, okuseleyo {net}",
    )


def cashflow_lines(lang: str, totals: dict[str, tuple[Decimal, Decimal]]) -> list[str]:
    """One line per currency. USD always shows; ZiG shows only when it was used.

    USD and ZiG are never added together: there is no single honest exchange rate.
    """
    lines = []
    for currency in ("USD", "ZiG"):
        income, outflow = totals.get(currency, (Decimal("0.00"), Decimal("0.00")))
        if currency == "USD" or income or outflow:
            lines.append(_cashflow_line(lang, currency, income, outflow))
    return lines


def today_message(lang: str, entry_count: int, totals: dict[str, tuple[Decimal, Decimal]]) -> str:
    if entry_count == 0:
        return _pick(
            lang,
            "Nothing recorded today yet.",
            "Hapana chawanyora nhasi.",
            "Akulalutho olubhalileyo lamuhla.",
        )
    header = _pick(
        lang,
        f"Today ({entry_count} entries)",
        f"Nhasi (zvinyorwa {entry_count})",
        f"Lamuhla (okubhaliweyo {entry_count})",
    )
    return "\n".join([header, *cashflow_lines(lang, totals)])


def weekly_header(lang: str = "en") -> str:
    return _pick(lang, "Weekly Insights:", "Pfupiso yevhiki:", "Isifinyezo seviki:")


def statement_message(
    lang: str,
    totals: dict[str, tuple[Decimal, Decimal]],
    active_days: int,
    share_link: str,
    ttl_hours: int,
) -> str:
    header = _pick(
        lang,
        "Monthly statement ready ✅",
        "Gwaro remwedzi ragadzirwa ✅",
        "Isitatimende senyanga sesilungile ✅",
    )
    days = _pick(
        lang,
        f"Active trading days: {active_days}",
        f"Mazuva ekushanda: {active_days}",
        f"Insuku zokusebenza: {active_days}",
    )
    link = _pick(
        lang,
        f"Lender PDF link (expires in {ttl_hours} hours): {share_link}",
        f"Link yePDF yemukweretesi (inopera mushure memaawa {ttl_hours}): {share_link}",
        f"I-link ye-PDF yomboleki (iphela ngemva kwamahora angu-{ttl_hours}): {share_link}",
    )
    return "\n".join([header, *cashflow_lines(lang, totals), days, link])


def deleted_message(lang: str = "en") -> str:
    return _pick(
        lang,
        "All your Creditledger messages, ledger entries, and statements have been "
        "permanently deleted. ✅",
        "Mameseji ako ese, zvinyorwa zvako nemagwaro ako zveCreditledger zvadzimwa zvachose. ✅",
        "Yonke imilayezo yakho, okubhaliweyo lezitatimende zakho zeCreditledger "
        "sekusuliwe ngokupheleleyo. ✅",
    )
