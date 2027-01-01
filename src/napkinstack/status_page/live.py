"""`--live`: the same page at an address, of this machine alone unless asked otherwise, read again
while someone looks at it."""

from __future__ import annotations

import secrets
import socket
import sys
import threading
import time
import traceback
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import IPv4Address, ip_address
from socketserver import TCPServer
from typing import Any

from .kept import PARTS, Late, answered, current, keep_forge, keep_plan
from .model import Reading, Unread
from .read import ForgeAnswer, PlanAnswer
from .sources.forge import MERGED, Forge
from .sources.plan import Plan

# Seconds from the end of one reading to the start of the next.
HERE = 5.0
PLAN = 60.0
FORGE = 90.0
LONGEST = 900.0  # between two questions to a forge that refuses
# A slow reading is spaced out: it takes a tenth of the time at most.
_SHARE = 10
LOCAL = "127.0.0.1"
SILENT = 30.0  # a visitor who sends nothing is let go
ENDING = 1.0  # given to a reading in progress when the command stops


class _Pace:
    """When one source is read next."""

    def __init__(self, every: float) -> None:
        self._every = self._wait = every
        self.due = float("-inf")

    def read(self, started: float, ended: float, refused: bool = False) -> None:
        self._wait = min(self._wait * 2, LONGEST) if refused else self._every
        self.due = ended + max(self._wait, _SHARE * (ended - started))


