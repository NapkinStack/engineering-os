"""`nstack status-page`: read the project, write one page, open it (PDR-0034)."""

from __future__ import annotations

import os
import sys
import tempfile
import webbrowser
from datetime import datetime
from pathlib import Path

from .read import read_page
from .render import render


def run(root: Path, out: Path | None, show: bool) -> int:
    """Write the page to `out/index.html`, in a new private folder when none is named: it holds
    people's names. A folder that cannot be read or written is said in one line, never raised."""
    root = root.resolve()
    try:
        # One gesture alone misses a case: listed but not entered, or entered but not listed.
        os.listdir(root)
        os.stat(f"{root}{os.sep}.")
        page = read_page(root, datetime.now().astimezone())
    except OSError as error:
        return _refuse(f"{root} cannot be read: {error.strerror or error}.",
                       "name the project's folder with --root, one you can open.")
    # Absolute without following links, so that a broken link stays broken.
    folder = Path(tempfile.mkdtemp(prefix="nstack-status-page-")) if out is None else Path(os.path.abspath(out))
    written = folder / "index.html"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        written.write_text(render(page), encoding="utf-8")
    except OSError as error:
        return _refuse(f"{folder} cannot take the page: {error.strerror or error}.",
                       "name a folder you can write to with --out, or leave it out for a new one.")
    print(_printable(written))
    if show and not _opened(written.as_uri()):
        print("WARNING [status-page] no browser opened the page.\n"
              "      Action: open the file above by hand; --no-open skips this.", file=sys.stderr)
    return 0


def _opened(address: str) -> bool:
    try:
        return webbrowser.open(address)
    except webbrowser.Error:
        return False


def _printable(path: Path) -> str:
    """The path, escaped where the terminal cannot carry a character of it."""
    encoding = sys.stdout.encoding or "utf-8"
    return str(path).encode(encoding, "backslashreplace").decode(encoding)


def _refuse(what: str, action: str) -> int:
    print(f"FAIL [status-page] {what}\n      Action: {action}", file=sys.stderr)
    return 1
