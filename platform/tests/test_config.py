"""#529: the project's settings — a default each, the decider's to change with one command.

The review budget was set by environment only: CI's workflow and every workstation that attests had
to be kept in agreement by hand. It is now two answers of the project, read alike wherever pr-scope
runs, and `nstack config` lists, reads and changes every setting the decider owns — on a branch, for
a pull request a human approves, the files written from the answer following it.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import yaml

from napkinstack import config, project

ROOT = Path(__file__).resolve().parents[2]
IDENTITY = {"GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}


@pytest.fixture(autouse=True)
def _identity(monkeypatch):
    for name, value in IDENTITY.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("NSTACK_AGENT", raising=False)
    for name in ("MAX_LINES", "MAX_FILES"):
        monkeypatch.delenv(name, raising=False)


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout.strip()


def test_the_engine_s_settings_are_copier_s_questions():
    """One list in two places — the engine's table and copier.yml — held the same: a setting the engine
    offers that Copier does not ask would be rendered away; a default that differs would lie."""
    questions = yaml.safe_load((ROOT / "copier.yml").read_text(encoding="utf-8"))
    types = {str: "str", int: "int", bool: "bool"}
    for name, setting in config.SETTINGS.items():
        question = questions[name]
        assert question["type"] == types[setting.kind], name
        assert tuple(question.get("choices", ())) == setting.choices, name
        if "{{" not in str(question["default"]):
            assert question["default"] == setting.default({"forge": "github"}), name
    assert config.SETTINGS["checks"].default({"forge": "github"}) == "forge"
    assert config.SETTINGS["checks"].default({"forge": "gitlab"}) == "attested"
    asked = {name for name in questions if not name.startswith("_")}
    assert asked == set(config.SETTINGS) | set(config.AT_INIT), "a question neither listed nor changeable"


def _scoped(tmp_path: Path, answers: str, lines: int) -> Path:
    root = tmp_path / "p"
    root.mkdir()
    _git(root, "init", "-q", "--initial-branch=main")
    (root / ".copier-answers.yml").write_text(answers, encoding="utf-8")
    (root / "modules/a").mkdir(parents=True)
    (root / "modules/a/x.txt").write_text("0\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    (root / "modules/a/x.txt").write_text("".join(f"{n}\n" for n in range(lines)), encoding="utf-8")
    _git(root, "commit", "-qam", "change")
    return root


@pytest.mark.parametrize(("answers", "env", "said"), [
    ("_commit: v0.34.9\n", {}, "/400 lines, 1/15 files (review_budget_lines, by default; review_budget_files, by default)"),
    ("_commit: v0.34.9\nreview_budget_lines: 800\n", {}, "/800 lines, 1/15 files (review_budget_lines in .copier-answers.yml"),
    ("_commit: v0.34.9\nreview_budget_lines: 800\n", {"MAX_LINES": "5"}, "/5 lines, 1/15 files (MAX_LINES in the environment"),
])
def test_pr_scope_reads_the_project_s_budget_the_environment_first(tmp_path, monkeypatch, capsys, answers, env, said):
    from napkinstack.fitness import pr_scope

    root = _scoped(tmp_path, answers, 3)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    pr_scope.run(root, "HEAD~1")
    assert said in capsys.readouterr().out


def test_a_repository_with_no_remote_is_measured_against_its_own_main(tmp_path, capsys):
    """D358 (#696): with no forge there is no remote, and `origin/main` was the default: every command reading a
    base failed, its Action the CI's fetch depth."""
    from napkinstack import base_ref, cli, compat
    from napkinstack.fitness import pr_scope

    root = _scoped(tmp_path, "_commit: v0.34.9\n", 3)
    assert base_ref.default(root) == "main"
    for run in (lambda: pr_scope.run(root, "origin/main"), lambda: compat.run(root, None, "origin/main")):
        assert run() == 1
        out = capsys.readouterr().out
        assert "this repository has no remote: pass its own default branch, --base main" in out, out
        assert "fetch-depth" not in out, out
    cli.main(["pr-scope", "--root", str(root)])
    assert "base 'origin/main' not found" not in capsys.readouterr().out
    _git(root, "remote", "add", "origin", str(tmp_path / "elsewhere"))
    assert base_ref.default(root) == "origin/main"
    assert pr_scope.run(root, "origin/main") == 1 and "fetch-depth: 0" in capsys.readouterr().out


def test_an_answer_that_is_no_budget_is_refused_naming_its_source(tmp_path, capsys):
    from napkinstack.fitness import pr_scope

    root = _scoped(tmp_path, "_commit: v0.34.9\nreview_budget_files: 0\n", 3)
    assert pr_scope.run(root, "HEAD~1") == 1
    out = capsys.readouterr().out
    assert "review_budget_files in .copier-answers.yml at HEAD~1: '0' is not a whole number above 0" in out, out
    assert "nstack config review_budget_files" in out


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    """A project made from the working tree, committed: config renders it again at its own version."""
    import shutil

    os.environ.update(IDENTITY)
    source = tmp_path_factory.mktemp("source") / "napkinstack"
    subprocess.run(["git", "clone", "-q", str(ROOT), str(source)], check=True)
    listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT, check=True,
                            capture_output=True, text=True).stdout.split("\0")
    for name in filter(None, listed):
        if (ROOT / name).is_file():
            (source / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, source / name)
        elif (source / name).is_file():
            (source / name).unlink()
    subprocess.run(["git", "add", "-A"], cwd=source, check=True)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "the working tree"], cwd=source, check=True)
    return source


