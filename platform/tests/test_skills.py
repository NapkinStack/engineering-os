import os

import pytest


def test_a_generated_skill_whose_playbook_is_gone_is_removed_never_a_person_s(tmp_path, capsys):
    """D220: a playbook an update removes left its skill loaded by the agent, said by no rule."""
    from napkinstack import skills

    playbooks = tmp_path / ".nstack" / "playbooks"
    playbooks.mkdir(parents=True)
    (playbooks / "kept.md").write_text("# Kept\n\nDo this.\n", encoding="utf-8")
    (tmp_path / ".nstack" / "skills.yaml").write_text(
        "skills:\n  kept:\n    source: .nstack/playbooks/kept.md\n    description: Use when keeping.\n", encoding="utf-8")
    gone = tmp_path / ".claude" / "skills" / "gone"
    gone.mkdir(parents=True)
    (gone / "SKILL.md").write_text("---\nname: gone\n---\n\n<!-- GENERATED from x by nstack skills - DO NOT EDIT.\n", encoding="utf-8")
    mine = tmp_path / ".claude" / "skills" / "mine"
    mine.mkdir()
    (mine / "SKILL.md").write_text("---\nname: mine\n---\n\nWritten by a person.\n", encoding="utf-8")
    assert skills.run(tmp_path) == 0
    assert not gone.exists() and (mine / "SKILL.md").is_file()
    assert "removed, their playbook gone: gone" in capsys.readouterr().out


def _project(root):
    playbooks = root / ".nstack" / "playbooks"
    playbooks.mkdir(parents=True)
    (playbooks / "kept.md").write_text("# Kept\n\nDo this.\n", encoding="utf-8")
    (root / ".nstack" / "skills.yaml").write_text(
        "skills:\n  kept:\n    source: .nstack/playbooks/kept.md\n    description: Use when keeping.\n", encoding="utf-8")


def test_the_skills_are_generated_for_every_agent_tool_the_same(tmp_path, capsys):
    """D245: Claude Code reads .claude/skills/; Codex and the Agent Skills tools read .agents/skills/.
    One playbook, one SKILL.md, in both."""
    from napkinstack import skills

    _project(tmp_path)
    assert skills.run(tmp_path) == 0
    claude = (tmp_path / ".claude/skills/kept/SKILL.md").read_text(encoding="utf-8")
    assert (tmp_path / ".agents/skills/kept/SKILL.md").read_text(encoding="utf-8") == claude
    out = capsys.readouterr().out
    assert ".claude/skills/" in out and ".agents/skills/" in out


def test_a_stale_skill_in_either_folder_fails_s3(tmp_path, capsys):
    from napkinstack import skills

    _project(tmp_path)
    assert skills.run(tmp_path) == 0
    (tmp_path / ".agents/skills/kept/SKILL.md").write_text("edited\n", encoding="utf-8")
    capsys.readouterr()
    assert skills.run(tmp_path, check_only=True) == 1
    assert "[S3] skill 'kept' out of sync with .nstack/playbooks/kept.md, in .agents/skills/" in capsys.readouterr().out


def test_s3_reads_only_the_folders_there_are(tmp_path, capsys):
    """A project that generated before D245 has .claude/skills/ alone: in sync, never failed for the other."""
    from napkinstack import skills

    _project(tmp_path)
    assert skills.run(tmp_path) == 0
    import shutil
    shutil.rmtree(tmp_path / ".agents")
    capsys.readouterr()
    assert skills.run(tmp_path, check_only=True) == 0, capsys.readouterr().out


def test_a_generated_skill_gone_is_removed_from_both_folders(tmp_path, capsys):
    from napkinstack import skills

    _project(tmp_path)
    for folder in (".claude", ".agents"):
        gone = tmp_path / folder / "skills" / "gone"
        gone.mkdir(parents=True)
        (gone / "SKILL.md").write_text("<!-- GENERATED from x by nstack skills - DO NOT EDIT.\n", encoding="utf-8")
    assert skills.run(tmp_path) == 0
    assert not (tmp_path / ".claude/skills/gone").exists() and not (tmp_path / ".agents/skills/gone").exists()


