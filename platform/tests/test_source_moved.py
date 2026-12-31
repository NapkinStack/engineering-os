"""D431: the framework's repository was renamed, NapkinStack/engineering-os -> NapkinStack/napkinstack.
A project created before records the former address: `nstack update` reads the new one, and writes it,
without leaning on the forge's redirection. A mirror, or any other source, is the project's choice."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from napkinstack import doctor, project

ROOT = Path(__file__).resolve().parents[2]
FORMER, NOW = "NapkinStack/engineering-os", "NapkinStack/napkinstack"

FORMS = ["https://github.com/{}.git", "https://github.com/{}", "https://github.com/{}/", "gh:{}", "gh:{}.git",
         "git@github.com:{}.git", "git@github.com:{}", "ssh://git@github.com/{}.git", "git+ssh://git@github.com/{}.git",
         "git+https://github.com/{}.git", "git+https://github.com/{}", "http://github.com/{}.git", "git://github.com/{}.git",
         "https://x-access-token@github.com/{}.git"]


@pytest.mark.parametrize("form", FORMS)
def test_the_former_address_is_the_new_one_in_the_same_form(form):
    assert project.official(form.format(FORMER)) == form.format(NOW)
    assert project.official(form.format(FORMER.lower())) == form.format(NOW), "a forge ignores the case"
    assert project.official(form.format(NOW)) == form.format(NOW)


@pytest.mark.parametrize("source", [
    "https://git.corp.internal/NapkinStack/engineering-os.git",
    "https://git.corp.internal/github.com/NapkinStack/engineering-os.git",
    "https://gitlab.com/NapkinStack/engineering-os.git", "gl:NapkinStack/engineering-os",
    "git@git.corp.internal:NapkinStack/engineering-os.git", "https://github.com/acme/engineering-os.git",
    "gh:acme/engineering-os", "https://github.com/NapkinStack/engineering-os-fork.git",
    "https://github.com/NapkinStack/engineering-os/tree/main", "/srv/NapkinStack/engineering-os",
    "../engineering-os", "https://github.com.evil.example/NapkinStack/engineering-os.git", ""])
def test_a_mirror_or_another_source_is_never_touched(source):
    assert project.official(source) == source


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def forge(tmp_path, monkeypatch) -> dict:
    """github.com as it is once the former name answers nothing at all: git reads the new address, and a
    mirror, from this repository; the former one leads nowhere. In a process of its own: Copier's git
    takes its environment when it is imported."""
    config = tmp_path / "gitconfig"
    nowhere = tmp_path / "nowhere"
    config.write_text("".join(
        f'[url "{target}"]\n' + "".join(f"\tinsteadOf = {base}{suffix}\n" for base in bases for suffix in (".git", ""))
        for target, bases in ((ROOT, [f"https://github.com/{NOW}", f"git@github.com:{NOW}", f"ssh://git@github.com/{NOW}",
                                      "https://git.corp.internal/NapkinStack/engineering-os"]),
                              (nowhere, [f"https://github.com/{FORMER}", f"git@github.com:{FORMER}",
                                         f"ssh://git@github.com/{FORMER}"]))), encoding="utf-8")
    return {**os.environ, "GIT_CONFIG_GLOBAL": str(config), "COPIER_CACHE_DIR": str(tmp_path / "mirrors"),
            "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}


def made(tmp_path: Path, version: str, source: str, monkeypatch) -> Path:
    """A project as `version` left it, recording `source`."""
    for name in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{name}_NAME", "test")
        monkeypatch.setenv(f"GIT_{name}_EMAIL", "test@example.invalid")
    root = tmp_path / "old"
    answers = {"project_name": "Demo", "github_repo": "acme/demo", "owner_team": "acme/platform"}
    assert project.init(root, answers, str(ROOT), version) == 0
    recorded(root, source)
    git(root, "commit", "--quiet", "--all", "--message", "Recorded source")
    return root


def recorded(root: Path, source: str) -> None:
    answers = root / project.ANSWERS
    lines = [f"_src_path: {source}" if line.startswith("_src_path:") else line
             for line in answers.read_text(encoding="utf-8").splitlines()]
    answers.write_text("\n".join(lines) + "\n", encoding="utf-8")


def nstack(root: Path, env: dict, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-m", "napkinstack", *args], cwd=root, env=env, capture_output=True, text=True)


@pytest.mark.parametrize(("version", "form"), [("v0.35.5", FORMS[0]), ("v0.51.0", "gh:{}"), ("v0.51.0", FORMS[5])])
def test_an_update_reads_and_writes_the_new_address(tmp_path, monkeypatch, forge, version, form):
    root = made(tmp_path, version, form.format(FORMER), monkeypatch)
    base = git(root, "rev-parse", "main")
    done = nstack(root, forge, "update", "--ref", "HEAD")
    assert done.returncode == 0, done.stdout + done.stderr
    assert project.answer(root, "_src_path") == form.format(NOW)
    assert f"_src_path: {form.format(FORMER)} -> {form.format(NOW)}" in done.stdout, done.stdout
    # What the versions crossed changed is quoted before (D461), and v0.52.0 names the former address there.
    result = done.stdout[done.stdout.index("Branch nstack/update-HEAD: "):]
    assert FORMER not in result.replace(form.format(FORMER) + " ->", ""), done.stdout
    # One commit on the update's branch, on main as it was: nothing of the way there is left.
    assert git(root, "rev-parse", "main") == base == git(root, "rev-parse", "HEAD^")
    assert git(root, "branch", "--show-current") == "nstack/update-HEAD"
    assert not git(root, "status", "--porcelain")


def test_a_project_already_at_the_version_still_takes_the_new_address(tmp_path, monkeypatch, forge):
    """Updated to it by an engine from before the rename, or staying at its version on purpose."""
    root = made(tmp_path, "v0.51.0", FORMS[0].format(FORMER), monkeypatch)
    done = nstack(root, forge, "update", "--ref", "v0.51.0")
    assert done.returncode == 0, done.stdout + done.stderr
    assert project.answer(root, "_src_path") == FORMS[0].format(NOW)
    assert project.answer(root, "_commit") == "v0.51.0"
    assert git(root, "diff", "--name-only", "main", "HEAD") == project.ANSWERS
    again = nstack(root, forge, "update", "--ref", "v0.51.0")
    assert again.returncode == 0 and "Already up to date" in again.stdout, again.stdout + again.stderr


def test_a_setting_changed_reads_the_new_address_too(tmp_path, monkeypatch, forge):
    root = made(tmp_path, "v0.51.0", FORMS[0].format(FORMER), monkeypatch)
    done = nstack(root, forge, "config", "hold_days", "3")
    assert done.returncode == 0, done.stdout + done.stderr
    assert project.answer(root, "_src_path") == FORMS[0].format(NOW)


def test_a_mirror_is_kept_by_an_update(tmp_path, monkeypatch, forge):
    mirror = "https://git.corp.internal/NapkinStack/engineering-os.git"
    root = made(tmp_path, "v0.51.0", mirror, monkeypatch)
    done = nstack(root, forge, "update", "--ref", "HEAD")
    assert done.returncode == 0, done.stdout + done.stderr
    assert project.answer(root, "_src_path") == mirror
    assert "_src_path:" not in done.stdout[done.stdout.index("Branch nstack/update-HEAD: "):], done.stdout


def test_an_update_that_fails_leaves_the_project_as_it_was(tmp_path, monkeypatch, forge):
    root = made(tmp_path, "v0.51.0", FORMS[0].format(FORMER), monkeypatch)
    base = git(root, "rev-parse", "main")
    done = nstack(root, forge, "update", "--ref", "v99.99.99")
    assert done.returncode == 1 and "FAIL [update]" in done.stdout, done.stdout + done.stderr
    assert git(root, "branch", "--show-current") == "main" and git(root, "rev-parse", "HEAD") == base
    assert not git(root, "status", "--porcelain")
    assert project.answer(root, "_src_path") == FORMS[0].format(FORMER)


def test_only_the_line_changed_by_hand_is_enough_for_a_later_update(tmp_path, monkeypatch, forge):
    """A project that stays at its version: the one line, committed, and an update much later."""
    root = made(tmp_path, "v0.35.5", FORMS[0].format(FORMER), monkeypatch)
    recorded(root, FORMS[0].format(NOW))
    git(root, "commit", "--quiet", "--all", "--message", "The framework's repository is renamed")
    done = nstack(root, forge, "update", "--ref", "HEAD")
    assert done.returncode == 0, done.stdout + done.stderr
    assert project.answer(root, "_src_path") == FORMS[0].format(NOW)


def test_doctor_says_a_former_address_and_never_a_mirror(tmp_path, monkeypatch):
    root = made(tmp_path, "v0.51.0", FORMS[0].format(FORMER), monkeypatch)
    row = next(one for one in doctor._workstation(root, project._answers(root)) if one[0] == "L7")
    assert row[2] == doctor.OK and "nstack update writes" in row[3] and FORMS[0].format(NOW) in row[3], row
    recorded(root, "https://git.corp.internal/NapkinStack/engineering-os.git")
    row = next(one for one in doctor._workstation(root, project._answers(root)) if one[0] == "L7")
    assert row[2:] == (doctor.OK, ""), row


def test_a_change_of_forge_reads_writes_and_says_the_new_address(tmp_path, monkeypatch, forge):
    root = made(tmp_path, "v0.51.0", FORMS[0].format(FORMER), monkeypatch)
    done = nstack(root, forge, "update", "--forge", "gitlab", "--repository", "acme/demo")
    assert done.returncode == 0, done.stdout + done.stderr
    assert project.answer(root, "_src_path") == FORMS[0].format(NOW)
    assert f"-> {FORMS[0].format(NOW)}" in done.stdout, done.stdout


def test_a_detached_worktree_takes_it_in_one_commit_on_the_default_branch(tmp_path, monkeypatch, forge):
    root = made(tmp_path, "v0.35.5", FORMS[0].format(FORMER), monkeypatch)
    beside = tmp_path / "beside"
    git(root, "worktree", "add", "--quiet", "--detach", str(beside), "main")
    done = nstack(beside, forge, "update", "--ref", "HEAD")
    assert done.returncode == 0, done.stdout + done.stderr
    assert git(beside, "rev-parse", "HEAD^") == git(root, "rev-parse", "main")
    assert project.answer(beside, "_src_path") == FORMS[0].format(NOW)


def test_an_address_written_another_way_is_refused_with_the_line_to_write(tmp_path, monkeypatch, forge):
    """Copier writes one plain line; another spelling is a person's, and is never half followed."""
    root = made(tmp_path, "v0.51.0", FORMS[0].format(FORMER), monkeypatch)
    recorded(root, f">-\n  {FORMS[0].format(FORMER)}")
    git(root, "commit", "--quiet", "--all", "--message", "Folded")
    done = nstack(root, forge, "update", "--ref", "HEAD")
    assert done.returncode == 1, done.stdout + done.stderr
    assert f"Action: write the line _src_path: {FORMS[0].format(NOW)}" in done.stdout, done.stdout
    assert git(root, "branch", "--show-current") == "main" and not git(root, "status", "--porcelain")


