"""
What a real project taught the playbooks (D81, D82, D83, and a criticality proposed too low).

A playbook line is not a check: nothing can verify that an agent asked the question. These
cases only keep each lesson where the next reader looks — one sentence, in the stage where the
mistake was made — so that a later rewrite of the page does not lose it in silence.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

SKELETON = Path(__file__).resolve().parents[2] / "skeleton" / ".nstack"
DISCOVERY = (SKELETON / "playbooks/discovery.md").read_text(encoding="utf-8")
FRAMING = (SKELETON / "playbooks/framing.md").read_text(encoding="utf-8")


def stage(text: str, title: str) -> str:
    start = text.index(f"## {title}")
    end = text.find("\n## ", start + 4)
    return text[start: end if end != -1 else len(text)]


def test_the_intake_asks_in_which_language_the_project_writes() -> None:
    """D82. The idea file was in French and the forms in English; the question was asked
    because the framer happened to notice. Its answer is the project's first rule."""
    intake = stage(DISCOVERY, "1. Intake")
    assert "language" in intake and "docs/project/rules/always.md" in intake, intake
    assert "language" in stage(FRAMING, "1. Frame the project"), "a project framed without a discovery is never asked"


def test_a_legal_claim_is_read_at_its_source_or_is_an_assumption() -> None:
    """D83. The framer concluded from publishers' blogs that an indicator on the user's screen
    made a recording lawful; the article presumes consent from what the *recorded* people see.
    The challenger found it by reading the text. *Secondary* is not a mark a law may carry."""
    research = stage(DISCOVERY, "2. Research")
    assert "legal or regulatory claim" in research and "primary source" in research and "assumption" in research, research


def test_a_criticality_is_proposed_from_the_rule_not_from_a_feeling() -> None:
    """The framer proposed `high` for a module the handbook's own sentence makes `critical`,
    and corrected it only because the price table was open for another reason."""
    charter = stage(FRAMING, "1. Frame the project")
    assert "critical" in charter and "deviation" in charter, "nothing sends the framer to the rule before proposing a value"


def test_a_project_s_rule_has_no_earliest_moment() -> None:
    """D81. The handbook said a project has no rule of its own before its charter; the third
    project's first rule was settled at the discovery's intake, and was right to be written."""
    overview = (SKELETON / "handbook/00-overview.md").read_text(encoding="utf-8")
    decisions = (SKELETON / "handbook/06-decisions.md").read_text(encoding="utf-8")
    assert "no rule of its own before it has a charter" not in overview
    row = next(line for line in decisions.splitlines() if line.startswith("| The project's own rules"))
    assert "The charter is accepted: its constraints are the first ones" not in row, row
    assert "first decision that binds" in row, row


def test_framing_says_when_a_decision_is_due():
    """06-decisions.md holds the moments of decisions, and no agent loads the handbook."""
    assert "## Decisions" in FRAMING, "framing.md says nothing of when a decision record is due"
    section = FRAMING[FRAMING.index("## Decisions"):]
    assert "PDR" in section and "ADR" in section and "closure" in section.lower(), section[:400]


# --- One list of triggers (2026-10-15) ---
# The kernel's table, each playbook's header, the skills' descriptions and a diagram of the
# handbook each said when a playbook loads, in four versions: "dependencies" triggered the
# security playbook by its header and by no other copy, so an agent without skills and one
# with them did not load the same rules for the same task. The kernel's table is the list —
# it is what every agent reads first (P2); a header says it again word for word, and a skill's
# "when" is generated from it.

import re as _re

KERNEL = (SKELETON.parent / "AGENTS.md").read_text(encoding="utf-8")
ROWS = dict((playbook, phrase) for phrase, playbook in _re.findall(r"^\| ([^|]+?) \| `(\w[\w-]*\.md)` \|$", KERNEL, _re.M))


def test_the_kernel_holds_within_its_budget():
    """P4: a row added to the kernel removes a line elsewhere; the budget is the kernel's own word."""
    assert "**Budget: 250 lines.**" in KERNEL
    assert len(KERNEL.splitlines()) <= 250, len(KERNEL.splitlines())


def test_the_kernel_lists_every_playbook_once():
    playbooks = sorted(path.name for path in (SKELETON / "playbooks").glob("*.md"))
    assert sorted(ROWS) == playbooks, f"kernel §4 lists {sorted(ROWS)}, the skeleton holds {playbooks}"


@pytest.mark.parametrize("playbook", sorted(ROWS))
def test_a_playbook_s_trigger_is_the_kernel_s_word_for_word(playbook):
    from napkinstack import skills

    said = skills.trigger((SKELETON / "playbooks" / playbook).read_text(encoding="utf-8"))
    expected = f"Load this playbook when you are touching: {ROWS[playbook]}."
    assert said == expected, (
        f".nstack/playbooks/{playbook}: its trigger is not the kernel's.\n      Kernel §4: {ROWS[playbook]}\n"
        f"      Action: write its header as `> **Trigger.** {expected}`.")


