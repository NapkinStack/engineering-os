"""
The charter and the cycles (PDR-0002): every rule proves it fails (P5) and names itself
(P6). Run by platform/tests/run.sh; its helpers are shared with test_pull_request.py.
"""

from __future__ import annotations

import datetime
from pathlib import Path

import pytest
import yaml

from napkinstack.fitness import plan

TODAY = datetime.date.today()
CHARTER = {"status": "accepted", "decider": "@alice",
           "success_criteria": ["Customers receive their invoice the day their order ships"]}


def cycle(start: datetime.date | None = None, weeks: int = 3, **changes) -> dict:
    """An accepted cycle started a week ago, with one ready deliverable; `None` removes a key."""
    start = start or TODAY - datetime.timedelta(days=7)
    data = {"goal": "Customers receive their invoices", "status": "accepted", "appetite_weeks": weeks,
            "start": start.isoformat(), "end": (start + datetime.timedelta(weeks=weeks)).isoformat(),
            "deliverables": [{"id": "D1", "title": "Send an invoice", "module": "login", "state": "ready",
                              "acceptance": ["Given an order, when it ships, then an invoice is sent"]}]}
    for key, value in changes.items():
        if value is None:
            data.pop(key, None)
        else:
            data[key] = value
    return data


def write(root, relative: str, front, body: str = "\n# Document\n") -> None:
    path = root / "docs" / "project" / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    text = front if isinstance(front, str) else "---\n" + yaml.safe_dump(front, sort_keys=False) + "---\n"
    path.write_text(text + body, encoding="utf-8")


def framed(root, charter=CHARTER, cycles: dict | None = None) -> None:
    write(root, "charter.md", charter)
    for name, data in (cycles if cycles is not None else {"01-first.md": cycle()}).items():
        write(root, f"cycles/{name}", data)


def deliverable(**changes) -> dict:
    item = cycle()["deliverables"][0]
    return {key: value for key, value in {**item, **changes}.items() if value is not None}


PLAN_CASES = {
    "C1 no front matter": (lambda r: write(r, "charter.md", "# Charter only"), "C1", True),
    "C1 front matter as a list": (lambda r: write(r, "charter.md", "---\n- a\n---\n"), "C1", True),
    "C2 unknown status": (lambda r: framed(r, {**CHARTER, "status": "draft"}), "C2", True),
    "C2 no decider": (lambda r: framed(r, {**CHARTER, "decider": ""}), "C2", True),
    "C2 no success criterion": (lambda r: framed(r, {**CHARTER, "success_criteria": []}), "C2", True),
    "C2 decider left as the template placeholder": (lambda r: framed(
        r, {**CHARTER, "decider": "@<github-handle>"}), "C2", True),
    "C2 decider not a handle": (lambda r: framed(r, {**CHARTER, "decider": "Fred Smith"}), "C2", True),
    "C2 decider a team, not a person": (lambda r: framed(
        r, {**CHARTER, "decider": "@NapkinStack/maintainers"}), "C2", True),
    "C3 no goal": (lambda r: framed(r, cycles={"01.md": cycle(goal="")}), "C3", True),
    "C3 a goal still the form's": (lambda r: framed(r, cycles={"01.md": cycle(goal="<One sentence: the outcome>")}), "C3", True),
    "C3 unknown status": (lambda r: framed(r, cycles={"01.md": cycle(status="running")}), "C3", True),
    "C3 appetite zero": (lambda r: framed(r, cycles={"01.md": cycle(appetite_weeks=0)}), "C3", True),
    "C3 appetite as a boolean": (lambda r: framed(r, cycles={"01.md": cycle(appetite_weeks=True)}), "C3", True),
    "C3 end not set by the appetite": (lambda r: framed(r, cycles={"01.md": cycle(end=TODAY.isoformat())}), "C3", True),
    "C3 both appetites (#370)": (lambda r: framed(r, cycles={"01.md": cycle(appetite_days=21)}), "C3", True),
    "C3 appetite in days zero": (lambda r: framed(r, cycles={"01.md": cycle(
        appetite_weeks=None, appetite_days=0, end=(TODAY - datetime.timedelta(days=7)).isoformat())}), "C3", True),
    "C3 end not set by the appetite in days": (lambda r: framed(r, cycles={"01.md": cycle(appetite_weeks=None,
                                                                                          appetite_days=4)}), "C3", True),
    "C3 start not a date": (lambda r: framed(r, cycles={"01.md": {**cycle(), "start": "soon"}}), "C3", True),
    "C3 accepted_on not a date (#354)": (lambda r: framed(r, cycles={"01.md": cycle(), "02.md": cycle(
        status="proposed", accepted_on="yes")}), "C3", True),
    "C4 no deliverable": (lambda r: framed(r, cycles={"01.md": cycle(deliverables=[])}), "C4", True),
    "C4 invalid id": (lambda r: framed(r, cycles={"01.md": cycle(deliverables=[deliverable(id="X1")])}), "C4", True),
    "C4 id used twice": (lambda r: framed(r, cycles={"01.md": cycle(deliverables=[deliverable(), deliverable()])}), "C4", True),
    "C4 no title": (lambda r: framed(r, cycles={"01.md": cycle(deliverables=[deliverable(title="")])}), "C4", True),
    "C4 unknown state": (lambda r: framed(r, cycles={"01.md": cycle(deliverables=[deliverable(state="wip")])}), "C4", True),
    "C4 ready without criteria": (lambda r: framed(r, cycles={"01.md": cycle(deliverables=[deliverable(acceptance=None)])}), "C4", True),
    "C5 two accepted cycles": (lambda r: framed(r, cycles={"01.md": cycle(), "02.md": cycle()}), "C5", True),
    "C5 accepted cycle, charter proposed": (lambda r: framed(r, {**CHARTER, "status": "proposed"}), "C5", True),
    "C6 closed without outcome": (lambda r: framed(r, cycles={"01.md": cycle(status="closed", ended_on=TODAY.isoformat())}), "C6", True),
    "C6 stopped, outcome of a closed cycle": (lambda r: framed(r, cycles={"01.md": cycle(
        status="stopped", outcome="shipped", ended_on=TODAY.isoformat())}), "C6", True),
    "C6 closed without its date": (lambda r: framed(r, cycles={"01.md": cycle(status="closed", outcome="completed")}), "C6", True),
    "C2 success criterion left as the template's (D51)": (lambda r: framed(
        r, {**CHARTER, "success_criteria": ["<An observable result, and when it is observed>"]}), "C2", True),
    "C4 title left as the template's (D51)": (lambda r: framed(r, cycles={"01.md": cycle(deliverables=[
        deliverable(title="<An outcome a user can observe; for a spike, the question it answers>")])}), "C4", True),
    "C4 acceptance left as the template's (D51)": (lambda r: framed(r, cycles={"01.md": cycle(deliverables=[
        deliverable(acceptance=["Given <context>, when <action>, then <observable result>"])])}), "C4", True),
}


def test_a_cycle_of_four_days_has_its_end_set_by_an_appetite_in_days(tmp_path, capsys):
    """#370: a four-day client engagement was written `appetite_weeks: 1`, and the engine read a
    week nobody agreed to. The appetite takes days too: still one decision, and one date."""
    start = TODAY - datetime.timedelta(days=1)
    framed(tmp_path, cycles={"01.md": cycle(start, appetite_weeks=None, appetite_days=4,
                                            end=(start + datetime.timedelta(days=4)).isoformat())})
    assert plan.run(tmp_path) == 0, capsys.readouterr().out


@pytest.mark.parametrize(("changes", "said"), [
    ({"appetite_days": 21}, "both set: the appetite is one decision"),
    ({"appetite_weeks": None, "appetite_days": 0, "end": (TODAY - datetime.timedelta(days=7)).isoformat()},
     "a whole number of at least 1"),
    ({"appetite_weeks": 0, "end": (TODAY - datetime.timedelta(days=7)).isoformat()}, "a whole number of at least 1"),
], ids=["both", "zero days", "zero weeks"])
def test_c3_says_which_appetite_is_wrong(tmp_path, capsys, changes, said):
    framed(tmp_path, cycles={"01.md": cycle(**changes)})
    assert plan.run(tmp_path) == 1
    assert said in capsys.readouterr().out


def test_an_appetite_key_left_empty_is_no_second_appetite(tmp_path, capsys):
    start = TODAY - datetime.timedelta(days=1)
    framed(tmp_path, cycles={"01.md": cycle(start, appetite_weeks="", appetite_days=4,
                                            end=(start + datetime.timedelta(days=4)).isoformat())})
    path = tmp_path / "docs" / "project" / "cycles" / "01.md"
    path.write_text(path.read_text(encoding="utf-8").replace("appetite_weeks: ''", "appetite_weeks:"), encoding="utf-8")
    assert plan.run(tmp_path) == 0, capsys.readouterr().out


@pytest.mark.parametrize(("prepare", "rule", "fails"), PLAN_CASES.values(), ids=PLAN_CASES.keys())
def test_plan(tmp_path, capsys, prepare, rule, fails):
    prepare(tmp_path)
    code = plan.run(tmp_path)
    output = capsys.readouterr().out
    assert f"[{rule}]" in output, output
    assert code == (1 if fails else 0), output


