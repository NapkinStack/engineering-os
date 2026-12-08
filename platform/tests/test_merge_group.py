"""#677: doctor's G22 accepts a merge queue in place of branches kept up to date, but a queue runs
only the workflows that trigger on `merge_group`; none did, so every entry waited on required checks
that never reported, and timed out. On a group, the jobs that judge the tree run; the jobs that judge
the pull request are skipped by their `if`, which GitHub reports as success for a required check."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from napkinstack import doctor

WORKFLOWS = Path(__file__).resolve().parents[2] / "skeleton" / ".github" / "workflows"
REQUIRED = ("governance.yml", "module-checks.yml", "pull-request.yml")


def _load(name):
    flow = yaml.safe_load((WORKFLOWS / name).read_text())
    return flow, flow.get("on", flow.get(True))


@pytest.mark.parametrize("name", REQUIRED)
def test_every_workflow_of_a_required_check_runs_on_a_queue_entry(name):
    _, on = _load(name)
    assert "merge_group" in on, f"{name}: no merge_group trigger"


def test_the_jobs_that_judge_the_pull_request_are_skipped_on_a_group():
    governance, _ = _load("governance.yml")
    assert governance["jobs"]["scope"]["if"] == "github.event_name == 'pull_request'"
    pull_request, _ = _load("pull-request.yml")
    assert pull_request["jobs"]["description"]["if"] == "github.event_name == 'pull_request'"
    assert "github.ref" in pull_request["concurrency"]["group"], "a group has no pull request number"


def test_the_jobs_that_judge_the_tree_compare_with_the_group_s_base():
    governance, _ = _load("governance.yml")
    hooks = next(step for step in governance["jobs"]["hooks"]["steps"] if step.get("name") == "No private session link in a message")
    assert "merge_group.base_sha" in hooks["env"]["BASE"]
    modules, _ = _load("module-checks.yml")
    every = next(step for step in modules["jobs"]["checks"]["steps"] if step.get("name") == "Every changed module")
    assert "merge_group.base_sha" in every["env"]["BASE"]
    script = (WORKFLOWS.parents[1] / ".nstack" / "check-modules.sh").read_text()
    assert "merge_group" in script, "a group's base not found is an error, as a pull request's"


class Queue:
    """A branch protected by a merge queue, branches not required up to date."""

    def __init__(self, root, local_checks=False):
        self.root = root
        self.checks = [{"context": doctor.LOCAL_CHECKS}] if local_checks else []

    def get(self, path, missing=False):
        if path == "":
            return {"default_branch": "main"}
        if path.startswith("/rules/branches/"):
            return [{"type": "merge_queue", "parameters": {}},
                    {"type": "required_status_checks", "parameters": {
                        "required_status_checks": self.checks,
                        "strict_required_status_checks_policy": getattr(self, "strict", False)}}]
        return {}


def _project(tmp_path, trigger=True):
    flows = tmp_path / ".github" / "workflows"
    flows.mkdir(parents=True)
    for name in REQUIRED:
        text = (WORKFLOWS / name).read_text()
        flows.joinpath(name).write_text(text if trigger else text.replace("  merge_group:\n", ""))
    return tmp_path


def test_g22_accepts_a_queue_the_workflows_run_on(tmp_path):
    assert doctor.CHECKS["G22"](Queue(_project(tmp_path))) is True


def test_g22_refuses_a_queue_no_workflow_runs_on_and_names_the_fix(tmp_path):
    with pytest.raises(doctor.Gap, match="merge_group") as gap:
        doctor.CHECKS["G22"](Queue(_project(tmp_path, trigger=False)))
    assert "nstack update" in str(gap.value), gap.value


def test_a_queue_with_the_local_checks_required_is_a_gap_even_beside_up_to_date(tmp_path):
    """Nothing posts the status on the commit a queue makes: a configuration that always fails."""
    queue = Queue(_project(tmp_path), local_checks=True)
    with pytest.raises(doctor.Gap, match="time out") as gap:
        doctor.CHECKS["G22"](queue)
    assert "branches up to date" in str(gap.value), gap.value
    queue.strict = True
    with pytest.raises(doctor.Gap, match="nstack / local checks"):
        doctor.CHECKS["G22"](queue)


def test_g22_refuses_a_queue_whose_workflow_is_not_found(tmp_path):
    root = _project(tmp_path)
    (root / ".github" / "workflows" / "module-checks.yml").rename(root / ".github" / "workflows" / "modules.yml")
    with pytest.raises(doctor.Gap, match="module-checks.yml"):
        doctor.CHECKS["G22"](Queue(root))
