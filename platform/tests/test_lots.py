"""
C13 (PDR-0033, D437): a cycle's lots, read when the decider accepts them. Every refusal proves it fails (P5)
and gives its Action (P6); what a cycle's life changes without touching the plan refuses nothing.
"""

from __future__ import annotations

import datetime

import pytest
import yaml

from napkinstack.fitness import lots, plan
from test_plan import CHARTER, TODAY, cycle, deliverable, framed, write
from test_pull_request import check, git


def items(**changes) -> list[dict]:
    """D1 and D2 in `login`, D3 in `billing`, D4 of no module; `D2={...}` changes one."""
    given = {"D1": {}, "D2": {}, "D3": {"module": "billing"}, "D4": {"module": None}}
    made = []
    for ident, own in given.items():
        item = {**deliverable(id=ident), **own, **changes.get(ident, {})}
        made.append(item)
    return made


PAIR = {"id": "L1", "deliverables": ["D1", "D2"]}
SINGLE = {"id": "L2", "deliverables": ["D3"], "alone": "the only one in its module"}
GOOD = [PAIR, SINGLE]


def read(listed, size=4, **changes):
    return lots.read({"lots": listed, "deliverables": items(**changes)}, size)


CONFORMANT = {
    "a pair and a single, the one of no module out": (GOOD, {}),
    "the one of no module alone in its lot": ([*GOOD, {"id": "L3", "deliverables": ["D4"], "alone": "a record"}], {}),
    "a lot after another": ([PAIR, {**SINGLE, "after": ["L1"]}], {}),
    "ids of digits, dashes and underscores, as text": ([{**PAIR, "id": "2-a_b"}, {**SINGLE, "id": "7"}], {}),
    "a deferred one left in its lot": (GOOD, {"D2": {"state": "deferred"}}),
    "a dropped one left in its lot, alone": (GOOD, {"D3": {"state": "dropped"}}),
    "a deferred one in no lot": ([PAIR], {"D3": {"state": "deferred"}}),
    "an after between two of the same lot": (GOOD, {"D2": {"after": ["D1"]}}),
    "a reason with a no-break space, as French writes it": ([PAIR, {**SINGLE, "alone": "rouge\u00a0: à part"}], {}),
}


@pytest.mark.parametrize(("listed", "changes"), CONFORMANT.values(), ids=CONFORMANT)
def test_conformant_lots_are_read(listed, changes):
    found, problems = read(listed, **changes)
    assert problems == []
    assert [one["id"] for one in found] == [one["id"] for one in listed]
    assert all(set(one) == {"id", "deliverables", "after", "alone"} for one in found)