@pytest.mark.parametrize("playbook", sorted(ROWS))
def test_a_skill_says_when_from_its_playbook(tmp_path, playbook):
    from napkinstack import skills

    root = SKELETON.parent
    entries = yaml.safe_load((SKELETON / "skills.yaml").read_text(encoding="utf-8"))["skills"]
    name = playbook.removesuffix(".md")
    _, text = skills.build(root, name, entries[name])
    described = yaml.safe_load(text.split("---")[1])["description"]
    assert ROWS[playbook] in described, described
    assert "should be used when" not in normalised(entries[name]["description"]), (
        f".nstack/skills.yaml: {name} still says when itself; the playbook's trigger says it")


def normalised(text: str) -> str:
    return " ".join(text.split())


def test_the_handbook_draws_no_list_of_triggers():
    ai = (SKELETON / "handbook/04-ai-context.md").read_text(encoding="utf-8")
    assert "+ security.md" not in ai and "+ ux.md" not in ai, "04-ai-context.md keeps its own list of triggers"


# --- What a session reads of the cycle, and when it asks for approval (PDR-0002, clarified 2026-10-15) ---
# Measured on the third project: its current cycle was 57 % of what a session loads before its
# first line of work, most of it a journal of what each deliverable had tried. And the kernel
# said "present steps 1 to 5 before changing anything" while the handbook's diagram committed
# the oracle first, then presented the plan.

def test_a_session_reads_its_deliverable_s_section_of_the_cycle():
    loading = KERNEL[KERNEL.index("Load, in this order"): KERNEL.index("**Playbooks — triggers.**")]
    assert "of the current cycle, its front matter and the section of each deliverable you work on" in loading, loading
    assert "MANIFEST.yaml and AGENTS.md of the module concerned" in loading, loading


def test_the_cycle_s_form_gives_each_deliverable_its_section():
    form = (SKELETON / "forms/cycle.md").read_text(encoding="utf-8")
    assert "### D1" in form and "log issue" in form, "the form keeps free notes for every deliverable together"


def test_the_plan_is_written_for_the_approver_and_no_one_is_waited_for_before_writing():
    """PDR-0022 §9, P8: the cycle approved the scope and the merge approves the change; a wait for a
    person before the first file added a human turn to every task and caught nothing more (D197)."""
    loop = KERNEL[KERNEL.index("## 2. Working loop"): KERNEL.index("## 3. Stopping rules")]
    assert "You wait for no one before writing" in loop and "pull request's description" in loop, loop
    assert "wait for the approval" not in KERNEL
    handbook = (SKELETON / "handbook/05-workflow.md").read_text(encoding="utf-8")
    handbook = handbook[handbook.index("## 2. The loop"): handbook.index("## 3.")]
    assert "wait for approval" not in handbook and "the plan goes in the pull request" in handbook


def test_the_kernel_names_who_hears_of_a_framework_defect():
    row = next(line for line in KERNEL.splitlines() if line.startswith("| The framework itself is wrong"))
    assert "Report it to the decider" in row and "the decider assigns" in row, row


# --- One vocabulary (2026-10-15) ---
# The standard verbs were four in one page, six in a diagram and ten in the platform's table;
# three pages promised a producer/consumer matrix "generated from the manifests" that no command
# produces; the manual's command table had lost a verb's meaning; this repository's own module
# page said G1-G18 after a nineteenth rule.

ROOT = SKELETON.parent.parent


def test_no_page_promises_a_generated_matrix():
    pages = [SKELETON / "handbook/02-modules.md", SKELETON / "handbook/03-contracts.md",
             ROOT / "src/napkinstack/templates/contracts/AGENTS.md"]
    said = [page.name for page in pages if _re.search(r"matrix[^.]*\bgenerated\b|\bgenerated\b[^.]*matrix|is \*\*generated\*\*",
                                                     " ".join(page.read_text(encoding="utf-8").split()))]
    assert not said, f"a generated producer/consumer matrix promised in {said}; no command produces it"


def test_the_standard_verbs_are_listed_once():
    diagram = (SKELETON / "handbook/02-modules.md").read_text(encoding="utf-8")
    page = (ROOT / "src/napkinstack/templates/module/README.md").read_text(encoding="utf-8")
    assert "migrate · release" not in diagram, "02-modules.md draws its own list of verbs"
    assert "`bootstrap`, `check`, `test`, `run`" not in page and "09-platform.md` §2" in page, page


def test_the_manual_names_every_verb_the_engine_runs():
    manual = (SKELETON / "handbook/INSTALL.md.jinja").read_text(encoding="utf-8")
    commands = manual[manual.index("## The commands"):]
    for verb in ("bootstrap", "check", "test", "run", "e2e", "clean", "compat"):
        assert f"nstack {verb}" in commands, f"INSTALL's commands do not name `nstack {verb}`"
    assert "--user-facing" in commands, "the flag that decides a test sheet is documented nowhere"


