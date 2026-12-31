"""`read_plan`: what `nstack plan --json` says, what it could not read, and what is refused."""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest
from page_project import _base_plan, _cycle

from napkinstack.status_page.model import Need, Unread
from napkinstack.status_page.sources.checks import ReadError
from napkinstack.status_page.sources.plan import Hold, Plan, read_plan

Change = Callable[[dict], Any]
ASK = "this cycle: approve the pull request"
BEHIND = "local copy is behind the default branch"
LINES = ("holds", "deliverables")
FIRST = (*LINES, 0)


def plan() -> dict:
    data = {**_base_plan(), "cycles": [_cycle()], "needs_you": [ASK]}
    data["holds"]["deliverables"] = [
        {"id": "D1", "state": "held", "person": "someone", "agents": ["an-agent[bot]"]},
        {"id": "D2", "state": "free", "person": None, "agents": []},
    ]
    return data


HELD = Hold("D1", "held", "someone", ("an-agent[bot]",), ())
FREE = Hold("D2", "free", None, (), ())


def at(*path: str | int, **values: object) -> Change:
    """Set `values` in the object at `path`."""

    def change(data: Any) -> None:
        for key in path:
            data = data[key]
        data.update(values)

    return change


def drop(*path: str | int) -> Change:
    def change(data: Any) -> None:
        for key in path[:-1]:
            data = data[key]
        del data[path[-1]]

    return change


def both(*changes: Change) -> Change:
    return lambda data: [change(data) for change in changes]


def read(change: Change | None = None) -> Plan:
    data = plan()
    if change is not None:
        change(data)
    return read_plan(json.dumps(data))


def said(what: str, reason: str) -> tuple[Unread, ...]:
    return (Unread(what=what, reason=reason),)


def merges(*numbers: object) -> list[dict]:
    return [{"commit": "a" * 40, "pull_request": number} for number in numbers]


def test_complete_plan() -> None:
    found = read()
    assert (found.cycle, found.needs, found.checks_passed) == ("20-short-name", (Need(text=ASK),), True)
    assert (found.holds, found.unread, found.stage) == ((HELD, FREE), (), None)


@pytest.mark.parametrize(
    ("change", "pick", "want"),
    [
        pytest.param(at("checks", passed=False), lambda p: p.checks_passed, False, id="checks failed"),
        pytest.param(at(*FIRST, state="weird"), lambda p: p.holds[0].state, "weird", id="state as written"),
        pytest.param(at(cycle=None), lambda p: (p.cycle, p.unread), (None, ()), id="no cycle"),
        pytest.param(at(holds=None), lambda p: (p.holds, p.unread), (None, ()), id="no holds"),
        pytest.param(
            both(at(needs_you=[]), at("holds", deliverables=[])),
            lambda p: (p.needs, p.holds, p.unread),
            ((), (), ()),
            id="empty lists are not unread",
        ),
        pytest.param(
            both(at(project=[]), at("cycle", extra=1), at(*FIRST, extra=True)),
            lambda p: (p.cycle, p.holds[0]),
            ("20-short-name", HELD),
            id="extra fields",
        ),
        pytest.param(drop(*FIRST, "agents"), lambda p: p.holds[0].agents, (), id="no agents"),
        pytest.param(
            at(*FIRST, merges=merges(None, 7, 12)),
            lambda p: p.holds[0].merges,
            (7, 12),
            id="merges in order, without nulls",
        ),
        pytest.param(at("holds", differs=None), lambda p: p.unread, (), id="differs null"),
        pytest.param(at(stage="framed"), lambda p: p.stage, "framed", id="framed"),
        pytest.param(at(stage="unframed"), lambda p: p.stage, "unframed", id="unframed"),
        pytest.param(at(stage="unreadable"), lambda p: p.stage, "unreadable", id="unreadable"),
        pytest.param(at(stage=None), lambda p: p.stage, None, id="stage null"),
        pytest.param(at(stage="half-framed"), lambda p: p.stage, None, id="stage unknown is not guessed"),
        pytest.param(at(stage=3), lambda p: p.stage, None, id="stage number"),
        # What could not be read is said, never taken as empty.
        pytest.param(
            at(needs_you=None, needs_you_unknown="broken"),
            lambda p: (p.needs, p.unread),
            (None, said("needs", "broken")),
            id="needs unknown",
        ),
        pytest.param(
            at(needs_you=None, stage="framed"),
            lambda p: (p.needs, p.unread),
            (None, said("needs", "nstack gave no reason")),
            id="needs null, no reason",
        ),
        pytest.param(
            at(needs_you=None, stage="unreadable"),
            lambda p: (p.needs, p.unread),
            (None, said("needs", "nstack gave no reason")),
            id="needs null, unreadable project",
        ),
        pytest.param(
            at(needs_you=None, stage="unframed"),
            lambda p: (p.needs, p.unread),
            (None, ()),
            id="needs null, unframed",
        ),
        pytest.param(
            at(holds={"unread": "broken", "deliverables": None}),
            lambda p: (p.holds, p.unread),
            (None, said("holds", "broken")),
            id="holds unread",
        ),
        pytest.param(
            both(at(needs_you=None, needs_you_unknown="no needs"), at(holds={"unread": "no holds"})),
            lambda p: (p.needs, p.holds, p.unread),
            (None, None, said("needs", "no needs") + said("holds", "no holds")),
            id="both unread, in order",
        ),
        pytest.param(
            at(*FIRST, merges=None),
            lambda p: (p.holds[0].merges, p.cycle, p.unread),
            (None, "20-short-name", said("merges", "nstack could not read them")),
            id="merges null costs the merges alone",
        ),
        pytest.param(
            at("holds", differs=BEHIND),
            lambda p: (p.holds, p.unread),
            ((HELD, FREE), said("holds", BEHIND)),
            id="differs keeps the lines",
        ),
        pytest.param(
            at("holds", unread="broken", differs=BEHIND),
            lambda p: (p.holds, p.unread),
            (None, said("holds", "broken")),
            id="unread wins over differs",
        ),
        pytest.param(
            at("holds", differs="write me at forge.example/x"),
            lambda p: p.unread,
            said("holds", "write me at forge.example/x"),
            id="plain text left alone",
        ),
    ],
)
def test_what_is_read(change: Change, pick: Callable[[Plan], object], want: object) -> None:
    assert pick(read(change)) == want


