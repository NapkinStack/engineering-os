"""Tooling review (PDR-0031 stage 2, D361): a project's tools are reviewed against its needs — the
product's at discovery and adoption, the agents' only against a measured cost —, replayed on events
the project already has; the decider decides, recorded; an agent never installs.
"""

import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKELETON = ROOT / "skeleton"
NSTACK = SKELETON / ".nstack"
PLAYBOOK = (NSTACK / "playbooks/tooling-review.md").read_text(encoding="utf-8")
KERNEL = (SKELETON / "AGENTS.md").read_text(encoding="utf-8")


def flat(text: str) -> str:
    return " ".join(text.split())


def test_the_kernel_holds_within_its_budget():
    """P4: adding the playbook's row removed a line elsewhere; the budget is the kernel's own word."""
    assert "**Budget: 250 lines.**" in KERNEL
    assert len(KERNEL.splitlines()) <= 250, len(KERNEL.splitlines())


def test_the_kernel_triggers_the_review():
    assert "| a tool the product or its agents need: proposing, reviewing or replacing one | `tooling-review.md` |" in KERNEL


def test_the_review_has_two_scopes_and_the_efficiency_one_needs_a_measured_cost():
    text = flat(PLAYBOOK)
    assert "**Product**" in text and "**Agent efficiency**" in text
    assert "Only against a cost the project measured" in text
    assert "With none, the review stops here and names the measurement to make" in text
    assert "The tool-free levers first" in text


def test_none_is_valid_and_the_agent_never_installs():
    text = flat(PLAYBOOK)
    assert '"None" is always a valid answer' in text
    assert "| None |" in PLAYBOOK, "the proposal's table holds a none row"
    assert "You never install, enable, configure or start a tool" in text


def test_the_review_searches_live_and_names_canonical_coordinates():
    text = flat(PLAYBOOK)
    assert "A live search, never recall" in text and "04-ai-context.md` §6" in text
    assert "canonical address and package coordinates" in text
    assert "measurements made by someone other than its vendor" in text
    assert "Popularity is not a criterion" in text


def test_a_structuring_tool_gets_a_record_with_a_dated_criterion_read_at_closure():
    text = flat(PLAYBOOK)
    assert "**structuring** tool" in text and "**dated success criterion**, `**YYYY-MM-DD**`" in text
    assert "(C10)" in text


def test_it_runs_at_discovery_adoption_and_on_events_never_on_a_timer():
    text = flat(PLAYBOOK)
    for event in ("At discovery", "At adoption", "a cycle's closure", "a new module", "a measured friction",
                  "success criterion reached or missed", "the decider's request"):
        assert event in text, event
    assert "Nothing runs on a timer" in text


def test_the_playbook_names_no_tool():
    """The tooling profile alone names tools (its replacement rule): the review names capabilities."""
    profile = (NSTACK / "tooling-profile.md").read_text(encoding="utf-8")
    cells = [row.split("|")[3] for row in profile.splitlines() if row.startswith("| ") and row.count("|") == 5]
    tools = {part.split()[0] for cell in cells
             for part in re.split(r"[,;—]| and ", re.sub(r"`[^`]*`|\([^)]*\)", "", cell)) if part.split()}
    tools -= {"Tool", "The", "Agent", "---"}
    assert {"uv", "gitleaks", "pre-commit", "Mermaid"} <= tools, tools
    prose = re.sub(r"```mermaid\n.*?```", "", PLAYBOOK, flags=re.S)
    named = {tool for tool in tools if re.search(rf"(?<![\w-]){re.escape(tool)}(?![\w-])", prose)}
    assert not named, f"tooling-review.md names {named}: only the tooling profile names a tool"


def test_discovery_proposes_the_product_tools_after_shape_before_the_challenge():
    discovery = (NSTACK / "playbooks/discovery.md").read_text(encoding="utf-8")
    shape, challenge = discovery.index("## 4. Shape"), discovery.index("## 5. Challenge")
    at = discovery.index("**The tools the product needs**")
    assert shape < at < challenge
    assert "tooling-review.md" in discovery[at:challenge]
    form = (NSTACK / "forms/discovery.md").read_text(encoding="utf-8")
    assert form.index("## 4. Shape") < form.index("**Product tools:**") < form.index("## 5. Challenge")


def test_adoption_records_the_agent_side_tools_already_run():
    adoption = (NSTACK / "playbooks/adoption.md").read_text(encoding="utf-8")
    interview = adoption[adoption.index("## 2. Interview"):adoption.index("## 3. Proposal")]
    assert "which agent-side tools the project already runs" in interview
    assert "tooling-review.md" in interview


def test_a_closure_offers_the_review():
    framing = (NSTACK / "playbooks/framing.md").read_text(encoding="utf-8")
    row = next(line for line in framing.splitlines() if line.startswith("| A cycle's **closure**"))
    assert "offer a **tooling review** (`tooling-review.md`)" in row and "the decider may decline it" in row


def test_a_skill_is_generated_from_the_playbook(tmp_path):
    from napkinstack import skills

    shutil.copytree(NSTACK, tmp_path / ".nstack")
    assert skills.run(tmp_path) == 0
    for folder in (".claude/skills", ".agents/skills"):
        text = (tmp_path / folder / "tooling-review/SKILL.md").read_text(encoding="utf-8")
        assert "name: tooling-review" in text and "never installed by an agent" in flat(text), text[:600]
    assert skills.run(tmp_path, check_only=True) == 0
