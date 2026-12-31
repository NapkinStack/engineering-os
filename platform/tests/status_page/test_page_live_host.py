"""`--host`: where `--live` listens, and what it says when other machines can read the page."""

import http.client
import threading
from pathlib import Path
from queue import Queue
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest

from status_page import __main__ as command
from status_page import live as server
from status_page.live import serve


def _served(host: str) -> tuple[str, str | None]:
    said: Queue = Queue()
    live = SimpleNamespace(page=lambda: "the page", wait=lambda: None)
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


@pytest.mark.parametrize("shared", [None, "http://192.0.2.7:1/key/"])
def test_the_terminal_says_who_can_read(tmp_path: Path, monkeypatch, capsys, shared: str | None) -> None:
    asked = []

    def stub(live: object, ready, host: str) -> None:
        asked.append(host)
        ready("http://127.0.0.1:1/key/", shared)

    monkeypatch.setattr(command, "serve", stub)
    monkeypatch.setattr(command, "ask_plan", lambda root: (None, None))
    chosen = [] if shared is None else ["--host", "0.0.0.0"]
    assert command.main([str(tmp_path), "--live", "--no-open", *chosen]) == 0
    out = capsys.readouterr().out
    assert asked == ["127.0.0.1" if shared is None else "0.0.0.0"]
    warned = ["Whoever has this address can read the page" in out, "unencrypted" in out]
    assert warned == [shared is not None] * 2
    assert shared is None or f"another machine: {shared}" in out


@pytest.mark.parametrize("wrong", [["--host", "0.0.0.0"], ["--live", "--host", ""]])
def test_a_host_that_means_nothing_is_refused(tmp_path: Path, monkeypatch, capsys, wrong: list[str]) -> None:
    monkeypatch.setattr(command, "serve", lambda *_: None)
    monkeypatch.setattr(command, "ask_plan", lambda root: (None, None))
    with pytest.raises(SystemExit) as stopped:
        command.main([str(tmp_path), *wrong])
    assert stopped.value.code == 2 and "--host" in capsys.readouterr().err
