"""Read a copy of the rules and the delegation ledger from a file, and refuse it if it is wrong.

A file is read whole, checked against the same models the tool uses, and either accepted or
refused: there is no partial load, and a refused file never falls back to something else. The
error says where the file is wrong, never what it said (it may hold text nobody should echo).
"""

import json
from pathlib import Path

from pydantic import ValidationError

from app.dfi.domain.policy_copy import PolicyCopy

MAX_BYTES = 256 * 1024


class PolicyCopyError(ValueError):
    """The file cannot be used as a copy. The message holds no content from the file."""


def parse_policy_copy(raw: bytes) -> PolicyCopy:
    if len(raw) > MAX_BYTES:
        raise PolicyCopyError(f"the file is larger than {MAX_BYTES} bytes")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise PolicyCopyError("the file is not UTF-8 JSON") from None
    try:
        return PolicyCopy.model_validate(data)
    except ValidationError as error:
        places = sorted({".".join(str(p) for p in e["loc"]) or "(root)" for e in error.errors()})
        raise PolicyCopyError("the file is not a valid copy at: " + ", ".join(places)) from None


def load_policy_copy(path: Path) -> PolicyCopy:
    try:
        raw = path.read_bytes()
    except OSError:
        raise PolicyCopyError("the file cannot be read") from None
    return parse_policy_copy(raw)
