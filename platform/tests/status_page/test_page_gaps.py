"""Wrong answers that no other test saw: each case fails on one injected defect."""

import re
import subprocess
from datetime import UTC, date, datetime
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest
from page_builders import deliverable, lot, page

from status_page.live import serve
from status_page.lots_map import lots_map
from status_page.model import Page, State
from status_page.read import ForgeAnswer, read_page
from status_page.sources.forge import Forge, PullRequest
from status_page.sources.git import read_trailers
from status_page.sources.plan import Hold, Plan
from status_page.sources.plan_cycles import Cycle, Planned
from status_page.state import merge_order

NOW = datetime(2026, 1, 10, tzinfo=UTC)


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def _pull(number: int, merged_at: datetime | None = None) -> PullRequest:
    return PullRequest(number, "ann", False, ("D1",), NOW, merged_at)


def _read(root: Path, holds=(), opened=(), merged=()) -> Page:
    """A page of one deliverable, from what the two commands would have said."""
    planned = (Planned("D1", "Title", None, "planned", (), ()),)
    cycle = Cycle(
        1, "1-one", "One", None, "open", date(2026, 1, 6), date(2026, 1, 20), None, None, planned, (), None
    )
    plan = Plan("1-one", (cycle,), None, holds, True, ())
    forge = Forge(opened, merged, (), ())
    answers = ((plan, None), ForgeAnswer(forge, merged))
    return read_page(root, NOW, transcripts=[], answers=answers)


def test_live_listens_on_this_machine_alone(monkeypatch) -> None:
    bound = []
    listening = lambda server: bound.append(server.socket.getsockname()[0])  # noqa: E731
    monkeypatch.setattr(ThreadingHTTPServer, "serve_forever", listening)
    serve(SimpleNamespace(wait=lambda: None), lambda *_: None)
    assert bound == ["127.0.0.1"]


def test_of_two_open_requests_the_first_is_linked(tmp_path: Path) -> None:
    held = (Hold("D1", "held", None, ("ann",), None),)
    assert _read(tmp_path, held, (_pull(12), _pull(9))).deliverables[0].pull_request == 9


def test_a_commit_of_the_first_day_names_its_session(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("GIT_COMMITTER_DATE", "2026-01-06T12:00:00+00:00")
    _git(tmp_path, "init", "-q")
    message = "Work\n\nDeliverable: D1\n\nAgent-Session: s1\n"
    who = ("-c", "user.name=Invented", "-c", "user.email=invented@example.invalid")
    _git(tmp_path, *who, "commit", "-q", "--allow-empty", "-m", message)
    assert read_trailers(tmp_path, date(2026, 1, 6), UTC) == ({"D1": {"s1"}}, None)


def test_a_request_on_two_lots_waits_for_the_deeper_one() -> None:
    items = [deliverable(i, State.REVIEW, pull_request=n) for i, n in (("D1", 5), ("D2", 6), ("D3", 5))]
    lots = (lot("A", ["D1"]), lot("B", ["D2"], ["A"]), lot("C", ["D3"], ["B"]))
    assert [step.pull_request for step in merge_order(items, lots)] == [6, 5]


def test_the_project_is_named_after_its_address(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "remote", "add", "origin", "https://example.org/org/acme.git")
    assert _read(tmp_path).project.name == "acme"


def test_of_two_holds_on_one_deliverable_the_first_counts(tmp_path: Path) -> None:
    holds = tuple(Hold("D1", state, None, (who,), None) for state, who in (("held", "ann"), ("free", "bob")))
    (only,) = _read(tmp_path, holds).deliverables
    assert (only.state, only.holder) == (State.PROGRESS, "ann")


def test_a_merged_request_reaches_the_thread_of_its_deliverable(tmp_path: Path) -> None:
    found = _read(tmp_path, (), (), (_pull(7, merged_at=NOW),))
    assert [(thread.deliverable, thread.last) for thread in found.work.threads] == [("D1", NOW.date())]


@pytest.mark.parametrize(("free", "widths"), [(29, ["n1", "n12"]), (12, ["n1", "n11"])])
def test_a_state_of_one_in_many_keeps_the_thinnest_segment(free: int, widths: list[str]) -> None:
    states = [State.FREE] * free + [State.DONE]
    items = [deliverable(f"D{n}", state) for n, state in enumerate(states)]
    drawn = lots_map(page(items, [lot("A", [item.id for item in items])]))
    assert re.findall(r'<i class="\w+ (n\d+)">', drawn) == widths