@pytest.mark.parametrize(("source", "after"), [
    *((form.format(FORMER), form.format(NOW)) for form in FORMS if not form.endswith("/")),
    *((kept, kept) for kept in ("https://git.corp.internal/NapkinStack/engineering-os.git",
                                "https://git.corp.internal/github.com/NapkinStack/engineering-os.git",
                                "https://github.com/NapkinStack/engineering-os-fork.git",
                                "git@git.corp.internal:NapkinStack/engineering-os.git"))])
def test_the_handbook_s_command_changes_the_official_address_alone(tmp_path, source, after):
    manual = (ROOT / "skeleton/.nstack/handbook/INSTALL.md.jinja").read_text(encoding="utf-8")
    command = next(line for line in manual.splitlines() if line.startswith("sed -i.bak"))
    answers = tmp_path / project.ANSWERS
    answers.write_text(f"_commit: v0.35.5\n_src_path: {source}\n", encoding="utf-8")
    subprocess.run(["bash", "-c", command], cwd=tmp_path, check=True)
    assert answers.read_text(encoding="utf-8") == f"_commit: v0.35.5\n_src_path: {after}\n"
    assert [one.name for one in tmp_path.iterdir()] == [project.ANSWERS]


def test_the_notes_are_named_at_the_new_address():
    assert project.release_notes(FORMS[0].format(FORMER), "v1", "v2").startswith(f"https://github.com/{NOW}/blob/v2/")


