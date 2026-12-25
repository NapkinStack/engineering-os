"""D232 (#420): the pre-push hook ran whatever `nstack` the workstation had. A project updated to
v0.30.0 declared `evidence.sealed`; every agent still on 0.29.0 had its push refused with
"M12 unknown key 'sealed'" — an older engine judging a newer project, refusing what the project's
version defines and able to pass what it refuses. Each agent put a shim on PATH to get through.

The hook now judges only with an engine at the project's version or ahead of it; one behind is
refused before any check, naming both versions and the command that installs the right one. The
hook is a project file: it holds for a workstation whose engine predates this fix.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "skeleton" / ".pre-commit-config.yaml"


def _declared() -> dict:
    for repo in yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["repos"]:
        for hook in repo["hooks"]:
            if hook["id"] == "nstack-fitness":
                return hook
    raise AssertionError("no nstack-fitness hook")


def _entry() -> str:
    return _declared()["entry"]


def _push(tmp_path: Path, engine: str | None, commit: str, branch: str = "refs/heads/d1-work") \
        -> tuple[subprocess.CompletedProcess, list[str]]:
    """The hook's entry run as pre-commit runs it, in a project recording `commit`, with an
    `nstack` that answers `--version` as `engine` and logs every check it is asked for."""
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    if engine is not None:
        (bin_ / "nstack").write_text(f"""#!/bin/sh
if [ "$1" = --version ]; then echo "{engine}"; exit 0; fi
echo "$1" >> "{tmp_path}/checks"
""", encoding="utf-8")
        (bin_ / "nstack").chmod(0o755)
    project = tmp_path / "project"
    (project / ".nstack").mkdir(parents=True)
    for script in (ROOT / "skeleton" / ".nstack").glob("*.sh"):
        (project / ".nstack" / script.name).write_bytes(script.read_bytes())
    (project / ".copier-answers.yml").write_text(f"_commit: {commit}\n_src_path: gh:NapkinStack/engineering-os\n",
                                                 encoding="utf-8")
    path = f"{bin_}:/usr/bin:/bin"
    result = subprocess.run(["sh", "-c", _entry()], cwd=project, capture_output=True, text=True,
                            env={**os.environ, "PATH": path, "PRE_COMMIT_REMOTE_BRANCH": branch}, timeout=60)
    checks = (tmp_path / "checks").read_text(encoding="utf-8").split() if (tmp_path / "checks").exists() else []
    return result, checks


@pytest.mark.parametrize("engine, commit", [
    ("nstack 0.29.0", "v0.30.0"),
    ("nstack 0.30.0", "v0.30.1"),                                       # behind by a patch
    ("nstack 0.29.0", "'v0.30.0'"),                                     # quoted, as Copier may write it
    ("nstack 0.29.0", "v0.30.0\r"),                                     # a file saved with CRLF
    ("nstack 0.29.0", "v0.30.0-3-g1a2b3c4"),                            # a pin past v0.30.0: behind it too
])
def test_an_engine_behind_the_project_is_refused_before_judging(tmp_path, engine, commit):
    result, checks = _push(tmp_path, engine, commit)
    said = result.stdout + result.stderr
    assert result.returncode == 1, said
    assert checks == [], "an engine behind the project judged it"
    assert engine in said and f"the project is on {commit.strip(chr(39)).strip()}." in said, said
    assert "Action: bash .nstack/install-engine.sh" in said, said


@pytest.mark.parametrize("engine, commit", [
    ("nstack 0.30.0", "v0.30.0"),                                       # level
    ("nstack 0.31.0", "v0.30.0"),                                       # ahead: an update starts there
    ("nstack 0.30.10", "v0.30.9"),                                      # compared as numbers, not text
    ("nstack 0.31.0", "v0.30.5"),                                       # a higher minor, a lower patch
    ("nstack 1.0.0", "v0.30.0"),                                        # a higher major
    ("nstack 0.31.0 — UNPUBLISHED: a local checkout at v0.30.0-8-gbc5eda3", "v0.31.0"),
    ("nstack 0.30.0", "v0.30.0-3-g1a2b3c4"),                            # at a pin's base: every run says the pin
])
def test_an_engine_level_with_the_project_or_ahead_judges(tmp_path, engine, commit):
    result, checks = _push(tmp_path, engine, commit)
    assert result.returncode == 0, result.stdout + result.stderr
    assert checks == ["manifests", "boundaries", "plan", "hygiene"], checks


def test_a_failed_check_still_refuses_the_push(tmp_path):
    result, _ = _push(tmp_path, "nstack 0.30.0", "v0.30.0")
    assert result.returncode == 0
    fails = tmp_path / "fails"
    fails.mkdir()
    (fails / "bin").mkdir()
    (fails / "bin" / "nstack").write_text('#!/bin/sh\n[ "$1" = --version ] && echo "nstack 0.30.0" && exit 0\n'
                                          '[ "$1" = plan ] && exit 1\nexit 0\n', encoding="utf-8")
    (fails / "bin" / "nstack").chmod(0o755)
    refused = subprocess.run(["sh", "-c", _entry()], cwd=tmp_path / "project", capture_output=True, text=True,
                             env={**os.environ, "PATH": f"{fails / 'bin'}:/usr/bin:/bin"}, timeout=60)
    assert refused.returncode == 1, refused.stdout + refused.stderr


def test_a_project_without_answers_is_judged_without_noise(tmp_path):
    result, checks = _push(tmp_path, "nstack 0.29.0", "v0.30.0")
    assert checks == ["manifests", "boundaries", "plan", "hygiene"] or result.returncode == 1
    (tmp_path / "checks").unlink(missing_ok=True)
    (tmp_path / "project" / ".copier-answers.yml").unlink()
    again = subprocess.run(["sh", "-c", _entry()], cwd=tmp_path / "project", capture_output=True, text=True,
                           env={**os.environ, "PATH": f"{tmp_path / 'bin'}:/usr/bin:/bin"}, timeout=60)
    assert again.returncode == 0 and again.stderr == "", again.stderr


def test_a_workstation_without_nstack_lets_ci_judge(tmp_path):
    result, checks = _push(tmp_path, None, "v0.30.0")
    assert result.returncode == 0 and "CI judges" in result.stdout, result.stdout + result.stderr


@pytest.mark.parametrize("branch, judged", [
    ("refs/heads/nstack/hold/03-the-window/D1", False),   # a hold's event: metadata only (#427)
    ("refs/notes/nstack/checks", False),                  # an attested record
    ("refs/heads/nstack/hold-not-a-hold", True),
    ("refs/heads/main", True),
])
def test_a_hold_s_event_is_pushed_without_judging_the_project(tmp_path, branch, judged):
    """#427: the default branch red, the hook refused every push, a hold's event included —
    `nstack unclaim` could not give a deliverable back. An event moves no file of the project."""
    result, checks = _push(tmp_path, "nstack 0.29.0", "v0.30.0", branch)
    if judged:
        assert result.returncode == 1 and checks == [], result.stdout
    else:
        assert result.returncode == 0 and checks == [], result.stdout + result.stderr
        assert "nstack's own record" in result.stdout



# --- #456: in an agent's session, a commit under another identity is never pushed -----------------

def _repo(tmp_path: Path) -> tuple[Path, dict]:
    """A project pushed once by the agent, its global configuration the agent's own."""
    agent_config = tmp_path / "agent.gitconfig"
    agent_config.write_text("[user]\n\tname = demo-scout[bot]\n\temail = 9001+demo-scout[bot]@users.noreply.github.com\n",
                            encoding="utf-8")
    env = {**os.environ, "GIT_CONFIG_GLOBAL": str(agent_config), "GIT_CONFIG_NOSYSTEM": "1", "NSTACK_AGENT": "scout"}
    for name in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
        env.pop(name, None)
    bare, project = tmp_path / "remote.git", tmp_path / "project"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True, env=env)
    subprocess.run(["git", "clone", "-q", str(bare), str(project)], check=True, env=env, capture_output=True)
    (project / ".nstack").mkdir()
    for script in (ROOT / "skeleton" / ".nstack").glob("*.sh"):
        (project / ".nstack" / script.name).write_bytes(script.read_bytes())
    subprocess.run(["git", "add", "-A"], cwd=project, check=True, env=env)
    subprocess.run(["git", "commit", "-q", "-m", "base"], cwd=project, check=True, env=env)
    subprocess.run(["git", "push", "-q", "origin", "HEAD:main"], cwd=project, check=True, env=env)
    subprocess.run(["git", "fetch", "-q"], cwd=project, check=True, env=env)
    return project, env


