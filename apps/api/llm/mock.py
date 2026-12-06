import json
import re
from typing import Any, Literal

from llm.base import AudioExtractionResult, LLMProvider, ModerationResult
from schemas import ExtractionResult

SHONA_MARKERS = {
    "ndatengesa",
    "tatengesa",
    "ndatenga",
    "ndabhadhara",
    "ndakwereta",
    "ndakweretesa",
    "ndapa",
    "chikwereti",
    "madomasi",
    "matomatoes",
    "hanyanisi",
    "muriwo",
    "chingwa",
    "shuga",
    "mafuta",
    "mazai",
    "upfu",
    "kabichi",
    "mbatatisi",
    "munyu",
    "sipo",
    "futi",
    "ku",
    "kwa",
    "dzosa",
    "nhasi",
    "vhiki",
    "dzima",
    "rubatsiro",
}

NDEBELE_MARKERS = {
    "ngithengise",
    "ngithenge",
    "ngibhadale",
    "ngiboleke",
    "ngibolekise",
    "ukweleta",
    "itamatisi",
    "anyanisi",
    "imibhida",
    "isinkwa",
    "ushukela",
    "amafutha",
    "amaqanda",
    "impuphu",
    "amazambane",
    "insipho",
    "impahla",
    "kanye",
    "lamuhla",
    "iviki",
    "sula",
    "usizo",
    "buyisela",
}

ITEM_ALIASES: list[tuple[str, str]] = [
    ("matomatoes", "tomatoes"),
    ("matomato", "tomatoes"),
    ("madomasi", "tomatoes"),
    ("itamatisi", "tomatoes"),
    ("tomatoes", "tomatoes"),
    ("tomato", "tomatoes"),
    ("hanyanisi", "onions"),
    ("anyanisi", "onions"),
    ("onions", "onions"),
    ("onion", "onions"),
    ("muriwo", "vegetables"),
    ("imibhida", "vegetables"),
    ("vegetables", "vegetables"),
    ("veggies", "vegetables"),
    ("chingwa", "bread"),
    ("isinkwa", "bread"),
    ("loaves", "bread"),
    ("bread", "bread"),
    ("shuga", "sugar"),
    ("ushukela", "sugar"),
    ("sugar", "sugar"),
    ("cooking oil", "cooking oil"),
    ("mafuta", "cooking oil"),
    ("amafutha", "cooking oil"),
    ("oil", "cooking oil"),
    ("mazai", "eggs"),
    ("amaqanda", "eggs"),
    ("eggs", "eggs"),
    ("mabhanana", "bananas"),
    ("bananas", "bananas"),
    ("banana", "bananas"),
    ("mbatatisi", "potatoes"),
    ("amazambane", "potatoes"),
    ("potatoes", "potatoes"),
    ("kabichi", "cabbage"),
    ("cabbage", "cabbage"),
    ("mealie meal", "mealie meal"),
    ("upfu", "mealie meal"),
    ("impuphu", "mealie meal"),
    ("sipo", "soap"),
    ("insipho", "soap"),
    ("soap", "soap"),
    ("munyu", "salt"),
    ("salt", "salt"),
    ("hair braiding", "hair braiding"),
    ("braided hair", "hair braiding"),
    ("braiding", "hair braiding"),
    ("braids", "hair braiding"),
    ("plaiting", "hair braiding"),
    ("haircut", "haircut"),
    ("hair", "hair styling"),
    ("kombi", "transport"),
    ("transport", "transport"),
    ("bus fare", "transport"),
    ("table fee", "table fee"),
    ("market fee", "market fee"),
    ("council", "market fee"),
    ("rent", "rent"),
    ("airtime", "airtime"),
    ("bundles", "data"),
    ("zesa", "electricity"),
    ("electricity", "electricity"),
    ("maplastic", "plastic bags"),
    ("plastics", "plastic bags"),
    ("bags", "plastic bags"),
    ("maheu", "maheu"),
    ("maputi", "maputi"),
    ("drinks", "drinks"),
    ("drink", "drinks"),
    ("impahla", "stock"),
    ("stock", "stock"),
    ("crates", "stock"),
    ("chikwereti", "loan"),
    ("ukweleta", "loan"),
]

UNCERTAIN_PATTERNS = [
    r"\bmaybe\b",
    r"\bnot sure\b",
    r"\bapprox\b",
    r"\baround\b",
    r"\bhmm\b",
    r"\bhameno\b",
    r"\bangazi\b",
    r"\bsomething like\b",
    r"\b\?\b",
]