@pytest.mark.parametrize("stopped_by", [None, ValueError("Copier stopped first"), KeyboardInterrupt()])
@pytest.mark.parametrize("held", [True, False])
def test_a_head_git_cannot_put_back_is_said_with_the_way_back(tmp_path, monkeypatch, capsys, held, stopped_by):
    """D432: git refused to put HEAD back, and the update spoke of the address: the line it asked for, committed as
    told, went on no branch, and what had stopped the merge first was lost."""
    import copier

    root = made(tmp_path, "v0.51.0", FORMS[0].format(FORMER), monkeypatch)
    if not held:
        git(root, "switch", "--quiet", "--detach")
    base, lock = git(root, "rev-parse", "HEAD"), root / ".git" / "HEAD.lock"

    def merge(**update):
        (root / "new-file.md").write_text("laid by the merge\n", encoding="utf-8")
        lock.touch()
        if stopped_by:
            raise stopped_by

    monkeypatch.setattr(copier, "run_update", merge)
    monkeypatch.setattr(project, "_undo", lambda root, base: None)  # stopped by the same lock: the command does it alone
    capsys.readouterr()
    assert project.update(root, "v99.0.0") == 1
    out = capsys.readouterr().out
    back = "switch main" if held else f"switch --detach {base}"
    assert "FAIL [update] git could not put HEAD back" in out and "HEAD.lock" in out, out
    assert "write the line _src_path" not in out, out
    assert (("Copier stopped first" in out) if isinstance(stopped_by, ValueError) else True), out
    assert (("KeyboardInterrupt" in out) if isinstance(stopped_by, KeyboardInterrupt) else True), out
    assert "every uncommitted change and untracked file" in out, out
    command = next(line for line in out.splitlines() if " reset --hard" in line).strip()
    assert command.endswith(back), command
    assert "--hard &&" in command, "a commit named there would move a branch the person has gone on with"
    # The way back, as printed, once what git names is cleared: the project as it was.
    lock.unlink()
    # Run from another checkout, which holds a person's work: --root named the project.
    other = tmp_path / "other"
    git(root, "worktree", "add", "--quiet", "-b", "mine", str(other), base)
    (other / "README.md").write_text("my work\n", encoding="utf-8")
    subprocess.run(["bash", "-c", command], cwd=other, check=True, capture_output=True)
    assert (other / "README.md").read_text(encoding="utf-8") == "my work\n" and git(other, "branch", "--show-current") == "mine"
    assert git(root, "rev-parse", "HEAD") == base and not git(root, "status", "--porcelain")
    assert git(root, "branch", "--show-current") == ("main" if held else "")


