"""`nstack dashboard`: read the project, write one page, open it; `--live`, serve it (PDR-0034)."""

from __future__ import annotations

import os
import signal
import sys
import tempfile
import webbrowser
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from .live import LOCAL, Live, serve
from .model import Reading
from .read import ForgeAnswer, PlanAnswer, ask_forge, ask_plan, read_page
from .render import render
from .sources.sessions import Kept


def run(root: Path, out: Path | None, show: bool, live: bool = False, host: str | None = None) -> int:
    """The page as a file, or `live`: served at `host` until it is stopped."""
    if live and out is not None:
        return _refuse("--live writes no file.", "leave out --out, or leave out --live for a file.")
    if host is not None and not live:
        return _refuse("--host is for --live.", "add --live, or leave out --host: a file is not served.")
    if host == "":  # it would mean every address
        return _refuse("--host names no address.",
                       "name one of this machine's, or leave --host out for this machine alone.")
    if host is not None and ":" in host:
        return _refuse("--host takes an IPv4 address, or a name.",
                       "name one of this machine's, 0.0.0.0 for every one, or leave --host out.")
    return _watch(root.resolve(), show, host or LOCAL) if live else _write(root.resolve(), out, show)


def _write(root: Path, out: Path | None, show: bool) -> int:
    """Write the page to `out/index.html`, in a new private folder when none is named: it holds
    people's names. A folder that cannot be read or written is said in one line, never raised."""
    try:
        _enter(root)
        page = read_page(root, _now())
    except OSError as error:
        return _unreadable(root, error)
    # Absolute without following links, so that a broken link stays broken.
    folder = Path(tempfile.mkdtemp(prefix="nstack-dashboard-")) if out is None else Path(os.path.abspath(out))
    written = folder / "index.html"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        written.write_text(render(page), encoding="utf-8")
    except OSError as error:
        return _refuse(f"{folder} cannot take the page: {error.strerror or error}.",
                       "name a folder you can write to with --out, or leave it out for a new one.")
    print(_printable(written))
    if show and not _opened(written.as_uri()):
        print("WARNING [dashboard] no browser opened the page.\n"
              "      Action: open the file above by hand; --no-open skips this.", file=sys.stderr)
    return 0


def _watch(root: Path, show: bool, host: str) -> int:
    """Serve the page at `host`, read again while someone looks at it, until Ctrl-C."""
    kept: Kept = {}

    def draw(plan: PlanAnswer, forge: ForgeAnswer, reads: tuple[Reading, ...]) -> str:
        return render(replace(read_page(root, _now(), (plan, forge), kept), reads=reads), live=True)

    def ready(address: str, shared: str | None) -> None:
        print(address)
        if shared is not None:
            print(f"From another machine: {shared}\n"
                  "Whoever has this address can read the page, people's names and the tokens shown included,\n"
                  "and it travels unencrypted.")
        print("Press Ctrl-C to stop.", flush=True)
        if show:
            # What a browser is started with is seen by every account: a private file leads there.
            door.write_text(f'<!doctype html><meta http-equiv="refresh" content="0;url={address}">', "utf-8")
            if not _opened(door.as_uri()):
                print("WARNING [dashboard] no browser opened the page.\n"
                      "      Action: open the address above by hand; --no-open skips this.", file=sys.stderr)

    # Stopped by another program, it ends as it does by hand.
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    # So does a terminal that closes, unless it was asked to outlive it; Windows has no such signal.
    closed = getattr(signal, "SIGHUP", None)
    if closed is not None and signal.getsignal(closed) is signal.SIG_DFL:
        signal.signal(closed, signal.default_int_handler)
    try:
        try:
            _enter(root)
            live = Live(lambda: ask_plan(root), lambda plan: ask_forge(root, plan), draw, _now)
        except OSError as error:
            return _unreadable(root, error)
        with tempfile.TemporaryDirectory(prefix="nstack-dashboard-") as private:
            door = Path(private) / "open.html"
            serve(live, ready, host)
    except OSError as error:
        return _refuse(f"the page cannot be served: {error.strerror or error}.",
                       "name an address of this machine with --host, or leave it out.")
    except KeyboardInterrupt:
        pass
    return 0


def _enter(root: Path) -> None:
    """One gesture alone misses a case: listed but not entered, or entered but not listed."""
    os.listdir(root)
    os.stat(f"{root}{os.sep}.")


def _unreadable(root: Path, error: OSError) -> int:
    return _refuse(f"{root} cannot be read: {error.strerror or error}.",
                   "name the project's folder with --root, one you can open.")


def _now() -> datetime:
    return datetime.now().astimezone()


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
    print(f"FAIL [dashboard] {what}\n      Action: {action}", file=sys.stderr)
    return 1
