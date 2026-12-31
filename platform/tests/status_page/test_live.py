"""`--live`: what is read again and when, who is answered, and how it stops."""

import http.client
import os
import signal
import subprocess
import sys
import threading
import time
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

import pytest

from napkinstack import cli
from napkinstack.status_page import command
from napkinstack.status_page import live as live_module
from napkinstack.status_page import read as read_module
from napkinstack.status_page.kept import PARTS
from napkinstack.status_page.live import FORGE, HERE, LONGEST, PLAN, Live
from napkinstack.status_page.model import Unread
from napkinstack.status_page.read import ForgeAnswer
from napkinstack.status_page.sources.forge import Forge
from napkinstack.status_page.sources.plan import Plan
from napkinstack.status_page.sources.plan_cycles import Cycle

START = datetime(2026, 1, 7, tzinfo=UTC)
CYCLE = Cycle(1, "one", "", None, "accepted", date(2026, 1, 1), date(2026, 1, 9), None, None, (), (), None)
REFUSED = ForgeAnswer(merged_unread=(Unread("merged pull requests", "no answer"),))


class Project:
    """A project whose every reading is counted, with a clock moved by hand."""

    def __init__(self) -> None:
        self.now = 0.0
        self.reads: list[str] = []
        self.cycle: str | None = "one"
        self.answer = ForgeAnswer()
        self.takes = {"plan": 0.0, "forge": 0.0, "here": 0.0}
        self.gone = self.no_plan = False
        self.drawn = 0
        self.live = Live(self._plan, self._forge, self._draw, self._time, lambda: self.now)

    def _read(self, what: str) -> None:
        self.reads.append(what)
        self.now += self.takes[what]

    def _plan(self):
        self._read("plan")
        if self.no_plan:
            return None, Unread("plan", "plan command failed")
        return Plan(self.cycle, (), None, None, True, ()), None

    def _forge(self, plan):
        self._read("forge")
        return self.answer

    def _time(self) -> datetime:
        return START + timedelta(seconds=self.now)

    def _draw(self, plan, forge, reads) -> str:
        self._read("here")
        self.shown = plan[0], forge.merged, {item.what: (item.at, item.reason) for item in reads}
        if self.gone:
            raise OSError("no such folder")
        self.drawn += 1
        return f"page {self.drawn}"

    def after(self, seconds: float) -> list[str]:
        """What one request reads once that time has passed."""
        self.now += seconds
        self.reads.clear()
        self.live.page()
        self.live.wait()
        return list(self.reads)


def test_the_first_page_is_whole() -> None:
    project = Project()
    assert project.reads == ["plan", "forge", "here"]
    assert project.live.page() == "page 1"


def test_nothing_is_read_before_it_is_due_nor_while_nobody_asks() -> None:
    project = Project()
    assert project.after(HERE - 1) == []
    assert project.after(1) == ["here"]
    project.reads.clear()
    project.now += 10 * LONGEST
    assert project.reads == []


def test_the_plan_and_the_forge_keep_their_own_time() -> None:
    project = Project()
    assert project.after(PLAN - 1) == ["here"]
    assert project.after(1 + HERE) == ["plan", "here"]
    assert project.after(FORGE - PLAN) == ["forge", "here"]


def test_another_cycle_asks_the_forge_at_once() -> None:
    project = Project()
    project.cycle = "two"
    assert project.after(PLAN) == ["plan", "forge", "here"]


def test_a_forge_that_refuses_is_asked_less_and_less_then_as_before() -> None:
    project = Project()
    project.answer = REFUSED
    assert "forge" in project.after(FORGE)
    assert "forge" not in project.after(2 * FORGE - 1)
    assert "forge" in project.after(HERE)
    for _ in range(5):
        project.after(LONGEST)
    project.answer = ForgeAnswer()
    assert "forge" not in project.after(LONGEST - 1)
    assert "forge" in project.after(HERE)
    assert "forge" in project.after(FORGE)


def test_a_forge_that_breaks_is_said_and_asked_less_too(capsys) -> None:
    project = Project()
    project.answer = ForgeAnswer(None, ())
    project.after(FORGE)
    ask = project.live._ask_forge
    project.live._ask_forge = lambda plan: ask(plan) and 1 // 0
    assert "forge" in project.after(FORGE)
    assert "ZeroDivisionError" in capsys.readouterr().err
    assert project.shown[1] == () and project.shown[2]["merged pull requests"][1] == "reading failed"
    assert "forge" not in project.after(2 * FORGE - 1)
    assert "forge" in project.after(HERE)