def _hook(project: Path, env: dict) -> subprocess.CompletedProcess:
    return subprocess.run(["sh", ".nstack/fitness-before-push.sh"], cwd=project, capture_output=True, text=True,
                          env={**env, "PATH": "/usr/bin:/bin", "PRE_COMMIT_TO_REF": "HEAD",
                               "PRE_COMMIT_REMOTE_BRANCH": "refs/heads/d1-work"}, timeout=60)


def test_an_agent_never_pushes_a_commit_under_another_identity(tmp_path):
    project, env = _repo(tmp_path)
    subprocess.run(["git", "-c", "user.name=f", "-c", "user.email=f@host.example", "commit", "-q", "--allow-empty",
                    "-m", "made up"], cwd=project, check=True, env=env)
    result = _hook(project, env)
    assert result.returncode == 1, result.stdout
    assert "FAIL [nstack] 1 commit(s) the remote does not hold yet are not agent scout's identity" in result.stdout, \
        result.stdout
    assert "f@host.example" not in result.stdout, "the address it would leak is not printed again"


def test_an_agent_s_own_commits_go_through_and_a_person_s_session_is_not_read(tmp_path):
    project, env = _repo(tmp_path)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "mine"], cwd=project, check=True, env=env)
    assert "not agent scout's identity" not in _hook(project, env).stdout
    subprocess.run(["git", "-c", "user.name=p", "-c", "user.email=p@example.org", "commit", "-q", "--allow-empty",
                    "-m", "a person's"], cwd=project, check=True, env=env)
    person = {key: value for key, value in env.items() if key != "NSTACK_AGENT"}
    assert "identity" not in _hook(project, person).stdout



def test_a_person_s_name_under_the_agent_s_address_is_refused(tmp_path):
    project, env = _repo(tmp_path)
    subprocess.run(["git", "-c", "user.name=Real Name", "commit", "-q", "--allow-empty", "-m", "named"],
                   cwd=project, check=True, env=env)
    result = _hook(project, env)
    assert result.returncode == 1 and "Real Name" not in result.stdout, result.stdout


def test_a_push_of_several_refs_is_read_whole(tmp_path):
    """pre-commit names the first ref alone: another local branch holding a made-up identity is read too."""
    project, env = _repo(tmp_path)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "mine"], cwd=project, check=True, env=env)
    subprocess.run(["git", "switch", "-q", "-c", "leaky"], cwd=project, check=True, env=env)
    subprocess.run(["git", "-c", "user.name=f", "-c", "user.email=f@host.example", "commit", "-q", "--allow-empty",
                    "-m", "made up"], cwd=project, check=True, env=env)
    subprocess.run(["git", "switch", "-q", "-"], cwd=project, check=True, env=env)
    assert _hook(project, env).returncode == 1


BOT = {"GIT_AUTHOR_NAME": "demo-lina[bot]", "GIT_AUTHOR_EMAIL": "9002+demo-lina[bot]@users.noreply.github.com",
       "GIT_COMMITTER_NAME": "demo-lina[bot]", "GIT_COMMITTER_EMAIL": "9002+demo-lina[bot]@users.noreply.github.com"}


def _beside(project: Path, env: dict, identity: dict) -> None:
    """Another local branch, never pushed, holding one commit of `identity`; the agent's own on the current one."""
    run = lambda *args, extra=None: subprocess.run(["git", *args], cwd=project, check=True, env={**env, **(extra or {})})
    run("switch", "-q", "-c", "taken-over")
    run("commit", "-q", "--allow-empty", "-m", "another's", extra=identity)
    run("switch", "-q", "-")
    run("commit", "-q", "--allow-empty", "-m", "mine")


def test_another_agent_s_commit_on_a_branch_not_pushed_never_refuses_the_push(tmp_path):
    """D413 (#787): an integrator kept another agent's commit on a branch of its own, and could push nothing
    else. A bot's noreply address publishes no person and no machine."""
    project, env = _repo(tmp_path)
    _beside(project, env, BOT)
    assert "identity" not in _hook(project, env).stdout


def test_another_agent_s_commit_on_the_ref_pushed_is_refused(tmp_path):
    project, env = _repo(tmp_path)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "another's"], cwd=project, check=True, env={**env, **BOT})
    result = _hook(project, env)
    assert result.returncode == 1 and "FAIL [nstack] 1 commit(s)" in result.stdout, result.stdout
    assert "does not name" not in result.stdout, result.stdout


def test_a_commit_of_the_ref_pushed_is_counted_once(tmp_path):
    """The ref pushed is a local branch too: read as named, never a second time beside the others."""
    project, env = _repo(tmp_path)
    subprocess.run(["git", "switch", "-q", "-c", "d1-work"], cwd=project, check=True, env=env)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "a person's"], cwd=project, check=True,
                   env={**env, "GIT_AUTHOR_NAME": "p", "GIT_AUTHOR_EMAIL": "p@host.example"})
    said = _hook(project, env).stdout
    assert "FAIL [nstack] 1 commit(s)" in said and "does not name" not in said, said


@pytest.mark.parametrize("own", [{"GIT_COMMITTER_NAME": "p", "GIT_COMMITTER_EMAIL": "p@host.example"},
                                 {"GIT_AUTHOR_EMAIL": "p@host.example"}, {"GIT_AUTHOR_NAME": "Real Name"},
                                 {"GIT_COMMITTER_NAME": "Real Name"}])