def _project(tmp_path: Path, source: Path) -> Path:
    root = tmp_path / "demo"
    answers = {"project_name": "Demo", "owner_team": "acme/platform", "forge": "github", "github_repo": "acme/demo"}
    assert project.init(root, answers, str(source), "HEAD") == 0
    return root


def test_config_lists_every_setting_with_its_value_and_source(tmp_path, made, capsys):
    root = _project(tmp_path, made)
    capsys.readouterr()
    assert config.run(root) == 0
    out = capsys.readouterr().out
    for name in config.SETTINGS:
        assert name in out, name
    assert "review_budget_lines    400" not in out or "(default)" in out
    assert "github_repo" in out and "nstack update --forge" in out
    assert config.run(root, "approval") == 0 and "approval: human" in capsys.readouterr().out


def test_a_change_is_laid_on_a_branch_with_the_files_it_writes(tmp_path, made, capsys):
    root = _project(tmp_path, made)
    owners = (root / ".github/CODEOWNERS").read_text(encoding="utf-8")
    capsys.readouterr()
    assert config.run(root, "approval", "agent", session="s-9") == 0, capsys.readouterr().out
    out = capsys.readouterr().out
    assert _git(root, "branch", "--show-current") == "nstack/config-approval"
    assert not _git(root, "status", "--porcelain"), "the change is committed on its branch"
    assert yaml.safe_load((root / ".copier-answers.yml").read_text(encoding="utf-8"))["approval"] == "agent"
    assert (root / ".github/CODEOWNERS").read_text(encoding="utf-8") != owners, "the code owners file follows"
    assert _git(root, "log", "-1", "--format=%(trailers:key=Agent-Session,valueonly)") == "s-9"
    assert "approval human -> agent" in out and "a pull request a human approves" in out
    _git(root, "switch", "-q", "main")
    assert config.run(root, "review_budget_lines", "800") == 0
    assert yaml.safe_load((root / ".copier-answers.yml").read_text(encoding="utf-8"))["review_budget_lines"] == 800


@pytest.mark.parametrize(("name", "value", "said"), [
    ("review_budget_lines", "lots", "give a whole number above 0"),
    ("review_budget_lines", "0", "give a whole number above 0"),
    ("review_budget_lines", "²", "give a whole number above 0"),  # D289: a digit to isdigit(), not to int()
    ("hold_days", "٣", "give a whole number above 0"),
    ("approval", "robots", "give human or agent"),
    ("agent_sockets", "maybe", "give true or false"),
    ("forge", "gitlab", "nstack update --forge"),
    ("colour", "blue", "no such setting"),
])
def test_a_value_or_a_setting_it_does_not_take_is_refused_before_anything_is_written(tmp_path, capsys, name, value, said):
    root = tmp_path / "p"
    root.mkdir()
    (root / ".copier-answers.yml").write_text("_commit: v0.34.9\nforge: github\n", encoding="utf-8")
    assert config.run(root, name, value) == 1
    assert said in capsys.readouterr().out


