"""Redact credentials from benchmark and accuracy provenance argv records."""
from __future__ import annotations

import json
import re
import sys
from collections.abc import Sequence

_SECRET_NAME = re.compile(
    r"(?:api[-_]?key|access[-_]?key|key|token|secret|pass(?:word|wd)?|credential|authorization|auth|cookie)",
    re.IGNORECASE,
)
_SECRET_VALUE = re.compile(
    r"(?:bearer|basic)\s+[A-Za-z0-9_+/.=~-]{4,}", re.IGNORECASE
)
_SECRET_PREFIX = re.compile(
    r"(?:^|[^A-Za-z0-9_])(?:sk-[A-Za-z0-9_-]{4,}|(?:hf|gh[pous]|github_pat)_[A-Za-z0-9_-]{8,}|AKIA[A-Z0-9]{8,}|glpat-[A-Za-z0-9_-]{8,}|npm_[A-Za-z0-9_-]{8,}|xox[bpras]-[A-Za-z0-9-]{8,})",
    re.IGNORECASE,
)
_URL_CREDENTIAL = re.compile(r"(https?://)[^/@\s]+@", re.IGNORECASE)
_INLINE_SECRET = re.compile(
    r"(?:api[-_]?key|access[-_]?key|key|token|secret|pass(?:word|wd)?|credential|authorization|auth|cookie)\s*[:=]\s*[^\s&]+",
    re.IGNORECASE,
)


def sanitize_argv(argv: Sequence[str]) -> list[str]:
    """Return an argv copy with secret-named, token-shaped, and URL credentials hidden."""
    out: list[str] = []
    redact_next = False
    for raw in argv:
        arg = str(raw)
        is_inline_secret = bool(_INLINE_SECRET.search(arg))
        if redact_next or is_inline_secret or _SECRET_VALUE.search(arg) or _SECRET_PREFIX.search(arg):
            out.append("<redacted>")
        else:
            out.append(_URL_CREDENTIAL.sub(r"\1<redacted>@", arg))
        redact_next = (
            "=" not in arg
            and arg.startswith("-")
            and bool(_SECRET_NAME.search(arg))
        )
    return out


def main() -> int:
    json.dump(sanitize_argv(sys.argv[1:]), sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
