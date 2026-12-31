"""What `nstack plan --json` says of an invented project, and its repository on disk."""

import subprocess
from pathlib import Path


def git_project(folder: Path) -> Path:
    """One commit on `main`, and a remote nobody asks."""
    root = folder / "acme"
    root.mkdir()
    for args in (("init", "-q", "-b", "main"), ("remote", "add", "origin", "https://github.example/acme.git"),
                 ("-c", "user.name=Invented Tester", "-c", "user.email=invented@example.invalid", "-c", "commit.gpgsign=false",
                  "commit", "-q", "--allow-empty", "-m", "Initial")):
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)
    return root


def _planned(ident: str, state: str | None = "ready", **more: object) -> dict:
    return {"id": ident, "title": f"Title {ident}", "module": None, "state": state, "acceptance": [], **more}


def _cycle(name: str = "20-short-name", **more: object) -> dict:
    """One cycle of the plan, as nstack writes it: D1 to D3 ready and D4 accepted, in two lots."""
    return {
        "number": int(name.split("-", 1)[0]),
        "name": name,
        "title": f"Cycle {name}",
        "goal": None,
        "status": "accepted",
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