def test_a_deliverable_with_no_executable_criterion_is_told_where_it_belongs(tmp_path, capsys):
    """D72. The pilot's D1 was "five private invitations, and we count who acts". C4 asked for
    acceptance criteria; the agent stopped and asked — the rule worked — and the answer, five
    times, was "simulate it". A gate that cannot be paid is paid in counterfeit, and the
    counterfeit is merged and reviewed like the rest.

    The framework already had the right home: a **spike**, whose criteria name what will be
    recorded and the threshold it is read against, and where **a refuted result is a delivered
    one** (05-workflow.md §3, .nstack/playbooks/framing.md). "Nobody acted" was a delivered D1. The door
    existed and the refusal did not mention it, so the rule stays and the message opens it."""
    framed(tmp_path, cycles={"01.md": cycle(deliverables=[deliverable(
        title="The private invitation: five DMs, and we count who acts", acceptance=None)])})
    assert plan.run(tmp_path) == 1
    output = capsys.readouterr().out
    assert "[C4]" in output, output
    assert "knowledge" in output, output            # what such work produces
    assert "spike" in output, output                # the framework's own home for it
    assert "refuted result is a delivered one" in output, output   # what the pilot did not know
    assert "dependency with a date" in output, output              # and what is not a deliverable
    assert "looks like proof" in output, output     # why leaving one door open costs


@pytest.mark.parametrize("after, said", [
    ({"D1": "D2"}, "deliverable D1: after 'D2', expected a list"),
    ({"D1": ["D9"]}, "deliverable D1: after D9, and this cycle has no such deliverable"),
    ({"D2": ["D2"]}, "after in a loop: D2 → D2"),
    ({"D1": ["D3"], "D2": ["D1"], "D3": ["D2"]}, "after in a loop: D1 → D3 → D2 → D1, each waiting for the next"),
    ({"D1": ["the first"]}, "deliverable D1: after ['the first'], expected a list"),
    ({"D1": ["D2", "D3"], "D2": ["D3"], "D3": []}, None),  # a later one is no fault: the file's order says nothing
])
def test_what_a_deliverable_waits_for_is_judged(tmp_path, capsys, after, said):
    """D423 (#792): an order written in prose names a deliverable renamed or gone, or runs in a loop, unseen."""
    framed(tmp_path, cycles={"01.md": cycle(deliverables=[
        deliverable(id=ident, after=after.get(ident)) for ident in ("D1", "D2", "D3")])})
    code, out = plan.run(tmp_path), capsys.readouterr().out
    assert code == (1 if said else 0), out
    assert out.count("[C4]") == (1 if said else 0) and (said or "compliant") in out, out


def test_a_closed_cycle_s_after_is_judged_as_the_rest_of_its_deliverables(tmp_path, capsys):
    """D423: C4 judges a closed cycle's titles, states and issues; an `after` it holds is no exception."""
    framed(tmp_path, cycles={"01.md": cycle(status="closed", outcome="completed", ended_on=TODAY.isoformat(),
                                            deliverables=[deliverable(id="D1", after=["D9"])])})
    code, out = plan.run(tmp_path), capsys.readouterr().out
    assert code == 1 and "deliverable D1: after D9, and this cycle has no such deliverable" in out, out


def test_plan_framed(tmp_path, capsys):
    framed(tmp_path, cycles={"01-first.md": cycle(), "_TEMPLATE.md": "not a cycle",
                             "00-before.md": cycle(status="closed", outcome="completed", ended_on=TODAY.isoformat()),
                             "02-next.md": cycle(status="proposed", deliverables=[deliverable(state="proposed", acceptance=None)])})
    assert plan.run(tmp_path) == 0, capsys.readouterr().out


def test_plan_not_framed_yet(tmp_path, capsys):
    (tmp_path / "docs" / "project" / "cycles").mkdir(parents=True)
    assert plan.run(tmp_path) == 0
    assert "the project is unframed" in capsys.readouterr().out


def test_plan_not_applicable(tmp_path, capsys):
    assert plan.run(tmp_path) == 0
    assert "not applicable" in capsys.readouterr().out


def module(root, name: str, *files: str) -> None:
    for file in ("MANIFEST.yaml", "README.md", *files):
        path = root / "modules" / name / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x\n", encoding="utf-8")


def test_c14_code_before_any_framing_is_said_and_refuses_nothing(tmp_path, capsys):
    (tmp_path / "docs/project").mkdir(parents=True)
    module(tmp_path, "described")
    assert plan.run(tmp_path) == 0
    assert "C14" not in capsys.readouterr().out, "a module's description is not code"
    module(tmp_path, "shop", "src/app.py")
    module(tmp_path, "mail", "src/mail.py")
    assert plan.run(tmp_path) == 0
    said = capsys.readouterr().out
    assert "WARNING [C14] modules/: mail, shop hold code, and the project has no discovery, no charter and no cycle" in said
    module(tmp_path, "alpha", "a.py")
    module(tmp_path, "beta", "b.py")
    plan.run(tmp_path)
    assert "alpha, beta, mail and 1 more hold code" in capsys.readouterr().out
    assert "Action:" in said and "nstack discover" in said and "stage and not a fault" in said, said


@pytest.mark.parametrize("started", ["discovery.md", "charter.md", "cycles/01-first.md", "adoption.md"])
def test_c14_is_silent_once_the_framing_has_started(tmp_path, capsys, started):
    module(tmp_path, "shop", "src/app.py")
    write(tmp_path, started, {})
    plan.run(tmp_path)
    assert "C14" not in capsys.readouterr().out


def test_c14_is_said_beside_a_failure(tmp_path, capsys):
    """A new project's first code meets C8, the module map still its form: the warning is not lost there."""
    (tmp_path / "docs/project").mkdir(parents=True)
    module(tmp_path, "shop", "src/app.py")
    (tmp_path / "modules/README.md").write_text(plan.MODULE_MAP_FORM + "\n", encoding="utf-8")
    assert plan.run(tmp_path) == 1
    said = capsys.readouterr().out
    assert "[C8]" in said and "[C14]" in said, said


@pytest.mark.parametrize("decider", ["@alice", "alice", "@a-l-i-c-e", "a" * 39])
def test_plan_accepts_a_person(tmp_path, capsys, decider):
    """A decision has one owner, named the way GitHub names people (PDR-0004, rule 3)."""
    framed(tmp_path, {**CHARTER, "decider": decider})
    assert plan.run(tmp_path) == 0, capsys.readouterr().out


@pytest.mark.parametrize("criterion", [
    "The first invoice reaches a customer before 2026-12-31",
    "The 95th percentile stays < 200 ms on launch day",
])
def test_plan_accepts_a_filled_criterion(tmp_path, capsys, criterion):
    """D51: a placeholder opens on a non-space, so a comparison is not one."""
    framed(tmp_path, {**CHARTER, "success_criteria": [criterion]})
    assert plan.run(tmp_path) == 0, capsys.readouterr().out


@pytest.mark.parametrize("criterion", [
    "Given the signup form, when a country is chosen in its `<select>`, then the price shows",
    "The client returns a `List<Invoice>` sorted by date",
    "`a > b` and `c < d` hold for every row",
    "The ``<details>`` block opens on a click",
])
def test_c4_reads_code_in_backticks_as_code(tmp_path, capsys, criterion):
    """D328 (#636): a deliverable's criterion naming an HTML element in code, `<select>`, was
    read as the template's placeholder and refused; the writer reworded it, less precisely.
    A template's placeholder is never written as code."""
    framed(tmp_path, cycles={"01.md": cycle(deliverables=[deliverable(acceptance=[criterion])])})
    assert plan.run(tmp_path) == 0, capsys.readouterr().out


def test_the_handbook_says_code_in_backticks_is_never_the_template_s_words():
    """D333: D328 stated where a project reads the plan's checks."""
    handbook = Path(__file__).resolve().parents[2] / "skeleton" / ".nstack" / "handbook" / "project.md"
    assert "code in backticks, such as `` `<select>` ``, is code" in handbook.read_text(encoding="utf-8")


@pytest.mark.parametrize("criterion", [
    "Given <context>, when <action>, then <observable result>",
    "The `form` is sent to <github-handle>",
    "An escaped \\`<context>` opens no code span",
])
def test_c4_still_refuses_a_bare_placeholder(tmp_path, capsys, criterion):
    """D328: only code spans are set aside; a bare placeholder beside one is still the form's."""
    framed(tmp_path, cycles={"01.md": cycle(deliverables=[deliverable(acceptance=[criterion])])})
    assert plan.run(tmp_path) == 1
    assert "[C4]" in capsys.readouterr().out


def skeleton_front_page() -> str:
    return (Path(__file__).resolve().parents[2] / "skeleton/README.md.jinja").read_text(encoding="utf-8")


def test_the_form_s_words_are_the_skeleton_s():
    """C8 reads words, so it must read the ones the skeleton writes: a placeholder reworded in
    the form and not in the rule is a rule that silently stopped refusing anything."""
    written = [line for line in skeleton_front_page().splitlines() if line.startswith("<") and line.endswith(">")]
    assert written and set(written) == set(plan.FRONT_PAGE_FORM), (written, plan.FRONT_PAGE_FORM)


def test_an_accepted_charter_refuses_a_front_page_left_as_its_form(tmp_path, capsys):
    """PDR-0010. Three projects were created and read: on each the front page said nothing of
    the product once the charter had said everything. The charter's acceptance is the first
    moment the front page can be written, and the last moment nobody has an excuse."""
    framed(tmp_path)
    (tmp_path / "README.md").write_text(skeleton_front_page().replace("{{ project_name }}", "Demo"), encoding="utf-8")
    assert plan.run(tmp_path) == 1
    output = capsys.readouterr().out
    assert "[C8] README.md" in output, output
    assert "<One sentence: what this project does.>" in output, output   # it names the words left
    assert ".nstack/handbook/06-decisions.md §10" in output, output               # and where the form is explained