class Live:
    """The last page read. Nothing is read while nobody asks for it, and never twice at once."""

    def __init__(
        self,
        ask_plan: Callable[[], PlanAnswer],
        ask_forge: Callable[[Plan | None], ForgeAnswer],
        draw: Callable[[PlanAnswer, ForgeAnswer, tuple[Reading, ...]], str],
        now: Callable[[], datetime],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._ask_plan, self._ask_forge, self._draw = ask_plan, ask_forge, draw
        self._now, self._clock = now, clock
        self._here, self._plan, self._forge = _Pace(HERE), _Pace(PLAN), _Pace(FORGE)
        self._said: PlanAnswer = (None, None)
        self._asked = ForgeAnswer()
        self._reads: dict[str, Reading] = {}
        self._lock = threading.Lock()
        self._reader: threading.Thread | None = None
        self._page: str | None = self._read()

    def page(self) -> str | None:
        """The last page, at once, none when the last reading broke;
        when it is due, the next one is read for the next request."""
        with self._lock:
            if not self._reading() and self._clock() >= self._here.due:
                self._reader = threading.Thread(target=self._refresh, daemon=True)
                self._reader.start()
            return self._page

    def wait(self, limit: float | None = None) -> None:
        """Return once nothing is being read, or after that many seconds."""
        if self._reader is not None:
            self._reader.join(limit)

    def _reading(self) -> bool:
        return self._reader is not None and self._reader.is_alive()

    def _refresh(self) -> None:
        try:
            self._page = self._read()
        except OSError:
            # A folder out of reach for now: the last page stays, and says when it was read.
            pass
        except Exception:
            # Nothing says how true the last page still is.
            self._page = None
            traceback.print_exc()

    def _read(self) -> str:
        started = self._clock()
        if started >= self._plan.due:
            before = self._said[0]
            self._said, late = keep_plan(self._said, self._ask_plan())
            self._plan.read(started, self._clock())
            self._note(("plan",) if self._said[0] is not None else (), late)
            if _about(before) != _about(self._said[0]):
                # What the forge said was about another cycle, or about none.
                self._asked, self._forge.due = ForgeAnswer(), float("-inf")
                self._reads = {"plan": self._reads["plan"]} if "plan" in self._reads else {}
        started = self._clock()
        if started >= self._forge.due:
            try:
                answer = self._ask_forge(self._said[0])
            except Exception:
                # A defect here, said in the terminal; for the page, a forge that did not answer.
                traceback.print_exc()
                answer = _no_forge(self._said[0])
            self._forge.read(started, self._clock(), answer.refused)
            self._asked, late = keep_forge(self._asked, answer)
            self._note(answered(self._asked), late)
        started = self._clock()
        try:
            return self._draw(self._said, self._asked, tuple(self._reads.values()))
        finally:
            self._here.read(started, self._clock())

    def _note(self, shown: tuple[str, ...], late: Late) -> None:
        """The time of what has just answered; the reason of what has not, beside its last time."""
        reasons = {item.what: item.reason for item in late}
        for what in shown:
            last = self._reads.get(what)
            if what in reasons and last is not None:
                self._reads[what] = replace(last, reason=reasons[what])
            else:
                self._reads[what] = Reading(what, self._now())


def _no_forge(plan: Plan | None) -> ForgeAnswer:
    lost = tuple(Unread(what, "reading failed") for what in PARTS)
    forge = Forge(None, None, None, lost) if current(plan) is not None else None
    return ForgeAnswer(forge, None, tuple(item for item in lost if item.what == MERGED))


def _about(plan: Plan | None) -> tuple[str | None, str | None]:
    return (plan.cycle if plan is not None else None), current(plan)


class _Server(ThreadingHTTPServer):
    def server_bind(self) -> None:
        """Python's own also looks for this machine's name, never used here: a slow question on a Mac."""
        TCPServer.server_bind(self)
        self.server_name, self.server_port = str(self.server_address[0]), self.server_address[1]

    def handle_error(self, request: Any, client_address: Any) -> None:
        """A visitor who leaves before the end is no error of the command; its terminal says the others."""
        if not isinstance(sys.exception(), (ConnectionError, TimeoutError)):
            super().handle_error(request, client_address)


def serve(live: Live, ready: Callable[[str, str | None], None], host: str = LOCAL) -> None:
    """Answer until interrupted, on this machine alone unless `host` says more.
    `ready` is given the address to open here, and the one other machines can use, if any.
    Other accounts, or other machines, reach the port too: only the address printed holds the key."""
    path = f"/{secrets.token_urlsafe(16)}/"

    class Handler(BaseHTTPRequestHandler):
        timeout = SILENT

        def do_GET(self) -> None:
            # A site whose name is made to point here would send its own name, never a number.
            if not _ours(self.headers.get("Host") or "", names, port):
                self.send_error(HTTPStatus.MISDIRECTED_REQUEST)
            elif self.path != path:
                self.send_error(HTTPStatus.NOT_FOUND)
            elif (page := live.page()) is None:
                self.send_error(HTTPStatus.INTERNAL_SERVER_ERROR)
            else:
                body = page.encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                # The rest of the policy is in the page; this part counts only as a header.
                self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
                self.send_header("Cross-Origin-Resource-Policy", "same-origin")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            """Nothing: the terminal keeps the address."""

    try:
        server = _Server((host, 0), Handler)
    except (OSError, UnicodeError) as exc:
        raise OSError(0, f"nothing can listen at --host {host} ({exc})") from exc
    answering = threading.Thread(target=server.serve_forever, daemon=True)
    with server:
        bound, port = str(server.server_address[0]), server.server_port
        everywhere = ip_address(bound).is_unspecified
        outside = _outside() if everywhere else bound
        names = {"localhost", host.lower(), outside.lower()}
        here = f"http://{LOCAL if everywhere else bound}:{port}{path}"
        shared = f"http://{outside}:{port}{path}"
        # It answers before the browser is started: one that runs in the terminal returns only once closed.
        answering.start()
        try:
            ready(here, None if ip_address(bound).is_loopback else shared)
            while answering.is_alive():
                answering.join(1)  # with no limit, Ctrl-C would not be heard on Windows
        finally:
            server.shutdown()
            server.server_close()
            live.wait(ENDING)


def _ours(said: str, names: set[str], port: int) -> bool:
    name, _, at = said.rpartition(":")
    try:
        return at == str(port) and (name.lower() in names or bool(IPv4Address(name)))
    except ValueError:
        return False


def _outside() -> str:
    """This machine's address on its network, else its name. Nothing is sent: a route is only picked."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
        try:
            route.connect(("192.0.2.1", 9))  # an address kept for examples
            return str(route.getsockname()[0])
        except OSError:
            return socket.gethostname()
