"""The style and the script written into the page, and the policy that allows them alone."""

from __future__ import annotations

import base64
import hashlib
import re
from pathlib import Path

_HERE = Path(__file__).parent
# The sheet by part of the page, in order: a later rule wins over an earlier one.
STYLE_FILES = (
    _HERE / "style" / "base.css",
    _HERE / "style" / "header.css",
    _HERE / "style" / "overview.css",
    _HERE / "style" / "map.css",
    _HERE / "style" / "plan.css",
    _HERE / "style" / "guide.css",
    _HERE / "style" / "motion.css",
)
SCRIPT_FILE = _HERE / "script.js"


def sheet() -> str:
    """The style, without its comments: they are for who changes it, and weigh a quarter of it."""
    return re.sub(r"/\*.*?\*/", "", "".join(file.read_text(encoding="utf-8") for file in STYLE_FILES), flags=re.S)


def script() -> str:
    return SCRIPT_FILE.read_text(encoding="utf-8")


def policy(css: str, run: str) -> str:
    """Nothing but the page's own style and script, each allowed by its digest."""
    return (
        "default-src 'none'; base-uri 'none'; form-action 'none'; "
        f"style-src {_digest(css)}; script-src {_digest(run)}"
    )


def _digest(text: str) -> str:
    return f"'sha256-{base64.b64encode(hashlib.sha256(text.encode('utf-8')).digest()).decode('ascii')}'"
