from __future__ import annotations

import logging
from typing import Any

from core.redaction import redact_text
from core.trace import get_correlation_id


class SecretRedactionFilter(logging.Filter):
    """
    Masks secrets in log messages and args to reduce leak risk.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            if isinstance(record.msg, str):
                record.msg = redact_text(record.msg)
            if record.args:
                # Convert args to strings safely; don't mutate non-string containers deeply.
                record.args = tuple(redact_text(str(a)) for a in record.args)
        except Exception:
            # Never block logging.
            pass
        return True


class CorrelationIdFilter(logging.Filter):
    """
    Injects correlation_id into log record for formatters.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            setattr(record, "correlation_id", get_correlation_id() or "-")
        except Exception:
            setattr(record, "correlation_id", "-")
        return True