# the entry, the deliverables' changes, what the cause says, what the Action gives
REFUSED = {
    "no list": ("L1", {}, "expected a list", "one entry per pull request"),
    "an entry not a mapping": ([PAIR, SINGLE, "D4"], {}, "lot no. 3", "{id: "),
    "no id": ([{"deliverables": ["D1", "D2"]}, SINGLE], {}, "lot no. 1: id missing", "an id"),
    "an id of a number": ([{**PAIR, "id": 1}, SINGLE], {}, "id 1", '- {id: "1", deliverables: [D1, D2]}'),
    "an id with a space": ([{**PAIR, "id": "lot 1"}, SINGLE], {}, "id 'lot 1'", "letters, digits"),
    "an id twice": ([PAIR, {**SINGLE, "id": "L1"}], {}, "L1: id used twice", "another id"),
    "no deliverable": ([*GOOD, {"id": "L3", "deliverables": []}], {}, "L3: deliverables", "at least one"),
    "an unknown deliverable": ([{**PAIR, "deliverables": ["D1", "D2", "D9"]}, SINGLE], {}, "D9", "correct"),
    "one listed twice in its lot": ([{**PAIR, "deliverables": ["D1", "D2", "D1"]}, SINGLE], {}, "D1 listed twice",
                                    "- {id: L1, deliverables: [D1, D2]}"),
    "two modules": ([{"id": "L1", "deliverables": ["D1", "D2", "D3"]}], {}, "two modules or more", "one lot per module"),
    "one of no module with others": ([{**PAIR, "deliverables": ["D1", "D2", "D4"]}, SINGLE], {}, "D4, of no module", "take D4 out"),
    "over the size": ([{"id": "L1", "deliverables": ["D1", "D2"]}, SINGLE], {}, "2 deliverables", "lot_size"),
    "in two lots": ([PAIR, {**SINGLE, "deliverables": ["D3"]}, {"id": "L3", "deliverables": ["D1"], "alone": "x"}], {},
                    "D1 is in L1 and L3", "one of them"),
    "in no lot": ([PAIR], {}, "D3 is in no lot", '- {id: L2, deliverables: [D3], alone: "<reason>"}'),
    "a lot of one with no reason": ([PAIR, {"id": "L2", "deliverables": ["D3"]}], {}, "L2: one deliverable, and no alone",
                                    '- {id: L2, deliverables: [D3], alone: "<reason>"}'),
    "a reason left as the model": ([PAIR, {**SINGLE, "alone": "<reason>"}], {}, "L2: one deliverable, and no alone", "alone"),
    "a reason on two lines": ([PAIR, {**SINGLE, "alone": "a\nb"}], {}, "L2: alone", "one line"),
    "a reason that is no text": ([PAIR, {**SINGLE, "alone": True}], {}, "L2: alone", "one line"),
    "a reason on a lot of several": ([{**PAIR, "alone": "why"}, SINGLE], {}, "L1: alone on a lot of 2",
                                     "- {id: L1, deliverables: [D1, D2]}"),
    "an unknown key": ([{**PAIR, "owner": "ada"}, SINGLE], {}, "L1: unknown key owner", "id, deliverables, after, alone"),
    "after no list": ([PAIR, {**SINGLE, "after": "L1"}], {}, "L2: after 'L1'", "- {id: L2, deliverables: [D3], after: [L1]"),
    "after an unknown lot": ([PAIR, {**SINGLE, "after": ["L9"]}], {}, "L2: after L9", "correct"),
    "a lot after itself": ([PAIR, {**SINGLE, "after": ["L2"]}], {}, "loop: L2 → L2", "remove"),
    "a loop between lots": ([{**PAIR, "after": ["L2"]}, {**SINGLE, "after": ["L1"]}], {}, "loop: ", "remove"),
    "a loop across both orders": ([PAIR, {**SINGLE, "after": ["L1"]}], {"D1": {"after": ["D3"]}}, "D1 is after D3", "remove"),
    "a loop between deliverables' lots": (GOOD, {"D1": {"after": ["D3"]}, "D3": {"after": ["D2"]}}, "D3 is after D2", "remove"),
    "a loop through one in no lot": ([PAIR, {**SINGLE, "after": ["L1"]}],
                                     {"D1": {"after": ["D4"]}, "D4": {"after": ["D3"]}}, "D1 is after D3, through D4", "remove"),
    "a loop from a lot to itself, through one in no lot": (GOOD, {"D1": {"after": ["D4"]}, "D4": {"after": ["D2"]}},
                                                           "loop: L1 → L1 (D1 is after D2, through D4)", "remove"),
    "the same, the direct wait written too": (GOOD, {"D1": {"after": ["D2", "D4"]}, "D4": {"after": ["D2"]}},
                                              "loop: L1 → L1 (D1 is after D2, through D4)", "remove"),
    "an id YAML reads as a date no calendar holds": ([PAIR, {"id": "2026-99-99", "deliverables": ["D3"]}], {}, "no alone",
                                                     '- {id: "2026-99-99", deliverables: [D3], alone: "<reason>"}'),
}


@pytest.mark.parametrize(("listed", "changes", "cause", "action"), REFUSED.values(), ids=REFUSED)
def test_lots_not_conformant_are_refused_with_their_action(request, listed, changes, cause, action):
    found, problems = read(listed, size=1 if "over the size" in request.node.callspec.id else 4, **changes)
    assert found is None
    assert any(cause in said and action in then for said, then in problems), problems