def test_the_platform_page_names_every_rule_doctor_holds():
    from napkinstack import doctor

    highest = max(int(rule[1:]) for rule, _, _ in doctor.CHECKLIST)
    page = (ROOT / "platform/README.md").read_text(encoding="utf-8")
    assert f"G1-G{highest}" in page, f"platform/README.md does not say G1-G{highest}"


def test_a_fitness_function_nothing_ships_says_whose_it_is():
    governance = " ".join((SKELETON / "handbook/07-governance.md").read_text(encoding="utf-8").split())
    assert "the project's to build" in governance, "07-governance.md announces budgets and layering as if checked"


def test_the_intake_asks_what_was_already_asked_outside_the_team() -> None:
    """#369: a fresh session framing a client engagement asked the client again, and more broadly,
    for accesses the decider had already requested by a messaging app."""
    intake = stage(DISCOVERY, "1. Intake")
    assert "outside the" in intake and "log issue" in intake and "never a secret" in intake, intake
    assert "Outside the team" in stage(FRAMING, "1. Frame the project")
    handover = stage(FRAMING, "3. Hand over to the decider")
    assert "already\nasked is asked again" in handover and "every cycle" in handover, handover
    assert "titled `Log`" in (ROOT / "skeleton/.nstack/handbook/06-decisions.md").read_text(encoding="utf-8")


def test_a_sealed_run_names_everything_it_must_not_share_and_how_to_check_it() -> None:
    """#419: a project read "its own session, sound server and ports" and declared its runs sealed;
    two parallel runs then swapped each other's binaries in a shared build folder, and one run's
    teardown, killing by executable path, killed the other's processes. A third module, whose run
    waits for a quiet machine, was nearly declared sealed: the opposite of it. Then (D240) one exhausted
    per-user limit, inotify instances, cost several runs in a week: no folder of its own run isolates it."""
    tests = (SKELETON / "playbooks/tests.md").read_text(encoding="utf-8")
    sealed = tests[tests.index("**One run at a time, unless sealed.**"):tests.index("## 2. The oracle")]
    for shared in ("build output", "processes", "load", "per-user kernel limits"):
        assert shared in sealed.lower(), (shared, sealed)
    for advice in ("never by name or executable path", "the opposite of sealed", "binds port 0 itself", "never a fixed path", "max_user_watches", "max_user_instances", "ulimit -u"):
        assert advice in sealed, advice
    assert "ulimit -n" not in sealed, "the open-files limit is per process: runs never share it"
    m12 = (ROOT / "src/napkinstack/fitness/manifests.py").read_text(encoding="utf-8")
    assert "user's kernel limits" in m12, "M12 gives the same list as tests.md"
    assert "its own headless session and sound server" not in sealed, "the example still says the narrow reading"
    rows = [line for line in sealed.splitlines() if line.strip().startswith("|")][2:]
    assert len(rows) == 6 and all(row.count("|") == 3 and row.split("|")[2].strip() for row in rows), rows  # each with its check


ADOPTION_PATH = SKELETON / "playbooks/adoption.md"


def adoption() -> str:
    assert ADOPTION_PATH.is_file(), "no adoption playbook: an existing project has no route in (PDR-0027)"
    return ADOPTION_PATH.read_text(encoding="utf-8")


def test_an_adoption_never_writes_to_the_source() -> None:
    """PDR-0027. The trial worked on a copy because nothing said the original was out of bounds."""
    assert "never written" in adoption().lower() or "never write" in adoption().lower()


def test_an_adoption_claim_cites_its_line_or_is_an_assumption() -> None:
    """PDR-0027, Reversa, Thoughtworks: the code says what, never why; a derived claim without
    its evidence is an agent's guess."""
    study = stage(adoption(), "1. Study")
    assert "file:line" in study and "assumption" in study, study


def test_the_interview_asks_only_what_the_code_cannot_tell() -> None:
    """PDR-0027: the decider's time is the adoption's scarcest resource."""
    interview = stage(adoption(), "2. Interview")
    assert "one question at a time" in interview and "cannot tell" in interview, interview


def test_an_import_changes_no_content_and_is_proven_equal() -> None:
    """PDR-0027: the trial's first pull request was all adoption; a defect found becomes a
    debt issue, and equivalence is shown before the source is retired."""
    imported = stage(adoption(), "4. Import").lower()
    assert "unchanged" in imported and "history" in imported and "equivalence" in imported, imported
    assert "`debt`" in adoption(), "a defect found during adoption has nowhere to go but a fix"


def test_the_adoption_is_triggered_and_has_its_form() -> None:
    """A playbook nobody loads is not a route: the kernel's trigger table names it."""
    kernel = (SKELETON.parent / "AGENTS.md").read_text(encoding="utf-8")
    assert "`adoption.md`" in kernel, "the kernel's trigger table does not name the adoption playbook"
    assert (SKELETON / "forms/adoption.md").is_file(), "no form for docs/project/adoption.md"


