"""Coordination (D364, #626): where several agents work on one project, one may pilot them — the
coordinator posture assigns held deliverables, names each change's verifier, orders the merges and
alone addresses the decider; the boundary rule is one writer per module's files at a time, which the
holds and one merge at a time (G22) already make safe.
"""

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKELETON = ROOT / "skeleton"
NSTACK = SKELETON / ".nstack"
PLAYBOOK = (NSTACK / "playbooks/coordination.md").read_text(encoding="utf-8")
KERNEL = (SKELETON / "AGENTS.md").read_text(encoding="utf-8")
AI = (NSTACK / "handbook/04-ai-context.md").read_text(encoding="utf-8")


def flat(text: str) -> str:
    return " ".join(text.split())


def test_the_kernel_names_the_posture_and_triggers_its_playbook():
    posture = flat(KERNEL[KERNEL.index("**Posture.**"): KERNEL.index("**Identity.**")])
    assert "to pilot other agents, the **coordinator**" in posture, posture
    assert "| piloting other agents: assigning deliverables, naming verifiers, ordering merges | `coordination.md` |" in KERNEL


def test_the_boundary_rule_is_one_writer_at_a_time_not_one_agent_per_module():
    multiple = flat(AI[AI.index("## 5. Multiple agents"): AI.index("## 6.")])
    assert "one writer per module's files at a time" in multiple, multiple
    assert "distinct deliverables of one module" in multiple and "(G22)" in multiple, multiple
    assert "work on two distinct modules" not in multiple, "the old rule forbade what holds and G22 allow"


def test_the_coordinator_keeps_every_rule_and_adds_none():
    text = flat(PLAYBOOK)
    assert "the author claims it from its own session" in text, "the hold is the author's, identity included"
    assert "Many pull requests ready on one slow module" in text, "the landing order is PDR-0029's, not the playbook's own"
    assert "resume note" not in text and "unblocks the most" not in text
    assert "never itself for a change it wrote, and never the author" in text
    assert "One merge at a time" in text and "G22" in text
    assert "only agent that addresses the decider" in text and "One message per milestone" in text
    never = flat(PLAYBOOK[PLAYBOOK.index("## Never"):])
    for rule in ("verify", "Claim a deliverable for another agent", "another author's branch", "Decide for the decider",
                 "Add a channel, a file or a tool"):
        assert rule in never, rule


def test_the_posture_is_written_wherever_postures_are():
    workflow = (NSTACK / "handbook/05-workflow.md").read_text(encoding="utf-8")
    glossary = (NSTACK / "handbook/glossary.md").read_text(encoding="utf-8")
    assert "| **Coordinator** | One agent, where several work on a project |" in workflow
    assert "| **Coordinator** |" in glossary


def test_the_playbook_names_no_agent_client_and_no_forge():
    for name in ("Claude", "Codex", "Cursor", "Gemini", "GitHub", "GitLab", "SendMessage"):
        assert name not in PLAYBOOK, name


def test_a_skill_is_generated_from_the_playbook(tmp_path):
    from napkinstack import skills

    shutil.copytree(NSTACK, tmp_path / ".nstack")
    assert skills.run(tmp_path) == 0
    for folder in (".claude/skills", ".agents/skills"):
        text = (tmp_path / folder / "coordination/SKILL.md").read_text(encoding="utf-8")
        assert "name: coordination" in text and "one writer per module's files at a time" in flat(text), text[:600]
    assert skills.run(tmp_path, check_only=True) == 0


def test_a_lot_is_said_where_it_is_decided_and_no_page_undoes_it():
    """D435: framing groups the lots, a session and an author take one whole, and
    no sentence that undid it comes back; the settings are named: 05-workflow §4 holds
    the budget's values, `nstack config` says the lot's."""
    read = {name: flat((SKELETON / name).read_text(encoding="utf-8")) for name in (
        "AGENTS.md", ".nstack/playbooks/framing.md", ".nstack/playbooks/pause-and-resume.md",
        ".nstack/handbook/04-ai-context.md", ".nstack/handbook/05-workflow.md", ".nstack/handbook/glossary.md",
        ".nstack/handbook/INSTALL.md.jinja", ".nstack/forms/cycle.md", ".nstack/handbook/09-platform.md", ".nstack/skills.yaml")}
    assert "**Lots** — say in the cycle file, in each one's section, which deliverables go together" in read[".nstack/playbooks/framing.md"]
    assert "one whole lot, per author" in flat(PLAYBOOK)
    assert "a lot is sized whole" in read["AGENTS.md"]
    assert "a deliverable done — in a lot, the whole lot" in read[".nstack/playbooks/pause-and-resume.md"]
    assert "another deliverable unless both are in one lot" in read[".nstack/handbook/04-ai-context.md"]
    assert "the section of each deliverable it works on" in read[".nstack/forms/cycle.md"]
    for name in ("AGENTS.md", ".nstack/handbook/04-ai-context.md", ".nstack/handbook/09-platform.md"):
        assert "the section of each deliverable you work on" in read[name], name
    assert "naming each author its deliverable or lot" in read[".nstack/skills.yaml"]
    undone = ("your deliverable's section", "another deliverable, another module", "one held deliverable per author", "its own deliverable's section, never",
              "a deliverable done, or the next work being another deliverable than")
    for name, text in {**read, "coordination": flat(PLAYBOOK)}.items():
        assert not [said for said in undone if said in text], name
    workflow = read[".nstack/handbook/05-workflow.md"]
    assert "| `review_budget_lines` |" in workflow and "| `review_budget_files` |" in workflow
    assert "a larger window is no reason to raise it" in workflow
    for name, text in {**read, "coordination": flat(PLAYBOOK)}.items():
        assert "4 by default" not in text and "~400" not in text and "400 lines / 15" not in text, f"{name} copies a setting's value"
