"""The module checks: one job, `Module checks`, running the framework's script (ADR-0005).

The required check keeps its name (G4). The job starts on a clean checkout and the script ends
each module with its `clean` verb on a self-hosted runner, even after a failure (D106) — GitHub's
hosted machines are thrown away after each job, a self-hosted runner keeps what a job left.
What the script does with a failing module is run by platform/tests/run.sh.
"""

import os
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / "skeleton/.github/workflows/module-checks.yml"
SCRIPT = ROOT / "skeleton/.nstack/check-modules.sh"
TEMPLATE = ROOT / "src/napkinstack/templates/module/MANIFEST.yaml"


def jobs():
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]


def test_the_module_checks_are_one_job_under_the_required_name():
    assert [job["name"] for job in jobs().values()] == ["Module checks"], (
        "each job is billed at least a minute; the required name is `Module checks` (G4, ADR-0005)")


def test_the_job_starts_on_a_clean_checkout_and_runs_the_framework_s_script():
    steps = next(iter(jobs().values()))["steps"]
    checkout = next(step for step in steps if str(step.get("uses", "")).startswith("actions/checkout@"))
    assert checkout["with"]["clean"] is True, "a project could turn the start's cleaning off unseen"
    assert any("bash .nstack/check-modules.sh" in str(step.get("run", "")) for step in steps)


def test_a_self_hosted_runner_needs_no_yaml_tool():
    for path in (WORKFLOW, SCRIPT):
        assert "yq" not in path.read_text(encoding="utf-8").split(), f"{path.name} calls yq"


def test_the_script_cleans_on_a_self_hosted_runner_only():
    text = SCRIPT.read_text(encoding="utf-8")
    assert 'nstack clean "$MODULE"' in text and "self-hosted" in text


def test_the_module_template_offers_the_verb():
    assert "#  clean:" in TEMPLATE.read_text(encoding="utf-8")


def test_the_script_writes_each_module_s_result_and_seconds_where_attest_asks(tmp_path):
    """D415 (#627, PDR-0029 §4.1): a file of its own, never read from the log, where a module may print anything."""
    (tmp_path / "bin").mkdir()
    fake = tmp_path / "bin/nstack"
    fake.write_text("#!/usr/bin/env bash\n"
                    "case \"$1 $2\" in\n"
                    "  'modules --root') printf 'slow\\tm/slow\\nbad\\tm/bad\\n';;\n"
                    "  'test slow') sleep 2.1; printf 'ghost\\t1\\t1\\n' >> \"${NSTACK_MODULES:-/dev/null}\";;\n"
                    "  'test bad') exit 1;;\n"
                    "esac\n", encoding="utf-8")
    fake.chmod(0o755)
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run([*git, "init", "-q"], cwd=tmp_path, check=True)
    for name in ("slow", "bad"):
        (tmp_path / "m" / name).mkdir(parents=True)
        (tmp_path / "m" / name / "MANIFEST.yaml").write_text("module:\n  criticality: standard\n", encoding="utf-8")
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "one"], cwd=tmp_path, check=True)
    env = {**os.environ, "PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}", "BASE": "HEAD"}
    env.pop("NSTACK_MODULES", None)
    plain = subprocess.run(["bash", str(SCRIPT)], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert plain.returncode == 1 and "Module checks failed: bad." in plain.stdout and not plain.stderr, plain
    said = tmp_path / "said"
    subprocess.run(["bash", str(SCRIPT)], cwd=tmp_path, env={**env, "NSTACK_MODULES": str(said)}, capture_output=True)
    slow, bad = (line.split("\t") for line in said.read_text(encoding="utf-8").splitlines())
    assert slow[:2] == ["slow", "1"] and 2 <= int(slow[2]) < 30, (slow, bad)
    assert bad[:2] == ["bad", "0"] and int(bad[2]) < 2, f"its own time, never the whole job's: {bad}"