def test_a_forge_that_breaks_after_another_cycle_is_said_not_read() -> None:
    project, given = Project(), []
    draw = project.live._draw
    project.live._draw = lambda plan, forge, reads: given.append(forge) or draw(plan, forge, reads)
    project.live._ask_forge = lambda plan: 1 // 0
    project.cycle = "two"
    project.after(PLAN)
    assert project.live._page is not None
    assert [(item.what, item.reason) for item in given[0].merged_unread] == [("merged pull requests", "reading failed")]
    open_cycle = replace(Plan("one", (), None, None, True, ()), cycles=(CYCLE,))
    assert [item.what for item in live_module._no_forge(open_cycle).forge.unread] == list(PARTS)


def test_an_answer_with_a_part_missing_is_a_refusal() -> None:
    lost = (Unread("issues", "no answer"),)
    assert ForgeAnswer(Forge((), (), None, lost), ()).refused
    assert not ForgeAnswer(Forge((), (), (), ()), ()).refused


def test_a_slow_reading_takes_a_tenth_of_the_time_at_most() -> None:
    project = Project()
    project.takes["plan"] = 12.0
    assert "plan" in project.after(PLAN)
    assert "plan" not in project.after(119)
    assert "plan" in project.after(HERE)


def test_a_folder_out_of_reach_keeps_the_last_page_then_is_read_again() -> None:
    project = Project()
    project.gone = True
    assert project.after(HERE) == ["here"]
    assert project.live.page() == "page 1"
    assert project.after(1) == []
    project.gone = False
    project.after(HERE)
    assert project.live.page() == "page 2"


def test_a_source_that_fails_keeps_its_values_and_its_time_until_it_answers() -> None:
    project = Project()
    project.answer = ForgeAnswer(None, ())
    project.after(FORGE)
    plan, _, reads = project.shown
    first = reads["merged pull requests"][0]
    project.no_plan, project.answer = True, REFUSED
    project.after(FORGE)
    assert project.shown[:2] == (plan, ())
    assert project.shown[2]["merged pull requests"] == (first, "no answer")
    assert project.shown[2]["plan"] == (reads["plan"][0], "plan command failed")
    project.no_plan, project.answer = False, ForgeAnswer(None, ())
    project.after(LONGEST)
    now = START + timedelta(seconds=project.now)
    assert project.shown[2] == {"plan": (now, None), "merged pull requests": (now, None)}


def test_nothing_is_kept_from_another_cycle() -> None:
    project = Project()
    project.answer = ForgeAnswer(None, ())
    project.after(FORGE)
    project.cycle, project.answer = "two", REFUSED
    project.after(FORGE)
    assert project.shown[1] is None
    assert list(project.shown[2]) == ["plan"]


def test_two_requests_never_read_at_once_and_none_waits() -> None:
    project, begun, go = Project(), threading.Event(), threading.Event()
    count = []

    def slow(plan, forge, reads) -> str:
        count.append(1)
        begun.set()
        assert go.wait(5)
        return "new"

    project.live._draw = slow
    project.now += HERE
    assert project.live.page() == "page 1"
    assert begun.wait(5)
    assert [project.live.page() for _ in range(3)] == ["page 1"] * 3
    go.set()
    project.live.wait()
    assert (project.live.page(), len(count)) == ("new", 1)


def test_requests_that_come_together_start_one_reading() -> None:
    project, go, together = Project(), threading.Event(), threading.Barrier(8)
    count = []
    project.live._draw = lambda *_: count.append(1) or go.wait(5) and "new"
    project.now += HERE

    def slowly() -> float:
        time.sleep(0.01)
        return project.now

    project.live._clock = slowly
    askers = [threading.Thread(target=lambda: (together.wait(5), project.live.page())) for _ in range(8)]
    for one in askers:
        one.start()
    for one in askers:
        one.join(5)
    go.set()
    project.live.wait()
    assert len(count) == 1


def test_a_long_reading_does_not_hold_the_command_that_stops() -> None:
    project, go = Project(), threading.Event()
    project.live._draw = lambda *_: go.wait(20) and "new"
    project.now += HERE
    project.live.page()
    began = time.monotonic()
    project.live.wait(0.1)
    assert time.monotonic() - began < 5
    assert project.live._reader.is_alive() and project.live._reader.daemon
    go.set()