@pytest.mark.parametrize("front_page", [
    None,                                                                  # a project with no README breaks no rule
    "# Demo\n\nNeighbours lend each other tools.\n\n<img src='a.png'>\n",  # an HTML tag is not a form's word
], ids=["no front page", "written, with a tag"])
def test_a_written_or_absent_front_page_is_not_refused(tmp_path, capsys, front_page):
    framed(tmp_path)
    if front_page is not None:
        (tmp_path / "README.md").write_text(front_page, encoding="utf-8")
    assert plan.run(tmp_path) == 0, capsys.readouterr().out


def test_a_proposed_charter_leaves_the_form_alone(tmp_path, capsys):
    """Before the charter is accepted nobody can honestly write what the product is: refusing
    the form then would be asking for the counterfeit C4 already taught us about (D72)."""
    framed(tmp_path, {**CHARTER, "status": "proposed"}, cycles={})
    (tmp_path / "README.md").write_text(skeleton_front_page(), encoding="utf-8")
    assert plan.run(tmp_path) == 0, capsys.readouterr().out


GO = {"decision": "go", "decider": "@alice", "decided_on": "2026-10-01", "challenger": "@bob",
      "idea": "docs/project/inputs/idea.md", "round": 1}
SENTENCE, DIAGRAM, RUN = plan.FRONT_PAGE_FORM
MAP = plan.MODULE_MAP_FORM


def test_a_go_asks_for_the_sentence_and_nothing_more(tmp_path, capsys):
    """A document has its moment. At a go the decider has confirmed for whom and what — one
    sentence — and nothing else: no charter says yet what the product talks to or how it runs.
    Asking for the whole front page here is asking for counterfeit; asking for nothing leaves
    a project that has decided to exist with a front page that says so nowhere."""
    write(tmp_path, "discovery.md", GO)
    (tmp_path / "README.md").write_text(skeleton_front_page(), encoding="utf-8")
    assert plan.run(tmp_path) == 1
    output = capsys.readouterr().out
    assert "[C8] README.md" in output and SENTENCE in output, output
    assert DIAGRAM not in output and RUN not in output, output          # not due yet
    assert "the discovery's decision is go" in output, output            # the event is named
    (tmp_path / "README.md").write_text(skeleton_front_page().replace(SENTENCE, "Neighbours lend tools."),
                                        encoding="utf-8")
    assert plan.run(tmp_path) == 0, capsys.readouterr().out


def test_a_discovery_not_decided_asks_nothing_of_the_front_page(tmp_path, capsys):
    write(tmp_path, "discovery.md", {**GO, "decision": "proposed", "decided_on": None, "challenger": ""})
    (tmp_path / "README.md").write_text(skeleton_front_page(), encoding="utf-8")
    assert plan.run(tmp_path) == 0, capsys.readouterr().out


def test_the_module_map_is_due_with_the_first_module(tmp_path, capsys):
    """The map of the modules cannot be drawn before there is one, and is the first thing a
    newcomer needs once there are two. Read from the repository, never declared — and, like
    every rule on a module, from its first file of code: the scaffolding's output stays green."""
    framed(tmp_path)
    (tmp_path / "modules").mkdir()
    (tmp_path / "modules" / "README.md").write_text(f"# Modules\n\n{MAP}\n", encoding="utf-8")
    assert plan.run(tmp_path) == 0, capsys.readouterr().out             # no module: nothing to draw
    (tmp_path / "modules" / "billing").mkdir()
    (tmp_path / "modules" / "billing" / "MANIFEST.yaml").write_text("name: billing\n", encoding="utf-8")
    assert plan.run(tmp_path) == 0, capsys.readouterr().out             # a scaffold stays green
    (tmp_path / "modules" / "billing" / "src").mkdir()
    (tmp_path / "modules" / "billing" / "src" / "invoice.py").write_text("TOTAL = 0\n", encoding="utf-8")
    assert plan.run(tmp_path) == 1
    output = capsys.readouterr().out
    assert "[C8] modules/README.md" in output and MAP in output, output
    assert "billing" in output, output                                   # the event is named


def test_the_map_s_words_are_the_skeleton_s():
    written = [line for line in (Path(__file__).resolve().parents[2] / "skeleton/modules/README.md")
               .read_text(encoding="utf-8").splitlines() if line.startswith("<") and line.endswith(">")]
    assert written == [plan.MODULE_MAP_FORM], written


# --- D138: a cycle's progress in one line (#219) --------------------------------------------

def progress_cycle(start, weeks=3, states=("accepted", "accepted", "in-progress", "ready", "dropped")):
    return cycle(start=start, weeks=weeks, deliverables=[deliverable(id=f"D{n}", state=state)
                                                         for n, state in enumerate(states, 1)])


def test_the_accepted_cycle_says_its_progress_in_one_line(tmp_path, capsys):
    framed(tmp_path, cycles={"03-the-window.md": progress_cycle(TODAY - datetime.timedelta(days=3))})
    assert plan.run(tmp_path) == 0
    line = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("Cycle 03-the-window:"))
    end = (TODAY - datetime.timedelta(days=3) + datetime.timedelta(weeks=3)).isoformat()
    assert line == f"Cycle 03-the-window: 2 of 4 accepted · 1 in progress · 1 ready · day 4 of 21, 18 left (ends {end})"


def test_a_dropped_deliverable_counts_in_nothing_and_a_state_absent_is_not_said(tmp_path, capsys):
    framed(tmp_path, cycles={"01-first.md": progress_cycle(TODAY, states=("accepted", "dropped"))})
    plan.run(tmp_path)
    line = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("Cycle 01-first:"))
    assert line.startswith("Cycle 01-first: 1 of 1 accepted · day 1 of 21")


def test_a_cycle_past_its_end_says_the_circuit_breaker(tmp_path, capsys):
    start = TODAY - datetime.timedelta(weeks=4)
    framed(tmp_path, cycles={"01-first.md": progress_cycle(start)})
    plan.run(tmp_path)
    out = capsys.readouterr().out
    ended = (start + datetime.timedelta(weeks=3)).isoformat()
    assert f"ended on {ended}, 7 days ago — the circuit breaker: the decider chooses" in out


def test_a_cycle_not_started_says_when_it_starts(tmp_path, capsys):
    framed(tmp_path, cycles={"01-first.md": progress_cycle(TODAY + datetime.timedelta(days=2))})
    plan.run(tmp_path)
    assert "starts in 2 days" in capsys.readouterr().out


def test_no_accepted_cycle_says_no_line(tmp_path, capsys):
    framed(tmp_path, cycles={"01-first.md": cycle(status="proposed")})
    plan.run(tmp_path)
    assert not any(line.startswith("Cycle ") for line in capsys.readouterr().out.splitlines())


def test_the_handbook_says_where_progress_is_read():
    page = (Path(__file__).resolve().parents[2] / "skeleton/.nstack/handbook/project.md").read_text(encoding="utf-8")
    assert "## A cycle's progress" in page and "nstack plan" in page.split("## A cycle's progress", 1)[1]


def test_a_cycle_whose_deliverables_are_not_a_list_is_reported_never_a_crash(tmp_path, capsys):
    framed(tmp_path, cycles={"01-first.md": cycle(deliverables=5)})
    assert plan.run(tmp_path) == 1
    assert "[C4]" in capsys.readouterr().out


@pytest.mark.parametrize("days_before_end, said", [(1, "day 21 of 21, 1 left"),
                                                   (0, "ended on")], ids=["last day", "end date"])
def test_the_end_date_is_the_first_day_over(tmp_path, capsys, days_before_end, said):
    """The cycle form: `end` is the first day the cycle is over — the circuit breaker."""
    start = TODAY + datetime.timedelta(days=days_before_end) - datetime.timedelta(weeks=3)
    framed(tmp_path, cycles={"01-first.md": progress_cycle(start)})
    plan.run(tmp_path)
    assert said in capsys.readouterr().out


@pytest.mark.parametrize("start, said", [(TODAY + datetime.timedelta(days=1), "starts in 1 day ("),
                                         (TODAY - datetime.timedelta(weeks=3, days=1), "1 day ago")])
def test_one_day_is_said_in_the_singular(tmp_path, capsys, start, said):
    framed(tmp_path, cycles={"01-first.md": progress_cycle(start)})
    plan.run(tmp_path)
    assert said in capsys.readouterr().out


def test_a_state_the_line_does_not_name_is_counted_as_other(tmp_path, capsys):
    framed(tmp_path, cycles={"01-first.md": progress_cycle(TODAY, states=("accepted", "doing"))})
    plan.run(tmp_path)
    assert "1 of 2 accepted · 1 other" in capsys.readouterr().out


def test_the_handbook_s_example_is_one_the_engine_prints():
    page = (Path(__file__).resolve().parents[2] / "skeleton/.nstack/handbook/project.md").read_text(encoding="utf-8")
    example = next(line for line in page.splitlines() if line.startswith("Cycle 03-the-window:"))
    import re
    day, length, left = map(int, re.search(r"day (\d+) of (\d+), (\d+) left", example).groups())
    assert day - 1 + left == length, example


# --- D155: the project across its cycles ------------------------------------------------------