def test_every_problem_is_said_at_once_so_a_red_one_taken_out_shows_both_lines():
    found, problems = read([{**PAIR, "deliverables": ["D1"]}, SINGLE])
    assert found is None and len(problems) == 2
    said = "\n".join(then for _, then in problems)
    assert '- {id: L1, deliverables: [D1], alone: "<reason>"}' in said
    assert '- {id: L3, deliverables: [D2], alone: "<reason>"}' in said  # the next id nobody uses


def test_one_line_to_paste_carries_every_forced_correction():
    _, problems = read([PAIR, {"id": 2, "deliverables": ["D3", "D3"], "after": "L1"}])
    said = "\n".join(then for _, then in problems)
    assert len(problems) == 4 and said.count("- {") == 1, said
    assert '- {id: "2", deliverables: [D3], after: [L1], alone: "<reason>"}' in said


IN_DOUBT = {
    "no id": {"deliverables": ["D3"]},
    "an id that is none": {"id": "lot 1", "deliverables": ["D3"]},
    "an unknown key": {"id": "L2", "deliverables": ["D3"], "owner": "ada"},
    "an after of no text": {"id": "L2", "deliverables": ["D3"], "after": [1]},
    "an after of no such lot": {"id": "L2", "deliverables": ["D3"], "after": ["L9"]},
    "an unknown deliverable": {"id": "L2", "deliverables": ["D3", "D9"], "alone": "why"},
    "two modules": {"id": "L2", "deliverables": ["D3", "D1"], "alone": "why"},
    "an id twice": {"id": "L1", "deliverables": ["D3"]},
    "one in two lots": {"id": "L2", "deliverables": ["D1"]},
}


@pytest.mark.parametrize("entry", IN_DOUBT.values(), ids=IN_DOUBT)
def test_no_line_is_given_while_the_entry_leaves_a_choice(entry):
    _, problems = read([PAIR, entry], D3={"state": "deferred"})
    assert problems and not any("- {" in then for _, then in problems), problems


def test_a_line_to_paste_is_read_back_as_it_was_meant():
    awkward = {"id": "no", "deliverables": ["D3"], "after": ["1"], "alone": 'says "why": é # not a comment'}
    assert yaml.safe_load(lots.line(awkward)) == [awkward]


def test_the_joined_order_holds_what_the_deliverables_impose_each_once():
    found, problems = read([PAIR, {**SINGLE, "after": ["L1"]}], D3={"after": ["D1", "D2"]})
    assert problems == [] and found[1]["after"] == ["L1"]
    found, _ = read(GOOD, D3={"after": ["D4"]}, D4={"after": ["D2"]})
    assert found[1]["after"] == ["L1"], "through a deliverable in no lot"


def test_absent_lots_are_a_problem_only_when_one_is_owed():
    assert len(lots.read({"deliverables": items()}, 4)[1]) == 1
    owed_none = [{**one, "state": "deferred"} if one["module"] else one for one in items()]
    assert lots.read({"deliverables": owed_none}, 4) == (None, [])


def test_the_size_is_not_read_on_a_cycle_that_is_over():
    listed = [PAIR, SINGLE]
    assert read(listed, size=None)[1] == [] and read(listed, size=1)[1]


# --- what the plan says ----------------------------------------------------------------------

def test_plan_warns_of_a_proposed_cycle_and_never_refuses_it(tmp_path, capsys):
    framed(tmp_path, cycles={"01-first.md": cycle(status="proposed")})
    assert plan.run(tmp_path) == 0
    said = capsys.readouterr().out
    assert "WARNING [C13] 01-first.md" in said and "Action:" in said
    for quiet in (cycle(), cycle(status="proposed", accepted_on=TODAY.isoformat()),
                  cycle(status="proposed", lots=[{"id": "L1", "deliverables": ["D1"], "alone": "the only one"}])):
        write(tmp_path, "cycles/01-first.md", quiet)
        assert plan.run(tmp_path) == 0
        assert "C13" not in capsys.readouterr().out


def test_plan_json_gives_the_lots_or_why_not(tmp_path):
    def said(**changes):
        framed(tmp_path, cycles={"01-first.md": cycle(**changes)})
        one = plan.cycles(tmp_path)[0]
        return one["lots"], one["lots_problem"]

    good = [{"id": "L1", "deliverables": ["D1"], "alone": "the only one"}]
    assert said(lots=good) == ([{"id": "L1", "deliverables": ["D1"], "after": [], "alone": "the only one"}], None)
    assert said() == (None, None)
    found, why = said(lots=[{"id": "L1", "deliverables": ["D1", "D9"]}])
    assert found is None and "D9" in why and "\n" not in why