def detect_language(text: str) -> str:
    tokens = set(re.findall(r"[a-zA-Z]+", text.lower()))
    sn_hits = len(tokens & SHONA_MARKERS)
    nd_hits = len(tokens & NDEBELE_MARKERS)
    if sn_hits > nd_hits and sn_hits > 0:
        return "sn"
    if nd_hits > sn_hits and nd_hits > 0:
        return "nd"
    return "en"


def _clarify_text(lang: str, reason: str = "general") -> str:
    if lang == "sn":
        if reason == "no_amount":
            return "Ndapota ndiudzewo kuti imarii (USD kana ZiG) uye chii chaitika?"
        return "Handina kunyatsonzwisisa. Wakutengesa, kutenga, kana kubhadhara, uye imarii?"
    if lang == "nd":
        if reason == "no_amount":
            return "Ngicela ungitshele ukuthi yimalini (USD kumbe ZiG) lokuthi uthengise kumbe uthengile?"
        return "Angizwisisanga kuhle. Uthengisile, uthengile, kumbe ubhadalile, njalo yimalini?"
    if reason == "no_amount":
        return "Could you share the amount (USD or ZiG) and whether it was a sale, purchase, or expense?"
    return "I wasn't completely sure about that entry. Was it a sale, a purchase or an expense, and for what item and amount?"


def _extract_amount_and_currency(segment: str) -> tuple[float | None, str]:
    lower = segment.lower()
    # Check ZiG / ZWG / RTGS first
    zig_match = re.search(
        r"(?:zig|zwg|rtgs)\s*\.?\s*(\d+(?:\.\d{1,2})?)|(\d+(?:\.\d{1,2})?)\s*(?:zig|zwg|rtgs)\b",
        lower,
    )
    if zig_match:
        val = zig_match.group(1) or zig_match.group(2)
        return float(val), "ZiG"

    # Check USD markers ($12, 12$, 12 usd, usd 12, 12 bucks)
    usd_match = re.search(
        r"(?:\$|usd\s*|us\$\s*)(\d+(?:\.\d{1,2})?)|(\d+(?:\.\d{1,2})?)\s*(?:\$|usd|bucks|dollars?)\b",
        lower,
    )
    if usd_match:
        val = usd_match.group(1) or usd_match.group(2)
        return float(val), "USD"

    # Fallback: standalone number (only if not clearly a quantity followed by unit)
    nums = list(re.finditer(r"\b(\d+(?:\.\d{1,2})?)\b", lower))
    if nums:
        # Take the last number as amount (e.g. "sold 3 tomatoes 12" -> 12). The currency may
        # be named away from the number, as in a follow-up answer: "5" then "it was in zig".
        currency = "ZiG" if re.search(r"\b(?:zig|zwg|rtgs)\b", lower) else "USD"
        return float(nums[-1].group(1)), currency
    return None, "USD"


def _extract_quantity(segment: str) -> float | None:
    m = re.search(
        r"\b(\d+(?:\.\d+)?)\s*(?:kg|kgs|crates?|boxes?|loaves?|packets?|bundles?|buckets?|tins?|litres?|l|pcs|pieces|heads|trays?)\b",
        segment.lower(),
    )
    if m:
        return float(m.group(1))
    return None


def _extract_counterparty(segment: str) -> str | None:
    m = re.search(
        r"\b(?:from|to|at|by)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?)",
        segment,
    )
    if m:
        candidate = m.group(1).strip()
        if candidate.lower() not in {"usd", "zig", "zwg", "today", "yesterday"}:
            return candidate
    m_shona = re.search(r"\b(?:ku|kwa)([A-Z][a-zA-Z]+)", segment)
    if m_shona:
        return m_shona.group(1).strip()
    return None


def _classify_type(segment: str) -> tuple[str | None, float]:
    lower = segment.lower()
    if any(
        w in lower
        for w in [
            "loan_out",
            "lent ",
            "chikwereti",
            "on credit",
            "ukweleta",
            "ngibolekise",
            "ndakweretesa",
            "owes me",
            "gave credit",
        ]
    ):
        # Distinguish repayment / borrowing
        if any(
            w in lower for w in ["borrowed", "ndakwereta ", "ngiboleke ", "paid back", "repaid"]
        ):
            return "loan_in", 0.9
        return "loan_out", 0.9

    if any(
        w in lower
        for w in ["borrowed", "ndakwereta", "ngiboleke", "loan from", "repaid me", "paid back"]
    ):
        return "loan_in", 0.9

    if any(
        w in lower
        for w in [
            "kombi",
            "transport",
            "rent",
            "table fee",
            "market fee",
            "council",
            "airtime",
            "zesa",
            "electricity",
            "plastic",
            "bags",
            "paid ",
            "ndabhadhara",
            "ngibhadale",
            "expense",
            "spent on",
        ]
    ):
        if any(w in lower for w in ["stock", "crates", "wholesale", "impahla"]):
            return "purchase", 0.92
        return "expense", 0.92

    if any(
        w in lower
        for w in [
            "bought",
            "ndatenga",
            "ngithenge",
            "restocked",
            "ordered stock",
            "stock",
            "impahla",
            "purchase",
        ]
    ):
        return "purchase", 0.93

    if any(
        w in lower
        for w in [
            "sold",
            "sale",
            "ndatengesa",
            "tatengesa",
            "ngithengise",
            "braided",
            "plaiting",
            "haircut",
            "customer paid",
            "made ",
            "earned",
        ]
    ):
        return "sale", 0.95

    return None, 0.45