def history(root, later: str = "") -> None:
    """Three cycles as a project lives them: one stopped and reframed, one closed, one running."""
    framed(root, charter={**CHARTER, "success_criteria": CHARTER["success_criteria"] * 3}, cycles={})
    write(root, "cycles/01-first.md", progress_cycle(TODAY - datetime.timedelta(weeks=6), states=(
        "accepted", "deferred", "deferred"), ) | {"status": "stopped", "outcome": "reframed", "ended_on": "2026-10-13"})
    write(root, "cycles/02-second.md", progress_cycle(TODAY - datetime.timedelta(weeks=3), states=(
        "accepted", "accepted")) | {"status": "closed", "outcome": "completed", "ended_on": "2026-10-17"})
    write(root, "cycles/03-third.md", progress_cycle(TODAY - datetime.timedelta(days=3)),
          body="\n# Cycle 03\n\n## Later\n\n" + later + "\n## Open questions\n")


def test_the_project_is_said_across_its_cycles(tmp_path):
    history(tmp_path, later="- Windows\n- macOS,\n  with the colleagues\n1. export\n")
    end = (TODAY - datetime.timedelta(days=3) + datetime.timedelta(weeks=3)).isoformat()
    assert plan.project(tmp_path) == [
        "Project: 0 of 3 success criteria met, recorded at each cycle's closure · 3 cycles: "
        "1 accepted, 1 closed, 1 stopped",
        "  01-first   stopped (reframed) on 2026-10-13 · 1 of 3 accepted · 2 deferred",
        "  02-second  closed (completed) on 2026-10-17 · 2 of 2 accepted",
        f"  03-third   in progress, ends {end} · 2 of 4 accepted · 1 in progress · 1 ready",
        "  Later in 03-third, for the next framing: 3 candidates",
    ]


@pytest.mark.parametrize("later, said", [
    ("", None),
    (plan.LATER_FORM[:60] + "\n" + plan.LATER_FORM[60:] + "\n", None),
    ("Export, and the other systems, once the window holds.\n", "candidates written as prose"),
    ("Candidates: export; the other systems.\n\n- the tray, added on the decider's word\n",
     "1 candidate listed, and prose"),
], ids=["absent", "the form's words", "prose", "prose and a list"])
def test_later_is_counted_said_or_left_out(tmp_path, later, said):
    history(tmp_path, later=later)
    lines = [line for line in plan.project(tmp_path) if "Later in" in line]
    assert lines == ([f"  Later in 03-third, for the next framing: {said}"] if said else [])


def test_the_later_form_is_the_cycle_form_s():
    form = (Path(__file__).resolve().parents[2] / "skeleton/.nstack/forms/cycle.md").read_text(encoding="utf-8")
    assert " ".join(form.split("## Later", 1)[1].split("## Open questions", 1)[0].split()) == plan.LATER_FORM


def test_between_two_cycles_the_ended_one_s_later_is_said_not_the_next_proposal_s(tmp_path):
    history(tmp_path)
    (tmp_path / "docs/project/cycles/03-third.md").unlink()
    write(tmp_path, "cycles/02-second.md", progress_cycle(TODAY - datetime.timedelta(weeks=3), states=("accepted",))
          | {"status": "closed", "outcome": "completed", "ended_on": "2026-10-17"}, body="\n## Later\n\n- the window\n")
    write(tmp_path, "cycles/03-third.md", cycle(status="proposed"), body="\n## Later\n\n" + plan.LATER_FORM + "\n")
    assert plan.project(tmp_path)[-1] == "  Later in 02-second, for the next framing: 1 candidate"


def test_what_the_rules_refuse_is_said_plainly_never_printed_raw(tmp_path):
    framed(tmp_path, charter={**CHARTER, "status": "draft"}, cycles={
        "01-a.md": cycle(status=None), "02-b.md": cycle(status="done"), "03-c.md": cycle(end=None),
        "04-d.md": {key: value for key, value in cycle(status="proposed").items() if key != "start"}})
    lines = plan.project(tmp_path)
    assert "None" not in "\n".join(lines), lines
    assert lines[0] == "Project: the charter's status unknown (C2) · 4 cycles: 1 accepted, 1 proposed, 2 other"
    assert [line.split("  ")[-1].split(" · ")[0] for line in lines[1:]] == [
        "status unknown (C3)", "status unknown (C3)", "in progress", "proposed"]


def test_an_unreadable_cycle_or_charter_is_said_never_a_crash(tmp_path):
    write(tmp_path, "charter.md", "# no front matter")
    write(tmp_path, "cycles/01-first.md", "# no front matter either")
    assert plan.project(tmp_path) == ["Project: no charter readable · 1 cycle: 1 other",
                                      "  01-first  front matter unreadable (C1)"]


def test_a_proposed_charter_and_cycle_are_said_as_proposals(tmp_path):
    framed(tmp_path, charter={**CHARTER, "status": "proposed"}, cycles={"01-first.md": cycle(status="proposed")})
    lines = plan.project(tmp_path)
    assert lines[0] == "Project: the charter is proposed · 1 cycle: 1 proposed"
    assert lines[1].startswith("  01-first  proposed, starts ")


def test_no_project_says_nothing(tmp_path, capsys):
    assert plan.project(tmp_path) == []
    (tmp_path / ".copier-answers.yml").write_text("_commit: v0.16.0\n", encoding="utf-8")
    assert plan.show(tmp_path) == 0 and capsys.readouterr().out == ""


def test_nstack_plan_says_the_project_and_fitness_does_not(tmp_path, capsys):
    from napkinstack import cli
    history(tmp_path)
    cli.main(["plan", "--root", str(tmp_path)])
    assert "\nProject: 0 of 3 success criteria met" in capsys.readouterr().out
    cli.main(["fitness", "--root", str(tmp_path)])
    assert "Project:" not in capsys.readouterr().out


def test_the_handbook_says_where_the_project_is_read():
    page = (Path(__file__).resolve().parents[2] / "skeleton/.nstack/handbook/project.md").read_text(encoding="utf-8")
    assert "## The project across its cycles" in page
    assert "nstack plan" in page.split("## The project across its cycles", 1)[1].split("\n## ", 1)[0]


# --- D158: what cannot be read is refused, never a traceback (#268) ---------------------------

@pytest.mark.parametrize("content, said", [
    ("---\nstart: 2026-13-45\n---\n".encode(), "a date that does not exist"),
    (b"---\ngoal: caf\xe9\n---\n", "not UTF-8 text"),
], ids=["impossible date", "not UTF-8"])
def test_a_front_matter_that_cannot_be_read_is_refused_as_c1(tmp_path, capsys, content, said):
    framed(tmp_path)
    (tmp_path / "docs/project/cycles/02-second.md").write_bytes(content)
    assert plan.run(tmp_path) == 1
    out = capsys.readouterr().out
    assert "[C1] docs/project/cycles/02-second.md" in out and said in out, out


# --- D159: the project's success, recorded where a cycle closes (PDR-0019) --------------------

def closed(*records, status="closed", outcome="completed") -> dict:
    data = progress_cycle(TODAY - datetime.timedelta(weeks=3), states=("accepted",)) | {
        "status": status, "outcome": outcome, "ended_on": "2026-10-17"}
    return data | ({"success": list(records)} if records else {})


def test_the_latest_closure_s_record_is_a_criterion_s_state(tmp_path):
    history(tmp_path)
    write(tmp_path, "cycles/01-first.md", closed({"criterion": 1, "state": "met"},
                                                 {"criterion": 2, "state": "observing", "since": "2026-10-01"},
                                                 status="stopped", outcome="reframed"))
    write(tmp_path, "cycles/02-second.md", closed({"criterion": 1, "state": "observing", "since": "2026-10-15"},
                                                  {"criterion": 2, "state": "met"}))
    assert plan.run(tmp_path) == 0
    assert plan.project(tmp_path)[0].startswith(
        "Project: 1 of 3 success criteria met · criterion 1 observed since 2026-10-15 · 3 cycles:")


def test_every_criterion_met_says_the_goal_is_reached(tmp_path):
    history(tmp_path)
    write(tmp_path, "cycles/02-second.md", closed(*({"criterion": n, "state": "met"} for n in (1, 2, 3))))
    assert plan.project(tmp_path)[0].startswith(
        "Project: 3 of 3 success criteria met — the charter's goal is reached: the decider says whether")


def test_a_record_only_a_closure_makes(tmp_path, capsys):
    history(tmp_path)
    write(tmp_path, "cycles/03-third.md", progress_cycle(TODAY - datetime.timedelta(days=3))
          | {"success": [{"criterion": 1, "state": "met"}]})
    assert plan.run(tmp_path) == 1
    assert "[C6] docs/project/cycles/03-third.md" in capsys.readouterr().out
    assert plan.project(tmp_path)[0].startswith("Project: 0 of 3 success criteria met")


@pytest.mark.parametrize("record, said", [
    ({"criterion": 4, "state": "met"}, "criterion 4, and the charter's filled criteria are numbered 1, 2, 3"),
    ("met", "expected a mapping (criterion, state, since)"),
    ({"criterion": "first", "state": "met"}, "criterion 'first', expected a number from 1"),
    ({"criterion": 1, "state": "done"}, "state 'done', expected one of ['met', 'observing']"),
    ({"criterion": 1, "state": "observing"}, "observing since when?"),
], ids=["outside the charter", "not a mapping", "not a number", "unknown state", "observing with no day"])
def test_a_record_the_charter_cannot_hold_is_refused_as_c6(tmp_path, capsys, record, said):
    history(tmp_path)
    write(tmp_path, "cycles/02-second.md", closed(record))
    assert plan.run(tmp_path) == 1
    out = capsys.readouterr().out
    assert "[C6] docs/project/cycles/02-second.md" in out and said in out, out