def test_an_agent_s_change_names_its_session(tmp_path, monkeypatch, capsys):
    root = tmp_path / "p"
    root.mkdir()
    (root / ".copier-answers.yml").write_text("_commit: v0.34.9\nforge: github\n", encoding="utf-8")
    monkeypatch.setenv("NSTACK_AGENT", "scout")
    assert config.run(root, "hold_days", "10") == 1
    assert "--session <this session>" in capsys.readouterr().out


# --- what a fresh verifier found: every guard of a change, and the values it writes ----------------

def _branches(root: Path) -> list[str]:
    return [line.strip("* ").strip() for line in _git(root, "branch").splitlines()]


@pytest.mark.parametrize(("said", "written"), [("true", True), ("false", None), ("yes", True)])
def test_a_bool_is_written_as_yaml_s_bool(tmp_path, made, said, written):
    root = _project(tmp_path, made)
    code = config.run(root, "agent_sockets", said)
    answers = yaml.safe_load((root / ".copier-answers.yml").read_text(encoding="utf-8"))
    if written is None:  # false is the default, already written at init: nothing to change, no branch
        assert code == 0 and _branches(root) == ["main"] and answers["agent_sockets"] is False
    else:
        assert code == 0 and answers["agent_sockets"] is True


def test_an_agent_with_its_session_changes_a_setting(tmp_path, made, monkeypatch):
    root = _project(tmp_path, made)
    monkeypatch.setenv("NSTACK_AGENT", "scout")
    assert config.run(root, "hold_days", "10", session="s-1") == 0
    assert _git(root, "log", "-1", "--format=%(trailers:key=Agent-Session,valueonly)") == "s-1"


def test_a_version_that_does_not_ask_the_setting_is_refused_leaving_the_tree_as_it_was(tmp_path, capsys):
    root = tmp_path / "old"
    answers = {"project_name": "Demo", "owner_team": "acme/platform", "forge": "github", "github_repo": "acme/demo"}
    assert project.init(root, answers, str(ROOT), "v0.34.9") == 0
    head = _git(root, "rev-parse", "HEAD")
    capsys.readouterr()
    assert config.run(root, "review_budget_lines", "800") == 1
    assert "does not know the setting review_budget_lines" in capsys.readouterr().out
    assert _git(root, "rev-parse", "HEAD") == head and not _git(root, "status", "--porcelain", "--ignored")
    assert _branches(root) == ["main"]


@pytest.mark.parametrize("held", ["branch", "dirty", "elsewhere", "forge by hand"])
def test_a_change_is_refused_where_it_would_carry_or_lose_something(tmp_path, made, capsys, held):
    root = _project(tmp_path, made)
    said_too = ""
    if held == "branch":
        _git(root, "branch", "nstack/config-hold-days")
        said = "Branch nstack/config-hold-days already exists"
    elif held == "dirty":
        (root / "README.md").write_text("changed\n", encoding="utf-8")
        said = "Working tree modified"
    elif held == "elsewhere":
        _git(root, "switch", "-q", "-c", "feature")
        said = "feature is checked out, not main"  # D313: and the command makes its own branch
        said_too = "nstack config makes its own branch: make none before"
    else:
        answers = root / ".copier-answers.yml"
        answers.write_text(answers.read_text(encoding="utf-8").replace("forge: github", "forge: gitlab"), encoding="utf-8")
        _git(root, "commit", "-qam", "by hand")
        said = "the answer was changed by hand"
    capsys.readouterr()
    assert config.run(root, "hold_days", "10") == 1
    out = capsys.readouterr().out
    assert said in out and said_too in out, out
    assert "nstack/config-hold-days" not in _branches(root) or held == "branch"


def test_a_conflict_is_laid_out_never_committed(tmp_path, made, capsys):
    root = _project(tmp_path, made)
    owners = root / ".github/CODEOWNERS"
    lines = owners.read_text(encoding="utf-8").splitlines()
    default = next(i for i, line in enumerate(lines) if line.startswith("*"))
    lines[default] = "*  @acme/platform @acme/leads"
    owners.write_text("\n".join(lines) + "\n", encoding="utf-8")
    _git(root, "commit", "-qam", "the project's own default owners")
    head = _git(root, "rev-parse", "HEAD")
    capsys.readouterr()
    assert config.run(root, "approval", "agent", session="s-2") == 1
    out = capsys.readouterr().out
    assert ".github/CODEOWNERS" in out and "<<<<<<<" in owners.read_text(encoding="utf-8")
    assert '--trailer "Agent-Session: s-2"' in out, "the Action keeps the agent's session"
    assert _git(root, "rev-parse", "HEAD") == head, "nothing committed"