@pytest.mark.parametrize("password", ["secret", "se/cret"])
@pytest.mark.parametrize("field", ["needs_you_unknown", "unread", "differs"])
def test_passwords_are_redacted(field: str, password: str) -> None:
    text = f"see https://user:{password}@forge.example/x for details"
    if field == "needs_you_unknown":
        change = at(needs_you=None, needs_you_unknown=text)
    else:
        change = at("holds", **{field: text})
    (unread,) = read(change).unread
    assert unread.reason == "see https://forge.example/x for details"


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("fatal: '/srv/ada/my shop.git' does not appear to be a git repository", "fatal: 'a local path' does not appear to be a git repository"),
        ("origin is a working clone (/srv/x/shop), not the shared remote", "origin is a working clone (a local path), not the shared remote"),
        ("origin is a working clone (file:///srv/x/shop), not it", "origin is a working clone (a local path), not it"),
        ("origin is a working clone (file://localhost/srv/x/shop), not it", "origin is a working clone (a local path), not it"),
        ("cannot read file:/srv/x, path=/srv/x", "cannot read a local path, path=a local path"),
        ("docs/*/x.md, src/{a,b}/c.py, <cycle>/<id>, https://[::1]/a/b", "docs/*/x.md, src/{a,b}/c.py, <cycle>/<id>, https://[::1]/a/b"),
        ("error: cannot open /srv/ada/shop/.git/FETCH_HEAD: Permission denied", "error: cannot open a local path: Permission denied"),
        (r"cannot open D:\work\shop, sorry", "cannot open a local path, sorry"),
        ("cannot open ~" + "/shop/x", "cannot open a local path"),
        ("fatal: unable to access 'https://forge.example/acme/shop.git/': timed out", "fatal: unable to access 'https://forge.example/acme/shop.git/': timed out"),
        ("yes and/or no, 3 / 4, docs/project/plan.md, git@forge.example:acme/shop.git", "yes and/or no, 3 / 4, docs/project/plan.md, git@forge.example:acme/shop.git"),
    ],
)
def test_a_path_of_this_machine_is_never_said(text: str, want: str) -> None:
    assert read(at("holds", unread=text)).unread == said("holds", want)
    assert read(at("holds", differs=text)).unread == said("holds", want)
    assert read(at(needs_you=None, needs_you_unknown=text)).unread == said("needs", want)


def test_a_hold_gives_its_times_and_an_unreadable_one_costs_that_time_alone() -> None:
    first, second = read(at(*FIRST, since="2026-01-05T08:00:00Z", last_worked="not a time")).holds
    assert (first.since, first.last_worked) == (datetime(2026, 1, 5, 8, tzinfo=UTC), None)
    assert (second.since, second.last_worked) == (None, None)


def refused(text: str, names: str) -> None:
    with pytest.raises(ReadError) as exc:
        read_plan(text)
    message = str(exc.value)
    assert message.startswith("nstack plan --json: ") and names in message


