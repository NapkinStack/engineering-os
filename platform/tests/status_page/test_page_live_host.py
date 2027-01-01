"""`--host`: where `--live` listens, and what it says when other machines can read the page."""

import http.client
import socket
import struct
import threading
from pathlib import Path
from queue import Queue
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest

from napkinstack import cli
from napkinstack.status_page import command
from napkinstack.status_page import live as server
from napkinstack.status_page.live import serve


def _served(host: str) -> tuple[str, str | None]:
    said: Queue = Queue()
    live = SimpleNamespace(page=lambda: "the page", wait=lambda limit: None)
    # A thread that ends with the tests: only an interruption stops the server.
    threading.Thread(target=serve, args=(live, lambda *both: said.put(both), host), daemon=True).start()
    return said.get(timeout=10)


def _status(address: str, host: str) -> int:
    at = urlsplit(address)
    connection = http.client.HTTPConnection("127.0.0.1", at.port, timeout=5)
    connection.request("GET", at.path, headers={"Host": f"{host}:{at.port}"})
    try:
        return connection.getresponse().status
    finally:
        connection.close()


@pytest.mark.parametrize("host", ["127.0.0.1", "0.0.0.0"])
def test_it_starts_without_looking_for_the_name_of_this_machine(
    monkeypatch: pytest.MonkeyPatch, host: str
) -> None:
    """Python's own server asks the network for it, which can take more than ten seconds on a Mac."""
    asked: list[str] = []
    monkeypatch.setattr("socket.getfqdn", lambda name="": asked.append(name) or "a-name")
    here, _ = _served(host)
    assert asked == [] and _status(here, "127.0.0.1") == 200


def test_every_address_is_open_only_when_asked() -> None:
    assert _served("127.0.0.1")[1] is None
    here, shared = _served("0.0.0.0")
    assert urlsplit(here).hostname == "127.0.0.1"
    assert urlsplit(shared).hostname not in ("127.0.0.1", "0.0.0.0", None)
    assert urlsplit(shared)[2] == urlsplit(here)[2] != "/", "the key is in both"


@pytest.mark.parametrize(
    ("host", "status"),
    [("127.0.0.1", 200), ("192.0.2.7", 200), ("localhost", 200), ("evil.example", 421), ("", 421)],
)
def test_a_name_made_to_point_here_gets_nothing(host: str, status: int) -> None:
    assert _status(_served("0.0.0.0")[0], host) == status


def test_the_name_given_to_other_machines_is_answered(monkeypatch) -> None:
    """Without a route the address is the machine's name; a browser sends it in small letters."""
    monkeypatch.setattr(server, "_outside", lambda: "MyBox")
    here, shared = _served("0.0.0.0")
    assert urlsplit(shared).netloc.startswith("MyBox:")
    assert _status(here, "mybox") == 200


def test_an_address_of_the_network_is_said_to_be_shared(monkeypatch) -> None:
    lan = SimpleNamespace(is_unspecified=False, is_loopback=False)
    monkeypatch.setattr(server, "ip_address", lambda bound: lan)
    here, shared = _served("127.0.0.1")
    assert here == shared


@pytest.mark.parametrize(
    ("said", "ours"),
    [("box:80", True), ("BOX:80", True), ("10.0.0.1:80", True)]
    + [("box:81", False), ("10.0.0.1:81", False), ("box", False), ("10.0.0.1", False), ("other:80", False)],
)
def test_a_request_names_this_machine_and_its_port(said: str, ours: bool) -> None:
    assert server._ours(said, {"box"}, 80) is ours


@pytest.mark.parametrize(("route", "expected"), [(True, "192.0.2.7"), (False, "MyBox")])
def test_the_outside_address_is_the_one_of_the_route_else_the_name(monkeypatch, route, expected) -> None:
    class Route:
        def __enter__(self):
            return self

        def __exit__(self, *_: object) -> None:
            pass

        def connect(self, at: object) -> None:
            if not route:
                raise OSError

        def getsockname(self):
            return "192.0.2.7", 1

    monkeypatch.setattr(server.socket, "socket", lambda *_: Route())
    monkeypatch.setattr(server.socket, "gethostname", lambda: "MyBox")
    assert server._outside() == expected


