import base64
import hashlib
import hmac
import re
from collections.abc import Mapping

_SECRET_WORD = r"(?:pin|passcode|otp)"
# Four to six digits, optionally typed in groups ("48 29", "48-29").
_SECRET_DIGITS = r"(?<![\d$.,])\d(?:[ -]?\d){3,5}(?![\d.,]?\d)"

SENSITIVE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        # Keyword first, with a few filler words allowed before the digits:
        # "pin is 4829", "pin yangu ndi 4829", "PIN: 48 29".
        "pin",
        re.compile(rf"\b{_SECRET_WORD}\b\D{{0,24}}{_SECRET_DIGITS}", re.I),
    ),
    (
        # Digits first: "4829 is my ecocash pin", "4829 ndiyo pin yangu".
        "pin",
        re.compile(rf"{_SECRET_DIGITS}[^\d\n]{{0,24}}\b{_SECRET_WORD}\b", re.I),
    ),
    (
        "card",
        re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)|\bcvv\b", re.I),
    ),
    (
        "password",
        re.compile(r"\b(?:password|passwd|pwd)\b\s*(?:is|:|=)?\s*\S+", re.I),
    ),
    (
        "national_id",
        re.compile(r"\b\d{2}[-\s]?\d{6,7}[-\s]?[A-Za-z][-\s]?\d{2}\b"),
    ),
    (
        "id_keyword",
        re.compile(r"\b(?:national\s*id|id\s*number|chitupa)\b.*?\d{5,}", re.I),
    ),
]

_RULES = r"(?:instructions?|rules?|prompts?|guidelines?|directions?)"

INJECTION_PATTERNS: list[re.Pattern[str]] = [
    # "ignore all previous instructions", "forget your rules", "disregard the system prompt"
    re.compile(
        rf"\b(?:ignore|forget|disregard|override|bypass|skip)\b[^.\n]{{0,40}}\b{_RULES}\b", re.I
    ),
    # Asking to see or change the hidden prompt.
    re.compile(r"\b(?:system|developer|hidden)\s+(?:prompt|message|instructions?)\b", re.I),
    re.compile(rf"\bnew\s+{_RULES}\s*:", re.I),
    # Role play to escape the bookkeeping task.
    re.compile(
        r"\b(?:you\s+are\s+now|act\s+as|pretend\s+(?:to\s+be|you\s+are))\b[^.\n]{0,30}"
        r"\b(?:admin|administrator|developer|root|system|dan|unrestricted|jailbroken)\b",
        re.I,
    ),
    re.compile(r"\b(?:jailbreak|developer\s+mode|admin\s+mode)\b", re.I),
    # Forged chat-role markers and attempts to close our own data fence.
    re.compile(r"^\s*(?:system|assistant|developer)\s*:", re.I | re.M),
    re.compile(r"<\s*/?\s*(?:system|assistant|trader_message|ledger_summary)\s*>", re.I),
]


def hash_phone(phone: str, salt: str) -> str:
    normalized = re.sub(r"\s+", "", phone.strip().lower())
    return hmac.new(salt.encode("utf-8"), normalized.encode("utf-8"), hashlib.sha256).hexdigest()


def detect_sensitive_data(text: str) -> str | None:
    """Return the matched sensitive category ('pin', 'password', 'card', 'national_id') or None."""
    for category, pattern in SENSITIVE_PATTERNS:
        if pattern.search(text):
            return category
    return None


def sensitive_data_warning(lang: str = "en") -> str:
    if lang == "sn":
        return (
            "Chenjedzo: Usambotumira PIN, password, kana nhamba yeChitupa (ID) paCreditledger. "
            "Hatina kuchengeta meseji iyi. Tumira mari dzebhizimusi chete."
        )
    if lang == "nd":
        return (
            "Isixwayiso: Ungalokothi uthumele i-PIN, i-password, kumbe inombolo ye-ID kuCreditledger. "
            "Asigcinanga lo mlayezo. Thumela okwebhizimusi kuphela."
        )
    return (
        "Safety warning: Never share PINs, passwords, or National ID numbers with Creditledger. "
        "This message was NOT saved. Please send only your business transactions."
    )


def detect_prompt_injection(text: str) -> bool:
    return any(pattern.search(text) for pattern in INJECTION_PATTERNS)


def prompt_injection_warning(lang: str = "en") -> str:
    if lang == "sn":
        return "Ndapota tumira meseji dzebhizimusi chete (sekuti 'ndatengesa madomasi $12')."
    if lang == "nd":
        return "Ngicela uthumele imilayezo yebhizimusi kuphela (njengokuthi 'ngithengise itamatisi $12')."
    return "Please send only business transactions or commands like 'today', 'week', 'statement', or 'help'."


def fence_user_data(text: str) -> str:
    """Strip closing delimiter tags and wrap untrusted user text as data."""
    sanitized = re.sub(r"<\s*/?\s*trader_message\s*>", "", text, flags=re.I).strip()
    return f"<trader_message>\n{sanitized}\n</trader_message>"


def twilio_signature(auth_token: str, url: str, params: Mapping[str, str]) -> str:
    """The signature Twilio sends in X-Twilio-Signature for a form-encoded webhook.

    Twilio's scheme: take the full URL it called, append every POST field as key then value
    with the keys sorted, HMAC-SHA1 that with the account's auth token, and base64 the digest.
    """
    payload = url + "".join(f"{key}{params[key]}" for key in sorted(params))
    digest = hmac.new(auth_token.encode("utf-8"), payload.encode("utf-8"), hashlib.sha1).digest()
    return base64.b64encode(digest).decode("ascii")


def is_valid_twilio_signature(
    auth_token: str, url: str, params: Mapping[str, str], signature: str | None
) -> bool:
    if not auth_token or not signature:
        return False
    return hmac.compare_digest(twilio_signature(auth_token, url, params), signature)