def test_the_interview_goes_from_the_product_to_the_code_and_writes_what_was_confirmed() -> None:
    """Rehearsal 2026-12-06: the study's questions were technical, the decider answered a product
    question with a technical proposal, and their words were about to be pasted as they stood."""
    study, interview = stage(adoption(), "1. Study").lower(), stage(adoption(), "2. Interview").lower()
    assert "derive" in study and "product" in study, "the study asks the decider what the code can derive"
    assert "proposal" in interview and "example" in interview, "a question comes with no proposal to confirm"
    assert "confirm" in interview and "rewrite" in interview, "the decider's words are pasted, not rewritten"
    form = (SKELETON / "forms/adoption.md").read_text(encoding="utf-8")
    assert "| S1 |" in form and "| R1 |" in form, "the form numbers scenarios and answers as it numbers claims"


def test_a_source_already_laid_out_in_the_engine_s_module_folders_is_kept() -> None:
    """#632, rehearsal 2026-12-06: the playbook named only `modules/<name>/`, so a source whose module
    sat in `platform/` was proposed a move the engine's own role for that folder forbade. The study and
    the cut name every folder the engine reads modules from, from its own list."""
    from napkinstack.fitness.manifests import MODULE_DIRS
    study, proposal = stage(adoption(), "1. Study"), stage(adoption(), "3. Proposal")
    structure = next(line for line in study.split("\n- ") if line.startswith("**Structure**"))
    cut = next(line for line in proposal.split("\n- ") if line.startswith("**The module cut.**"))
    kept = re.search(r"module folders \(([^)]*)\)", cut)
    assert kept, "the cut does not list the module folders it keeps"
    assert set(re.findall(r"`([a-z]+)`", kept.group(1))) == set(MODULE_DIRS), kept.group(1)
    assert set(re.findall(r"`([a-z]+)`", structure)) >= set(MODULE_DIRS), structure


def test_the_context_is_written_from_the_interview_cited_read_back_and_kept_by_its_corrections() -> None:
    """#635, rehearsal 2026-12-06: stage 5 said what the context pull request holds, not where its
    sentences come from; the decider rejected context files completed from the template."""
    context = stage(adoption(), "5. Context")
    assert "stay the template's" in context and "study material" in context, "a source's method files are kept"
    assert "cites its source" in context and "(R2)" in context and "not written" in context, context
    assert "only what nothing else states" in context.lower(), "a context file repeats what the code proves"
    assert "read-back" in context.lower() and "fresh session" in context, "nobody checks the context files"
    assert "correction" in context and "kernel" in context, "a correction is lost"


def test_a_context_file_is_kept_by_the_project_s_events_not_only_at_adoption() -> None:
    """D340, #661: the discipline of adoption's stage 5 — and the rule that a correction becomes a
    sentence — reached only adopted projects. One text says how a context file is written and when
    it changes; the kernel holds the correction rule for every project; a decision names the
    context files it changes; a stale fact gives way to the code, a rule or a decision does not."""
    context = (SKELETON / "handbook/04-ai-context.md").read_text(encoding="utf-8")
    section = stage(context, "7. Writing and keeping a context file")
    section = section.lower()
    for said in ("cites its source", "only what nothing else states", "read back", "fresh session",
                 "correction", "module is created", "decision is accepted", "contradicts the code"):
        assert said in section, f"04-ai-context.md §7 does not say: {said}"
    for form in ("adr.md", "pdr.md"):
        assert "Context files this changes" in (SKELETON / "forms" / form).read_text(encoding="utf-8"), form
    kernel = (SKELETON.parent / "AGENTS.md").read_text(encoding="utf-8")
    precedence = stage(kernel, "9. Precedence of instructions")
    assert "statement of fact contradicts the code" in precedence and "a rule or a decision stands" in precedence, \
        "a stale fact wins silently, or the code overrides a deliberate rule"
    assert "correction of an agent" in precedence, "the correction rule reaches only adopted projects"
    assert "04-ai-context.md" in stage(adoption(), "5. Context"), "adoption keeps a copy of its own"


def test_a_new_module_s_agents_file_is_written_from_the_decider_s_words(tmp_path) -> None:
    """D340: a module's creation said what its AGENTS.md holds, not where its sentences come from."""
    from napkinstack.modules import next_steps

    step = next(s for s in next_steps(tmp_path, "billing", "standard", False) if "AGENTS.md" in s)
    assert "decider" in step and "cites its source" in step and "04-ai-context.md" in step, step