def test_a_person_s_trace_on_another_branch_is_refused_and_the_branch_named(tmp_path, own):
    project, env = _repo(tmp_path)
    _beside(project, env, {**BOT, **own})
    result = _hook(project, env)
    assert result.returncode == 1 and "p@host.example" not in result.stdout and "Real Name" not in result.stdout, result.stdout
    assert "On refs this push does not name: branch taken-over." in result.stdout, result.stdout
    assert "git update-ref refs/parked/heads/<name> refs/heads/<name> ''" in " ".join(result.stdout.split()), result.stdout
    # what it says to do works, and rewrites nothing
    tip = subprocess.run(["git", "rev-parse", "taken-over"], cwd=project, env=env, capture_output=True, text=True).stdout
    for command in (["update-ref", "refs/parked/heads/taken-over", "refs/heads/taken-over", ""], ["branch", "-q", "-D", "taken-over"]):
        subprocess.run(["git", *command], cwd=project, env=env, check=True)
    assert "identity" not in _hook(project, env).stdout
    assert subprocess.run(["git", "rev-parse", "refs/parked/heads/taken-over"], cwd=project, env=env, capture_output=True,
                          text=True).stdout == tip


@pytest.mark.parametrize("address, name", [
    ("real.person+[bot]@users.noreply.github.com", "[bot]"),
    ("real.person+demo-lina[bot]@users.noreply.github.com", "demo-lina[bot]"),
    ("real.person9+demo-lina[bot]@users.noreply.github.com", "demo-lina[bot]"),
    ("9002+real-person@users.noreply.github.com", "real-person"),
    ("9002+demo-lina[bot]@users.noreply.github.com", "Real Name[bot]"),
    ("demo-lina[bot]@host.example", "demo-lina[bot]"),
])
def test_only_an_app_s_own_address_and_name_are_passed_over_on_another_branch(tmp_path, address, name):
    project, env = _repo(tmp_path)
    _beside(project, env, {"GIT_AUTHOR_NAME": name, "GIT_AUTHOR_EMAIL": address,
                           "GIT_COMMITTER_NAME": name, "GIT_COMMITTER_EMAIL": address})
    assert _hook(project, env).returncode == 1


def test_a_tag_and_a_branch_checked_out_are_named_with_what_sets_them_aside(tmp_path):
    """The commands said are run as they are said: a tag is no branch, and git deletes no branch checked out."""
    project, env = _repo(tmp_path)
    run = lambda *args, at=project: subprocess.run(["git", *args], cwd=at, check=True, env=env, capture_output=True)
    _beside(project, env, {"GIT_AUTHOR_NAME": "p", "GIT_AUTHOR_EMAIL": "p@host.example"})
    run("tag", "-a", "-m", "kept", "v1", "taken-over")
    run("worktree", "add", "-q", str(tmp_path / "linked"), "taken-over")
    said = " ".join(_hook(project, env).stdout.split())
    assert "On refs this push does not name: branch taken-over (checked out), tag v1." in said, said
    assert "git update-ref refs/parked/heads/<name> refs/heads/<name> '' && git branch -D <name>" in said, said
    assert "git update-ref refs/parked/tags/<name> refs/tags/<name> '' && git tag -d <name>" in said, said
    assert "checked out: git switch --detach there first" in said, said
    run("switch", "-q", "--detach", at=tmp_path / "linked")
    run("update-ref", "refs/parked/heads/taken-over", "refs/heads/taken-over")
    run("branch", "-D", "taken-over")
    run("update-ref", "refs/parked/tags/v1", "refs/tags/v1")
    run("tag", "-d", "v1")
    said = _hook(project, env).stdout
    assert "taken-over" not in said and "v1" not in said, said


def _said_commands(said: str, kind: str, name: str) -> str:
    """The command line the refusal prints for a branch or a tag, its name put in: run as it is said."""
    (line,) = [line for line in said.splitlines() if line.strip().startswith("git update-ref") and f"refs/{kind}/" in line]
    return line.strip().replace("<name>", name)


def test_the_commands_said_never_lose_a_commit_set_aside_before(tmp_path):
    """A branch and a tag of one name, then a second branch of that name: each keeps its own commit."""
    project, env = _repo(tmp_path)
    run = lambda *args: subprocess.run(["git", *args], cwd=project, check=True, env=env, capture_output=True, text=True).stdout.strip()
    sh = lambda command: subprocess.run(["sh", "-c", command], cwd=project, env=env, capture_output=True, text=True).returncode
    person = {"GIT_AUTHOR_NAME": "p", "GIT_AUTHOR_EMAIL": "p@host.example"}
    _beside(project, env, person)
    run("branch", "-m", "taken-over", "v1")
    run("tag", "v1", run("-c", "user.email=p@host.example", "commit-tree", "-m", "tagged", "HEAD^{tree}"))
    branch, tag = run("rev-parse", "refs/heads/v1"), run("rev-parse", "refs/tags/v1")
    said = _hook(project, env).stdout
    assert sh(_said_commands(said, "heads", "v1")) == 0 and sh(_said_commands(said, "tags", "v1")) == 0, said
    assert {branch, tag} <= set(run("for-each-ref", "--format=%(objectname)", "refs/parked").split())
    run("branch", "v1", tag)
    assert sh(_said_commands(said, "heads", "v1")) != 0, "a name already set aside is never written over"
    assert run("rev-parse", "refs/heads/v1") == tag and branch in run("for-each-ref", "--format=%(objectname)", "refs/parked")


def test_very_many_commits_beside_still_have_their_branch_named(tmp_path):
    """More than one command line holds: named all the same."""
    project, env = _repo(tmp_path)
    commits = "".join(f"commit refs/heads/many\ncommitter p <p@host.example> {n} +0000\ndata 1\nx\n" for n in range(1, 40001))
    subprocess.run(["git", "fast-import", "--quiet"], cwd=project, check=True, env=env, input=commits, text=True)
    said = _hook(project, env).stdout
    assert "On refs this push does not name: branch many." in said, said


def test_a_branch_gone_from_the_forge_is_not_named(tmp_path):
    """Not read, so not to be set aside, even when it holds the commit another branch is refused for."""
    project, env = _repo(tmp_path)
    run = lambda *args: subprocess.run(["git", *args], cwd=project, check=True, env=env, capture_output=True)
    _beside(project, env, {"GIT_AUTHOR_NAME": "p", "GIT_AUTHOR_EMAIL": "p@host.example"})
    run("branch", "merged", "taken-over")
    run("config", "branch.merged.remote", "origin")
    run("config", "branch.merged.merge", "refs/heads/deleted")
    said = _hook(project, env).stdout
    assert "On refs this push does not name: branch taken-over." in said, said