def test_the_cycle_form_shows_the_record_commented():
    form = (Path(__file__).resolve().parents[2] / "skeleton/.nstack/forms/cycle.md").read_text(encoding="utf-8")
    front = form.split("---", 2)[1]
    assert "# success:" in front and "observing" in front
    assert "success" not in (plan.read_front_matter(
        Path(__file__).resolve().parents[2] / "skeleton/.nstack/forms/cycle.md")[0] or {})


def test_the_form_s_example_left_in_the_charter_is_listed_never_counted(tmp_path, capsys):
    history(tmp_path)
    write(tmp_path, "charter.md", {**CHARTER, "success_criteria": [
        "First", "<An observable result, and when it is observed>", "Third"]})
    write(tmp_path, "cycles/02-second.md", closed({"criterion": 1, "state": "met"}, {"criterion": 3, "state": "met"}))
    assert plan.project(tmp_path)[0].startswith("Project: 2 of 2 success criteria met — the charter's goal is reached")
    write(tmp_path, "cycles/02-second.md", closed({"criterion": 2, "state": "met"}))
    assert plan.run(tmp_path) == 1
    assert "criterion 2, and the charter's filled criteria are numbered 1, 3" in capsys.readouterr().out


def test_what_c6_refuses_the_view_never_counts(tmp_path, capsys):
    history(tmp_path)
    write(tmp_path, "cycles/02-second.md", closed(*({"criterion": n, "state": "met"} for n in (True, -1, 0, 1, 1))))
    assert plan.run(tmp_path) == 1
    assert "criterion 1 recorded twice in this closure" in capsys.readouterr().out
    assert plan.project(tmp_path)[0].startswith("Project: 1 of 3 success criteria met")


# --- D160: a value of the wrong kind is refused, never a traceback --------------------------

WRONG_KIND = {
    "charter status": (lambda r: framed(r, {**CHARTER, "status": ["accepted"]}), "C2"),
    "cycle status": (lambda r: framed(r, cycles={"01-first.md": cycle(status={"a": 1})}), "C3"),
    "deliverable state": (lambda r: framed(r, cycles={"01-first.md": cycle(deliverables=[deliverable(state=["ready"])])}), "C4"),
    "outcome": (lambda r: framed(r, cycles={"01-first.md": closed(outcome=["completed"])}), "C6"),
    "success state": (lambda r: framed(r, cycles={"01-first.md": closed({"criterion": 1, "state": ["met"]})}), "C6"),
    "discovery decision": (lambda r: write(r, "discovery.md", {"decision": ["go"]}), "C7"),
}


@pytest.mark.parametrize("prepare, rule", WRONG_KIND.values(), ids=WRONG_KIND.keys())
def test_a_value_of_the_wrong_kind_is_refused_never_a_traceback(tmp_path, capsys, prepare, rule):
    from napkinstack import board, cli
    prepare(tmp_path)
    assert plan.run(tmp_path) == 1
    assert f"[{rule}] docs/project/" in capsys.readouterr().out
    cli.main(["plan", "--root", str(tmp_path)])
    board.desired(tmp_path)
    said = "\n".join(plan.project(tmp_path))
    assert "['" not in said and "{'" not in said, said


def test_a_deliverable_state_of_the_wrong_kind_is_not_taken_nor_delivered(tmp_path):
    from napkinstack import hold, pull_request
    framed(tmp_path, cycles={"01-first.md": cycle(deliverables=[deliverable(state=["ready"])])})
    assert "is '['ready']': work starts on a ready deliverable" in hold._deliverable(tmp_path, "D1")
    failed = []
    pull_request.check_cycle(tmp_path, "Deliverable: D1", set(), TODAY, lambda rule, message: failed.append(rule))
    assert "K3" in failed



# --- D168: a closure reads the decisions whose criterion is due (PDR-0020) -------------------

def decision(root, name: str, criterion: str, status: str = "Accepted", date: str = "2026-09-01") -> None:
    """A record whose other sections name dates the closure reached: only its criterion is read."""
    path = root / "docs" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# {path.stem}\n\n- **Status**: {status}\n- **Date**: {date}\n\n---\n\n## Decision\n\n"
                    f"Shipped by 2026-09-15.\n\n## Success criterion\n\n{criterion}\n\n## Removal condition\n\n"
                    "Removed if unused by 2026-09-30.\n", encoding="utf-8")


def judged(root) -> str:
    """What `nstack plan` and `nstack fitness` say, both passing."""
    import contextlib
    import io

    from napkinstack import cli
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        assert plan.run(root) == 0
        assert cli.main(["fitness", "--root", str(root)]) == 0
    return said.getvalue()


BEFORE = "Observed before **2026-10-01**."
DUE_CASES = {
    "a date the closure reached": ("adr/0003-x.md", "Observed before **2026-10-01**.", {}, True),
    "the closure's own day": ("pdr/0001-x.md", "Observed before **2026-10-17**.", {}, True),
    "the cycle named by its file": ("adr/0003-x.md", "Observed by the end of 03-the-window.", {}, True),
    "the cycle named by its number": ("adr/0003-x.md", "Observed in cycle 3.", {}, True),
    "read at the closure": ("adr/0003-x.md", f"{BEFORE}\n\nRead at 03-the-window's closure, 2026-10-18: met", {}, False),
    "read at the closure, the cycle by its number": (
        "adr/0003-x.md", f"{BEFORE}\n\nRead at cycle 03's closure, 2026-10-26: missed", {}, False),
    "read, the cycle in backticks and words after": (
        "adr/0003-x.md", f"{BEFORE}\n\nRead at `03-the-window`'s closure, 2026-10-18: met; see 04-next", {}, False),
    "a reading dated before the closure": (
        "adr/0003-x.md", "Observed before **2026-10-17**.\n\nRead at 03-the-window's closure, 2026-10-16: met", {}, True),
    "a reading of another closure": ("adr/0003-x.md", "By the end of 03-the-window.\n\n"
                                                      "Read at 02-other's closure, 2026-10-18: met", {}, True),
    "a date no closure reached yet": ("adr/0003-x.md", "Observed before **2026-10-18**.", {}, False),
    "no date and no cycle": ("adr/0003-x.md", "Observed when users say so.", {}, False),
    "a date written otherwise": ("adr/0003-x.md", "Observed before 1 October 2026.", {}, False),
    "a date only in a comment": ("adr/0003-x.md", "<!-- Observed before **2026-01-01** -->", {}, False),
    # PDR-0023: only a date written in bold is due; another is a reference, an amendment, a remark.
    "a plain date": ("adr/0003-x.md", "Observed before 2026-10-01.", {}, False),
    "an amendment date alone": ("pdr/0001-x.md", "Observed by users (PDR-0004, amended 2026-10-01).", {}, False),
    "an amendment date beside a bold one not reached": (
        "pdr/0001-x.md", "Observed (PDR-0004, amended 2026-10-01) before **2026-10-18**.", {}, False),
    "an amendment date beside a bold one reached": (
        "pdr/0001-x.md", "Observed (PDR-0004, amended 2026-10-20) before **2026-10-01**.", {}, True),
    "a bold date inside words": ("adr/0003-x.md", "Observed **before 2026-10-01**.", {}, False),
    "a superseded record": ("adr/0003-x.md", BEFORE, {"status": "Superseded by ADR-0004"}, False),
    "a proposed record": ("pdr/0001-x.md", BEFORE, {"status": "Proposed"}, False),
    "a record dated after the closure": ("adr/0003-x.md", BEFORE, {"date": "2026-10-20"}, False),
    # D332 (#625): the form's fallback line says what is done if the criterion fails, never when it is read.
    "a cycle named only in the fallback": ("adr/0003-x.md", "Observed before **2026-10-18**.\n\nWhat we do if it is "
                                           "not: supersede; if cycle 03's spike refutes it, a new record.", {}, False),
    "a cycle named in a fallback over two lines": ("adr/0003-x.md", "Observed before **2026-10-18**.\n\nWhat we do if "
                                                   "it is not: supersede\nonce 03-the-window refutes it.", {}, False),
    "a bold date only in the fallback": ("adr/0003-x.md", "Observed before **2026-10-18**.\n\nWhat we do if it is "
                                         "not: roll back by **2026-10-01**.", {}, False),
    "a cycle named only in a PDR's fallback": ("pdr/0001-x.md", "Observed before **2026-10-18**.\n\nIf the criterion "
                                               "is not met: supersede if cycle 03 refutes it.", {}, False),
    "a cycle named in a fallback in bold, as a list item": (
        "adr/0003-x.md", "Observed before **2026-10-18**.\n\n- **What we do if it is not**: supersede after cycle 03.",
        {}, False),
    "a due cycle beside a fallback": ("adr/0003-x.md", "Observed in cycle 3.\n\nWhat we do if it is not: supersede.",
                                      {}, True),
    "a due date after a fallback": ("adr/0003-x.md", "What we do if it is not: supersede.\n\nObserved before "
                                    "**2026-10-01**.", {}, True),
}


