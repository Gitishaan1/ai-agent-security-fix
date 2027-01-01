"""Small hashing helpers for Second Look. Standard library only."""

import hashlib
import json


def canonical_json(value) -> str:
    """The same value always gives the same text: sorted keys, no spaces."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
