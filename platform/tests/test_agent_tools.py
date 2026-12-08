"""ADR-0014 (PDR-0028): the team declares the agent tools it uses; an adapter is written only for a
declared tool that does not read AGENTS.md by default, skills go only where a declared tool reads
them, and doctor's L11 checks each way in. While the answer is empty, nothing changes."""

from __future__ import annotations

from pathlib import Path

import jinja2
import pytest
import yaml

from napkinstack import agents, config, doctor, skills

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(("said", "names"), [
    ("", []),
    ("  ", []),
    ("Claude-Code, codex", ["claude-code", "codex"]),
    ("codex,codex , CLAUDE-CODE,,", ["codex", "claude-code"]),
    ("my-own-tool", ["my-own-tool"]),
])
def test_the_answer_is_read_lower_case_trimmed_once_each_in_the_order_given(said, names):
    assert agents.normalise(said) == names
    assert agents.shown(said) == ", ".join(names)


def test_the_known_tools_are_held_once_and_two_need_an_adapter():
    assert set(agents.TOOLS) == {"claude-code", "codex", "cursor", "copilot", "windsurf", "cline", "kiro", "junie",
                                 "antigravity", "gemini-cli", "aider"}
    assert {name for name, tool in agents.TOOLS.items() if tool.adapter} == {"gemini-cli", "aider"}


@pytest.mark.parametrize(("said", "excluded"), [
    ("", {"/.gemini", "/.aider.conf.yml"}),
    ("claude-code, codex", {"/.gemini", "/.aider.conf.yml"}),
    (" Gemini-CLI ,codex", {"/.aider.conf.yml"}),
    ("aider", {"/.gemini"}),
    ("gemini-cli, aider", set()),
    ("gemini-clix", {"/.gemini", "/.aider.conf.yml"}),
])
def test_copier_reads_the_answer_as_the_engine_does(said, excluded):
    """The adapters are left out by copier.yml's _exclude, which Jinja reads: the same names as the engine."""
    questions = yaml.safe_load((ROOT / "copier.yml").read_text(encoding="utf-8"))
    rendered = {jinja2.Environment().from_string(rule).render(agents=said, forge="github")
                for rule in questions["_exclude"] if "agents" in rule}
    adapters = {"/" + tool.adapter.split("/")[0] for tool in agents.TOOLS.values() if tool.adapter}
    assert rendered - {""} == excluded
    assert adapters == {"/.gemini", "/.aider.conf.yml"}
    for name in agents.normalise(said):
        if name in agents.TOOLS and agents.TOOLS[name].adapter:
            assert "/" + agents.TOOLS[name].adapter.split("/")[0] not in rendered


def test_the_adapters_in_the_skeleton_name_agents_md():
    for tool in agents.TOOLS.values():
        if tool.adapter:
            assert "AGENTS.md" in (ROOT / "skeleton" / tool.adapter).read_text(encoding="utf-8"), tool.adapter


@pytest.mark.parametrize(("said", "folders"), [
    ("", {".claude/skills", ".agents/skills"}),
    ("claude-code", {".claude/skills"}),
    ("codex", {".agents/skills"}),
    ("my-own-tool", {".agents/skills"}),
    ("claude-code, cursor", {".claude/skills", ".agents/skills"}),
])
def test_skills_go_to_the_folders_the_declared_tools_read(said, folders):
    assert {folder.as_posix() for folder in agents.folders(agents.normalise(said))} == folders


def test_agents_is_a_setting_free_text_normalised():
    assert config.SETTINGS["agents"].default({}) == ""
    assert config._parse("agents", " Codex ,claude-code") == ("codex, claude-code", None)
    assert config._parse("agents", "") == ("", None)


def _skilled(root: Path, said: str | None) -> None:
    playbooks = root / ".nstack" / "playbooks"
    playbooks.mkdir(parents=True)
    (playbooks / "kept.md").write_text("# Kept\n\nDo this.\n", encoding="utf-8")
    (root / ".nstack" / "skills.yaml").write_text(
        "skills:\n  kept:\n    source: .nstack/playbooks/kept.md\n    description: Use when keeping.\n", encoding="utf-8")
    if said is not None:
        (root / ".copier-answers.yml").write_text(f"_commit: v0.35.13\nagents: '{said}'\n", encoding="utf-8")


def test_skills_are_written_only_where_a_declared_tool_reads_them(tmp_path, capsys):
    from napkinstack import skills

    _skilled(tmp_path, "codex")
    assert skills.run(tmp_path) == 0
    assert (tmp_path / ".agents/skills/kept/SKILL.md").is_file()
    assert not (tmp_path / ".claude/skills").exists()
    assert skills.run(tmp_path, check_only=True) == 0


def test_a_folder_no_declared_tool_reads_loses_the_generated_skills_only(tmp_path, capsys):
    _skilled(tmp_path, None)
    assert skills.run(tmp_path) == 0
    mine = tmp_path / ".claude/skills/mine"
    mine.mkdir()
    (mine / "SKILL.md").write_text("---\nname: mine\n---\n\nWritten by a person.\n", encoding="utf-8")
    (tmp_path / ".copier-answers.yml").write_text("agents: codex\n", encoding="utf-8")
    capsys.readouterr()
    assert skills.run(tmp_path, check_only=True) == 1
    out = capsys.readouterr().out
    assert "[S3] skill 'kept' in .claude/skills/, which no declared tool reads (agents: codex)" in out, out
    assert skills.run(tmp_path) == 0
    assert not (tmp_path / ".claude/skills/kept").exists() and (mine / "SKILL.md").is_file()
    assert (tmp_path / ".agents/skills/kept/SKILL.md").is_file()
    assert skills.run(tmp_path, check_only=True) == 0