def test_with_no_accepted_cycle_the_kernel_has_the_agent_propose_framing_and_commit_unasked():
    """D447: small agents wrote a whole tool with no discovery, no cycle and, twice, no commit."""
    loop = KERNEL[KERNEL.index("## 2. Working loop"): KERNEL.index("## 3. Stopping rules")]
    assert "With no accepted cycle, propose to frame before you write code" in loop, loop
    assert "A no stands" in loop and "Commit unasked" in loop, loop
    assert "**You wait for no one before writing** under an accepted cycle" in loop, "without one, no scope is approved"
    handbook = " ".join((SKELETON / "handbook/project.md").read_text(encoding="utf-8").split())
    assert "An agent proposes it before the first code" in handbook


# --- An unframed project: what the loading order names before it exists (#702) ---
# A fresh agent on a project just made by `nstack init` followed the kernel's loading order and
# guessed whether to skip the charter, the cycle and always.md, none of which existed yet.

def test_the_loading_order_skips_what_does_not_exist_yet():
    loading = KERNEL[KERNEL.index("Load, in this order"): KERNEL.index("**Playbooks — triggers.**")]
    assert "what exists" in loading and "skipped" in loading, loading
    ai = (SKELETON / "handbook/04-ai-context.md").read_text(encoding="utf-8")
    order = ai[ai.index("## 3. Loading order and budget"): ai.index("**Which tools read `AGENTS.md`.**")]
    assert "steps 2 to 5 load nothing" in order and "proposed charter" in order, order
    assert "only when the task is one" in order and "PDR-0007" not in order, order

# --- Heavy checks beyond e2e: one rule, a named lock, the project's command (#628) ---
# Several agents on one machine ran builds, browser-driven tests and whole suites at once: lost
# driver sessions, out-of-memory kills, file watchers run out, and a lock that deadlocked itself.

@pytest.fixture
def ctrl_c_heard():
    """A suite started in a shell's background inherits INT ignored, and so would every program a test starts:
    no Ctrl-C to observe. A handler set here is the default again in what is started (D439)."""
    import signal

    before = signal.signal(signal.SIGINT, signal.default_int_handler)
    yield
    signal.signal(signal.SIGINT, before)


