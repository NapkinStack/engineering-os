"""The style and the scripts written into the page, and the policy that allows them alone."""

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
    _HERE / "style" / "guide_work.css",
    _HERE / "style" / "decisions.css",
    _HERE / "style" / "versions.css",
    _HERE / "style" / "motion.css",
)
SCRIPT_FILE = _HERE / "script.js"
# Only in the page of `--live`.
LIVE_STYLE_FILE = _HERE / "live.css"
LIVE_SCRIPT_FILE = _HERE / "live.js"
MOTION_SCRIPT_FILE = _HERE / "motion.js"


def sheet(live: bool) -> str:
    """The style, without its comments: they are for who changes it, and weigh a quarter of it."""
    files = (*STYLE_FILES, LIVE_STYLE_FILE) if live else STYLE_FILES
    return re.sub(r"/\*.*?\*/", "", "".join(file.read_text(encoding="utf-8") for file in files), flags=re.S)


def scripts(live: bool) -> tuple[str, ...]:
    """The scripts in order: the live ones first, they keep the page as it was written."""
    files = (MOTION_SCRIPT_FILE, LIVE_SCRIPT_FILE, SCRIPT_FILE) if live else (SCRIPT_FILE,)
    return tuple(file.read_text(encoding="utf-8") for file in files)


def policy(css: str, run: tuple[str, ...], live: bool) -> str:
    """Nothing but the page's own style and scripts, each allowed by its digest; the live
    page may also ask the address it comes from."""
    asks = "connect-src 'self'; " if live else ""
    return (
        f"default-src 'none'; base-uri 'none'; form-action 'none'; {asks}"
        f"style-src {_digest(css)}; script-src {' '.join(_digest(script) for script in run)}"
    )


def _digest(text: str) -> str:
    return f"'sha256-{base64.b64encode(hashlib.sha256(text.encode('utf-8')).digest()).decode('ascii')}'"
