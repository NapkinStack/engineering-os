"""An invented project on disk: a git repository, and scripts answering for nstack and gh."""

import json
import os
import subprocess
from pathlib import Path

# `plan-scenario.json` says what the fake nstack answers; latin-1 carries bytes that are no UTF-8.
FAKE_PLAN = r"""#!/usr/bin/env python3
import json
import sys
from pathlib import Path

scenario = json.loads((Path(__file__).parent / "plan-scenario.json").read_text(encoding="utf-8"))
sys.stdout.buffer.write(scenario.get("plan", "").encode("latin-1"))
sys.stderr.buffer.write(scenario.get("err", "").encode("latin-1"))
sys.exit(scenario.get("exit", 0))
"""


FAKE_GH = r"""#!/usr/bin/env python3
import json
import sys
from pathlib import Path

scenario = json.loads((Path(__file__).parent / "gh-scenario.json").read_text(encoding="utf-8"))
args = sys.argv[1:]
kind = "issues"
if args[:2] == ["pr", "list"]:
    kind = "merged" if "--state" in args and args[args.index("--state") + 1] == "merged" else "open"
entry = scenario.get(kind, {})
if entry.get("exit"):
    print("secret output", file=sys.stderr)
    sys.exit(entry["exit"])
sys.stdout.write(entry.get("output", "[]"))
"""


def _git(root: Path, *args: str, input_text: str | None = None) -> None:
    env = dict(os.environ)
    env.update(
        {"GIT_AUTHOR_DATE": "2026-01-06T12:00:00+00:00", "GIT_COMMITTER_DATE": "2026-01-06T12:00:00+00:00"}
    )
    result = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "-c",
            "user.name=Invented Tester",
            "-c",
            "user.email=invented@example.invalid",
            *args,
        ],
        capture_output=True,
        text=True,
        input=input_text,
        env=env,
    )
    assert result.returncode == 0, result.stderr


def _commit(root: Path, message: str, name: str = "file.txt") -> None:
    (root / name).write_text(f"{name} {message[:12]}\n")
    _git(root, "add", name)
    _git(root, "commit", "-q", "-F", "-", input_text=message)


def _script(tmp_path: Path, name: str, text: str, scenario_name: str, scenario: dict) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)
    (tmp_path / scenario_name).write_text(json.dumps(scenario), encoding="utf-8")
    return path


def _pr(number: int, deliverable: str, draft: bool = False) -> dict:
    return {
        "number": number,
        "author": {"login": "ada"},
        "isDraft": draft,
        "body": f"Deliverable: {deliverable}\n",
        "createdAt": "2026-01-06T12:00:00+00:00",
        "mergedAt": None,
    }


def _planned(ident: str, state: str | None = "ready", **more: object) -> dict:
    return {"id": ident, "title": f"Title {ident}", "module": None, "state": state, "acceptance": [], **more}


def _cycle(name: str = "20-short-name", **more: object) -> dict:
    """One cycle of the plan, as nstack writes it: D1 to D3 ready and D4 accepted, in two lots."""
    return {
        "number": int(name.split("-", 1)[0]),
        "name": name,
        "title": f"Cycle {name}",
        "goal": None,
        "status": "open",
        "start": "2026-01-05",
        "end": "2026-01-12",
        "ended_on": None,
        "outcome": None,
        "deliverables": [*map(_planned, ("D1", "D2", "D3")), _planned("D4", "accepted")],
        "lots": [
            {"id": "L1", "deliverables": ["D1", "D2"], "after": []},
            {"id": "L2", "deliverables": ["D3", "D4"], "after": ["L1"]},
        ],
        "lots_problem": None,
        **more,
    }


def _hold(ident: str, state: str, agent: str | None = None, *merges: int | None) -> dict:
    return {
        "id": ident,
        "state": state,
        "person": "Grace" if state in ("held", "stale", "delivered", "accepted") else None,
        "agents": [agent] if agent else [],
        "merges": [{"commit": "a" * 40, "pull_request": number} for number in merges],
    }


def _base_plan() -> dict:
    """D1 delivered by pull request 5, D2 free, D3 held."""
    return {
        "schema": 1,
        "needs_you": ["Approve D2"],
        "needs_you_unknown": None,
        "checks": {"passed": True, "said": "Plan: compliant."},
        "cycle": {"name": "20-short-name"},
        "holds": {
            "unread": None,
            "deliverables": [
                _hold("D3", "held", "ada[bot]"),
                _hold("D1", "delivered", None, 5),
                _hold("D2", "free"),
            ],
        },
    }


def _acme(
    tmp_path: Path, plan: dict, commit_message: str = "Initial (#5)\n\nDeliverable: D1\n"
) -> tuple[Path, Path, Path]:
    """The project on disk and its two commands; `plan` gets one cycle when it lists none."""
    root = tmp_path / "acme"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "remote", "add", "origin", "https://github.example/acme.git")
    _commit(root, commit_message)
    plan.setdefault("cycles", [_cycle()])
    plan_command = _script(tmp_path, "fake-plan", FAKE_PLAN, "plan-scenario.json", {"plan": json.dumps(plan)})
    forge_command = _script(tmp_path, "fake-gh", FAKE_GH, "gh-scenario.json", {})
    return root, plan_command, forge_command
