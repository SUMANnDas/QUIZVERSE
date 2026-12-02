"""Input sanitization, NoSQL injection prevention, and ObjectId validation."""

import re
from typing import Any
from bson import ObjectId

_DANGEROUS_HTML_RE = re.compile(
    r"<\s*/?\s*(script|iframe|object|embed|form|meta|link|style|svg)\b[^>]*>",
    re.IGNORECASE,
)
_EVENT_HANDLER_RE = re.compile(r"\bon\w+\s*=", re.IGNORECASE)
_JS_URI_RE = re.compile(r"(javascript|vbscript)\s*:", re.IGNORECASE)
_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class UnsafeInputError(ValueError):
    """Raised when input contains prohibited NoSQL operator keys or malformed IDs."""


def assert_no_nosql_injection(payload: Any, path: str = "root") -> Any:
    """Recursively reject dict keys beginning with '$' or containing '.' to stop Mongo operator injection."""
    if isinstance(payload, dict):
        for key, value in payload.items():
            if not isinstance(key, str):
                raise UnsafeInputError(f"Non-string key at {path}")
            if key.startswith("$") or "." in key or "\x00" in key:
                raise UnsafeInputError(f"Disallowed key '{key}' at {path}")
            assert_no_nosql_injection(value, f"{path}.{key}")
    elif isinstance(payload, list):
        for idx, item in enumerate(payload):
            assert_no_nosql_injection(item, f"{path}[{idx}]")
    return payload


def sanitize_text(value: str, max_length: int = 10000) -> str:
    """Strip control characters and dangerous HTML/script constructs iteratively while preserving math operators."""
    if not isinstance(value, str):
        return ""
    cleaned = _CTRL_CHARS_RE.sub("", value)
    for _ in range(5):
        next_cleaned = _DANGEROUS_HTML_RE.sub("", cleaned)
        next_cleaned = _EVENT_HANDLER_RE.sub("", next_cleaned)
        next_cleaned = _JS_URI_RE.sub("", next_cleaned)
        if next_cleaned == cleaned:
            break
        cleaned = next_cleaned
    return cleaned.strip()[:max_length]


def is_safe_image_data_url(value: str) -> bool:
    """Validate that an inline question image uses an allowed base64 image data URI without embedded scripts."""
    if not isinstance(value, str):
        return False
    if not re.match(r"^data:image/(png|jpeg|jpg|webp|gif|svg\+xml);base64,[A-Za-z0-9+/=\s]+$", value, re.IGNORECASE):
        return False
    lower = value.lower()
    if "svg+xml" in lower:
        import base64
        try:
            decoded = base64.b64decode(value.split(",", 1)[1]).decode("utf-8", errors="ignore").lower()
            if "<script" in decoded or "javascript:" in decoded or re.search(r"\bon\w+\s*=", decoded):
                return False
        except Exception:
            return False
    return True


def sanitize_structure(value: Any) -> Any:
    """Recursively sanitize string values inside nested dicts/lists."""
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, list):
        return [sanitize_structure(v) for v in value]
    if isinstance(value, dict):
        return {k: sanitize_structure(v) for k, v in value.items()}
    return value


def parse_object_id(raw_id: str, label: str = "id") -> ObjectId:
    """Validate and convert a 24-char hex string into a BSON ObjectId."""
    if not isinstance(raw_id, str) or not ObjectId.is_valid(raw_id):
        raise UnsafeInputError(f"Invalid {label} format")
    return ObjectId(raw_id)


def escape_regex_query(term: str) -> str:
    """Escape regex metacharacters for safe MongoDB text/prefix searches."""
    return re.escape(sanitize_text(term, max_length=200))