def test_checks_forge_is_refused_where_no_ci_is_shipped(tmp_path, capsys):
    root = tmp_path / "p"
    root.mkdir()
    (root / ".copier-answers.yml").write_text("_commit: v0.34.9\nforge: gitlab\nchecks: attested\n", encoding="utf-8")
    assert config.run(root, "checks", "forge") == 1
    assert "no CI is shipped off GitHub" in capsys.readouterr().out


def test_an_unreadable_answers_file_is_said_never_a_traceback(tmp_path, capsys):
    from napkinstack.fitness import pr_scope

    root = _scoped(tmp_path, "_commit: v0.34.9\nforge: [unclosed\n", 3)
    assert pr_scope.run(root, "HEAD~1") == 0
    out = capsys.readouterr().out
    assert "cannot be read" in out and "at HEAD~1: the defaults measure this change" in out, out
    assert out.count("WARNING [pr-scope]") == 1 and "/400 lines, 1/15 files" in out
    assert config.run(root) == 1 and "fix the file's YAML" in capsys.readouterr().out


def test_a_setting_written_as_text_is_said(tmp_path, capsys):
    root = tmp_path / "p"
    root.mkdir()
    (root / ".copier-answers.yml").write_text('_commit: v0.34.9\nforge: github\nagent_sockets: "true"\n', encoding="utf-8")
    assert config.run(root, "agent_sockets") == 0
    assert "NOT a bool" in capsys.readouterr().out


# --- D289: what an independent review of v0.34.10 found ----------------------------------------

def test_a_pull_request_never_sets_the_budget_it_is_measured_by(tmp_path, capsys):
    """The answers are read at the base: a change that raises its own budget is measured by the old one."""
    from napkinstack.fitness import pr_scope

    root = _scoped(tmp_path, "_commit: v0.34.9\nreview_budget_lines: 2\n", 2)
    (root / ".copier-answers.yml").write_text("_commit: v0.34.9\nreview_budget_lines: 1000\n", encoding="utf-8")
    (root / "modules/a/x.txt").write_text("".join(f"{n}\n" for n in range(9)), encoding="utf-8")
    _git(root, "commit", "-qam", "a large change that raises its own budget")
    pr_scope.run(root, "HEAD~2")
    out = capsys.readouterr().out
    assert "/2 lines" in out and "review_budget_lines in .copier-answers.yml at HEAD~2" in out, out
    assert "WARNING [P2] Over the review budget" in out


def test_the_pull_request_that_fixes_an_unreadable_file_is_measured_not_refused(tmp_path, capsys):
    """The base's file cannot be read: refusing would refuse its own fix too."""
    from napkinstack.fitness import pr_scope

    root = _scoped(tmp_path, "_commit: v0.34.9\nreview_budget_lines: [\n", 2)
    (root / ".copier-answers.yml").write_text("_commit: v0.34.9\nreview_budget_lines: 600\n", encoding="utf-8")
    _git(root, "commit", "-qam", "the fix")
    assert pr_scope.run(root, "HEAD~1") == 0
    assert "the defaults measure this change" in capsys.readouterr().out


def test_a_base_without_the_answers_file_reads_the_defaults(tmp_path, capsys):
    from napkinstack.fitness import pr_scope

    root = _scoped(tmp_path, "_commit: v0.34.9\n", 3)
    _git(root, "rm", "-q", ".copier-answers.yml")
    _git(root, "commit", "-qm", "no answers")
    (root / "modules/a/x.txt").write_text("1\n", encoding="utf-8")
    _git(root, "commit", "-qam", "change")
    pr_scope.run(root, "HEAD~1")
    assert "/400 lines, 1/15 files (review_budget_lines, by default" in capsys.readouterr().out


@pytest.mark.parametrize("said", ["²", "-3", "1.5", " 7"])
def test_a_budget_int_refuses_is_said_never_a_traceback(tmp_path, monkeypatch, capsys, said):
    from napkinstack.fitness import pr_scope

    root = _scoped(tmp_path, f"_commit: v0.34.9\nreview_budget_lines: '{said}'\n", 3)
    assert pr_scope.run(root, "HEAD~1") == 1 and "is not a whole number above 0" in capsys.readouterr().out
    monkeypatch.setenv("MAX_LINES", said)
    assert pr_scope.run(root, "HEAD~1") == 1 and "MAX_LINES in the environment" in capsys.readouterr().out