@pytest.mark.parametrize(("name", "criterion", "header", "warned"), DUE_CASES.values(), ids=DUE_CASES.keys())
def test_a_closure_is_told_which_decisions_are_due_and_nothing_fails(tmp_path, name, criterion, header, warned):
    framed(tmp_path, cycles={"03-the-window.md": closed(), "04-next.md": cycle()})
    decision(tmp_path, name, criterion, **header)
    said = judged(tmp_path)
    assert said.count("its success criterion is due at") == (2 if warned else 0), said  # by plan, by fitness
    if warned:
        assert f"[C10] docs/{name}\n      its success criterion is due at 03-the-window's closure (2026-10-17)" in said
        assert "\"Read at 03-the-window's closure, <YYYY-MM-DD>: met | missed | superseded\"" in said


PLAIN_CASES = {
    "a plain date the closure reached": ("Observed before 2026-10-01.", True),
    "a bold run holding words": ("Observed **before 2026-10-01**.", True),
    "an amendment date alone": ("Observed by users (PDR-0004, amended 2026-10-01).", False),
    "an amendment date beside a bold one": ("Observed (PDR-0004, amended 2026-10-01) before **2026-10-18**.", False),
    "a bold date and a plain one": ("Observed from 2026-09-20 before **2026-10-18**.", False),
    "a plain date no closure reached yet": ("Observed before 2026-10-18.", False),
    "a plain date beside a named cycle": ("Observed by the end of cycle 04 (2026-10-01).", False),
    "a plain date only in the fallback": ("Observed when users say so.\n\nWhat we do if it is not: revisit "
                                          "after 2026-10-01.", False),
    "a plain date already read": ("Observed before 2026-10-01.\n\nRead at 03-the-window's closure, 2026-10-18: met",
                                  False),
}


@pytest.mark.parametrize(("criterion", "noted"), PLAIN_CASES.values(), ids=PLAIN_CASES.keys())
def test_a_plain_due_date_a_closure_reached_is_said_never_read(tmp_path, criterion, noted):
    """PDR-0023: a plain date is not read as due; a record that held only one is told so, not dropped."""
    framed(tmp_path, cycles={"03-the-window.md": closed(), "04-next.md": cycle()})
    decision(tmp_path, "adr/0003-x.md", criterion)
    said = judged(tmp_path)
    assert "is due at" not in said, said
    assert said.count("WARNING [C10]") == (2 if noted else 0), said
    if noted:
        assert ("[C10] docs/adr/0003-x.md\n      its success criterion holds 2026-10-01, a date 03-the-window's "
                "closure (2026-10-17) reached, but no due date C10 can read") in said, said
        assert "put the due date in bold, **YYYY-MM-DD**" in said, said


def test_a_later_date_is_due_again_at_the_closure_that_reaches_it(tmp_path):
    framed(tmp_path, cycles={"03-the-window.md": closed(), "04-next.md": closed() | {"ended_on": "2026-11-07"}})
    decision(tmp_path, "adr/0003-x.md", "First by **2026-10-01**, then by **2026-11-01**.\n\n"
                                        "Read at 03-the-window's closure, 2026-10-18: met")
    said = judged(tmp_path)
    assert "due at 04-next's closure (2026-11-07)" in said and "due at 03-the-window's" not in said, said


def test_the_forms_show_the_reading_line_the_rule_reads():
    root = Path(__file__).resolve().parents[2] / "skeleton" / ".nstack" / "forms"
    for form in ("pdr.md", "adr.md"):
        section = plan.CRITERION.search((root / form).read_text(encoding="utf-8"))[1]
        assert "Read at <cycle>'s closure, <YYYY-MM-DD>: met | missed | superseded" in section, form
        assert not plan.DAY.search(section), form  # the form itself is never due
    # D332: the fallback paragraph C10 leaves out is each form's own line
    for form, line in (("adr.md", "What we do if it is not: <correct · supersede · roll back>"),
                       ("pdr.md", "If the criterion is not met: <adjust · supersede · remove>")):
        section = plan.CRITERION.search((root / form).read_text(encoding="utf-8"))[1]
        assert plan.FALLBACK.search(section)[0] == line, form


def test_a_reading_after_a_date_answers_it_though_the_cycle_named_stopped_before(tmp_path):
    """A criterion dated by the end its cycle planned, the cycle stopped earlier: read once the date
    passed, it is never due again — and a record's folder holding what is not a file stops nothing."""
    framed(tmp_path, cycles={"01-first.md": closed(status="stopped", outcome="reframed") | {"ended_on": "2026-10-13"},
                             "02-second.md": closed() | {"ended_on": "2026-11-07"}})
    decision(tmp_path, "adr/0002-x.md", "By the end of cycle 01 (2026-10-27).\n\n"
                                        "Read at cycle 01's closure, 2026-10-27: missed")
    (tmp_path / "docs" / "adr" / "0009-folder.md").mkdir()
    (tmp_path / "docs" / "adr" / "0010-gone.md").symlink_to(tmp_path / "nowhere")
    assert "WARNING [C10]" not in judged(tmp_path)


def test_a_cycle_whose_file_name_holds_a_space_can_be_read(tmp_path):
    framed(tmp_path, cycles={"03 the window.md": closed()})
    decision(tmp_path, "adr/0003-x.md", "By the end of 03 the window.\n\nRead at 03 the window's closure, 2026-10-18: met")
    assert "WARNING [C10]" not in judged(tmp_path)


# PDR-0022: what needs a person, first; "nothing" only when it is certain.

def needing(root, capsys) -> str:
    capsys.readouterr()
    assert plan.needs(root) == 0
    return capsys.readouterr().out


EMPTY = "\n## What needs a person\n\n| Deliverable | Who | The literal gesture |\n|---|---|---|\n"
TABLE = """
### What needs a person

| Deliverable | Who | The literal gesture |
|---|---|---|
| D1 | The decider | Say yes in #12 |
| D1, D2 on a Mac | The colleague | Run the app, then answer #426 |
| <D1> | <who> | <the literal gesture> |
| Everyone | The decider | Read the release notes |
"""


def with_table(root, states=("ready", "ready"), table=TABLE, start=None, **over):
    framed(root, cycles={"01-first.md": progress_cycle(start or TODAY, states=states) | over})
    path = root / "docs/project/cycles/01-first.md"
    path.write_text(path.read_text(encoding="utf-8") + table, encoding="utf-8")


def test_nothing_needs_you_only_on_a_section_that_says_so(tmp_path, capsys):
    with_table(tmp_path, table=EMPTY)
    assert needing(tmp_path, capsys) == "Nothing needs you.\n"


def test_no_section_is_never_nothing(tmp_path, capsys):
    with_table(tmp_path, table="")
    out = needing(tmp_path, capsys)
    assert "cannot say" in out and "has no *What needs a person*" in out and "Nothing" not in out


def test_each_row_is_listed_with_who_and_the_gesture(tmp_path, capsys):
    with_table(tmp_path)
    out = needing(tmp_path, capsys)
    assert out.startswith("Needs you (3):\n")
    assert "  D1 — The decider: Say yes in #12" in out
    assert "  D1, D2 on a Mac — The colleague: Run the app, then answer #426" in out
    assert "  Everyone — The decider: Read the release notes" in out and "<who>" not in out


@pytest.mark.parametrize("done", ["accepted", "deferred", "dropped"])
def test_a_plain_row_goes_with_its_deliverable_s_state(tmp_path, capsys, done):
    with_table(tmp_path, states=(done, "ready"))
    out = needing(tmp_path, capsys)
    assert "Say yes in #12" not in out and "Run the app" in out


def delivered_with(monkeypatch, *answers):
    from napkinstack import hold

    monkeypatch.setattr(hold, "delivered", lambda root, path, data: {"D1", "D2"})
    monkeypatch.setattr(hold, "read", lambda root, cycle, ident: hold.Hold(event="deliver", criteria=list(answers)))


def test_a_delivered_row_goes_only_when_its_gesture_names_what_the_record_answers(tmp_path, capsys, monkeypatch):
    with_table(tmp_path)
    delivered_with(monkeypatch, "1 #12")
    out = needing(tmp_path, capsys)
    assert "Say yes in #12" not in out
    assert "Run the app" in out, "a row saying more than its ids waits for a person"


def test_a_criterion_held_by_several_answers_closes_the_row_any_of_them_names(tmp_path, capsys, monkeypatch):
    """#346: a criterion records each answer given; the row whose gesture names one of them goes."""
    with_table(tmp_path)
    delivered_with(monkeypatch, "1 #7 #12 #13")
    assert "Say yes in #12" not in needing(tmp_path, capsys)


def test_a_delivery_answering_something_else_leaves_the_trial_listed(tmp_path, capsys, monkeypatch):
    with_table(tmp_path)
    delivered_with(monkeypatch, "1 #7")
    assert "Say yes in #12" in needing(tmp_path, capsys)


def test_a_person_s_trial_row_stays_after_the_delivery_is_recorded(tmp_path, capsys, monkeypatch):
    with_table(tmp_path, table=EMPTY + "| D1, trial | The colleague | Run the app, answer #426 |\n")
    delivered_with(monkeypatch, "1 #426")
    assert "Run the app" in needing(tmp_path, capsys)


@pytest.mark.parametrize("cell", ["D1-D3", "D1 to D3", "D1–D3"])
def test_a_range_stays_for_one_left(tmp_path, capsys, cell):
    with_table(tmp_path, states=("accepted", "ready", "accepted"), table=EMPTY + f"| {cell} | Me | Run |\n")
    assert "Run" in needing(tmp_path, capsys)