def test_a_skills_folder_git_ignores_is_said(tmp_path, capsys):
    """D252: the skills are committed; a .gitignore from before still leaving them out is said."""
    import subprocess

    from napkinstack import skills

    _project(tmp_path)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_text(".claude/skills/\n", encoding="utf-8")
    assert skills.run(tmp_path) == 0
    out = capsys.readouterr().out
    assert "WARNING: .claude/skills/ is ignored by git" in out and ".agents/skills/ is ignored" not in out, out
    (tmp_path / ".gitignore").write_text("", encoding="utf-8")
    assert skills.run(tmp_path) == 0
    assert "is ignored" not in capsys.readouterr().out


def test_an_update_regenerates_the_skills_where_the_project_declares_them(tmp_path):
    """D252: before the update's commit, so they travel in it; a project that never had them gets them."""
    from napkinstack import project

    _project(tmp_path)
    said = project._refresh_skills(tmp_path)
    assert said and "in the update's commit" in said, said
    assert (tmp_path / ".claude/skills/kept/SKILL.md").is_file() and (tmp_path / ".agents/skills/kept/SKILL.md").is_file()


def test_a_project_without_skills_is_not_given_any_by_an_update(tmp_path):
    from napkinstack import project

    assert project._refresh_skills(tmp_path) is None and not (tmp_path / ".claude").exists()


def test_the_review_budget_leaves_the_generated_skills_out():
    from napkinstack.fitness import pr_scope

    for path in (".claude/skills/tests/SKILL.md", ".agents/skills/tests/SKILL.md"):
        assert pr_scope.GENERATED.search(path), path
    assert not pr_scope.GENERATED.search(".claude/settings.json")
    assert not pr_scope.GENERATED.search("modules/billing/skills/x.py")


def test_the_skeleton_commits_the_skills_and_folds_them_in_review():
    from pathlib import Path

    root = Path(__file__).resolve().parents[2] / "skeleton"
    ignored = [line.strip() for line in (root / ".gitignore").read_text(encoding="utf-8").splitlines()
               if line.strip() and not line.startswith("#")]
    assert not any("skills" in line for line in ignored), ignored
    attributes = (root / ".gitattributes").read_text(encoding="utf-8")
    assert ".claude/skills/** linguist-generated=true" in attributes
    assert ".agents/skills/** linguist-generated=true" in attributes


def test_a_folder_holding_only_a_person_s_skills_is_not_read_by_s3(tmp_path, capsys):
    """D248: a project that keeps skills of its own in .agents/skills/, tracked, has that folder in a
    fresh clone with no generated skill in it: S3 does not ask for every playbook there."""
    from napkinstack import skills

    _project(tmp_path)
    mine = tmp_path / ".agents" / "skills" / "mine"
    mine.mkdir(parents=True)
    (mine / "SKILL.md").write_text("---\nname: mine\n---\n\nWritten by a person.\n", encoding="utf-8")
    assert skills.run(tmp_path, check_only=True) == 0, capsys.readouterr().out
    assert skills.run(tmp_path) == 0  # generated there too, beside the person's
    assert (mine / "SKILL.md").read_text(encoding="utf-8").endswith("Written by a person.\n")
    capsys.readouterr()
    assert skills.run(tmp_path, check_only=True) == 0, "generated there, and in sync"


def test_a_folder_with_a_generated_skill_of_no_playbook_is_read(tmp_path, capsys):
    """The banner alone marks the folder as nstack's: a skill left from a playbook gone, beside a person's."""
    from napkinstack import skills

    _project(tmp_path)
    for name, text in (("gone", "<!-- GENERATED from x by nstack skills - DO NOT EDIT.\n"), ("mine", "Mine.\n")):
        (tmp_path / ".agents/skills" / name).mkdir(parents=True)
        (tmp_path / ".agents/skills" / name / "SKILL.md").write_text(text, encoding="utf-8")
    assert skills.run(tmp_path, check_only=True) == 1
    assert "[S3] skill 'kept' missing from .agents/skills/" in capsys.readouterr().out