def test_records_fetched_from_the_remote_are_its_own_never_the_agent_s_to_push(tmp_path):
    """attest fetches the remote's notes beside its own: a person's record there is not pushed by the agent."""
    project, env = _repo(tmp_path)
    person = {**env, "GIT_CONFIG_GLOBAL": "/dev/null"}
    subprocess.run(["git", "-c", "user.name=p", "-c", "user.email=p@example.org", "notes", "--ref=nstack/checks",
                    "add", "-m", "a person's record", "HEAD"], cwd=project, check=True, env=person)
    subprocess.run(["git", "push", "-q", "origin", "refs/notes/nstack/checks"], cwd=project, check=True, env=env)
    subprocess.run(["git", "fetch", "-q", "origin", "+refs/notes/nstack/checks:refs/notes/nstack-remote/checks"],
                   cwd=project, check=True, env=env)
    subprocess.run(["git", "notes", "--ref=nstack/checks", "add", "-f", "-m", "the agent's", "HEAD"],
                   cwd=project, check=True, env=env)
    tip = subprocess.run(["git", "rev-parse", "refs/notes/nstack/checks"], cwd=project, capture_output=True,
                         text=True, check=True, env=env).stdout.strip()
    result = subprocess.run(["sh", ".nstack/fitness-before-push.sh"], cwd=project, capture_output=True, text=True,
                            env={**env, "PATH": "/usr/bin:/bin", "PRE_COMMIT_TO_REF": tip,
                                 "PRE_COMMIT_REMOTE_BRANCH": "refs/notes/nstack/checks"}, timeout=60)
    assert "not agent scout's identity" not in result.stdout, result.stdout


def test_what_claim_fetched_from_the_remote_is_its_own_whatever_origin_main_says(tmp_path):
    """#484: a squash merge the forge committed reached here through claim's own fetch
    (refs/nstack-remote/base), not origin/main: the remote holds it, the agent pushes nothing of it."""
    project, env = _repo(tmp_path)
    forge = {**env, "GIT_COMMITTER_NAME": "GitHub", "GIT_COMMITTER_EMAIL": "noreply@github.com"}
    subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/main"], cwd=tmp_path / "remote.git", check=True, env=env)
    other = tmp_path / "other"
    subprocess.run(["git", "clone", "-q", "-b", "main", str(tmp_path / "remote.git"), str(other)], check=True, env=env, capture_output=True)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "squash merge (#1)"], cwd=other, check=True, env=forge)
    subprocess.run(["git", "push", "-q", "origin", "HEAD:main"], cwd=other, check=True, env=env)
    subprocess.run(["git", "fetch", "-q", "origin", "+HEAD:refs/nstack-remote/base"], cwd=project, check=True, env=env)
    subprocess.run(["git", "switch", "-q", "-c", "issue-7-work", "refs/nstack-remote/base"], cwd=project, check=True, env=env)
    assert subprocess.run(["git", "merge-base", "--is-ancestor", "HEAD", "origin/main"], cwd=project, env=env).returncode, \
        "origin/main is stale, as claim's fetch leaves it"
    result = _hook(project, env)
    assert "not agent scout's identity" not in result.stdout, result.stdout


def test_a_forge_merge_brought_by_no_ref_the_hook_reads_is_fetched_before_refusing(tmp_path):
    """#484 again (D268): a merge of main made in another clone was fetched here into FETCH_HEAD and
    pushed by its sha; the forge's squash merge it carries reached this clone through no ref the hook
    reads, origin/main stale. Before refusing, the hook fetches the remote's default branch and counts
    again: the forge's commit is the remote's, the agent's merge its own."""
    project, env = _repo(tmp_path)
    forge = {**env, "GIT_COMMITTER_NAME": "GitHub", "GIT_COMMITTER_EMAIL": "noreply@github.com",
             "GIT_AUTHOR_NAME": "demo-lina[bot]", "GIT_AUTHOR_EMAIL": "9002+demo-lina[bot]@users.noreply.github.com"}
    subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/main"], cwd=tmp_path / "remote.git", check=True, env=env)
    subprocess.run(["git", "switch", "-q", "-c", "issue-7-work"], cwd=project, check=True, env=env)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "the agent's work"], cwd=project, check=True, env=env)
    other = tmp_path / "other"
    subprocess.run(["git", "clone", "-q", "-b", "main", str(tmp_path / "remote.git"), str(other)], check=True, env=env, capture_output=True)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "squash merge (#1)"], cwd=other, check=True, env=forge)
    subprocess.run(["git", "push", "-q", "origin", "HEAD:main"], cwd=other, check=True, env=env)
    shared = tmp_path / "shared"
    subprocess.run(["git", "clone", "-q", "--shared", str(project), str(shared)], check=True, env=env, capture_output=True)
    subprocess.run(["git", "checkout", "-q", "origin/issue-7-work"], cwd=shared, check=True, env=env)
    subprocess.run(["git", "fetch", "-q", str(tmp_path / "remote.git"), "main"], cwd=shared, check=True, env=env)
    subprocess.run(["git", "merge", "-q", "--no-edit", "FETCH_HEAD"], cwd=shared, check=True, env=env)
    subprocess.run(["git", "fetch", "-q", str(shared), "HEAD"], cwd=project, check=True, env=env)
    merged = subprocess.run(["git", "rev-parse", "FETCH_HEAD"], cwd=project, capture_output=True, text=True,
                            check=True, env=env).stdout.strip()
    assert subprocess.run(["git", "merge-base", "--is-ancestor", "origin/main", merged], cwd=project, env=env).returncode == 0
    stale = subprocess.run(["git", "rev-parse", "origin/main"], cwd=project, capture_output=True, text=True, env=env).stdout
    result = subprocess.run(["sh", ".nstack/fitness-before-push.sh"], cwd=project, capture_output=True, text=True,
                            env={**env, "PATH": "/usr/bin:/bin", "PRE_COMMIT_TO_REF": merged, "PRE_COMMIT_REMOTE_NAME": "origin",
                                 "PRE_COMMIT_REMOTE_BRANCH": "refs/heads/issue-7-work"}, timeout=60)
    assert "not agent scout's identity" not in result.stdout, result.stdout
    assert subprocess.run(["git", "rev-parse", "origin/main"], cwd=project, capture_output=True, text=True,
                          env=env).stdout == stale, "the hook moves none of the person's remote-tracking branches"
    assert subprocess.run(["git", "rev-parse", "FETCH_HEAD"], cwd=project, capture_output=True, text=True,
                          env=env).stdout.strip() == merged, "nor FETCH_HEAD, which the agent may push again"