def test_the_page_served_is_given_when_each_source_was_read(tmp_path, monkeypatch) -> None:
    drawn = []
    monkeypatch.setattr(command, "ask_plan", lambda root: (Plan(None, (), None, None, True, ()), None))
    monkeypatch.setattr(command, "ask_forge", lambda root, plan: ForgeAnswer(None, ()))
    monkeypatch.setattr(command, "render", lambda page, live: drawn.append(page) or "page")
    monkeypatch.setattr(command, "serve", lambda *_: None)
    assert command.run(tmp_path, None, False, live=True) == 0
    assert [item.what for item in drawn[0].reads] == ["plan", "merged pull requests"]


def test_who_is_at_work_is_said_by_the_live_page_alone(tmp_path, monkeypatch) -> None:
    given = []
    work = read_module.build_work
    monkeypatch.setattr(read_module, "build_work", lambda *args, now: given.append(now) or work(*args, now=now))
    said = Plan("one", (CYCLE,), None, None, True, ()), None
    monkeypatch.setattr(read_module, "ask_plan", lambda root: said)
    monkeypatch.setattr(read_module, "ask_forge", lambda root, plan: ForgeAnswer())
    read_module.read_page(tmp_path, START)
    read_module.read_page(tmp_path, START, (said, ForgeAnswer()))
    assert given == [None, START]


