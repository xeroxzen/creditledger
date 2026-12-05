import re

COMMAND_ALIASES: dict[str, set[str]] = {
    "undo": {"undo", "dzosa", "buyisela", "cancel last"},
    "today": {"today", "nhasi", "lamuhla"},
    "week": {"week", "vhiki", "iviki", "weekly"},
    "statement": {"statement", "gwaro", "isitatimende", "pdf", "monthly statement"},
    "delete": {"delete my data", "dzima data rangu", "sula idatha yami", "delete data"},
    "help": {"help", "rubatsiro", "usizo", "menu", "?"},
    "opt_in": {"yes", "ehe", "yebo", "agree", "start", "ok"},
}


def parse_command(text: str) -> str | None:
    cleaned = re.sub(r"[!.]+$", "", text.strip().lower())
    cleaned = re.sub(r"\s+", " ", cleaned)
    for cmd, aliases in COMMAND_ALIASES.items():
        if cleaned in aliases:
            return cmd
    return None


def consent_prompt(lang: str = "en") -> str:
    if lang == "sn":
        return (
            "Mauya kuBhuku! Tinokubatsira kunyora bhuku rebhizimusi rako kubva kumameseji ako. "
            "Hatimbofa takakumbira PIN kana ID yako, uye unogona kudzima data rako chero nguva nekunyora 'dzima data rangu'. "
            "Pindura 'EHE' kuti utange."
        )
    if lang == "nd":
        return (
            "Siyakwamukela kuBhuku! Sikusiza ukubhala ibhuku lebhizimusi lakho ngemilayezo yakho. "
            "Asisoze sicele i-PIN kumbe i-ID yakho, njalo ungasula idatha yakho nganoma yisiphi isikhathi ngokubhala 'sula idatha yami'. "
            "Phendula ngokuthi 'YEBO' ukuze uqale."
        )
    return (
        "Welcome to Bhuku! We turn your daily sales & expense messages into a clear business ledger "
        "and monthly statement you control. We NEVER ask for PINs or IDs, and you can erase everything "
        "anytime by replying 'delete my data'. Reply 'YES' (or 'EHE' / 'YEBO') to opt in."
    )


def help_message(lang: str = "en") -> str:
    if lang == "sn":
        return (
            "Bhuku Rubatsiro:\n"
            "- Tumira kutengesa/kutenga: 'ndatengesa madomasi $12'\n"
            "- 'dzosa' / 'undo': bvisa rekodhi yekupedzisira\n"
            "- 'nhasi' / 'today': pfupiso yanhasi\n"
            "- 'vhiki' / 'week': pfupiso yevhiki nezano\n"
            "- 'gwaro' / 'statement': gadzira monthly PDF statement\n"
            "- 'dzima data rangu': bvisa data rako rese"
        )
    if lang == "nd":
        return (
            "Bhuku Usizo:\n"
            "- Thumela okuthengisile/okuthengile: 'ngithengise itamatisi $12'\n"
            "- 'buyisela' / 'undo': susa okubhalwe ekugcineni\n"
            "- 'lamuhla' / 'today': isifinyezo salamuhla\n"
            "- 'iviki' / 'week': isifinyezo seviki lezeluleko\n"
            "- 'isitatimende' / 'statement': yakha i-PDF statement yenyanga\n"
            "- 'sula idatha yami': susa yonke idatha yakho"
        )
    return (
        "Bhuku Help:\n"
        "- Log entries naturally: 'ndatengesa madomasi $12' or 'bought stock $30 from Mbare'\n"
        "- 'undo' (dzosa / buyisela): remove your last recorded entry\n"
        "- 'today' (nhasi / lamuhla): today's summary\n"
        "- 'week' (vhiki / iviki): 7-day summary + 3 insights\n"
        "- 'statement' (gwaro / isitatimende): generate a monthly PDF & expiring share link\n"
        "- 'delete my data' (dzima data rangu / sula idatha yami): permanently delete your data"
    )