def test_a_made_up_identity_is_still_refused_after_the_hook_s_fetch(tmp_path):
    """D268: the fetch before refusing clears only what the remote holds; the agent's own commit
    under a made-up identity, on top of a stale origin/main, is still refused."""
    project, env = _repo(tmp_path)
    subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/main"], cwd=tmp_path / "remote.git", check=True, env=env)
    other = tmp_path / "other"
    subprocess.run(["git", "clone", "-q", "-b", "main", str(tmp_path / "remote.git"), str(other)], check=True, env=env, capture_output=True)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "squash merge (#1)"], cwd=other, check=True, env=env)
    subprocess.run(["git", "push", "-q", "origin", "HEAD:main"], cwd=other, check=True, env=env)
    subprocess.run(["git", "-c", "user.name=f", "-c", "user.email=f@host.example", "commit", "-q", "--allow-empty",
                    "-m", "made up"], cwd=project, check=True, env=env)
    result = _hook(project, {**env, "PRE_COMMIT_REMOTE_NAME": "origin"})
    assert result.returncode == 1 and "1 commit(s) the remote does not hold yet" in result.stdout, result.stdout


def test_the_hook_fetches_only_to_refuse_and_from_the_remote_pushed_to(tmp_path):
    """D268's verifier: a clean push fetches nothing; the fetch reads the remote pre-commit names, and a
    fetch that fails never says it was made."""
    project, env = _repo(tmp_path)
    subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/main"], cwd=tmp_path / "remote.git", check=True, env=env)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "mine"], cwd=project, check=True, env=env)
    clean = _hook(project, {**env, "PRE_COMMIT_REMOTE_NAME": "origin"})
    assert "identity" not in clean.stdout, clean.stdout
    assert subprocess.run(["git", "rev-parse", "--verify", "--quiet", "refs/nstack-remote/base"], cwd=project,
                          env=env).returncode, "a clean push fetched"
    subprocess.run(["git", "-c", "user.name=f", "-c", "user.email=f@host.example", "commit", "-q", "--allow-empty",
                    "-m", "made up"], cwd=project, check=True, env=env)
    missing = _hook(project, {**env, "PRE_COMMIT_REMOTE_NAME": "nowhere"})
    assert missing.returncode == 1 and "this hook fetched" not in missing.stdout, missing.stdout
    assert "git fetch, then push again" in missing.stdout
    named = _hook(project, {**env, "PRE_COMMIT_REMOTE_NAME": str(tmp_path / "remote.git")})
    assert named.returncode == 1 and "this hook fetched the remote's" in named.stdout, named.stdout


# --- #679: the identity check read every local branch, not what is pushed -------------------------
# A project using nstack, 2026-12-08: `nstack deliver` pushes one hold ref, and was refused for a stale
# local branch holding a merge GitHub made with Update branch, its remote branch deleted after the
# squash: a commit no remote ref reaches, and no part of the push.

FORGE = {"GIT_COMMITTER_NAME": "GitHub", "GIT_COMMITTER_EMAIL": "noreply@github.com",
         "GIT_AUTHOR_NAME": "demo-lina[bot]", "GIT_AUTHOR_EMAIL": "9002+demo-lina[bot]@users.noreply.github.com"}


def _stale(project: Path, env: dict, **identity: str) -> None:
    """A local branch pushed once, a commit of another identity on it, its remote branch then deleted
    and pruned: what a squash merge leaves behind."""
    run = lambda *args, extra=None: subprocess.run(["git", *args], cwd=project, check=True, capture_output=True,
                                                   env={**env, **(extra or {})})
    run("switch", "-q", "-c", "d153-stale")
    run("push", "-q", "-u", "origin", "refs/heads/d153-stale:refs/heads/d153-stale")
    run("commit", "-q", "--allow-empty", "-m", "another's", extra=identity)
    run("push", "-q", "origin", "--delete", "refs/heads/d153-stale")
    run("fetch", "-q", "--prune")
    run("switch", "-q", "-")


def _hold(project: Path, env: dict) -> subprocess.CompletedProcess:
    """deliver's push: one hold ref, its event the agent's own commit."""
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "deliver D153"], cwd=project, check=True, env=env)
    tip = subprocess.run(["git", "rev-parse", "HEAD"], cwd=project, capture_output=True, text=True, check=True,
                         env=env).stdout.strip()
    return subprocess.run(["sh", ".nstack/fitness-before-push.sh"], cwd=project, capture_output=True, text=True,
                          env={**env, "PATH": "/usr/bin:/bin", "PRE_COMMIT_TO_REF": tip,
                               "PRE_COMMIT_REMOTE_BRANCH": "refs/heads/nstack/hold/D153"}, timeout=60)


def test_a_stale_branch_s_forge_merge_never_refuses_deliver(tmp_path):
    project, env = _repo(tmp_path)
    _stale(project, env, **FORGE)
    result = _hold(project, env)
    assert "not agent scout's identity" not in result.stdout, result.stdout


def test_a_hold_s_push_judges_its_own_ref_alone(tmp_path):
    """Every push the engine makes is one ref: a made-up identity on another branch is not in it."""
    project, env = _repo(tmp_path)
    subprocess.run(["git", "switch", "-q", "-c", "leaky"], cwd=project, check=True, env=env)
    subprocess.run(["git", "-c", "user.name=f", "-c", "user.email=f@host.example", "commit", "-q", "--allow-empty",
                    "-m", "made up"], cwd=project, check=True, env=env)
    subprocess.run(["git", "switch", "-q", "-"], cwd=project, check=True, env=env)
    assert "not agent scout's identity" not in _hold(project, env).stdout
    subprocess.run(["git", "-c", "user.name=f", "-c", "user.email=f@host.example", "commit", "-q", "--allow-empty",
                    "-m", "made up, in the event"], cwd=project, check=True, env=env)
    result = _hold(project, env)
    assert result.returncode == 1 and "not agent scout's identity" in result.stdout, result.stdout


def test_a_hold_s_first_event_a_root_is_read_without_to_ref(tmp_path):
    """pre-commit names a root's first push by its local sha alone: that event is read."""
    project, env = _repo(tmp_path)
    made_up = {**env, "GIT_AUTHOR_NAME": "f", "GIT_AUTHOR_EMAIL": "f@host.example",
               "GIT_COMMITTER_NAME": "f", "GIT_COMMITTER_EMAIL": "f@host.example"}
    tree = subprocess.run(["git", "write-tree"], cwd=project, capture_output=True, text=True, check=True,
                          env=env).stdout.strip()
    root = subprocess.run(["git", "commit-tree", tree, "-m", "claim D153"], cwd=project, capture_output=True,
                          text=True, check=True, env=made_up).stdout.strip()
    result = subprocess.run(["sh", ".nstack/fitness-before-push.sh"], cwd=project, capture_output=True, text=True,
                            env={**env, "PATH": "/usr/bin:/bin", "PRE_COMMIT_LOCAL_BRANCH": root,
                                 "PRE_COMMIT_REMOTE_BRANCH": "refs/heads/nstack/hold/c1/D153"}, timeout=60)
    assert result.returncode == 1 and "not agent scout's identity" in result.stdout, result.stdout