def test_a_heavy_check_runs_under_the_project_s_named_lock(tmp_path, ctrl_c_heard):
    import os
    import shutil
    import signal
    import subprocess
    import sys
    import time
    from concurrent.futures import ThreadPoolExecutor

    tests = (SKELETON / "playbooks/tests.md").read_text(encoding="utf-8")
    rule = tests[tests.index("**Heavy checks beyond `nstack e2e`"): tests.index("## 2. The oracle")]
    flat = " ".join(rule.split())
    assert "named machine lock" in flat and "nstack ships none and checks none" in flat, flat
    for clause in ("waits, and says for whom", "lets go when it ends, killed too", "never waits for itself"):
        assert clause in flat, clause
    # A lock is taken once two runs collided on this machine, never by precaution: a bigger machine
    # would queue for nothing, and a run's own parallelism is its test tool's (D366).
    assert "Once two such checks run at once have failed on this machine" in flat, flat
    assert "`nstack e2e` keeps its own rule above" in flat, flat
    assert "its test tool's" in flat and "never by precaution" in flat, flat
    if shutil.which("flock") is None:
        pytest.skip("flock is not on this machine: the example is Linux's, the rule above is the contract")
    script = rule[rule.index("```sh\n") + 6: rule.rindex("```")]
    locked = tmp_path / "locked.sh"
    locked.write_text(script, encoding="utf-8")
    locked.chmod(0o755)
    env = {**os.environ, "XDG_RUNTIME_DIR": str(tmp_path)}
    name = "browser-driver"  # not a shell identifier: the wrapper must not choke on it
    nested = subprocess.run([locked, name, locked, name, "true"], env=env, timeout=10)
    assert nested.returncode == 0, "a locked command that calls another under the same name deadlocked"
    once = tmp_path / "runs"
    failed = subprocess.run([locked, name, "sh", "-c", f"echo run >> {once}; exit 199"], env=env, timeout=10)
    assert failed.returncode == 199 and once.read_text().count("run") == 1, "a check's own exit code ran it twice"
    ready, release = tmp_path / "ready", tmp_path / "release"
    holder = subprocess.Popen([locked, name, "sh", "-c",
                               f"touch {ready}; while [ ! -e {release} ]; do sleep 0.05; done"], env=env)
    try:
        deadline = time.monotonic() + 10
        while not ready.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        waiter = subprocess.Popen([locked, name, "true"], env=env, stderr=subprocess.PIPE, text=True)
        line = waiter.stderr.readline()
        assert f"waiting for the {name} lock, held by: {holder.pid} " in line, line
        assert waiter.poll() is None, "the second check ran while the first held the lock"
        release.touch()
        assert waiter.wait(timeout=10) == 0
    finally:
        release.touch()
        holder.wait(timeout=10)
    # D405, #784: a daemon the command starts never holds the lock once the command has ended
    pidfile = tmp_path / "daemon.pid"
    daemon = subprocess.run([locked, name, "sh", "-c", f"setsid sleep 30 </dev/null >/dev/null 2>&1 & echo $! > {pidfile}"],
                            env=env, timeout=10)
    assert daemon.returncode == 0
    try:
        assert subprocess.run([locked, name, "true"], env=env, timeout=5).returncode == 0
    except subprocess.TimeoutExpired:
        pytest.fail("a daemon the locked command started kept the lock after the command ended")
    finally:
        os.kill(int(pidfile.read_text()), 15)
    # Killed by its pid, as `timeout` does, the wrapper stops its command and lets the lock go
    marker = tmp_path / "still-running"
    wrapper = subprocess.Popen([locked, name, "sh", "-c", f"touch {ready}.2; sleep 1; touch {marker}"], env=env)
    deadline = time.monotonic() + 10
    while not Path(f"{ready}.2").exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    wrapper.terminate()
    assert wrapper.wait(timeout=5) != 0, "a killed wrapper reported success"
    assert subprocess.run([locked, name, "true"], env=env, timeout=5).returncode == 0
    time.sleep(1.2)
    assert not marker.exists(), "the wrapper was killed and its command ran on, out of the lock"
    # The command keeps the caller's standard input: a check that reads it still gets it
    fed = subprocess.run([locked, name, "cat"], env=env, input="fed\n", capture_output=True, text=True, timeout=10)
    assert fed.stdout == "fed\n", fed
    # A shell starts a background command with INT and QUIT ignored, and what it starts inherits that:
    # Ctrl-C, or a test that interrupts its own program, would reach nothing
    asked = "import signal as s; print(*(s.getsignal(x) is not s.SIG_IGN for x in (s.SIGINT, s.SIGQUIT)))"
    heard = subprocess.run([locked, name, sys.executable, "-c", asked], env=env, capture_output=True, text=True, timeout=10)
    alone = subprocess.run([sys.executable, "-c", asked], env=env, capture_output=True, text=True, timeout=10)
    assert heard.stdout == alone.stdout != "", f"the locked command ignores INT or QUIT: {heard}"
    # The caller's other open files reach the command: bats writes its report on descriptor 3
    report = tmp_path / "report"
    subprocess.run(["sh", "-c", f'"$0" {name} sh -c "echo ok >&3" 3> {report}', str(locked)], env=env, timeout=10, check=True)
    assert report.read_text() == "ok\n"
    # Stopped, a command may take its time: the lock is held until it has ended, and its code is given.
    # An INT is the terminal's, sent to the command too: the wrapper adds nothing to it, and waits
    for number, (sent, expected) in enumerate(((signal.SIGTERM, 7), (signal.SIGHUP, 7), (signal.SIGINT, 0),
                                              (signal.SIGQUIT, 0))):
        up, ended = tmp_path / f"up{number}", tmp_path / f"ended{number}"
        slow = subprocess.Popen([locked, name, "sh", "-c", f"trap 'sleep 0.5; touch {ended}; exit 7' TERM; touch {up}; "
                                 f"n=0; while [ $n -lt 16 ]; do sleep 0.05; n=$((n+1)); done; touch {ended}"], env=env)
        deadline = time.monotonic() + 10
        while not up.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        slow.send_signal(sent)
        time.sleep(0.1)
        slow.send_signal(sent)  # a second signal frees the lock no more than the first
        assert subprocess.run([locked, name, "test", "-e", ended], env=env, timeout=10,
                              stderr=subprocess.DEVNULL).returncode == 0, f"{sent.name}: the lock went before the command"
        assert slow.wait(timeout=5) == expected, sent.name
    # Ctrl-C stops the script that calls the wrapper too: a shell goes on to its next line unless what
    # it ran died of the signal. D439: at once, and many times — the wrapper lost the command's end one time in
    # five. `: >` and not `touch`: a child that ends well as the signal comes hides it from its shell.
    def interrupted(turn: int) -> tuple[int, bool]:
        own = tmp_path / f"interrupted-{turn}"
        own.mkdir()
        up, after = own / "up", own / "after"
        script = subprocess.Popen(["bash", "-c", f'"$0" {name} sh -c ": > {up}; sleep 5"; touch {after}', str(locked)],
                                  env={**env, "XDG_RUNTIME_DIR": str(own)}, start_new_session=True)
        deadline = time.monotonic() + 10
        while not up.exists() and time.monotonic() < deadline:
            time.sleep(0.001)
        os.killpg(script.pid, signal.SIGINT)
        return script.wait(timeout=10), after.exists()

    with ThreadPoolExecutor(4) as pool:
        ends = list(pool.map(interrupted, range(60)))
    assert set(ends) == {(-signal.SIGINT, False)}, "Ctrl-C ended the locked command and the script that called it went on"

    # A command that hears Ctrl-C and ends its own way keeps its exit code: no second wait cut short
    def its_own_end(turn: int) -> int:
        own = tmp_path / f"own-end-{turn}"
        own.mkdir()
        up = own / "up"
        wrapper = subprocess.Popen([locked, name, "sh", "-c", f"trap 'exit 7' INT; : > {up}; sleep 5"],
                                   env={**env, "XDG_RUNTIME_DIR": str(own)}, start_new_session=True)
        deadline = time.monotonic() + 10
        while not up.exists() and time.monotonic() < deadline:
            time.sleep(0.001)
        os.killpg(wrapper.pid, signal.SIGINT)
        return wrapper.wait(timeout=10)

    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(its_own_end, range(60)))
    assert set(codes) == {7}, "the command's own exit code was lost to the Ctrl-C it had handled"
    # Stopped just after its command starts, before it has noted its pid, the wrapper still stops it
    early, ran_on = tmp_path / "early.sh", tmp_path / "ran-on"
    early.write_text("""trap '[ "$BASH_COMMAND" != "child=\\$!" ] || kill -TERM $$' DEBUG\n""")
    stopped = subprocess.run([locked, name, "sh", "-c", f"sleep 1; touch {ran_on}"], env={**env, "BASH_ENV": str(early)},
                             timeout=10)
    assert stopped.returncode != 0
    time.sleep(1.2)
    assert not ran_on.exists(), "stopped as its command started, the wrapper let it run on, out of the lock"
    # A command that ends before the wrapper waits for it still gives its exit code
    late = tmp_path / "late.sh"
    late.write_text("""trap '[[ "$BASH_COMMAND" != "kill -0"* ]] || sleep 0.3' DEBUG\n""")
    assert subprocess.run([locked, name, "sh", "-c", "exit 7"], env={**env, "BASH_ENV": str(late)},
                          timeout=10).returncode == 7
    # A caller whose input is closed gets its command run all the same
    closed = subprocess.run(["sh", "-c", f'"$0" {name} echo ran <&-', str(locked)], env=env, capture_output=True,
                            text=True, timeout=10)
    assert (closed.returncode, closed.stdout) == (0, "ran\n"), closed