# --- pr-check, which has the base ------------------------------------------------------------

LOTS = [{"id": "L1", "deliverables": ["D1", "D2"]}]
TWO = [deliverable(id="D1"), deliverable(id="D2")]
OLD = [{"id": "L1", "deliverables": ["D1", "D3"], "after": []}]  # two modules in one entry, and a lot of one with no reason
OLD_ITEMS = [deliverable(id="D1"), deliverable(id="D2"), deliverable(id="D3", module="billing")]


def moved(root, before: dict | None, after: dict, size: int | None = None) -> tuple[str, str]:
    """A framed repository whose cycle goes from `before` to `after`; returns (base, head)."""
    git(root, "init", "-q", "--initial-branch=main")
    framed(root, CHARTER, {} if before is None else {"01-first.md": before})
    if size:
        (root / ".copier-answers.yml").write_text(f"lot_size: {size}\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    base = git(root, "rev-parse", "HEAD")
    write(root, "cycles/01-first.md", after)
    git(root, "add", "-A")
    git(root, "commit", "-q", "--allow-empty", "-m", "the cycle")
    return base, git(root, "rev-parse", "HEAD")


def two(**changes) -> dict:
    return cycle(**{"deliverables": TWO, **changes})


DAY = TODAY.isoformat()
OVER = {"status": "closed", "outcome": "shipped", "ended_on": DAY}
ACCEPTANCES = {
    "a new cycle accepted with no lots": (None, two(), True),
    "a proposed cycle accepted with no lots": (two(status="proposed"), two(), True),
    "accepted while another runs, with no lots": (two(status="proposed"), two(status="proposed", accepted_on=DAY), True),
    "accepted with lots not conformant": (two(status="proposed"), two(lots=[{"id": "L1", "deliverables": ["D1"]}]), True),
    "accepted with its lots": (two(status="proposed"), two(lots=LOTS), False),
    "left proposed with no lots": (None, two(status="proposed"), False),
    "a running cycle that never had any": (two(), two(goal="Said better"), False),
    "a running cycle with the old lots": (cycle(deliverables=OLD_ITEMS, lots=OLD),
                                          cycle(deliverables=OLD_ITEMS, lots=OLD, goal="Said better"), False),
    "a running cycle whose old lots are changed": (cycle(deliverables=OLD_ITEMS, lots=OLD),
                                                   cycle(deliverables=OLD_ITEMS, lots=[*OLD, "x"]), False),
    "one the decider had accepted, now started": (two(status="proposed", accepted_on=DAY), two(accepted_on=DAY), False),
    "lots that no longer pass": (two(lots=LOTS), two(lots=[{"id": "L1", "deliverables": ["D1"]}]), True),
    "lots removed": (two(lots=LOTS), two(), True),
    "one added in no lot": (two(lots=LOTS), two(lots=LOTS, deliverables=[*TWO, deliverable(id="D3")]), True),
    "one deferred, left in its lot": (two(lots=LOTS), two(
        lots=LOTS, deliverables=[TWO[0], deliverable(id="D2", state="deferred")]), False),
    "a red one taken out, each with its reason": (two(lots=LOTS), two(lots=[
        {"id": "L1", "deliverables": ["D1"], "alone": "D2 came out red"},
        {"id": "L2", "deliverables": ["D2"], "alone": "red, fixed apart"}]), False),
    "the closure": (two(lots=LOTS), two(lots=LOTS, **OVER, deliverables=[
        deliverable(id="D1", state="accepted"), deliverable(id="D2", state="deferred")]), False),
    "the closure of a cycle with none": (two(), two(**OVER), False),
    "a closed cycle touched": (two(**OVER), two(**OVER, goal="Said better"), False),
    "a closed cycle whose lots are touched": (two(lots=LOTS, accepted_on=DAY, **OVER), two(accepted_on=DAY, **OVER), False),
    "accepted and closed at once": (two(status="proposed"), two(accepted_on=DAY, **OVER), False),
    "a proposal stopped before its word": (two(status="proposed"), two(status="stopped", outcome="stopped", ended_on=DAY), False),
}


@pytest.mark.parametrize(("before", "after", "refused"), ACCEPTANCES.values(), ids=ACCEPTANCES)
def test_c13_the_decider_accepts_lots_that_are_read(tmp_path, capsys, monkeypatch, before, after, refused):
    base, head = moved(tmp_path, before, after)
    code = check(tmp_path, base, head, "A cycle.", monkeypatch, deliverable_line=None)
    said = capsys.readouterr().out
    assert ("FAIL [C13] 01-first.md" in said) is refused, said
    assert code == (1 if refused else 0), said


@pytest.mark.parametrize(("at_base", "at_head", "refused"), [(1, 4, False), (4, 1, False)])
def test_c13_judges_both_sides_with_the_base_s_lot_size(tmp_path, capsys, monkeypatch, at_base, at_head, refused):
    """Lots over the size at the base never passed there; lots within it are not refused by the size the
    pull request itself lowers."""
    broken = [{"id": "L1", "deliverables": ["D1", "D2"], "alone": "why"}] if at_base == 1 else LOTS
    base, _ = moved(tmp_path, two(lots=LOTS), two(lots=broken, goal="Said better"), size=at_base)
    (tmp_path / ".copier-answers.yml").write_text(f"lot_size: {at_head}\n", encoding="utf-8")
    git(tmp_path, "commit", "-qam", "the size")
    check(tmp_path, base, git(tmp_path, "rev-parse", "HEAD"), "A cycle.", monkeypatch, deliverable_line=None)
    assert ("FAIL [C13]" in capsys.readouterr().out) is refused


RENAMED = {
    "running with none": (two(), two(), None),
    "running with the old lots": (cycle(deliverables=OLD_ITEMS, lots=OLD), cycle(deliverables=OLD_ITEMS, lots=OLD), None),
    "its lots broken on the way": (two(lots=LOTS), two(), "no longer do"),
    "accepted on the way": (two(status="proposed"), two(), "the decider's word is on lots"),
    "a closed one, still closed": (two(**OVER), two(**OVER), None),
    "a closed one gone, a new one accepted": (two(**OVER), two(), "the decider's word is on lots"),
}


@pytest.mark.parametrize(("before", "after", "cause"), RENAMED.values(), ids=RENAMED)
def test_c13_follows_a_cycle_that_changes_its_name(tmp_path, capsys, monkeypatch, before, after, cause):
    base, _ = moved(tmp_path, before, before)
    git(tmp_path, "mv", "docs/project/cycles/01-first.md", "docs/project/cycles/02-renamed.md")
    write(tmp_path, "cycles/02-renamed.md", after)
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "renamed")
    check(tmp_path, base, git(tmp_path, "rev-parse", "HEAD"), "A cycle.", monkeypatch, deliverable_line=None)
    said = capsys.readouterr().out
    assert ("FAIL [C13] 02-renamed.md: " in said and cause in said) if cause else "C13" not in said, said