def test_a_range_goes_when_all_are_done_and_a_passing_mention_never_does(tmp_path, capsys):
    with_table(tmp_path, states=("accepted", "accepted", "ready"), table=EMPTY + "| D1-D2 | Me | Run |\n| Before D1 starts | Me | Pick |\n")
    out = needing(tmp_path, capsys)
    assert "Run" not in out and "Pick" in out


@pytest.mark.parametrize("heading", ["# What needs a person", "##### What needs a person", "### What Needs A Person",
                                     "### **What needs a person**", "### What needs a person:", "## 5. What needs a person",
                                     "### What needs a human", "### What needs a person in this cycle"])
def test_the_heading_is_read_however_it_is_written(tmp_path, capsys, heading):
    with_table(tmp_path, table=f"\n{heading}\n\n| A | B | C |\n|---|---|---|\n| D1 | Me | Run |\n")
    assert "D1 — Me: Run" in needing(tmp_path, capsys)


@pytest.mark.parametrize("body", ["- D1: me, run it\n", "Someone runs the trial.\n", "| D1 | Me |\n|---|---|\n| D1 | run |\n",
                                  "| D1 | Me | Run |\n"])
def test_a_filled_section_nstack_cannot_read_is_said_never_nothing(tmp_path, capsys, body):
    with_table(tmp_path, table=f"\n## What needs a person\n\n{body}")
    out = needing(tmp_path, capsys)
    assert "Nothing needs you" not in out and ("no table nstack can read" in out or "with no gesture" in out or "D1 — Me: Run" in out)


def test_a_sub_heading_a_fence_a_comment_and_a_second_table_are_read_as_they_are(tmp_path, capsys):
    with_table(tmp_path, table="\n## What needs a person\n\n### Trials\n\n| A | B | C |\n|---|---|---|\n| D1 | Me | One |\n\n```\n# a comment\n```\n\n"
                               "| A | B | C |\n|---|---|---|\n| D2 | Me | Two |\n\n<!-- | D1 | Me | Hidden | -->\n\n## Later\n\n| A | B | C |\n|---|---|---|\n| D1 | Me | Elsewhere |\n")
    out = needing(tmp_path, capsys)
    assert out.startswith("Needs you (2):") and "One" in out and "Two" in out and "Hidden" not in out and "Elsewhere" not in out


def test_cells_with_pipes_and_the_form_s_placeholders(tmp_path, capsys):
    with_table(tmp_path, table=EMPTY + "| D1 | Me | a \\| b |\n| D2 | <who> | <the literal gesture> |\n| <kbd>Store</kbd> | Me | Press |\n")
    out = needing(tmp_path, capsys)
    assert "D1 — Me: a | b" in out and "<who>" not in out and "Press" in out


def test_a_long_gesture_says_where_the_rest_is(tmp_path, capsys):
    with_table(tmp_path, table=EMPTY + "| D1 | Me | " + "x" * 300 + " |\n")
    line = next(one for one in needing(tmp_path, capsys).splitlines() if "D1" in one)
    assert len(line) < 220 and line.endswith("… (01-first.md)")


def test_a_cycle_at_its_end_needs_the_decider(tmp_path, capsys):
    with_table(tmp_path, table=EMPTY, start=TODAY - datetime.timedelta(weeks=9))
    out = needing(tmp_path, capsys)
    assert "01-first" in out and "ended on" in out and "you choose" in out


def test_a_cycle_with_nothing_left_needs_its_closure(tmp_path, capsys):
    with_table(tmp_path, states=("accepted", "dropped"), table=EMPTY)
    assert "nothing left to deliver" in needing(tmp_path, capsys)


def test_a_cycle_proposed_a_charter_proposed_and_no_cycle(tmp_path, capsys):
    framed(tmp_path, cycles={"01-first.md": progress_cycle(TODAY) | {"status": "proposed"}})
    assert "01-first waits for your word" in needing(tmp_path, capsys)
    other = tmp_path / "other"
    other.mkdir()
    framed(other, cycles={})
    assert "no cycle is open" in needing(other, capsys)
    third = tmp_path / "third"
    third.mkdir()
    framed(third, {**CHARTER, "status": "proposed"}, cycles={})
    assert "the charter waits for your word" in needing(third, capsys)


@pytest.mark.parametrize("over", [{"end": "soon"}, {"deliverables": None}, {"status": "Accepted"}])
def test_a_plan_its_checks_refuse_is_never_nothing(tmp_path, capsys, over):
    with_table(tmp_path, table=EMPTY, **over)
    out = needing(tmp_path, capsys)
    assert "cannot say" in out and "Nothing" not in out and "frame the next" not in out


def test_a_next_cycle_accepted_while_one_runs_waits_for_its_closure_not_for_the_decider(tmp_path, capsys):
    """#354: the decider's word on the next cycle, given while the current one runs, has a field —
    `accepted_on` on a cycle still proposed, since C5 keeps one accepted cycle at a time. The plan
    stays compliant, stops asking for the word, and says when the cycle starts."""
    with_table(tmp_path, table=EMPTY)
    write(tmp_path, "cycles/02-next.md", cycle(start=TODAY + datetime.timedelta(days=14), status="proposed",
                                               accepted_on="2026-11-03"))
    assert plan.run(tmp_path) == 0, capsys.readouterr().out
    assert needing(tmp_path, capsys) == "Nothing needs you.\n"
    assert plan.project(tmp_path)[2].startswith("  02-next   accepted on 2026-11-03, starts at 01-first's closure · ")
    write(tmp_path, "cycles/02-next.md", cycle(start=TODAY + datetime.timedelta(days=14), status="proposed"))
    assert "02-next waits for your word" in needing(tmp_path, capsys)


@pytest.mark.parametrize("ended", [closed(), closed(status="stopped", outcome="stopped"),
                                   closed(status="stopped", outcome="reframed")], ids=["closed", "stopped", "reframed"])
def test_a_cycle_accepted_with_none_running_needs_the_decider_s_approval_never_a_new_framing(tmp_path, capsys, ended):
    """No cycle runs — the closure did not start it, or the project stopped or was reframed since the word: the
    pull request setting it accepted is the decider's to approve, never "frame the next one". Two of them are
    both listed: the decider chooses. A date written as YAML reads as one."""
    framed(tmp_path, cycles={"01-first.md": ended | {"ended_on": "2026-11-03"},
                             "02-next.md": cycle(status="proposed", accepted_on=datetime.date(2026, 11, 1))})
    out = needing(tmp_path, capsys)
    assert out == ("Needs you (1):\n  02-next was accepted on 2026-11-01 and no cycle runs: its status: accepted "
                   "and its start, in a pull request you approve\n"), out
    assert plan.project(tmp_path)[2].startswith(
        "  02-next   accepted on 2026-11-01, no cycle runs: set its status: accepted and its start · ")
    write(tmp_path, "cycles/03-other.md", cycle(status="proposed", accepted_on="2026-11-02"))
    assert needing(tmp_path, capsys).startswith("Needs you (2):")


def test_two_accepted_cycles_are_never_nothing(tmp_path, capsys):
    framed(tmp_path, cycles={"01.md": progress_cycle(TODAY), "02.md": progress_cycle(TODAY)})
    assert "cannot say" in needing(tmp_path, capsys)


def test_an_agent_s_work_is_not_listed_a_decision_due_is_a_warning_below(tmp_path, capsys, monkeypatch):
    with_table(tmp_path, table=EMPTY)
    monkeypatch.setattr(plan, "_due", lambda root, read: ["[C10] docs/adr/0001.md"])
    assert needing(tmp_path, capsys) == "Nothing needs you.\n"


def test_an_unframed_project_or_an_unreadable_file_says_no_nothing(tmp_path, capsys):
    assert needing(tmp_path, capsys) == ""
    framed(tmp_path, cycles={"01-first.md": progress_cycle(TODAY)})
    (tmp_path / "docs/project/cycles/01-first.md").write_bytes(b"\xff\xfe not yaml")
    assert "Nothing needs you" not in needing(tmp_path, capsys)


def test_the_command_says_it_before_the_plan(tmp_path, capsys):
    from napkinstack import cli

    with_table(tmp_path)
    capsys.readouterr()
    cli.main(["plan", "--root", str(tmp_path)])
    out = capsys.readouterr().out
    assert out.index("Needs you (") < out.index("Plan: charter")


# --- #666: K3 refuses a title from which deliver would not read the deliverable after a squash ----------

@pytest.mark.parametrize(("titles", "refused"), [
    (None, None),
    (["D1 — the work"], None),
    (["the work (D1)"], None),
    (["D1 (1/2) — the first half"], None),
    (["shell D1: the work"], "The title 'shell D1: the work'"),
    (["D1 — the work", "wip"], "Its one commit 'wip'"),
    (['Revert "D1 — the work"'], None),
])
def test_k3_refuses_a_title_the_squash_would_leave_unread(tmp_path, titles, refused):
    from napkinstack import pull_request
    framed(tmp_path, cycles={"01-first.md": cycle(deliverables=[deliverable(state="in-progress")])})
    failed = []
    pull_request.check_cycle(tmp_path, "Deliverable: D1", set(), TODAY, lambda rule, message: failed.append(message),
                             titles=titles)
    said = [message for message in failed if "as nstack deliver reads a merge" in message]
    if refused is None:
        assert not said, said
    else:
        assert said and refused in said[0] and '"D1 — <what it does>"' in said[0], said