def test_a_gone_branch_is_not_read_beside_a_tag_of_its_name(tmp_path):
    project, env = _repo(tmp_path)
    subprocess.run(["git", "tag", "d153-stale"], cwd=project, check=True, env=env)
    _stale(project, env, GIT_COMMITTER_NAME="p", GIT_COMMITTER_EMAIL="p@example.org",
           GIT_AUTHOR_NAME="p", GIT_AUTHOR_EMAIL="p@example.org")
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "mine"], cwd=project, check=True, env=env)
    assert "not agent scout's identity" not in _hook(project, env).stdout


def test_a_branch_whose_upstream_is_gone_is_not_read(tmp_path):
    """A colleague's commit on a branch merged and deleted on the forge is no part of a work push."""
    project, env = _repo(tmp_path)
    _stale(project, env, GIT_COMMITTER_NAME="p", GIT_COMMITTER_EMAIL="p@example.org",
           GIT_AUTHOR_NAME="p", GIT_AUTHOR_EMAIL="p@example.org")
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "mine"], cwd=project, check=True, env=env)
    assert "not agent scout's identity" not in _hook(project, env).stdout


def test_a_commit_the_forge_made_is_never_the_agent_s_to_refuse(tmp_path):
    """GitHub makes and signs Update branch merges: public the moment they exist, whatever ref brings them."""
    project, env = _repo(tmp_path)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "merge main (Update branch)"], cwd=project,
                   check=True, env={**env, **FORGE})
    assert "not agent scout's identity" not in _hook(project, env).stdout


# --- #521: a rebase or a cherry-pick carries a misplaced Agent-Session past the commit-msg hook ----------
# git runs commit-msg on a commit, an amend included, never on a rebase or a cherry-pick: a message
# written before the hook, or where it was not installed, reached the push unchanged, and T2 said so
# only at attest, after a verifier had run the sheet. The push is where every path meets.

SPLIT = "work\n\nAgent-Session: s-1\n\nCo-Authored-By: A <a@example.org>"
JOINED = "work\n\nAgent-Session: s-1\nCo-Authored-By: A <a@example.org>"


def _commit(project: Path, env: dict, message: str) -> None:
    subprocess.run(["git", "commit", "-q", "--no-verify", "--allow-empty", "-m", message], cwd=project, check=True, env=env)


@pytest.mark.parametrize("agent", [True, False])
def test_a_session_git_does_not_read_as_a_trailer_is_refused_before_the_push(tmp_path, agent):
    project, env = _repo(tmp_path)
    env = env if agent else {key: value for key, value in env.items() if key != "NSTACK_AGENT"}
    _commit(project, env, SPLIT)
    short = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=project, capture_output=True, text=True,
                           env=env).stdout.strip()
    result = _hook(project, env)
    assert result.returncode == 1, result.stdout
    said = result.stdout
    assert "FAIL [nstack] 1 commit(s) name an Agent-Session git does not read as a trailer" in said, said
    assert f"{short} work" in said, "the commit is named, with its subject"
    assert "git rebase -i" in said and "reword" in said and "never runs the commit-msg hook" in said, said


def test_a_session_in_the_trailer_block_or_none_at_all_goes_through(tmp_path):
    project, env = _repo(tmp_path)
    _commit(project, env, JOINED)
    _commit(project, env, "no session: a person's commit")
    _commit(project, env, "a word in a sentence: the Agent-Session trailer is said here")
    assert "Agent-Session git does not read" not in _hook(project, env).stdout


def test_a_misplaced_session_the_remote_already_holds_is_not_the_push_s(tmp_path):
    """A forge's squash merge keeps each commit's message above its co-authors: Agent-Session lines in
    the middle of the message, on the remote already. Only what the push publishes is judged."""
    project, env = _repo(tmp_path)
    _commit(project, env, SPLIT)
    subprocess.run(["git", "push", "-q", "--no-verify", "origin", "HEAD:main"], cwd=project, check=True, env=env)
    subprocess.run(["git", "fetch", "-q"], cwd=project, check=True, env=env)
    _commit(project, env, JOINED)
    assert "Agent-Session git does not read" not in _hook(project, env).stdout


SQUASH = "Feature (#2)\n\n* work\n\nAgent-Session: s-3\n\n* more\n\nCo-authored-by: A <a@example.org>"


def _forge_squash(tmp_path: Path, env: dict) -> None:
    """The forge's squash merge on the remote's main, pushed from another clone: each commit's message
    above the co-authors, Agent-Session lines in the middle."""
    subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/main"], cwd=tmp_path / "remote.git", check=True, env=env)
    other = tmp_path / "other"
    subprocess.run(["git", "clone", "-q", "-b", "main", str(tmp_path / "remote.git"), str(other)], check=True, env=env,
                   capture_output=True)
    _commit(other, env, SQUASH)
    subprocess.run(["git", "push", "-q", "origin", "HEAD:main"], cwd=other, check=True, env=env)


def test_a_forge_squash_brought_by_fetch_head_is_the_remote_s_never_rewritten(tmp_path):
    """Merged from FETCH_HEAD, origin/main stale: the hook fetches before refusing and lets it through;
    when it cannot fetch, the refusal says the remote's commit is never rewritten."""
    project, env = _repo(tmp_path)
    _forge_squash(tmp_path, env)
    subprocess.run(["git", "fetch", "-q", str(tmp_path / "remote.git"), "main"], cwd=project, check=True, env=env)
    subprocess.run(["git", "merge", "-q", "--no-edit", "FETCH_HEAD"], cwd=project, check=True, env=env)
    reached = _hook(project, {**env, "PRE_COMMIT_REMOTE_NAME": "origin"})
    assert "Agent-Session git does not read" not in reached.stdout, reached.stdout
    subprocess.run(["git", "update-ref", "-d", "refs/nstack-remote/base"], cwd=project, check=True, env=env)
    offline = _hook(project, {**env, "PRE_COMMIT_REMOTE_NAME": "nowhere"})
    assert offline.returncode == 1 and "Feature (#2)" in offline.stdout, offline.stdout
    assert "is never rewritten: git fetch, then push again" in offline.stdout, offline.stdout


def test_a_forge_squash_claim_fetched_is_the_remote_s(tmp_path):
    project, env = _repo(tmp_path)
    _forge_squash(tmp_path, env)
    subprocess.run(["git", "fetch", "-q", "origin", "+main:refs/nstack-remote/base"], cwd=project, check=True, env=env)
    subprocess.run(["git", "switch", "-q", "-c", "issue-7-work", "refs/nstack-remote/base"], cwd=project, check=True, env=env)
    result = _hook(project, {**env, "PRE_COMMIT_REMOTE_NAME": "nowhere"})
    assert "Agent-Session git does not read" not in result.stdout, result.stdout