def test_a_value_of_the_wrong_type_is_changed_not_called_already_set(tmp_path, made, capsys):
    """1 == True in Python, and the engine reads agent_sockets with `is True`: `1` keeps the sandbox closed."""
    root = _project(tmp_path, made)
    answers = root / ".copier-answers.yml"
    answers.write_text(answers.read_text(encoding="utf-8").replace("agent_sockets: false", "agent_sockets: 1"),
                       encoding="utf-8")
    _git(root, "commit", "-qam", "by hand")
    capsys.readouterr()
    assert config.run(root, "agent_sockets") == 0 and "NOT a bool (int in the file)" in capsys.readouterr().out
    assert config.run(root, "agent_sockets", "true") == 0
    out = capsys.readouterr().out
    assert "already" not in out, out
    assert yaml.safe_load(answers.read_text(encoding="utf-8"))["agent_sockets"] is True


def test_an_answer_already_refused_is_named_and_the_tree_left_as_it_was(tmp_path, made, capsys):
    """`checks: forge` written by hand on GitLab: changing `approval` is refused by copier.yml's validator
    on `checks`, and the refusal says so, not that `approval`'s value is wrong."""
    root = tmp_path / "g"
    answers = {"project_name": "Demo", "owner_team": "acme/platform", "forge": "gitlab", "repository": "acme/demo"}
    assert project.init(root, answers, str(made), "HEAD") == 0
    file = root / ".copier-answers.yml"
    file.write_text(file.read_text(encoding="utf-8").replace("checks: attested", "checks: forge"), encoding="utf-8")
    _git(root, "commit", "-qam", "by hand")
    head = _git(root, "rev-parse", "HEAD")
    capsys.readouterr()
    assert config.run(root, "approval", "agent") == 1
    out = capsys.readouterr().out
    assert "The answer refused is checks" in out and "nstack config checks" in out, out
    assert _git(root, "rev-parse", "HEAD") == head and not _git(root, "status", "--porcelain")


def test_a_render_that_stops_half_way_leaves_nothing_behind(tmp_path, made, monkeypatch, capsys):
    root = _project(tmp_path, made)
    head = _git(root, "rev-parse", "HEAD")

    def stops(**kwargs):
        (kwargs["dst_path"] / "README.md").write_text("half\n", encoding="utf-8")
        (kwargs["dst_path"] / "new.txt").write_text("half\n", encoding="utf-8")
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(project, "_merge", stops)
    assert config.run(root, "hold_days", "10") == 1
    assert "No space left on device" in capsys.readouterr().out
    assert _git(root, "rev-parse", "HEAD") == head and not _git(root, "status", "--porcelain")


@pytest.mark.parametrize("forge", [[], ["--forge", "gitlab", "--repository", "acme/demo"]])
def test_an_agent_s_update_without_its_session_is_refused_before_anything_is_written(tmp_path, monkeypatch,
                                                                                    capsys, forge):
    """#533: the commit would carry no Agent-Session, and pr-check's T2 refuses it."""
    from napkinstack import cli

    root = tmp_path / "p"
    root.mkdir()
    (root / ".copier-answers.yml").write_text("_commit: v0.34.9\nforge: github\n", encoding="utf-8")
    called = []
    monkeypatch.setattr(project, "update", lambda *a, **k: called.append(a) or 0)
    monkeypatch.setattr(project, "change_forge", lambda *a, **k: called.append(a) or 0)
    monkeypatch.setenv("NSTACK_AGENT", "scout")
    assert cli.main(["update", "--root", str(root), *forge]) == 1
    assert "--session <this session>" in capsys.readouterr().out and not called
    assert cli.main(["update", "--root", str(root), "--session", "s-1", *forge]) == 0 and len(called) == 1
    monkeypatch.delenv("NSTACK_AGENT")
    assert cli.main(["update", "--root", str(root), *forge]) == 0 and len(called) == 2, "a person's run is unchanged"


