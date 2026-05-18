from __future__ import annotations

import re
from typing import Any


REDACTED = "********"


_SENSITIVE_KEYS = [
    "authorization",
    "password",
    "secret",
    "token",
    "api_key",
    "key",
    "jwt",
    "signature",
    "x-razorpay-signature",
    "razorpay_key_secret",
    "razorpay_webhook_secret",
    "razorpay_key_id",  # not strictly secret, but avoid accidental logging
]


def redact_text(text: str) -> str:
    if not text:
        return text

    redacted = text

    # Header-like patterns: Authorization: Bearer ...
    redacted = re.sub(r"(?i)(authorization\s*:\s*)(.+)", r"\1" + REDACTED, redacted)

    # JSON-ish patterns: "key": "value"
    for key in _SENSITIVE_KEYS:
        redacted = re.sub(
            rf'(?i)("{re.escape(key)}"\s*:\s*)"(.*?)"',
            rf'\1"{REDACTED}"',
            redacted,
        )
        redacted = re.sub(
            rf"(?i)({re.escape(key)}\s*=\s*)(\S+)",
            rf"\1{REDACTED}",
            redacted,
        )

    # Common Bearer/JWT patterns
    redacted = re.sub(r"(?i)\bBearer\s+[A-Za-z0-9._-]+\b", "Bearer " + REDACTED, redacted)

    return redacted


def redact_obj(obj: Any) -> Any:
    """
    Best-effort redaction for dict-like objects.
    """
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if str(k).strip().lower() in _SENSITIVE_KEYS:
                out[k] = REDACTED
            else:
                out[k] = redact_obj(v)
        return out
    if isinstance(obj, list):
        return [redact_obj(x) for x in obj]
    if isinstance(obj, tuple):
        return tuple(redact_obj(x) for x in obj)
    if isinstance(obj, str):
        return redact_text(obj)
    return obj