@pytest.mark.parametrize(
    ("text", "names"),
    [
        ("{not json", "JSON"),
        ("9" * 5000, "JSON"),
        ("[" * 100000, "JSON"),
        ("[]", "object"),
        ("42", "object"),
        ('"text"', "object"),
    ],
    ids=["broken", "huge number", "deep nesting", "list", "number", "string"],
)
def test_a_text_that_is_no_plan_is_refused(text: str, names: str) -> None:
    refused(text, names)


@pytest.mark.parametrize(
    ("change", "names"),
    [
        pytest.param(at(schema=2), "schema", id="schema 2"),
        pytest.param(at(schema="1"), "schema", id="schema string"),
        pytest.param(at(schema=True), "schema", id="schema true"),
        pytest.param(drop("schema"), "schema", id="no schema"),
        pytest.param(drop("needs_you"), "needs_you", id="no needs_you"),
        pytest.param(drop("cycle"), "cycle", id="no cycle"),
        pytest.param(drop("holds"), "holds", id="no holds"),
        pytest.param(drop("checks"), "checks", id="no checks"),
        pytest.param(at(checks=None), "checks", id="checks null"),
        pytest.param(at(checks=[]), "checks", id="checks list"),
        pytest.param(at(checks={}), "checks passed", id="checks empty"),
        pytest.param(at("checks", passed=None), "checks passed", id="passed null"),
        pytest.param(at("checks", passed=0), "checks passed", id="passed 0"),
        pytest.param(at("checks", passed=1), "checks passed", id="passed 1"),
        pytest.param(at("checks", passed="false"), "checks passed", id="passed string"),
        pytest.param(at(needs_you="approve"), "needs_you", id="needs string"),
        pytest.param(at(needs_you=[1]), "needs_you", id="needs number"),
        pytest.param(at(needs_you_unknown=3), "needs_you_unknown", id="needs unknown number"),
        pytest.param(at(cycle="20-short-name"), "cycle is not an object", id="cycle string"),
        pytest.param(at(cycle={}), "cycle name", id="cycle without a name"),
        pytest.param(at(holds=[]), "holds", id="holds list"),
        pytest.param(at("holds", unread=3), "holds.unread", id="unread number"),
        pytest.param(at("holds", differs=3), "holds.differs", id="differs number"),
        pytest.param(at("holds", differs=[]), "holds.differs", id="differs list"),
        pytest.param(at("holds", differs={}), "holds.differs", id="differs object"),
        pytest.param(at("holds", differs=True), "holds.differs", id="differs true"),
        pytest.param(drop(*LINES), "holds deliverables", id="no lines"),
        pytest.param(at("holds", deliverables={}), "holds.deliverables", id="lines object"),
        pytest.param(
            both(at("holds", differs=BEHIND), drop(*LINES)),
            "holds deliverables",
            id="differs does not excuse missing lines",
        ),
        pytest.param(
            at("holds", differs=BEHIND, deliverables="D1"),
            "holds.deliverables",
            id="differs does not excuse lines of another shape",
        ),
        pytest.param(at("holds", deliverables=["text"]), "deliverable is not an object", id="line text"),
        pytest.param(drop(*FIRST, "id"), "deliverable id", id="no id"),
        pytest.param(at(*FIRST, id=3), "deliverable id", id="id number"),
        pytest.param(drop(*FIRST, "state"), "deliverable state", id="no state"),
        pytest.param(at(*FIRST, state=None), "deliverable state", id="state null"),
        pytest.param(at(*FIRST, person=1), "deliverable person", id="person number"),
        pytest.param(at(*FIRST, agents="an-agent[bot]"), "deliverable agents", id="agents string"),
        pytest.param(at(*FIRST, agents=[3]), "deliverable agents", id="agent number"),
        pytest.param(at(*FIRST, merges={}), "merges", id="merges object"),
        pytest.param(at(*FIRST, merges="text"), "merges", id="merges string"),
        pytest.param(at(*FIRST, merges=5), "merges", id="merges number"),
        pytest.param(at(*FIRST, merges=True), "merges", id="merges true"),
        pytest.param(at(*FIRST, merges=["text"]), "merge", id="merge string"),
        pytest.param(at(*FIRST, merges=[{"commit": "a"}]), "pull_request", id="merge without a number"),
        pytest.param(at(*FIRST, merges=merges(True)), "pull_request", id="merge number true"),
        pytest.param(at(*FIRST, merges=merges(5.0)), "pull_request", id="merge number 5.0"),
        pytest.param(at(*FIRST, merges=merges("5")), "pull_request", id="merge number string"),
    ],
)
def test_a_plan_of_another_shape_is_refused(change: Change, names: str) -> None:
    data = plan()
    change(data)
    refused(json.dumps(data), names)
