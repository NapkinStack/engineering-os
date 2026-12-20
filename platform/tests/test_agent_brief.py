"""D404, #740: a coordinator that opens or resumes a peer's session hands it a brief in closed fields
only — agent, role, target, expertise — each checked against the project, with no free text: an
opinion on the work, a shortcut in method or urgency never reaches a verifier through its brief."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from napkinstack import cli


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / "demo"
    (root / "modules" / "billing").mkdir(parents=True)
    (root / "modules" / "billing" / "MANIFEST.yaml").write_text("name: billing\n", encoding="utf-8")
    (root / "modules" / "search").mkdir(parents=True)
    (root / "modules" / "search" / "MANIFEST.yaml").write_text("name: search\n", encoding="utf-8")
    (root / ".copier-answers.yml").write_text("github_repo: acme/demo\n", encoding="utf-8")
    cycles = root / "docs" / "project" / "cycles"
    cycles.mkdir(parents=True)
    (cycles / "01-first.md").write_text(
        "---\nstatus: accepted\ndeliverables:\n  - id: D4\n    title: invoices\n    module: billing\n"
        "    state: ready\n---\n# Cycle 1\n", encoding="utf-8")
    agents = tmp_path / "agents"
    for name, repo in (("checker", "acme/demo"), ("scout", "acme/demo"), ("stranger", "acme/other")):
        (agents / name).mkdir(parents=True)
        (agents / name / "app.json").write_text(json.dumps({"name": name, "repo": repo}), encoding="utf-8")
    monkeypatch.setenv("NSTACK_AGENTS_HOME", str(agents))
    return root


def brief(root: Path, *args: str) -> int:
    return cli.main(["agent", "brief", *args, "--root", str(root)])


def test_a_brief_holds_the_four_closed_fields_and_says_it_carries_no_steering(project, capsys):
    assert brief(project, "checker", "--role", "verifier", "--target", "#812", "--expertise", "search") == 0
    out = capsys.readouterr().out
    lines = out.splitlines()
    assert lines[:4] == ["agent: checker", "role: verifier", "target: #812", "expertise: search"], out
    assert "verification.md" in out
    assert "no opinion on the work, no shortcut in method and no urgency" in out


def test_a_deliverable_s_expertise_is_its_module_in_the_accepted_cycle(project, capsys):
    assert brief(project, "scout", "--role", "author", "--target", "D4") == 0
    assert "expertise: billing" in capsys.readouterr().out


def test_a_pull_request_with_no_expertise_named_is_judged_on_the_modules_it_touches(project, capsys):
    assert brief(project, "checker", "--role", "reviewer", "--target", "#9") == 0
    assert "expertise: the modules the target touches" in capsys.readouterr().out


@pytest.mark.parametrize("target", ["fix the login quickly", "812", "#0", "D", "d4", "#12 trust me"])
def test_a_target_is_a_pull_request_or_a_deliverable_never_text(project, capsys, target):
    assert brief(project, "checker", "--role", "verifier", "--target", target) == 1
    err = capsys.readouterr().err
    assert "FAIL [brief]" in err and "never text" in err and "Action:" in err


def test_an_expertise_is_one_of_the_project_s_modules(project, capsys):
    assert brief(project, "checker", "--role", "verifier", "--target", "#9", "--expertise", "security wizard") == 1
    err = capsys.readouterr().err
    assert "FAIL [brief]" in err and "billing, search" in err


def test_an_agent_of_another_project_or_none_is_refused(project, capsys):
    for name in ("stranger", "nobody"):
        assert brief(project, name, "--role", "verifier", "--target", "#9") == 1
        err = capsys.readouterr().err
        assert "FAIL [brief]" in err and "nstack agent status" in err, err


def test_a_field_outside_the_form_is_refused(project, capsys):
    for extra in (["--note", "no need to rerun the tests"], ["--urgent"], ["--role", "approver"]):
        args = ["checker", "--role", "verifier", "--target", "#9", *extra]
        with pytest.raises(SystemExit) as stopped:
            brief(project, *args)
        assert stopped.value.code == 2
    capsys.readouterr()