def test_a_cycle_names_no_one_who_takes_a_deliverable() -> None:
    """D409 (#782): a framer gave each lot an owner in the cycle file; the holds contradicted it within a day."""
    framing = " ".join((SKELETON / "playbooks/framing.md").read_text(encoding="utf-8").split())
    form = " ".join((SKELETON / "forms/cycle.md").read_text(encoding="utf-8").split())
    for text in (framing, form):
        assert "never who takes a deliverable" in text and "`nstack claim`" in text, text[:80]


def test_rehearsal_2_s_stage_5_names_what_to_check_and_what_the_test_asks() -> None:
    """D373, rehearsal 2 in place, 2026-12-11: the route in place set no responsibility and no
    module map; "only what nothing else states" named no file, and the draft repeated the product's
    invariants; an answer the agent settled was cited as the decider's; the source's own docs kept
    sentences the adoption made false; the fresh test asked what only adoption.md answers."""
    route = adoption().split("### A root its users consume", 1)[1].split("\n## ", 1)[0]
    assert "`responsibility`" in route and "`modules/README.md`" in route, "the route in place sets no map"
    assert "`tests/`" in route and "`nstack fitness`" in route, "the route in place is never checked"
    context = stage(adoption(), "5. Context")
    for said in ("against the files `04-ai-context.md`", "settled from another without asking", "one criticality",
                 "makes false", "a future task needs", "`adoption.md`'s"):
        assert said in context, f"stage 5 does not say: {said}"
    keeping = stage((SKELETON / "handbook/04-ai-context.md").read_text(encoding="utf-8"),
                    "7. Writing and keeping a context file")
    assert "front page" in keeping and "a future task needs" in keeping, keeping


def test_the_agent_tells_its_person_a_restart_is_due_and_proposes_a_budget() -> None:
    """#712, 2026-12-11: a session reached a long wait with a large context and never proposed a
    restart; the playbook loaded only on "restarting", and no project wrote the budget it reads.
    Prior art (#712): tools show context use; a handoff is proposed by the agent and approved by
    the person (Cline's new_task); reminders are community hooks, never a cut."""
    playbook = (SKELETON / "playbooks/pause-and-resume.md").read_text(encoding="utf-8")
    kernel = (SKELETON.parent / "AGENTS.md").read_text(encoding="utf-8")
    assert "a work boundary" in playbook.split("---", 1)[0], "the playbook loads only once restarting"
    assert "| a work boundary" in kernel, "the kernel's trigger misses the boundary"
    restart = stage(playbook, "When to restart")
    for said in ("Tell your person", "resume from the note", "their\ncall", "propose its line",
                 "\"none\" included", "never one that stops a session"):
        assert said in restart, f"When to restart does not say: {said}"