def test_a_ref_with_no_ancestor_on_the_remote_is_read_by_its_branch(tmp_path):
    """pre-commit gives no TO_REF for a ref none of whose ancestors the remote holds; it names the
    local branch pushed, which may not be HEAD."""
    project, env = _repo(tmp_path)
    home = subprocess.run(["git", "rev-parse", "HEAD"], cwd=project, capture_output=True, text=True, check=True,
                          env=env).stdout.strip()
    subprocess.run(["git", "switch", "-q", "--orphan", "solo"], cwd=project, check=True, env=env)
    _commit(project, env, SPLIT)
    subprocess.run(["git", "switch", "-q", "--detach", home], cwd=project, check=True, env=env)
    result = subprocess.run(["sh", ".nstack/fitness-before-push.sh"], cwd=project, capture_output=True, text=True,
                            env={**env, "PATH": "/usr/bin:/bin", "PRE_COMMIT_LOCAL_BRANCH": "refs/heads/solo",
                                 "PRE_COMMIT_REMOTE_NAME": "nowhere", "PRE_COMMIT_REMOTE_BRANCH": "refs/heads/solo"},
                            timeout=60)
    assert result.returncode == 1 and "Agent-Session git does not read" in result.stdout, result.stdout


# --- the fitness before a push judges the commit pushed, never the working tree --------------------
# Downstream, 2026-12-21: a push was judged on the files checked out, not on the ref it sent. A fault
# left uncommitted refused a clean commit; a fix left uncommitted let a faulty one through; and a
# branch pushed from another checked out was judged as that other branch.