@pytest.mark.skipif(sys.platform == "win32", reason="no such signal there")
def test_a_command_asked_to_outlive_its_terminal_does(under_nohup, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(command, "serve", lambda *_: None)
    monkeypatch.setattr(command, "ask_plan", lambda root: (None, None))
    before = signal.getsignal(signal.SIGTERM)
    try:
        assert command.run(tmp_path, None, False, live=True) == 0
        assert signal.getsignal(signal.SIGHUP) is signal.SIG_IGN
    finally:
        signal.signal(signal.SIGTERM, before)


def test_a_reading_that_breaks_shows_no_page_until_the_next_one(capsys) -> None:
    project = Project()
    draw = project.live._draw
    project.live._draw = lambda *_: 1 // 0
    project.after(HERE)
    assert project.live.page() is None
    project.live.wait()
    assert "ZeroDivisionError" in capsys.readouterr().err
    project.live._draw = draw
    project.after(HERE)
    assert project.live.page() == "page 2"


def test_the_browser_is_given_a_private_file_and_not_the_address(tmp_path: Path, monkeypatch, capsys) -> None:
    seen = []

    def started(url: str) -> bool:
        file = Path(url2pathname(urlsplit(url).path))
        seen.append((url, file.read_text("utf-8"), file.parent.stat().st_mode & 0o77, file))
        raise KeyboardInterrupt

    monkeypatch.setattr("webbrowser.open", started)
    assert cli.main(["dashboard", "--root", str(tmp_path), "--live"]) == 0
    address = capsys.readouterr().out.splitlines()[0]
    ((url, text, others, file),) = seen
    assert address not in url and f"url={address}" in text
    assert others == 0 or sys.platform == "win32"
    assert not file.parent.exists()


def _default_signals() -> None:
    """Ctrl-C and a closed terminal act on the command, whatever the run of the tests ignores:
    a background shell hands that down for the one, `nohup` for the other."""
    for one in (signal.SIGINT, signal.SIGHUP):
        signal.signal(one, signal.SIG_DFL)


@pytest.fixture
def under_nohup():
    """Run the SIGHUP case as `nohup` would, so the check does not depend on how pytest was started."""
    if sys.platform == "win32":
        yield
        return
    before = signal.signal(signal.SIGHUP, signal.SIG_IGN)
    yield
    signal.signal(signal.SIGHUP, before)


@pytest.fixture
def served(tmp_path: Path):
    """The command itself on a folder with nothing to read, and its address."""
    root = tmp_path / "acme"
    root.mkdir()
    process = subprocess.Popen(
        [sys.executable, "-P", "-m", "napkinstack", "dashboard", "--root", str(root), "--live", "--no-open"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env={**os.environ, "TMPDIR": str(tmp_path)},
        cwd=tmp_path,
        preexec_fn=None if sys.platform == "win32" else _default_signals,
    )
    assert process.stdout is not None
    yield process, urlsplit(process.stdout.readline().strip()), root
    process.kill()
    process.communicate()


def _ask(address, path=None, host=None, method="GET"):
    connection = http.client.HTTPConnection("127.0.0.1", address.port, timeout=5)
    headers = {} if host is None else {"Host": host}
    connection.request(method, address.path if path is None else path, headers=headers)
    answer = connection.getresponse()
    body = answer.read().decode()
    connection.close()
    return answer, body


def test_the_page_is_answered_at_its_address_alone(served) -> None:
    _, address, root = served
    assert address.hostname == "127.0.0.1"
    answer, body = _ask(address)
    assert answer.status == 200
    assert "<title>acme</title>" in body
    assert answer.getheader("Content-Type") == "text/html; charset=utf-8"
    assert answer.getheader("Content-Security-Policy") == "frame-ancestors 'none'"
    assert answer.getheader("Cache-Control") == "no-store"
    assert answer.getheader("Cross-Origin-Resource-Policy") == "same-origin"
    assert answer.getheader("X-Content-Type-Options") == "nosniff"
    assert answer.getheader("Referrer-Policy") == "no-referrer"
    assert len(address.path.strip("/")) >= 22, "a key nobody guesses: 128 bits"
    assert _ask(address, host=f"localhost:{address.port}")[0].status == 200
    for path in ("/", "/index.html", address.path + "x", address.path + "../"):
        refused, said = _ask(address, path)
        assert (refused.status, "acme" in said) == (404, False), path
    assert list(root.iterdir()) == [], "nothing is written in the project"


def test_another_host_or_another_method_gets_nothing(served) -> None:
    _, address, _ = served
    for host in ("evil.example", f"evil.example:{address.port}", "127.0.0.1", ""):
        answer, body = _ask(address, host=host)
        assert (answer.status, "<title>acme" in body) == (421, False), host
    for method in ("POST", "PUT", "DELETE", "OPTIONS"):
        answer, body = _ask(address, method=method)
        assert (answer.status, "<title>acme" in body) == (501, False), method


@pytest.mark.skipif(sys.platform == "win32", reason="no signal is sent to a process there")
@pytest.mark.parametrize("sent", ["SIGINT", "SIGTERM", "SIGHUP"])
def test_it_stops_cleanly_and_leaves_no_port(under_nohup, served, sent) -> None:
    process, address, _ = served
    _ask(address)
    process.send_signal(getattr(signal, sent))
    _, said = process.communicate(timeout=10)
    assert (process.returncode, said) == (0, "")
    with pytest.raises(ConnectionRefusedError):
        _ask(address)


@pytest.mark.parametrize(
    ("options", "said"),
    [(["--live", "--out", "here"], "--live writes no file"), (["--host", "127.0.0.1"], "--host is for --live"),
     (["--live", "--host", ""], "--host names no address"), (["--live", "--host", "::1"], "--host takes an IPv4 address"),
     (["--live", "--host", "192.0.2.1"], "cannot be served")],
)
def test_options_that_do_not_go_together_are_refused_before_anything_is_written(tmp_path, monkeypatch, capsys, options, said):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["dashboard", "--root", str(tmp_path), "--no-open", *options]) == 1
    out, err = capsys.readouterr()
    assert out == "" and f"FAIL [dashboard] {said}" in err.replace("the page ", "") and "\n      Action: " in err
    assert list(tmp_path.iterdir()) == []


@pytest.mark.skipif(sys.platform == "win32", reason="file modes are not enforced on Windows")
def test_a_project_that_cannot_be_read_is_refused_and_not_served(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(command, "serve", lambda *_: pytest.fail("served"))
    root = tmp_path / "acme"
    root.mkdir(mode=0o000)
    try:
        assert command.run(root, None, False, live=True) == 1
    finally:
        root.chmod(0o700)
    out, err = capsys.readouterr()
    assert out == "" and "cannot be read" in err and "Action: name the project's folder with --root" in err


def test_a_browser_that_does_not_open_leaves_the_address(tmp_path, monkeypatch, capsys):
    def stop(live, ready, host):
        ready("http://127.0.0.1:1/key/", None)

    monkeypatch.setattr(command, "serve", stop)
    monkeypatch.setattr("webbrowser.open", lambda url: False)
    assert cli.main(["dashboard", "--root", str(tmp_path), "--live"]) == 0
    out, err = capsys.readouterr()
    assert out.startswith("http://127.0.0.1:1/key/\n") and "Action: open the address above by hand" in err
