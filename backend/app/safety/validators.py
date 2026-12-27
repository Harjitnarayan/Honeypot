import re
from dataclasses import dataclass

_EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b")
_UPI_RE = re.compile(r"\b[a-zA-Z0-9._-]{2,256}@[a-zA-Z]{2,64}(?![a-zA-Z0-9._-])")
_URL_RE = re.compile(r"https?://[^\s<>\"',;]+", re.IGNORECASE)
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)|\+\d{10,15}\b")
_IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
_BANK_ACCT_RE = re.compile(r"\b\d{11,18}\b")
_BTC_RE = re.compile(r"\b(?:bc1[a-z0-9]{25,62}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})\b")
_ETH_RE = re.compile(r"\b0x[a-fA-F0-9]{40}\b")
_TRON_RE = re.compile(r"\bT[A-Za-z1-9]{33}\b")
_HANDLE_RE = re.compile(r"(?<![a-zA-Z0-9._%+-])@[a-zA-Z0-9_]{3,32}\b")

_KNOWN_EMAIL_TLDS = {".com", ".in", ".org", ".net", ".io", ".co", ".gov", ".edu", ".info", ".me"}


@dataclass
class ExtractedCandidate:
    indicator_type: str
    raw_value: str
    normalized_value: str
    evidence_tag: str  # observed | claimed | inferred
    extraction_method: str  # regex | validator | llm | regex+llm
    is_valid_format: bool
    confidence: float


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10 and digits[0] in "6789":
        return f"+91{digits}"
    if digits.startswith("91") and len(digits) == 12:
        return f"+{digits}"
    return f"+{digits}" if raw.strip().startswith("+") else digits


def validate_upi_id(value: str) -> bool:
    v = value.strip().lower()
    if "@" not in v or " " in v:
        return False
    local, handle = v.split("@", 1)
    if "." in handle:
        # Likely an email domain rather than a UPI PSP handle
        return False
    return bool(re.fullmatch(r"[a-z0-9._-]{2,256}", local) and re.fullmatch(r"[a-z]{2,64}", handle))


def extract_regex_indicators(text: str) -> list[ExtractedCandidate]:
    """Deterministically extract and validate indicators directly observed in message text."""
    results: list[ExtractedCandidate] = []
    seen: set[tuple[str, str]] = set()

    def _add(item: ExtractedCandidate) -> None:
        key = (item.indicator_type, item.normalized_value)
        if key not in seen:
            seen.add(key)
            results.append(item)

    emails_found: set[str] = set()
    for m in _EMAIL_RE.findall(text):
        norm = m.strip().lower()
        emails_found.add(norm)
        _add(ExtractedCandidate("email", m, norm, "observed", "regex+validator", True, 0.98))

    for m in _UPI_RE.findall(text):
        norm = m.strip().lower()
        if norm in emails_found:
            continue
        if any(norm.endswith(tld) for tld in _KNOWN_EMAIL_TLDS):
            continue
        if validate_upi_id(norm):
            _add(ExtractedCandidate("upi_id", m, norm, "observed", "regex+validator", True, 0.95))

    for m in _URL_RE.findall(text):
        norm = m.strip().rstrip(".)")
        _add(ExtractedCandidate("url", m, norm.lower(), "observed", "regex", True, 0.97))

    for m in _PHONE_RE.findall(text):
        norm = normalize_phone(m)
        _add(ExtractedCandidate("phone", m, norm, "observed", "regex+validator", True, 0.94))

    for m in _IFSC_RE.findall(text):
        _add(ExtractedCandidate("ifsc", m, m.upper(), "observed", "regex+validator", True, 0.96))

    for m in _BANK_ACCT_RE.findall(text):
        # Avoid double-counting phone numbers as bank account numbers
        if len(m) == 12 and m.startswith("91") and m[2] in "6789":
            continue
        _add(ExtractedCandidate("bank_account", m, m, "observed", "regex", True, 0.72))

    for m in _BTC_RE.findall(text):
        _add(ExtractedCandidate("crypto_wallet", m, m, "observed", "regex+validator", True, 0.93))
    for m in _ETH_RE.findall(text):
        _add(ExtractedCandidate("crypto_wallet", m, m.lower(), "observed", "regex+validator", True, 0.96))
    for m in _TRON_RE.findall(text):
        _add(ExtractedCandidate("crypto_wallet", m, m, "observed", "regex+validator", True, 0.90))

    for m in _HANDLE_RE.findall(text):
        norm = m.lower()
        _add(ExtractedCandidate("handle", m, norm, "observed", "regex", True, 0.90))

    return results