def test_the_agents_answer_writes_its_adapters_and_skills_and_withdrawing_it_removes_them(tmp_path, made, capsys):
    """ADR-0014: init with gemini-cli writes the Gemini adapter and only .agents/skills/; config agents ""
    renders the project again — the adapter goes (measured: Copier removes a file its answer now excludes)
    and both skills folders are written, in the branch's one commit."""
    root = tmp_path / "demo"
    answers = {"project_name": "Demo", "owner_team": "acme/platform", "forge": "github", "github_repo": "acme/demo",
               "agents": "Gemini-CLI, codex"}
    assert project.init(root, answers, str(made), "HEAD") == 0
    assert yaml.safe_load((root / ".copier-answers.yml").read_text(encoding="utf-8"))["agents"] == "gemini-cli, codex"
    assert "AGENTS.md" in (root / ".gemini/settings.json").read_text(encoding="utf-8")
    assert not (root / ".aider.conf.yml").exists() and not (root / ".claude/skills").exists()
    assert any((root / ".agents/skills").glob("*/SKILL.md"))
    capsys.readouterr()
    assert config.run(root, "agents", "", session="s-9") == 0, capsys.readouterr().out
    assert not (root / ".gemini/settings.json").exists()
    assert any((root / ".claude/skills").glob("*/SKILL.md")) and any((root / ".agents/skills").glob("*/SKILL.md"))
    assert not _git(root, "status", "--porcelain"), "everything in the branch's commit"
    from napkinstack import skills

    assert skills.run(root, check_only=True) == 0


def test_a_project_that_never_answered_agents_gets_no_adapter(tmp_path, made):
    root = _project(tmp_path, made)
    assert not (root / ".gemini").exists() and not (root / ".aider.conf.yml").exists()
    assert yaml.safe_load((root / ".copier-answers.yml").read_text(encoding="utf-8"))["agents"] == ""


def test_a_setting_commits_the_skills_an_agent_s_sparse_clone_leaves_out(tmp_path, made, capsys):
    """#734: in an agent's clone .claude/skills/ is outside the sparse checkout. config agents committed
    with `git add --all`, which skipped what it regenerated: now the regenerated skills are committed,
    then left out of the working tree again; a withdrawal is committed too."""
    root = tmp_path / "demo"
    answers = {"project_name": "Demo", "owner_team": "acme/platform", "forge": "github", "github_repo": "acme/demo",
               "agents": "claude-code, codex"}
    assert project.init(root, answers, str(made), "HEAD") == 0
    assert _git(root, "ls-files", ".claude/skills"), "committed by init"
    subprocess.run(["git", "sparse-checkout", "set", "--no-cone", "/*", "!/.claude/skills/"], cwd=root, check=True)
    assert not (root / ".claude/skills").exists()
    capsys.readouterr()
    assert config.run(root, "agents", "codex", session="s-9") == 0, capsys.readouterr().out
    assert not _git(root, "ls-files", ".claude/skills"), "the skills no declared tool reads leave the commit"
    assert not _git(root, "status", "--porcelain")
    _git(root, "switch", "-q", "main")
    _git(root, "merge", "-q", "--ff-only", "nstack/config-agents")
    _git(root, "branch", "-q", "-d", "nstack/config-agents")
    capsys.readouterr()
    assert config.run(root, "agents", "", session="s-9") == 0, capsys.readouterr().out
    assert _git(root, "ls-files", ".claude/skills"), "regenerated and committed"
    assert not _git(root, "status", "--porcelain")
    assert not (root / ".claude/skills").exists(), "left out of the working tree again"


def test_a_failed_reapply_is_said_with_its_command(tmp_path, monkeypatch, capsys):
    """#734: committed, but the skills left in the working tree would be masked as deleted by the agent's
    sandbox: a reapply that fails is a WARNING naming the command, never silence."""
    real = project._git

    def failing(root, *args, **options):
        if args[:2] == ("sparse-checkout", "reapply"):
            return subprocess.CompletedProcess(args, 1, "", "error: file held open")
        return real(root, *args, **options)

    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=tmp_path, check=True)
    for key, value in (("user.name", "P"), ("user.email", "p@example.com"), ("core.sparseCheckout", "true")):
        _git(tmp_path, "config", key, value)
    (tmp_path / "a.txt").write_text("a\n", encoding="utf-8")
    monkeypatch.setattr(project, "_git", failing)
    assert project._commit_update(tmp_path, "m") is None
    out = capsys.readouterr().out
    assert "WARNING" in out and "file held open" in out and "git sparse-checkout reapply" in out, out