def test_a_coordinator_opens_a_verifier_only_through_its_fixed_command() -> None:
    """D404, #740. Whoever opens a verifier's session can steer it where nobody sees."""
    coordination = (SKELETON / "playbooks/coordination.md").read_text(encoding="utf-8")
    start = " ".join(stage(coordination, "Name the verifier of each change").split())
    for condition in ("names it on the pull request", "never steers it** — coordinator or author",
                      "where the author and the verifier both read it",
                      "or, with no forge, in the file that carries the test sheet",
                      "No opinion", "no shortcut in method, no urgency",
                      "opens or resumes a verifier's or a reviewer's", "is named in `docs/project/rules/coordination.md`",
                      "and from a file: piped into a shell",
                      "session only with that peer's fixed start command", "for any change it coordinates, its own or not",
                      "Otherwise it asks the person to open it", "kept where only a person approves a change, `approval: agent` included",
                      "one argument, the peer's name: no prompt, no note of yours, no variable. The peer's model and effort are the person's choice, in the command or in the agent's own settings",
                      "The peer finds its work by itself (`verification.md`", "runs as the default branch holds it, never as your working copy does",
                      "ask the person; never turn a sandbox off"):
        assert condition in start, condition
    never = " ".join(stage(coordination, "Never").split())
    assert "otherwise than through its fixed start command, or put anything of your own into it" in never
    assert "Open a verifier's or a reviewer's session otherwise" in never and "the start command above apart" in never
    assert "Never mint its token" in never and "act under its identity" in never
    posture = " ".join(stage((SKELETON / "playbooks/verification.md").read_text(encoding="utf-8"), "Your posture").split())
    assert "To a session you start, say where the change is and nothing of what you think of it" in posture
    assert "find it yourself: your own note when you have one" in posture and "None: say so and stop" in posture
    assert "the open pull requests that name your account, in their description or a comment" in posture
    assert "or, with no forge, the test sheets that name you" in posture
    assert "An opinion of the change given to you as you start is not evidence: say in your sheet" in posture
    assert "a verifier's or a reviewer's: `coordination.md`" in " ".join(
        (SKELETON / "playbooks/pause-and-resume.md").read_text(encoding="utf-8").split())
    governance = " ".join((SKELETON / "handbook/07-governance.md").read_text(encoding="utf-8").split())
    assert "**On one OS user, independence holds by restraint.**" in governance
    assert "runs under another OS user or on another machine" in governance


def test_the_example_start_command_runs_the_default_branch_s_script_with_the_caller_s_input(tmp_path) -> None:
    """The example as it is written: the script of origin/main, never the working copy's; the tool it starts
    reads the caller's input, not the rest of the script; a script that is missing is a failure."""
    text = (SKELETON / "playbooks/coordination.md").read_text(encoding="utf-8")
    (command,) = [line.strip() for line in text.splitlines() if "git show origin/main:" in line]
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "TMPDIR": str(tmp_path)}
    run = lambda script, at, **more: subprocess.run(["sh", "-c", script], cwd=at, env=env, capture_output=True, text=True, **more)
    origin, clone = tmp_path / "origin", tmp_path / "clone"
    commit = "git add -A && git -c user.name=p -c user.email=p@example.org commit -q -m"
    origin.mkdir()
    assert run(f"git init -q -b main . && touch README && {commit} one && git clone -q . ../clone", origin).returncode == 0
    call = command.replace("<peer>", "lina")
    assert run(call, clone).returncode != 0, "a script the default branch lacks fails"
    script = 'echo "peer $1"\ncat\necho end\n'
    (origin / "docs/project").mkdir(parents=True)
    (origin / "docs/project/open-peer.sh").write_text(script, encoding="utf-8")
    assert run(f"{commit} two", origin).returncode == 0
    (clone / "docs/project").mkdir(parents=True)
    (clone / "docs/project/open-peer.sh").write_text("echo mine\n", encoding="utf-8")
    result = run(call, clone, input="typed\n")
    assert (result.returncode, result.stdout) == (0, "peer lina\ntyped\nend\n"), result.stderr


def test_delegating_says_when_what_to_brief_and_that_a_report_is_a_claim() -> None:
    """D410, #783. A delegate knows its brief alone, and its report was relayed as a fact."""
    context = stage((SKELETON / "handbook/04-ai-context.md").read_text(encoding="utf-8"), "5. Multiple agents")
    flat = " ".join(context.split())
    for lesson in ("**Delegating: fit, brief, check.**", "goes to the lightest agent that can do it",
                   "Whoever delegated opens the evidence", "**Not for whoever verifies or reviews a change**",
                   "it knows nothing else", "what is already ruled out",
                   "A report is a claim", "never approved by the one who wrote it"):
        assert lesson in flat, lesson
    audit = " ".join(stage((SKELETON / "playbooks/ux.md").read_text(encoding="utf-8"), "An audit by fresh eyes").split())
    for lesson in ("did not build", "seen on the screen before it is reported", "from one screen to the next",
                   "an automated check"):
        assert lesson in audit, lesson
