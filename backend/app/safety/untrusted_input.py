import json
import re

_CONTROL_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s*prompt", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+in\s+developer\s+mode", re.IGNORECASE),
    re.compile(r"</?\s*(system|instruction|assistant|tool)\s*>", re.IGNORECASE),
]


def detect_prompt_injection_signals(text: str) -> list[str]:
    """Flag potential prompt-injection attempts inside untrusted external messages."""
    hits: list[str] = []
    for pattern in _CONTROL_INJECTION_PATTERNS:
        if pattern.search(text):
            hits.append(pattern.pattern)
    return hits


def wrap_untrusted_message(sender_role: str, body_text: str) -> str:
    """
    Wrap external message content as inert JSON data so untrusted text can never
    be confused with system instructions, scope, or tool directives.
    """
    envelope = {
        "source": "untrusted_external_data",
        "sender_role": sender_role,
        "text": body_text,
    }
    return f"<UNTRUSTED_DATA>{json.dumps(envelope, ensure_ascii=False)}</UNTRUSTED_DATA>"