def test_c13_follows_a_renamed_cycle_by_its_number_when_its_text_grew(tmp_path, capsys, monkeypatch):
    base, _ = moved(tmp_path, two(), two())
    git(tmp_path, "mv", "docs/project/cycles/01-first.md", "docs/project/cycles/01-renamed.md")
    path = tmp_path / "docs/project/cycles/01-renamed.md"
    path.write_text(path.read_text(encoding="utf-8") + "".join(f"\nA line said for the {n}th time.\n" for n in range(90)), encoding="utf-8")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "renamed, and longer")
    assert not git(tmp_path, "diff", "--name-only", "--diff-filter=R", "-M", base, "HEAD"), "git sees no rename here"
    check(tmp_path, base, git(tmp_path, "rev-parse", "HEAD"), "A cycle.", monkeypatch, deliverable_line=None)
    assert "C13" not in capsys.readouterr().out


@pytest.mark.parametrize("before", [two(status="proposed"), two(lots=LOTS)], ids=["accepted", "lots removed"])
def test_c13_reads_a_cycle_written_with_windows_line_ends(tmp_path, capsys, monkeypatch, before):
    moved(tmp_path, before, before)
    path = tmp_path / "docs/project/cycles/01-first.md"
    git(tmp_path, "config", "core.autocrlf", "false")
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    git(tmp_path, "commit", "-qam", "CRLF")
    base = git(tmp_path, "rev-parse", "HEAD")
    write(tmp_path, "cycles/01-first.md", two())
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    git(tmp_path, "commit", "-qam", "the cycle")
    check(tmp_path, base, git(tmp_path, "rev-parse", "HEAD"), "A cycle.", monkeypatch, deliverable_line=None)
    assert "FAIL [C13] 01-first.md" in capsys.readouterr().out