@pytest.mark.parametrize("host", ["192.0.2.1", "no..name"])
def test_an_address_not_of_this_machine_is_refused(host: str) -> None:
    with pytest.raises(OSError, match="--host"):
        serve(SimpleNamespace(), lambda *_: None, host)


def test_each_run_has_a_key_of_its_own() -> None:
    assert urlsplit(_served("127.0.0.1")[0].strip()).path != urlsplit(_served("127.0.0.1")[0]).path


def test_the_page_is_answered_while_the_browser_is_started() -> None:
    """One that runs in the terminal returns only once it is closed."""
    live = SimpleNamespace(page=lambda: "the page", wait=lambda limit: None)
    seen = []

    def browse(here: str, shared: str | None) -> None:
        seen.append(_status(here, "127.0.0.1"))
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        serve(live, browse)
    assert seen == [200]


def test_when_it_stops_the_port_closes_before_the_reading_is_waited_for() -> None:
    at, waited = [], []

    def wait(limit: float) -> None:
        with pytest.raises(ConnectionRefusedError):
            socket.create_connection(("127.0.0.1", at[0]), 5)
        waited.append(limit)

    def stop(here: str, shared: str | None) -> None:
        at.append(urlsplit(here).port)
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        serve(SimpleNamespace(wait=wait), stop)
    assert waited == [server.ENDING]


def test_a_visitor_who_leaves_midway_is_not_said_in_the_terminal(monkeypatch, capsys) -> None:
    ended, handle = threading.Event(), server._Server.handle_error
    taken, take = threading.Event(), server._Server.process_request

    def accepted(*args) -> None:
        take(*args)
        taken.set()

    def noted(*args) -> None:
        handle(*args)
        ended.set()

    monkeypatch.setattr(server._Server, "handle_error", noted)
    monkeypatch.setattr(server._Server, "process_request", accepted)
    port = urlsplit(_served("127.0.0.1")[0]).port
    visitor = socket.create_connection(("127.0.0.1", port), 5)
    visitor.sendall(b"GET / HTTP/1.1\r\nHost")
    assert taken.wait(5)
    visitor.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))  # closed by a reset
    visitor.close()
    assert ended.wait(5)
    assert capsys.readouterr().err == ""


def test_a_defect_of_the_server_is_said_in_the_terminal(monkeypatch, capsys) -> None:
    with server._Server(("127.0.0.1", 0), None) as one:
        try:
            raise ValueError("a defect")
        except ValueError:
            one.handle_error(None, ("127.0.0.1", 1))
    assert "a defect" in capsys.readouterr().err


def test_a_visitor_who_sends_nothing_is_let_go(monkeypatch) -> None:
    monkeypatch.setattr(server, "SILENT", 0.1)
    port = urlsplit(_served("127.0.0.1")[0]).port
    with socket.create_connection(("127.0.0.1", port), 5) as visitor:
        assert visitor.recv(1) == b""


@pytest.mark.parametrize("shared", [None, "http://192.0.2.7:1/key/"])
def test_the_terminal_says_who_can_read(tmp_path: Path, monkeypatch, capsys, shared: str | None) -> None:
    asked = []

    def stub(live: object, ready, host: str) -> None:
        asked.append(host)
        ready("http://127.0.0.1:1/key/", shared)

    monkeypatch.setattr(command, "serve", stub)
    monkeypatch.setattr(command, "ask_plan", lambda root: (None, None))
    chosen = [] if shared is None else ["--host", "0.0.0.0"]
    assert cli.main(["dashboard", "--root", str(tmp_path), "--live", "--no-open", *chosen]) == 0
    out = capsys.readouterr().out
    assert asked == ["127.0.0.1" if shared is None else "0.0.0.0"]
    warned = ["Whoever has this address can read the page" in out, "unencrypted" in out]
    assert warned == [shared is not None] * 2
    assert shared is None or f"another machine: {shared}" in out