def test_an_update_says_a_skills_folder_its_commit_left_out(tmp_path):
    """A .gitignore that still names a folder: the update says so, never "in the update's commit"."""
    import subprocess

    from napkinstack import project

    _project(tmp_path)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_text(".claude/skills/\n.agents/skills/\n", encoding="utf-8")
    said = project._refresh_skills(tmp_path)
    assert said and "not all in the update's commit" in said and ".claude/skills/ is ignored by git" in said, said
    # The line is the project's own here: the update just ran and left it (rehearsal 2, 2026-12-11).
    assert "update does" not in said and "never one of the project's own" in said, said


def test_a_folder_the_sandbox_protects_is_said_and_the_other_written(tmp_path, capsys):
    """D261: inside an agent's Claude Code sandbox, .claude/skills/ cannot be written — an agent never
    rewrites its own instructions. The other folder is written, the protected one said, never a crash."""
    from napkinstack import skills

    _project(tmp_path)
    (tmp_path / ".claude").mkdir()
    os.mkfifo(tmp_path / ".claude" / "skills")  # stands in for the sandbox's placeholder: not a folder
    assert skills.run(tmp_path) == 0
    assert (tmp_path / ".agents/skills/kept/SKILL.md").is_file()
    out = capsys.readouterr().out
    assert "Skills generated in .agents/skills/: 1" in out
    assert "WARNING: .claude/skills/ could not be written" in out and "outside any sandbox" in out


@pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="POSIX permissions, not root")
def test_a_folder_no_sandbox_protects_still_fails_when_unwritable(tmp_path):
    """D261's neighbour: .agents/skills/ is no sandbox's; a write that fails there is a failure."""
    from napkinstack import skills

    _project(tmp_path)
    (tmp_path / ".agents").mkdir()
    (tmp_path / ".agents").chmod(0o500)
    try:
        with pytest.raises(PermissionError):
            skills.run(tmp_path)
    finally:
        (tmp_path / ".agents").chmod(0o755)


def test_an_update_commits_the_skills_an_agent_s_sparse_clone_leaves_out(tmp_path):
    """#734: in an agent's clone the skills are outside the sparse checkout; `git add --all` skipped them,
    and the update's commit held the playbooks without the skills that follow them. They are committed,
    then left out of the working tree again, as the agent's sandbox needs."""
    import subprocess

    from napkinstack import project

    def git(*args):
        return subprocess.run(["git", *args], cwd=tmp_path, capture_output=True, text=True, check=True).stdout

    git("init", "-q", "-b", "main")
    git("config", "user.name", "P")
    git("config", "user.email", "p@example.com")
    skill = tmp_path / ".claude/skills/kept/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("old\n", encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text("old\n", encoding="utf-8")
    git("add", "--all")
    git("commit", "-qm", "start")
    git("sparse-checkout", "set", "--no-cone", "/*", "!/.claude/skills/")
    assert not skill.exists()
    skill.parent.mkdir(parents=True)
    skill.write_text("new\n", encoding="utf-8")  # as the update regenerates it
    (tmp_path / "AGENTS.md").write_text("new\n", encoding="utf-8")
    assert project._commit_update(tmp_path, "NapkinStack a -> b") is None
    assert git("show", "HEAD:.claude/skills/kept/SKILL.md") == "new\n"
    assert git("show", "HEAD:AGENTS.md") == "new\n"
    assert not git("status", "--porcelain").strip()
    assert not skill.exists() and git("ls-files", "-v", ".claude/skills").startswith("S "), "left out again"