def _l11(root: Path, said: str) -> tuple[str, str]:
    return doctor._agent_tools(root, {"agents": said})


def test_l11_an_empty_answer_with_no_claude_file_is_compliant(tmp_path):
    assert _l11(tmp_path, "") == (doctor.OK, "")


def test_l11_a_declared_tool_without_its_adapter_is_a_gap(tmp_path):
    status, detail = _l11(tmp_path, "codex, gemini-cli")
    assert status == doctor.GAP and ".gemini/settings.json" in detail and "nstack update" in detail, detail
    (tmp_path / ".gemini").mkdir()
    (tmp_path / ".gemini/settings.json").write_text('{"context": {"fileName": ["GEMINI.md"]}}\n', encoding="utf-8")
    status, detail = _l11(tmp_path, "codex, gemini-cli")
    assert status == doctor.GAP and "does not name AGENTS.md" in detail, detail
    (tmp_path / ".gemini/settings.json").write_text('{"context": {"fileName": ["AGENTS.md", "GEMINI.md"]}}\n',
                                                    encoding="utf-8")
    assert _l11(tmp_path, "codex, gemini-cli") == (doctor.OK, "")


@pytest.mark.parametrize("where", ["CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md", "modules/billing/CLAUDE.md"])
def test_l11_a_claude_file_without_the_import_is_a_gap_whatever_the_answer(tmp_path, where):
    path = tmp_path / where
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# Notes\n\nUse tabs.\n", encoding="utf-8")
    status, detail = _l11(tmp_path, "")
    assert status == doctor.GAP and where in detail and "@AGENTS.md" in detail, detail
    path.write_text("@AGENTS.md\n\nUse tabs.\n", encoding="utf-8")
    assert _l11(tmp_path, "")[0] == doctor.OK


def test_l11_an_unknown_tool_and_a_stale_adapter_are_said_never_a_gap(tmp_path):
    (tmp_path / ".aider.conf.yml").write_text("read: [AGENTS.md]\n", encoding="utf-8")
    status, detail = _l11(tmp_path, "my-own-tool")
    assert status == doctor.OK
    assert "my-own-tool" in detail and "no adapter is known" in detail, detail
    assert ".aider.conf.yml" in detail and "aider is not declared" in detail and "can go" in detail, detail
    assert _l11(tmp_path, "")[1] == "", "an empty answer asserts nothing: the team's own files are theirs"


def test_a_protected_folder_no_declared_tool_reads_is_said_never_a_traceback(tmp_path, capsys):
    """The sandbox write-protects .claude/skills/ (D261): withdrawing from it is refused like writing to it."""
    import os

    _skilled(tmp_path, None)
    assert skills.run(tmp_path) == 0
    (tmp_path / ".copier-answers.yml").write_text("agents: codex\n", encoding="utf-8")
    protected = [tmp_path / ".claude/skills", tmp_path / ".claude/skills/kept"]
    for folder in protected:
        os.chmod(folder, 0o555)
    try:
        capsys.readouterr()
        assert skills.run(tmp_path) == 0
        out = capsys.readouterr().out
        assert "WARNING: .claude/skills/ could not be written" in out, out
    finally:
        for folder in protected:
            os.chmod(folder, 0o755)


def test_s3_names_a_declared_tool_s_folder_left_without_skills(tmp_path, capsys):
    _skilled(tmp_path, "codex")
    assert skills.run(tmp_path) == 0
    (tmp_path / ".copier-answers.yml").write_text("agents: 'claude-code, codex'\n", encoding="utf-8")
    capsys.readouterr()
    assert skills.run(tmp_path, check_only=True) == 1
    assert "[S3] skill 'kept' missing from .claude/skills/" in capsys.readouterr().out


def test_l11_accepts_the_relative_import(tmp_path):
    (tmp_path / "CLAUDE.md").write_text("@./AGENTS.md\n", encoding="utf-8")
    assert _l11(tmp_path, "")[0] == doctor.OK


def test_an_answer_typed_at_copier_s_prompt_is_written_as_the_engine_reads_it(tmp_path):
    from napkinstack import project

    (tmp_path / ".copier-answers.yml").write_text("_commit: v1\nagents: ' Gemini-CLI ,Codex'\nforge: github\n",
                                                  encoding="utf-8")
    project._normalise_agents(tmp_path)
    assert yaml.safe_load((tmp_path / ".copier-answers.yml").read_text(encoding="utf-8")) == {
        "_commit": "v1", "agents": "gemini-cli, codex", "forge": "github"}


@pytest.mark.parametrize("written", [None, ["codex"], 42])
def test_l11_an_answer_that_is_no_list_of_names_is_a_gap(tmp_path, written):
    """N3: an `agents` written by hand as no string is read as nothing declared; L11 says so."""
    status, detail = doctor._agent_tools(tmp_path, {"agents": written})
    assert status == doctor.GAP and "not a comma-separated list" in detail and "nstack config agents" in detail, detail
    assert doctor._agent_tools(tmp_path, {})[0] == doctor.OK, "no answer at all: a project from before the question"


def test_withdrawing_an_answer_never_given_changes_nothing(tmp_path, capsys):
    """N6: `nstack config agents ""` on a project that never answered: the same as no answer, no branch."""
    (tmp_path / ".copier-answers.yml").write_text("_commit: v0.35.13\n", encoding="utf-8")
    assert config.run(tmp_path, "agents", "") == 0
    assert "agents is already" in capsys.readouterr().out