@pytest.mark.parametrize(("forge", "merge", "expected"), [
    ("github", False, ["wip"]),
    ("github", True, []),
    ("gitlab", False, []),
])
def test_the_one_commit_subject_counts_on_github_with_merges_counted(tmp_path, monkeypatch, forge, merge, expected):
    """#666, N1/N2: GitHub's squash takes the one commit's subject; a merge from main makes two commits."""
    import subprocess
    from napkinstack import pull_request, project
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(project, "forge", lambda root: forge)
    run = lambda *args: subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True, text=True).stdout
    run("init", "-q", "-b", "main")
    run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "base")
    run("switch", "-q", "-c", "work")
    run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "wip")
    if merge:
        run("switch", "-q", "main")
        run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "on main")
        run("switch", "-q", "work")
        run("-c", "user.name=t", "-c", "user.email=t@t", "merge", "-q", "--no-ff", "-m", "Merge main", "main")
    assert pull_request._squash_subject(tmp_path, "main", "HEAD") == expected


ASSUMPTIONS = ("\n## 1. Study\n\n**Assumptions** — the questions:\n\n| # | Question | Settled by |\n|---|---|---|\n"
               "| A1 | Who uses it? | R1 |\n| A2 | Is the old API still called? | |\n\n## 2. Interview\n\n"
               "| # | Question | Answer | Settles |\n|---|---|---|---|\n| R1 | Who? | Shops | A1 |\n")


@pytest.mark.parametrize("decision, body, failed", [
    ("go", ASSUMPTIONS, True),
    ("clarify", ASSUMPTIONS, False),
    ("go", ASSUMPTIONS.replace("called? | |", "called? | R1 |"), False),
    ("go", "\n**Assumptions** — none:\n\n| # | Question | Settled by |\n|---|---|---|\n| A1 | | |\n", False),
])
def test_an_adoption_s_go_holds_no_unconfirmed_assumption(tmp_path, capsys, decision, body, failed):
    """PDR-0027 acceptance criterion 3: a charter accepted with an assumption open fails a check.
    The adoption's go accepts the cut and its charter; the form's empty row asks nothing."""
    write(tmp_path, "adoption.md", {"decision": decision, "decider": "@alice", "decided_on": "2026-12-05"}, body)
    assert plan.run(tmp_path) == (1 if failed else 0)
    out = capsys.readouterr().out
    assert ("[C7] docs/project/adoption.md" in out and "A2 unsettled" in out and "A1" not in out.split("unsettled")[0]) == failed, out


# --- #751: a lot — every Deliverable: line judged (K3, K5), at most lot_size of one module -------------

def lot(*items: dict) -> dict:
    return {"01-first.md": cycle(deliverables=[deliverable(id=f"D{n}", title=f"Work {n}", **changes)
                                               for n, changes in enumerate(items, start=1)])}


def k3(root, body: str, titles=None) -> tuple[list[str], list[str]]:
    from napkinstack import pull_request
    failed, said = [], []
    pull_request.check_cycle(root, body, set(), TODAY, lambda rule, message: failed.append(f"{rule} {message}"),
                             said.append, titles=titles)
    return failed, said


LOT = "Deliverable: D1\nDeliverable: D2\n"


def test_k3_judges_every_deliverable_line_not_only_the_first(tmp_path):
    framed(tmp_path, cycles=lot({}, {"state": "proposed"}))
    failed, _ = k3(tmp_path, LOT)
    assert len(failed) == 1 and "deliverable D2 is 'proposed'" in failed[0], failed


def test_k3_names_a_second_deliverable_missing_from_the_cycle(tmp_path):
    framed(tmp_path)
    failed, _ = k3(tmp_path, "Deliverable: D1\nDeliverable: D9\n")
    assert len(failed) == 1 and "deliverable D9 is not in 01-first.md" in failed[0], failed


@pytest.mark.parametrize(("title", "missed"), [
    ("the work (D1, D2)", ""),
    ("D1, D2 — the work", "D1, D2"),  # deliver reads one id at the head, a list at the end
    ("D1 — the work", "D2"),
])
def test_k3_wants_the_title_to_name_every_deliverable_of_the_lot(tmp_path, title, missed):
    framed(tmp_path, cycles=lot({}, {}))
    failed, _ = k3(tmp_path, LOT, titles=[title])
    assert bool(failed) is bool(missed), failed
    if missed:
        assert f"does not name {missed} as" in failed[0] and '"<what it does> (D1, D2)"' in failed[0], failed


def test_k3_refuses_a_lot_of_two_modules(tmp_path):
    framed(tmp_path, cycles=lot({}, {"module": "billing"}))
    failed, _ = k3(tmp_path, LOT)
    assert len(failed) == 1 and "D1 in login, D2 in billing" in failed[0] and "one module" in failed[0], failed


def test_k3_refuses_a_lot_over_its_size_and_the_project_sets_it(tmp_path):
    framed(tmp_path, cycles=lot(*({} for _ in range(5))))
    body = "".join(f"Deliverable: D{n}\n" for n in range(1, 6))
    failed, _ = k3(tmp_path, body)
    assert len(failed) == 1 and "5 deliverables" in failed[0] and "lot_size" in failed[0] and "4" in failed[0], failed
    (tmp_path / ".copier-answers.yml").write_text("_commit: v0.46.0\nlot_size: 5\n", encoding="utf-8")
    assert k3(tmp_path, body)[0] == []


def test_k3_reads_a_line_written_twice_once(tmp_path):
    framed(tmp_path)
    assert k3(tmp_path, "Deliverable: D1\ndeliverable: d1\n")[0] == []


def test_k3_reads_lot_size_at_the_base_a_pull_request_never_raises_its_own(tmp_path):
    import subprocess
    from napkinstack import pull_request
    run = lambda *args: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=tmp_path,
                                       check=True, capture_output=True, text=True)
    framed(tmp_path, cycles=lot(*({} for _ in range(5))))
    (tmp_path / ".copier-answers.yml").write_text("_commit: v0.46.0\n", encoding="utf-8")
    run("init", "-q", "-b", "main")
    run("add", "-A")
    run("commit", "-q", "-m", "base")
    (tmp_path / ".copier-answers.yml").write_text("_commit: v0.46.0\nlot_size: 5\n", encoding="utf-8")
    body = "".join(f"Deliverable: D{n}\n" for n in range(1, 6))
    failed = []
    pull_request.check_cycle(tmp_path, body, set(), TODAY, lambda rule, message: failed.append(message), base="HEAD")
    assert len(failed) == 1 and "at most 4 (lot_size, default)" in failed[0], failed


def test_k3_refuses_a_title_naming_a_deliverable_no_line_names(tmp_path):
    """#756 verifier: deliver reads every id of the squash's title; pr-check judges each it would record."""
    framed(tmp_path, cycles=lot({}, {"state": "proposed"}))
    failed, _ = k3(tmp_path, "Deliverable: D1\n", titles=["the work (D1, D2)"])
    assert len(failed) == 1 and "names D2" in failed[0] and "Deliverable: D2" in failed[0], failed


def test_k3_refuses_a_lot_mixing_a_module_with_none(tmp_path):
    """#756 verifier: a deliverable of no module (a spike, a record) is no part of a module's lot."""
    framed(tmp_path, cycles=lot({}, {"module": None}))
    failed, _ = k3(tmp_path, LOT)
    assert len(failed) == 1 and "D1 in login, D2 in no module" in failed[0], failed


def test_k3_refuses_a_lot_of_deliverables_of_no_module(tmp_path):
    """D393 (audit): a deliverable of no module is its own home; two of them are no lot."""
    framed(tmp_path, cycles=lot({"module": None}, {"module": None}))
    failed, _ = k3(tmp_path, LOT)
    assert len(failed) == 1 and "D1 in no module, D2 in no module" in failed[0], failed


def test_k3_names_each_title_with_the_ids_it_misses(tmp_path):
    """#756 verifier: the title and its one commit's subject miss different ids; each is named with its own."""
    framed(tmp_path, cycles=lot({}, {}))
    failed, _ = k3(tmp_path, LOT, titles=["work (D1)", "work (D2)"])
    assert len(failed) == 1, failed
    assert "The title 'work (D1)' does not name D2" in failed[0] and "Its one commit 'work (D2)' does not name D1" in failed[0], failed


def test_k3_judges_the_state_of_a_deliverable_the_title_misses(tmp_path):
    """#756 verifier: one round tells the author both."""
    framed(tmp_path, cycles=lot({}, {"state": "proposed"}))
    failed, _ = k3(tmp_path, LOT, titles=["the work (D1)"])
    assert len(failed) == 2 and any("does not name D2" in one for one in failed) \
        and any("deliverable D2 is 'proposed'" in one for one in failed), failed


@pytest.mark.parametrize("answer", ["0", "-1", "2.5", "abc", "'0'"])
def test_k3_says_a_lot_size_it_cannot_read_on_any_pull_request(tmp_path, answer):
    """#756 verifier: a bad lot_size is said whenever it is read, not only when it refuses a lot."""
    framed(tmp_path, cycles=lot({}, {}))
    (tmp_path / ".copier-answers.yml").write_text(f"_commit: v0.46.0\nlot_size: {answer}\n", encoding="utf-8")
    failed, said = k3(tmp_path, LOT)
    assert failed == [] and any("lot_size" in one and "default" in one and "4" in one for one in said), said