@pytest.mark.parametrize("project", ["", "sub dir/"])
def test_a_sparse_clone_drops_the_skill_of_a_playbook_gone(tmp_path, project):
    """#734: a skill the agent's sparse clone keeps out of the working tree escaped the removal of a
    skill whose playbook is gone; its removal is staged, a person's own skill kept — in a project at
    the repository's root or in a subfolder, and one also marked assume-unchanged."""
    import subprocess
    from pathlib import Path

    from napkinstack import project as engine
    from napkinstack import skills

    def git(*args):
        return subprocess.run(["git", *args], cwd=tmp_path, capture_output=True, text=True, check=True).stdout

    git("init", "-q", "-b", "main")
    git("config", "user.name", "P")
    git("config", "user.email", "p@example.com")
    root = tmp_path / project
    root.mkdir(exist_ok=True)
    (root / "AGENTS.md").write_text("kernel\n", encoding="utf-8")  # a project is more than its skills
    for name, text in (("gone", f"{skills.MARK}\n"), ("also", f"{skills.MARK}\n"), ("mine", "a person's own\n")):
        (root / ".claude/skills" / name).mkdir(parents=True)
        (root / ".claude/skills" / name / "SKILL.md").write_text(text, encoding="utf-8")
    git("add", "--all")
    git("commit", "-qm", "start")
    git("sparse-checkout", "set", "--no-cone", "/*", f"!/{project}.claude/skills/")
    git("update-index", "--assume-unchanged", f"{project}.claude/skills/also/SKILL.md")
    assert skills._unstage_hidden(root, Path(".claude/skills"), set()) == {"gone", "also"}
    assert engine._commit_update(tmp_path, "NapkinStack a -> b") is None
    assert git("ls-tree", "-r", "--name-only", "HEAD", "--", f"{project}.claude").splitlines() == [f"{project}.claude/skills/mine/SKILL.md"]


def test_skills_alone_in_a_sparse_clone_withdraws_a_folder_no_tool_reads_and_says_how_to_commit(tmp_path, capsys):
    """#734: .claude/skills/ hidden whole by the sparse checkout never counted as generated: its skills
    stayed committed once no declared tool read them. Their removal is staged, and the Action says the
    sparse commit and the reapply."""
    import subprocess

    from napkinstack import skills

    def git(*args):
        return subprocess.run(["git", *args], cwd=tmp_path, capture_output=True, text=True, check=True).stdout

    playbooks = tmp_path / ".nstack" / "playbooks"
    playbooks.mkdir(parents=True)
    (playbooks / "kept.md").write_text("# Kept\n\nDo this.\n", encoding="utf-8")
    (tmp_path / ".nstack" / "skills.yaml").write_text(
        "skills:\n  kept:\n    source: .nstack/playbooks/kept.md\n    description: Use when keeping.\n", encoding="utf-8")
    (tmp_path / ".copier-answers.yml").write_text("agents: claude-code, codex\n", encoding="utf-8")
    git("init", "-q", "-b", "main")
    git("config", "user.name", "P")
    git("config", "user.email", "p@example.com")
    assert skills.run(tmp_path) == 0
    git("add", "--all")
    git("commit", "-qm", "start")
    git("sparse-checkout", "set", "--no-cone", "/*", "!/.claude/skills/")
    (tmp_path / ".copier-answers.yml").write_text("agents: codex\n", encoding="utf-8")
    capsys.readouterr()
    assert skills.run(tmp_path) == 0
    out = capsys.readouterr().out
    assert git("diff", "--cached", "--name-status").split() == ["D", ".claude/skills/kept/SKILL.md"]
    assert "git add --all --sparse" in out and "sparse-checkout reapply" in out, out


def test_skills_alone_in_a_sparse_clone_with_nothing_to_commit_still_gives_the_reapply(tmp_path, capsys):
    """#734: with nothing changed, the Action claimed a staged removal and chained the reapply behind a
    commit that had nothing to commit — the skills stayed in the working tree. The reapply stands alone."""
    import subprocess

    from napkinstack import skills

    def git(*args):
        return subprocess.run(["git", *args], cwd=tmp_path, capture_output=True, text=True, check=True).stdout

    _project(tmp_path)
    git("init", "-q", "-b", "main")
    git("config", "user.name", "P")
    git("config", "user.email", "p@example.com")
    assert skills.run(tmp_path) == 0
    git("add", "--all")
    git("commit", "-qm", "start")
    git("sparse-checkout", "set", "--no-cone", "/*", "!/.claude/skills/")
    capsys.readouterr()
    assert skills.run(tmp_path) == 0
    out = capsys.readouterr().out
    assert "already staged" not in out and "git commit && git sparse-checkout" not in out, out
    assert "committed or not, git update-index -q --refresh && git sparse-checkout reapply" in out, out
    git("update-index", "-q", "--refresh")
    git("sparse-checkout", "reapply")
    assert not git("status", "--porcelain").strip() and not list((tmp_path / ".claude/skills").rglob("SKILL.md"))
