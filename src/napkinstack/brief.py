"""`nstack agent brief`: the brief a coordinator hands a peer's session, in closed fields only (D404, #740).

A coordinator that opens or resumes a peer's session — an author, a verifier, a reviewer — gives it
what to work on, never how to judge it: an opinion on the work, a shortcut in method or urgency in a
brief steers a verifier's reading, and nobody else sees it. So the brief has four fields, each
checked against the project — the agent, its role, its target, its expertise — and no free text;
what the coordinator wants to flag goes in a message or a comment others can see and contest."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from napkinstack import agent, modules
from napkinstack.fitness import plan

ROLES = ("author", "verifier", "reviewer")
TARGET = re.compile(r"#[1-9][0-9]*|D[1-9][0-9]*")
PLAYBOOK = {"author": ".nstack/playbooks/coordination.md (Assign) and .nstack/handbook/05-workflow.md",
            "verifier": ".nstack/playbooks/verification.md",
            "reviewer": ".nstack/handbook/07-governance.md (Where another agent approves)"}


def _fail(why: str, action: str) -> int:
    print(f"FAIL [brief] {why}\n      Action: {action}", file=sys.stderr)
    return 1


def brief(root: Path, name: str, role: str, target: str, expertise: list[str] | None) -> int:
    app = agent._load(name)
    repo = agent._project(root)
    if app is None or not repo or app.get("repo") != repo:
        return _fail(f"{name} is not one of this project's agents: a brief names one of them.",
                     "nstack agent status lists them; a person adds one with nstack agent add.")
    if not TARGET.fullmatch(target):
        return _fail(f"target '{target}' is neither a pull request (#12) nor a deliverable (D4): a target is never text.",
                     "name the pull request's number or the deliverable's id.")
    known = sorted(modules._modules(root))
    if expertise:
        unknown = [one for one in expertise if one not in known]
        if unknown:
            return _fail(f"expertise {', '.join(unknown)} is not one of this project's modules "
                         f"({', '.join(known) or 'none'}): expertise is taken from the project, never written.",
                         "name a module, or leave --expertise out.")
        chosen = expertise
    else:
        chosen = _derived(root, target)
    print(f"agent: {name}\nrole: {role}\ntarget: {target}\n"
          f"expertise: {', '.join(chosen) if chosen else 'the modules the target touches'}\n"
          f"read: {PLAYBOOK[role]}\n"
          "Resume from your note if you have one. This brief carries no opinion on the work, no shortcut in method "
          "and no urgency: what the coordinator flags is in a message or a comment you can read and contest.")
    return 0


def _derived(root: Path, target: str) -> list[str]:
    """A deliverable's module, as the accepted cycle names it; a pull request's is the files it touches."""
    if not target.startswith("D"):
        return []
    cycle = plan.accepted_cycle(root)
    items = cycle[1].get("deliverables") if cycle else None
    for item in items if isinstance(items, list) else []:
        if isinstance(item, dict) and str(item.get("id")) == target and isinstance(item.get("module"), str):
            return [item["module"]]
    return []