def _extract_item(segment: str, tx_type: str | None) -> str:
    lower = segment.lower()
    for alias, normalized in ITEM_ALIASES:
        if re.search(rf"\b{re.escape(alias)}\b", lower):
            return normalized
    if tx_type == "expense":
        return "general expense"
    if tx_type == "purchase":
        return "stock"
    if tx_type in {"loan_in", "loan_out"}:
        return "loan"
    return "general goods"


def _split_clauses(text: str) -> list[str]:
    """Split a message into one clause per transaction."""
    return [
        s.strip()
        for s in re.split(r"\s+(?:and|plus|futi|kanye)\s+|[,;]\s+|\s+\+\s+", text, flags=re.I)
        if s.strip()
    ]


class MockProvider(LLMProvider):
    """Deterministic offline LLM, audio, translation, & moderation provider for tests/demos."""

    MODERATION_BLOCKLIST = (
        "kill yourself",
        "bomb making",
        "hate speech test",
        "illegal weapons",
    )

    async def complete(
        self,
        messages: list[dict[str, str]],
        json_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        schema_title = (json_schema or {}).get("title", "")
        user_content = "\n".join(m["content"] for m in messages if m["role"] == "user")

        if "WeeklyInsights" in schema_title or "<ledger_summary>" in user_content:
            return self._generate_insights(user_content)
        return self._extract_transactions(user_content)

    async def extract(self, text: str, earlier_text: str | None = None) -> ExtractionResult:
        raw = self._extract_transactions(text, earlier_text=earlier_text)
        return ExtractionResult.model_validate(raw)

    async def extract_audio(
        self, audio_bytes: bytes, content_type: str = "audio/ogg"
    ) -> AudioExtractionResult:
        transcript = await self.transcribe(audio_bytes, content_type=content_type)
        extraction = await self.extract(transcript)
        return AudioExtractionResult(
            extraction=extraction,
            transcript=transcript,
            path_used="audio_direct",
        )

    async def extract_audio_direct(
        self, audio_bytes: bytes, content_type: str = "audio/ogg"
    ) -> ExtractionResult:
        return (await self.extract_audio(audio_bytes, content_type)).extraction

    async def transcribe(
        self, audio_bytes: bytes, content_type: str = "audio/ogg", model: str | None = None
    ) -> str:
        # Support tagged audio payloads for eval comparisons (e.g., b"VOICE:ndatengesa madomasi $12")
        if audio_bytes.startswith(b"VOICE:"):
            return audio_bytes[6:].decode("utf-8", errors="ignore").strip()
        # Deterministic voice-note stub for offline tests/demos.
        if b"shona" in audio_bytes.lower():
            return "ndatengesa madomasi $12"
        if b"ndebele" in audio_bytes.lower():
            return "ngithengise itamatisi $10"
        return "sold tomatoes $12 and paid kombi $2"

    async def translate(self, text: str, target: Literal["en", "sn", "nd"]) -> str:
        # Deterministic pass-through with lightweight phrase mapping for offline tests.
        if target == "sn" and text.lower().startswith("no recent transaction"):
            return "Hapana rekodhi ichangobva kunyorwa yekudzosa."
        if target == "nd" and text.lower().startswith("no recent transaction"):
            return "Akukho okubhalwe mhlapha okungabuyiselwa."
        return text

    async def moderate(self, text: str) -> ModerationResult:
        lower = text.lower()
        for phrase in self.MODERATION_BLOCKLIST:
            if phrase in lower:
                return ModerationResult(
                    flagged=True,
                    categories=["safety_policy"],
                    reason=f"Flagged by moderation policy ({phrase})",
                )
        return ModerationResult(flagged=False)

    def _extract_transactions(
        self, user_content: str, earlier_text: str | None = None
    ) -> dict[str, Any]:
        m = re.search(r"<trader_message>(.*?)</trader_message>", user_content, re.DOTALL)
        raw_text = (m.group(1) if m else user_content).strip()
        earlier = (earlier_text or "").strip()
        lang = detect_language(f"{earlier} {raw_text}")

        segments = _split_clauses(raw_text)
        if earlier:
            # `raw_text` answers a clarifying question about `earlier`. An answer that gives no
            # figure ("tomatoes, sale") only describes the earlier entry, so it stays in one
            # piece; either way it completes the last clause of the earlier message.
            answer = segments if re.search(r"\d", raw_text) else [raw_text]
            segments = _split_clauses(earlier)
            if segments and answer:
                segments[-1] = f"{segments[-1]} {answer[0]}"
                answer = answer[1:]
            segments += answer
        if not segments:
            return {
                "transactions": [],
                "clarifying_question": _clarify_text(lang, "no_amount"),
                "language": lang,
            }

        # In a follow-up the answer settles any hedging in the earlier message, so only a
        # hedge in the answer itself keeps the entry uncertain.
        is_uncertain = any(re.search(pat, raw_text.lower()) for pat in UNCERTAIN_PATTERNS)

        transactions: list[dict[str, Any]] = []
        low_conf = False
        last_tx_type: str | None = None

        for seg in segments:
            amount, currency = _extract_amount_and_currency(seg)
            if amount is None or amount <= 0:
                continue

            tx_type, base_conf = _classify_type(seg)
            if tx_type is None:
                if last_tx_type is not None:
                    tx_type = last_tx_type
                    base_conf = 0.88
                else:
                    # Ambiguous intent -> low confidence
                    tx_type = "sale"
                    base_conf = 0.55
            else:
                last_tx_type = tx_type

            if is_uncertain:
                base_conf = min(base_conf, 0.55)

            item = _extract_item(seg, tx_type)
            if item == "general goods" and base_conf < 0.7:
                base_conf = 0.5

            if base_conf < 0.7:
                low_conf = True

            transactions.append(
                {
                    "type": tx_type,
                    "item": item,
                    "quantity": _extract_quantity(seg),
                    "amount": round(amount, 2),
                    "currency": currency,
                    "counterparty": _extract_counterparty(seg),
                    "confidence": round(base_conf, 2),
                }
            )

        if not transactions:
            return {
                "transactions": [],
                "clarifying_question": _clarify_text(lang, "no_amount"),
                "language": lang,
            }

        if low_conf:
            return {
                "transactions": transactions,
                "clarifying_question": _clarify_text(lang, "general"),
                "language": lang,
            }

        return {
            "transactions": transactions,
            "clarifying_question": None,
            "language": lang,
        }

    def _generate_insights(self, user_content: str) -> dict[str, Any]:
        m = re.search(r"<ledger_summary>(.*?)</ledger_summary>", user_content, re.DOTALL)
        payload: dict[str, Any] = {}
        if m:
            try:
                payload = json.loads(m.group(1).strip())
            except json.JSONDecodeError:
                payload = {}

        lang = payload.get("language", "en")
        inc = float(payload.get("income_usd", 0.0))
        exp = float(payload.get("expenses_usd", 0.0))
        net = inc - exp
        top_item = payload.get("top_item", "tomatoes")
        days = int(payload.get("active_days", 0))

        if lang == "sn":
            insights = [
                f"Vhiki rino wakaita mari inosvika ${inc:.2f} uye wakashandisa ${exp:.2f}, uchisara ne${net:.2f}.",
                f"Chinhu chako chakanyanya kutengwa ndi{top_item}. Ramba uine stock yakakwana.",
                f"Wakashanda mazuva {days} vhiki rino; kunyora mazuva ese kunosimbisa nhoroondo yako yekukwereta.",
            ]
        elif lang == "nd":
            insights = [
                f"Kuleli viki uthole ${inc:.2f}, wasebenzisa ${exp:.2f}, kwasala ${net:.2f}.",
                f"Okuthengiswa kakhulu ngu{top_item}. Qhubeka ugcina impahla ikhona.",
                f"Usebenze insuku ezingu-{days} kuleli viki; ukubhala nsuku zonke kwakha umlando wakho wokuboleka.",
            ]
        else:
            insights = [
                f"This week you brought in ${inc:.2f} and spent ${exp:.2f}, leaving ${net:.2f} net cashflow.",
                f"Your top-selling item was {top_item}. Keeping steady stock of it protects your margins.",
                f"You logged sales on {days} active trading days; consistent daily records strengthen your monthly statement.",
            ]

        return {"insights": insights, "language": lang}
