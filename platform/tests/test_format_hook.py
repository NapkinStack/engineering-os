"""D316 (#593): downstream, a red `cargo fmt --check` was seen only at attest, after the push and the
verifier's round: no hook ran the formatter a module declares. A module now declares it as its
`format` verb, and the pre-commit hook nstack-format runs it on the modules whose files are staged.
Where nstack, or the module's own tool, is missing, it says so and lets the commit go: CI judges."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from test_guardrails import VALID, degrade, write_module

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "skeleton" / ".pre-commit-config.yaml"
UGLY = "! grep -q ugly src/page.txt"  # a formatter's check: fails on what it would rewrite
ENV = {"GIT_AUTHOR_NAME": "P", "GIT_AUTHOR_EMAIL": "p@example.com",
       "GIT_COMMITTER_NAME": "P", "GIT_COMMITTER_EMAIL": "p@example.com"}


def _hook() -> dict:
    for repo in yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["repos"]:
        for hook in repo["hooks"]:
            if hook["id"] == "nstack-format":
                return hook
    raise AssertionError("no nstack-format hook")


def _project(tmp_path: Path, formats: dict[str, str | None]) -> Path:
    project = tmp_path / "project"
    (project / ".nstack").mkdir(parents=True)
    script = ROOT / "skeleton" / ".nstack" / "format-before-commit.sh"
    (project / ".nstack" / script.name).write_bytes(script.read_bytes())
    for name, command in formats.items():
        commands = {"check": "true", "test": "true", **({"format": command} if command else {})}
        write_module(project, name, degrade(module__name=name, commands=commands), {"src/page.txt": "neat\n"})
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=project, check=True)
    subprocess.run(["git", "add", "-A"], cwd=project, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "base"], cwd=project, check=True, env={**os.environ, **ENV})
    return project


def _commit(project: Path, staged: dict[str, str], engine: bool = True) -> subprocess.CompletedProcess:
    for path, content in staged.items():
        (project / path).write_text(content, encoding="utf-8")
        subprocess.run(["git", "add", path], cwd=project, check=True)
    nstack = Path(sys.executable).parent  # this checkout's engine, never one elsewhere on PATH
    path = f"{nstack}:/usr/bin:/bin" if engine else "/usr/bin:/bin"
    return subprocess.run(["sh", "-c", _hook()["entry"]], cwd=project, capture_output=True, text=True,
                          env={**os.environ, "PATH": path}, timeout=120)


def test_the_hook_runs_at_a_commit_and_judges_what_is_staged():
    hook = _hook()
    assert hook["stages"] == ["pre-commit"] and hook["language"] == "system" and hook["pass_filenames"] is False


def test_a_staged_module_not_formatted_is_refused_by_name(tmp_path):
    project = _project(tmp_path, {"billing": UGLY, "orders": UGLY})
    done = _commit(project, {"modules/billing/src/page.txt": "ugly\n"})
    assert done.returncode == 1, done.stdout + done.stderr
    assert "not formatted: billing." in done.stdout and "Action:" in done.stdout


def test_a_formatted_module_passes(tmp_path):
    project = _project(tmp_path, {"billing": UGLY})
    done = _commit(project, {"modules/billing/src/page.txt": "neater\n"})
    assert done.returncode == 0, done.stdout + done.stderr
    assert "billing: ! grep -q ugly src/page.txt" in done.stderr, "the module's own command, from its folder"


def test_only_the_modules_whose_files_are_staged_are_judged(tmp_path):
    project = _project(tmp_path, {"bill": UGLY, "billing": UGLY, "orders": UGLY})
    (project / "modules/orders/src/page.txt").write_text("ugly\n", encoding="utf-8")  # changed, not staged
    (project / "modules/bill/src/page.txt").write_text("ugly\n", encoding="utf-8")  # a folder billing's begins with
    done = _commit(project, {"modules/billing/src/page.txt": "neater\n"})
    assert done.returncode == 0, done.stdout + done.stderr
    assert "orders" not in done.stdout + done.stderr and "-> bill:" not in done.stderr


def test_every_staged_module_is_judged_whatever_its_formatter_reads(tmp_path):
    """A formatter reading its standard input never takes the list of modules still to judge."""
    project = _project(tmp_path, {"billing": "cat >/dev/null; " + UGLY, "orders": UGLY})
    done = _commit(project, {"modules/billing/src/page.txt": "neater\n", "modules/orders/src/page.txt": "ugly\n"})
    assert done.returncode == 1 and "not formatted: orders." in done.stdout, done.stdout + done.stderr


def test_a_path_git_would_quote_is_judged(tmp_path):
    project = _project(tmp_path, {"billing": "! grep -rq ugly src"})
    done = _commit(project, {"modules/billing/src/café.txt": "ugly\n"})
    assert done.returncode == 1 and "not formatted: billing." in done.stdout, done.stdout + done.stderr


def test_an_engine_older_than_the_verb_lets_the_commit_go(tmp_path):
    """An engine that predates `format` refuses it as an unknown command: never a commit refused for that."""
    project = _project(tmp_path, {"billing": UGLY})
    old = tmp_path / "old"
    old.mkdir()
    (old / "nstack").write_text('#!/bin/sh\n[ "$1" = format ] && exit 2\nexit 0\n', encoding="utf-8")
    (old / "nstack").chmod(0o755)
    (project / "modules/billing/src/page.txt").write_text("ugly\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=project, check=True)
    done = subprocess.run(["sh", "-c", _hook()["entry"]], cwd=project, capture_output=True, text=True,
                          env={**os.environ, "PATH": f"{old}:/usr/bin:/bin"}, timeout=60)
    assert done.returncode == 0 and "this nstack has no format verb" in done.stdout, done.stdout + done.stderr


@pytest.mark.parametrize("formats, said", [
    ({"billing": "no-such-formatter --check"}, "billing: its formatter is not installed here: judged in CI"),
    ({"billing": None}, "billing: format not declared, no formatter to run"),
])
def test_a_formatter_missing_here_or_undeclared_lets_the_commit_go(tmp_path, formats, said):
    project = _project(tmp_path, formats)
    done = _commit(project, {"modules/billing/src/page.txt": "ugly\n"})
    assert done.returncode == 0, done.stdout + done.stderr
    assert said in done.stdout + done.stderr


def test_without_nstack_the_commit_goes_and_ci_judges(tmp_path):
    project = _project(tmp_path, {"billing": UGLY})
    done = _commit(project, {"modules/billing/src/page.txt": "ugly\n"}, engine=False)
    assert done.returncode == 0 and "nstack is not installed: formatting is judged in CI" in done.stdout


def test_module_checks_runs_the_formatter_too():
    """The one line a module declares is judged in CI as at the commit: before check, after bootstrap."""
    script = (ROOT / "skeleton" / ".nstack" / "check-modules.sh").read_text(encoding="utf-8")
    assert 'nstack bootstrap "$MODULE" && nstack format "$MODULE" && nstack check "$MODULE"' in script


def test_its_case_arms_open_with_a_parenthesis_for_macos_sh():
    """macOS's /bin/sh is bash 3.2, which refuses a `pattern)` arm of a `case` inside `$(…)` — « syntax
    error near unexpected token `;;' » —, so every commit failed on a Mac while CI's dash said nothing.
    The `(pattern)` form, POSIX too, is read by both; this test says so where no bash 3.2 runs."""
    script = (ROOT / "skeleton" / ".nstack" / "format-before-commit.sh").read_text(encoding="utf-8")
    arms, inside = [], False
    for line in (raw.strip() for raw in script.splitlines()):
        if line.startswith("case ") and line.endswith(" in"):
            inside = True
        elif line == "esac":
            inside = False
        elif inside and line and not line.startswith("#"):
            arms.append(line)
    assert len(arms) == 3, arms
    assert all(arm.startswith("(") for arm in arms), arms


def test_the_shipped_scripts_parse_with_this_machines_shell():
    """Each shipped script read by the shell its first line names, as this machine has it: where `sh`
    is bash 3.2 — a Mac —, a script it cannot read fails here before any project meets it."""
    for script in sorted((ROOT / "skeleton" / ".nstack").glob("*.sh")):
        first = script.read_text(encoding="utf-8").splitlines()[0]
        shell = "bash" if first.endswith("bash") else "sh"
        done = subprocess.run([shell, "-n", str(script)], capture_output=True, text=True)
        assert done.returncode == 0, f"{script.name} ({shell}): {done.stderr}"