def test_a_head_that_never_moved_is_not_said_to_be_lost(tmp_path, monkeypatch, capsys):
    """D432: a lock there before the run stops it before HEAD moves: nothing to put back, nothing to discard."""
    root = made(tmp_path, "v0.51.0", FORMS[0].format(FORMER), monkeypatch)
    lock = root / ".git" / "HEAD.lock"
    lock.touch()
    capsys.readouterr()
    assert project.update(root, "v99.0.0") == 1
    out = capsys.readouterr().out
    assert "HEAD.lock" in out and "Action: fix what git says" in out, out
    assert "reset --hard" not in out and "write the line _src_path" not in out, out
    lock.unlink()
    assert git(root, "branch", "--show-current") == "main" and not git(root, "status", "--porcelain")


def test_the_way_back_quotes_the_folder_and_the_branch(tmp_path):
    odd = tmp_path / "it's here"
    odd.mkdir()
    git(odd, "init", "--quiet", "--initial-branch=a$(touch${IFS}PWNED)")
    git(odd, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "--quiet", "--allow-empty", "-m", "one")
    command = project._way_back(odd, "refs/heads/a$(touch${IFS}PWNED)", git(odd, "rev-parse", "HEAD"))
    subprocess.run(["bash", "-c", command], cwd=tmp_path, check=True, capture_output=True)
    assert not list(tmp_path.rglob("PWNED")) and git(odd, "branch", "--show-current") == "a$(touch${IFS}PWNED)"
