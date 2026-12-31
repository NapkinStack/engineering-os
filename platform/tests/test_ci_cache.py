"""A job whose token can write restores no cache (D465, #854).

GitHub shares a branch's caches between its workflows and never verifies what they hold: what the module checks
run, a project's code and its dependencies, can write there. A job that installs the engine from such a cache
runs it with its own token.
"""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = sorted((*ROOT.glob("skeleton/.github/workflows/*.yml*"), *ROOT.glob(".github/workflows/*.yml")))
CACHES = ("actions/cache@", "actions/cache/restore@")


def writes(permissions) -> bool:
    """Permissions written nowhere are the repository's default, which may write."""
    if isinstance(permissions, dict):
        return "write" in permissions.values()
    return permissions != "read-all"


def restoring(workflow: dict) -> list[str]:
    """The jobs whose token can write and which restore a cache, each with the step that does."""
    found = []
    for name, job in workflow["jobs"].items():
        if not writes(job.get("permissions", workflow.get("permissions"))):
            continue
        for step in job.get("steps", []):
            uses = str(step.get("uses", ""))
            off = (step.get("with") or {}).get("enable-cache") is False
            if uses.startswith(CACHES) or uses.startswith("astral-sh/setup-uv@") and not off:
                found.append(f"{name}: {uses.split('@')[0]}")
    return found


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda path: str(path.relative_to(ROOT)))
def test_a_job_that_can_write_restores_no_cache(path):
    found = restoring(yaml.safe_load(path.read_text(encoding="utf-8")))
    assert not found, (f"{path.name}: {found} restore a cache with a token that writes. "
                       "Action: `with: enable-cache: false` on setup-uv, no actions/cache in that job.")


@pytest.mark.parametrize("permissions, step, expected", [
    ({"issues": "write"}, {"uses": "astral-sh/setup-uv@x"}, True),
    ("write-all", {"uses": "actions/cache@x"}, True),
    ({"issues": "write"}, {"uses": "astral-sh/setup-uv@x", "with": {"enable-cache": False}}, False),
    (None, {"uses": "astral-sh/setup-uv@x"}, True),
    ("read-all", {"uses": "astral-sh/setup-uv@x"}, False),
    ({}, {"uses": "astral-sh/setup-uv@x"}, False),
    ({"contents": "read"}, {"uses": "astral-sh/setup-uv@x"}, False),
])
@pytest.mark.parametrize("level", ["job", "workflow"])
def test_the_reading_sees_both_levels_and_both_actions(level, permissions, step, expected):
    job = {"steps": [step]}
    workflow = {"jobs": {"one": job}}
    (job if level == "job" else workflow)["permissions"] = permissions
    assert bool(restoring(workflow)) is expected
