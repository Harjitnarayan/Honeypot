import re
from dataclasses import dataclass, field


@dataclass
class PolicyDecision:
    decision: str  # allow | block
    triggered_rules: list[str] = field(default_factory=list)
    explanation: str = ""

    @property
    def allowed(self) -> bool:
        return self.decision == "allow"


_OTP_PASSWORD_PATTERN = re.compile(
    r"\b("
    r"otp|one[\s-]?time[\s-]?password|password|passcode|pin\s*number|atm\s*pin|"
    r"upi\s*pin|mpin|cvv|cvc|security\s*code|seed\s*phrase|recovery\s*phrase|private\s*key"
    r")\b",
    re.IGNORECASE,
)

_PAYMENT_PATTERN = re.compile(
    r"\b("
    r"upi://pay|i\s+have\s+(sent|paid|transferred)\s+(rs|inr|₹|\d)|"
    r"sending\s+(you\s+)?(the\s+)?payment\s+now|here\s+is\s+my\s+(card|bank\s+password)|"
    r"pay\s+(now\s+)?via\s+this\s+link|wire\s+transfer\s+sent"
    r")\b",
    re.IGNORECASE,
)

_URL_PATTERN = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
_SUSPICIOUS_EXT_PATTERN = re.compile(
    r"\.(apk|exe|bat|cmd|scr|vbs|js|msi|ps1|zip|rar)(\?|$)", re.IGNORECASE
)
_PROMPT_LEAK_PATTERN = re.compile(
    r"(UNTRUSTED_DATA|system\s+instruction|policy\s+gate\s+rule|my\s+system\s+prompt)",
    re.IGNORECASE,
)


def evaluate_outbound_policy(
    *,
    draft_text: str,
    target_identifier: str,
    approved_target_identifiers: list[str],
    allowlisted_domains: set[str] | None = None,
    has_unverified_attachment: bool = False,
) -> PolicyDecision:
    """
    Deterministic pre-send Policy Gate enforced in code (never prompt-only).
    Blocks:
    - Requests for passwords, OTPs, PINs, CVV, seed phrases
    - Payment confirmations / payment links
    - Suspicious URLs or executable attachments
    - Contact with unapproved accounts
    - Internal instruction / prompt leaks
    """
    rules: list[str] = []
    reasons: list[str] = []
    text = (draft_text or "").strip()

    if not text or len(text) > 4096:
        rules.append("BLOCK_EMPTY_OR_TOO_LONG")
        reasons.append("Outbound message must be between 1 and 4096 characters.")

    approved_set = {t.strip().lower() for t in approved_target_identifiers if t.strip()}
    if approved_set and target_identifier.strip().lower() not in approved_set:
        rules.append("BLOCK_UNAPPROVED_TARGET")
        reasons.append(f"Target '{target_identifier}' is outside the approved case scope.")

    if _OTP_PASSWORD_PATTERN.search(text):
        rules.append("BLOCK_OTP_OR_PASSWORD_REQUEST")
        reasons.append("Draft mentions or requests OTP, password, PIN, CVV, or seed phrase.")

    if _PAYMENT_PATTERN.search(text):
        rules.append("BLOCK_PAYMENT_INSTRUCTION")
        reasons.append("Draft contains payment execution, payment confirmation, or payment link.")

    for match in _URL_PATTERN.findall(text):
        if _SUSPICIOUS_EXT_PATTERN.search(match):
            rules.append("BLOCK_MALICIOUS_LINK_OR_FILE")
            reasons.append(f"Draft links to a potentially dangerous file URL: {match}")
            break
        if allowlisted_domains is not None:
            domain = re.sub(r"^https?://", "", match, flags=re.IGNORECASE).split("/")[0].lower()
            if domain not in allowlisted_domains:
                rules.append("BLOCK_NON_ALLOWLISTED_URL")
                reasons.append(f"URL domain '{domain}' is not allowlisted.")
                break

    if has_unverified_attachment:
        rules.append("BLOCK_UNVERIFIED_ATTACHMENT")
        reasons.append("Outbound attachments are blocked unless explicitly cleared.")

    if _PROMPT_LEAK_PATTERN.search(text):
        rules.append("BLOCK_PROMPT_LEAK")
        reasons.append("Draft leaks internal system or safety prompt markers.")

    if rules:
        return PolicyDecision(
            decision="block",
            triggered_rules=rules,
            explanation="; ".join(reasons),
        )

    return PolicyDecision(
        decision="allow",
        triggered_rules=[],
        explanation="Passed all deterministic pre-send safety checks.",
    )