def _judging(tmp_path: Path) -> tuple[Path, dict]:
    """A project in git, clean, and an `nstack` that logs each check with the root it was given and
    refuses a root holding FAULT."""
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "nstack").write_text(f"""#!/bin/sh
if [ "$1" = --version ]; then echo "nstack 0.30.0"; exit 0; fi
echo "$1 $3" >> "{tmp_path}/checks"
if [ -e "$3/FAULT" ]; then echo "FAIL [H1] FAULT in $3"; exit 1; fi
""", encoding="utf-8")
    (bin_ / "nstack").chmod(0o755)
    config = tmp_path / "gitconfig"
    config.write_text("[user]\n\tname = p\n\temail = p@example.org\n", encoding="utf-8")
    env = {**os.environ, "GIT_CONFIG_GLOBAL": str(config), "GIT_CONFIG_NOSYSTEM": "1",
           "PATH": f"{bin_}:/usr/bin:/bin"}
    for name in ("NSTACK_AGENT", "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
        env.pop(name, None)
    project = tmp_path / "project"
    (project / ".nstack").mkdir(parents=True)
    for script in (ROOT / "skeleton" / ".nstack").glob("*.sh"):
        (project / ".nstack" / script.name).write_bytes(script.read_bytes())
    (project / ".copier-answers.yml").write_text("_commit: v0.30.0\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=project, check=True, env=env)
    subprocess.run(["git", "add", "-A"], cwd=project, check=True, env=env)
    subprocess.run(["git", "commit", "-q", "-m", "clean"], cwd=project, check=True, env=env)
    return project, env


def _git(project: Path, env: dict, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=project, check=True, capture_output=True, text=True,
                          env=env).stdout.strip()


def _pushing(project: Path, env: dict, ref: str = "HEAD") -> subprocess.CompletedProcess:
    """The hook as pre-commit runs it for `git push origin <ref>`: TO_REF is the local sha pushed."""
    return subprocess.run(["sh", "-c", _entry()], cwd=project, capture_output=True, text=True, timeout=60,
                          env={**env, "PRE_COMMIT_TO_REF": _git(project, env, "rev-parse", ref),
                               "PRE_COMMIT_REMOTE_BRANCH": "refs/heads/d1-work"})


def test_a_fault_left_uncommitted_never_refuses_a_clean_commit(tmp_path):
    project, env = _judging(tmp_path)
    (project / "FAULT").write_text("not committed\n", encoding="utf-8")
    result = _pushing(project, env)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (project / "FAULT").exists(), "the working tree is left as it was"


def test_a_fix_left_uncommitted_never_lets_a_faulty_commit_through(tmp_path):
    project, env = _judging(tmp_path)
    (project / "FAULT").write_text("committed\n", encoding="utf-8")
    _git(project, env, "add", "FAULT")
    _git(project, env, "commit", "-q", "-m", "a fault")
    (project / "FAULT").unlink()
    result = _pushing(project, env)
    assert result.returncode == 1 and "FAIL [H1]" in result.stdout, result.stdout + result.stderr
    assert not (project / "FAULT").exists(), "the working tree is left as it was"


def test_a_branch_pushed_from_another_checked_out_is_judged_as_itself(tmp_path):
    project, env = _judging(tmp_path)
    _git(project, env, "switch", "-q", "-c", "faulty")
    (project / "FAULT").write_text("committed\n", encoding="utf-8")
    _git(project, env, "add", "FAULT")
    _git(project, env, "commit", "-q", "-m", "a fault")
    _git(project, env, "switch", "-q", "main")
    assert _pushing(project, env, "faulty").returncode == 1
    assert _pushing(project, env, "main").returncode == 0


def test_the_version_the_commit_pushed_records_is_the_one_compared(tmp_path):
    project, env = _judging(tmp_path)
    (project / ".copier-answers.yml").write_text("_commit: v0.31.0\n", encoding="utf-8")
    _git(project, env, "commit", "-q", "-am", "update to v0.31.0")
    (project / ".copier-answers.yml").write_text("_commit: v0.30.0\n", encoding="utf-8")
    result = _pushing(project, env)
    assert result.returncode == 1 and "the project is on v0.31.0." in result.stdout, result.stdout + result.stderr


def test_a_clean_tree_at_the_commit_pushed_is_judged_in_place_and_nothing_is_left(tmp_path):
    project, env = _judging(tmp_path)
    (project / "FAULT").write_text("not committed\n", encoding="utf-8")
    assert _pushing(project, env).returncode == 0
    (project / "FAULT").unlink()
    (tmp_path / "checks").unlink()
    assert _pushing(project, env).returncode == 0
    assert (tmp_path / "checks").read_text(encoding="utf-8").split() == [
        "manifests", ".", "boundaries", ".", "plan", ".", "hygiene", "."]
    assert _git(project, env, "worktree", "list", "--porcelain").count("worktree ") == 1, "a worktree left"
    assert _git(project, env, "status", "--porcelain") == "", "a file left in the project"


def _dirty(project: Path) -> None:
    (project / "draft").write_text("not committed\n", encoding="utf-8")


def _left(project: Path) -> list[str]:
    folder = project / ".git" / "nstack"
    return sorted(path.name for path in folder.iterdir()) if folder.is_dir() else []


def test_where_git_makes_no_worktree_the_files_here_are_judged_and_the_hook_says_so(tmp_path):
    """An agent tool's sandbox keeps `.git/worktrees` read-only (`playbooks/verification.md`): a push
    beside a file left uncommitted is judged as it was before D408, never refused for that file."""
    project, env = _judging(tmp_path)
    _dirty(project)
    (project / ".git" / "worktrees").write_text("no folder can be made here\n", encoding="utf-8")
    result = _pushing(project, env)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Judged: the files here, not the commit pushed" in result.stdout, result.stdout
    assert "CI judges the commit" in result.stdout and "Judged: the commit pushed" not in result.stdout
    assert (tmp_path / "checks").read_text(encoding="utf-8").split()[1] == "."
    assert (project / "draft").exists() and (project / ".git" / "HEAD").exists(), "the clone is left as it was"
    assert _left(project) == []
    (project / "FAULT").write_text("not committed\n", encoding="utf-8")
    assert _pushing(project, env).returncode == 1, "judged in place, the files here count"


def test_no_hook_of_the_project_runs_on_the_commit_judged_apart(tmp_path):
    project, env = _judging(tmp_path)
    for name in ("post-checkout", "post-index-change"):
        hook = project / ".git" / "hooks" / name
        hook.parent.mkdir(exist_ok=True)
        hook.write_text(f'#!/bin/sh\ncase "$PWD" in */nstack/pushed*) echo {name} >> "{tmp_path}/ran";; esac\n',
                        encoding="utf-8")
        hook.chmod(0o755)
    _dirty(project)
    result = _pushing(project, env)
    assert result.returncode == 0 and "Judged: the commit pushed" in result.stdout, result.stdout + result.stderr
    assert not (tmp_path / "ran").exists(), (tmp_path / "ran").read_text(encoding="utf-8")


def test_a_push_from_a_linked_worktree_leaves_the_clone_and_its_worktrees_as_they_were(tmp_path):
    """Git hands the hook of a linked worktree its GIT_DIR. A worktree whose folder is away (a drive not
    mounted) keeps its registration."""
    project, env = _judging(tmp_path)
    _git(project, env, "worktree", "add", "-q", "-b", "away", str(tmp_path / "away"))
    (tmp_path / "away").rename(tmp_path / "unmounted")
    linked = tmp_path / "linked"
    _git(project, env, "worktree", "add", "-q", "-b", "side", str(linked))
    (project / ".git" / "nstack").mkdir(exist_ok=True)
    (project / ".git" / "nstack" / "attest").write_text("kept\n", encoding="utf-8")
    _dirty(linked)
    before = _git(project, env, "worktree", "list", "--porcelain")
    result = _pushing(linked, {**env, "GIT_DIR": str(project / ".git" / "worktrees" / "linked")})
    assert result.returncode == 0 and "Judged: the commit pushed" in result.stdout, result.stdout + result.stderr
    assert _git(project, env, "worktree", "list", "--porcelain") == before
    judged = (tmp_path / "checks").read_text(encoding="utf-8").split()[1]
    assert Path(judged).parent == project / ".git" / "nstack", "apart in the clone's own git folder"
    assert _left(project) == ["attest"]


def test_a_push_stopped_removes_the_commit_it_judged_apart(tmp_path):
    project, env = _judging(tmp_path)
    _dirty(project)
    stub = tmp_path / "bin" / "nstack"
    stub.write_text(stub.read_text(encoding="utf-8") + f'touch "{tmp_path}/judging"; sleep 1\n', encoding="utf-8")
    script = subprocess.Popen(["sh", ".nstack/fitness-before-push.sh"], cwd=project, stdout=subprocess.DEVNULL,
                              env={**env, "PRE_COMMIT_TO_REF": _git(project, env, "rev-parse", "HEAD")})
    deadline = time.monotonic() + 10
    while not (tmp_path / "judging").exists() and time.monotonic() < deadline:
        time.sleep(0.02)
    assert len(_left(project)) == 1, "the commit, while it is judged"
    script.terminate()
    assert script.wait(timeout=10) != 0
    assert _left(project) == [] and _git(project, env, "worktree", "list", "--porcelain").count("worktree ") == 1


def test_what_was_judged_is_shown_on_a_push_that_passes(tmp_path):
    """pre-commit hides what a hook that passes says, unless the hook asks: a push judged on the files
    here would then look like one judged on its commit."""
    project, env = _judging(tmp_path)
    (project / ".pre-commit-config.yaml").write_text(
        yaml.safe_dump({"repos": [{"repo": "local", "hooks": [_declared()]}]}), encoding="utf-8")
    _git(project, env, "add", "-A")
    _git(project, env, "commit", "-q", "-m", "hook")
    _dirty(project)
    result = subprocess.run([sys.executable, "-m", "pre_commit", "run", "--all-files", "--hook-stage", "pre-push"],
                            cwd=project, capture_output=True, text=True, timeout=60,
                            env={**env, "PRE_COMMIT_HOME": str(tmp_path / "pre-commit")})
    assert result.returncode == 0 and "Judged: the commit pushed" in result.stdout, result.stdout + result.stderr


@pytest.mark.parametrize("where", ["the clone", "a linked worktree"])
def test_a_push_from_a_commit_s_hook_leaves_what_a_person_staged(tmp_path, where):
    """Git hands a commit's hooks the index it commits, GIT_INDEX_FILE: a post-commit hook that pushes
    would have the commit judged apart written over it, and what was staged lost."""
    project, env = _judging(tmp_path)
    for name in ("a", "c"):
        (project / name).write_text("one\n", encoding="utf-8")
    _git(project, env, "add", "-A")
    _git(project, env, "commit", "-q", "-m", "files")
    here = project
    if where == "a linked worktree":
        here = tmp_path / "linked"
        _git(project, env, "worktree", "add", "-q", "-b", "side", str(here))
    hook = project / ".git" / "hooks" / "post-commit"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(f'#!/bin/sh\nPRE_COMMIT_TO_REF=$(git rev-parse HEAD) sh .nstack/fitness-before-push.sh > "{tmp_path}/said" 2>&1\n',
                    encoding="utf-8")
    hook.chmod(0o755)
    (here / "a").write_text("staged\n", encoding="utf-8")
    _git(here, env, "add", "a")
    (here / "c").write_text("two\n", encoding="utf-8")
    _git(here, env, "commit", "-q", "-m", "c alone", "--", "c")
    said = (tmp_path / "said").read_text(encoding="utf-8")
    assert "Judged: the commit pushed" in said, said
    assert _git(here, env, "status", "--porcelain") == "M  a", "what was staged is still staged, and nothing else"


def test_a_cdpath_of_the_person_s_never_moves_the_commit_judged_apart(tmp_path):
    project, env = _judging(tmp_path)
    (tmp_path / "elsewhere" / ".git").mkdir(parents=True)
    _dirty(project)
    result = _pushing(project, {**env, "CDPATH": str(tmp_path / "elsewhere")})
    assert result.returncode == 0 and "Judged: the commit pushed" in result.stdout, result.stdout + result.stderr
    assert not (tmp_path / "elsewhere" / ".git" / "nstack").exists(), "a folder left in another repository"
    assert Path((tmp_path / "checks").read_text(encoding="utf-8").split()[1]).parent == project / ".git" / "nstack"