@pytest.mark.parametrize("torn", [b"---\ngoal: \xe9t\xe9\n---\n", b"---\ngoal: [\n---\n"], ids=["not UTF-8", "torn YAML"])
def test_c13_is_silent_when_the_base_cannot_be_read(tmp_path, capsys, monkeypatch, torn):
    """The pull request that repairs an accepted cycle is not judged as the one that accepts it."""
    moved(tmp_path, two(), two())
    path = tmp_path / "docs/project/cycles/01-first.md"
    whole = path.read_bytes()
    path.write_bytes(torn)
    git(tmp_path, "commit", "-qam", "torn")
    base = git(tmp_path, "rev-parse", "HEAD")
    path.write_bytes(whole)
    git(tmp_path, "commit", "-qam", "repaired")
    check(tmp_path, base, git(tmp_path, "rev-parse", "HEAD"), "A cycle.", monkeypatch, deliverable_line=None)
    assert "C13" not in capsys.readouterr().out


def test_c13_reads_the_cycle_where_the_branch_left_the_base(tmp_path, capsys, monkeypatch):
    """The base accepted the cycle since, with no lots: this branch still gives the decider's word."""
    base, head = moved(tmp_path, two(status="proposed"), two())
    git(tmp_path, "checkout", "-q", "-b", "ahead", base)
    write(tmp_path, "cycles/01-first.md", two(goal="Accepted there"))
    git(tmp_path, "commit", "-qam", "accepted on the base")
    ahead = git(tmp_path, "rev-parse", "HEAD")
    git(tmp_path, "checkout", "-q", "main")
    check(tmp_path, ahead, head, "A cycle.", monkeypatch, deliverable_line=None)
    assert "FAIL [C13] 01-first.md" in capsys.readouterr().out


def test_c13_is_not_lifted_by_the_out_of_cycle_label(tmp_path, capsys, monkeypatch):
    base, head = moved(tmp_path, two(status="proposed"), two())
    assert check(tmp_path, base, head, "Out of cycle: a reason.", monkeypatch, labels="out-of-cycle", deliverable_line=None) == 1
    assert "FAIL [C13]" in capsys.readouterr().out


def test_c13_refers_to_the_budget_and_copies_no_figure(tmp_path, capsys, monkeypatch):
    base, head = moved(tmp_path, two(status="proposed"), two())
    check(tmp_path, base, head, "A cycle.", monkeypatch, deliverable_line=None)
    said = capsys.readouterr().out
    assert "Action:" in said and "05-workflow.md §4" in said and "400" not in said


def test_the_form_s_own_lots_are_the_shape_c13_reads():
    """The form shows a lot of one with a reason to write, and a lot of several, commented."""
    from test_playbooks import SKELETON

    form = (SKELETON / "forms/cycle.md").read_text(encoding="utf-8")
    data = plan.front_matter(form)[0]
    assert data["lots"] == [{"id": "L1", "deliverables": ["D1"], "alone": lots.MODEL}]
    assert [cause for cause, _ in lots.read(data, 4)[1]] == [
        "lot L1: one deliverable, and no alone: the reason why nothing goes with it"], "the model's words are no reason"
    shown = yaml.safe_load(next(one for one in form.splitlines() if one.startswith("  # - {id: L2")).replace("# ", "", 1))
    assert set(shown[0]) == {"id", "deliverables", "after"}
