"""#670: a required check with no expected source is met by a commit status of its name posted by
anyone who may write statuses — and every agent App `nstack agent add` makes holds Commit statuses:
write, for `nstack / local checks` (D221). An agent could post `Test sheet and cycle` green on its
own head. The five CI jobs are pinned to GitHub Actions, whose id is read from the forge, never
written here: GitHub Enterprise Server has its own."""

from __future__ import annotations

import pytest

from napkinstack import doctor, settings

ACTIONS = 15368


class Branch:
    """The rules of the default branch, and the GitHub Actions App, as the forge answers them."""

    def __init__(self, checks, actions=ACTIONS):
        self.checks, self.actions, self.read = checks, actions, []

    def get(self, path, missing=False):
        self.read.append(path)
        if path == "":
            return {"default_branch": "main"}
        if path == "/apps/github-actions":
            return {"slug": "github-actions", "id": self.actions}
        if path.startswith("/rules/branches/"):
            return [{"type": "required_status_checks", "parameters": {"required_status_checks": self.checks}}]
        return {}


def test_g4_holds_the_five_jobs_pinned_to_github_actions():
    branch = Branch([{"context": job, "integration_id": ACTIONS} for job in doctor.JOBS])
    assert doctor.CHECKS["G4"](branch) is True
    assert "/apps/github-actions" in branch.read, "the id is read from the forge"


def test_g4_fails_a_job_any_source_may_post():
    checks = [{"context": job, "integration_id": ACTIONS} for job in doctor.JOBS[:-1]]
    assert doctor.CHECKS["G4"](Branch([*checks, {"context": doctor.JOBS[-1]}])) is False


def test_g4_fails_a_job_pinned_to_another_app():
    checks = [{"context": job, "integration_id": ACTIONS} for job in doctor.JOBS]
    checks[3] = {"context": doctor.JOBS[3], "integration_id": 999}
    assert doctor.CHECKS["G4"](Branch(checks)) is False


def test_g4_reads_the_id_the_forge_gives_on_enterprise_server():
    branch = Branch([{"context": job, "integration_id": 42} for job in doctor.JOBS], actions=42)
    assert doctor.CHECKS["G4"](branch) is True


def test_g4_s_row_names_the_source_and_its_fix():
    [(_, setting, action)] = [line for line in doctor.CHECKLIST if line[0] == "G4"]
    assert "GitHub Actions" in setting and "GitHub Actions" in action, (setting, action)
    assert "nstack settings" in action, action


def test_the_ruleset_planned_pins_each_job_to_the_id_read():
    body = settings.ruleset({"G4"}, actions=ACTIONS)
    [rule] = [rule for rule in body["rules"] if rule["type"] == "required_status_checks"]
    assert rule["parameters"]["required_status_checks"] == [
        {"context": job, "integration_id": ACTIONS} for job in doctor.JOBS]


def test_settings_reads_the_actions_id_from_the_forge():
    calls, _ = settings.plan(Branch([]), {"G4"})
    [(_, method, path, body)] = calls
    [rule] = [rule for rule in body["rules"] if rule["type"] == "required_status_checks"]
    assert {check["integration_id"] for check in rule["parameters"]["required_status_checks"]} == {ACTIONS}


def test_settings_without_the_id_says_the_source_is_left_to_pin():
    calls, notes = settings.plan(None, {"G4"})
    [(_, _, _, body)] = calls
    [rule] = [rule for rule in body["rules"] if rule["type"] == "required_status_checks"]
    assert all("integration_id" not in check for check in rule["parameters"]["required_status_checks"])
    assert any(note.startswith("G4") and "GitHub Actions" in note and "source" in note for note in notes), notes


class Unread(Branch):
    """The forge refuses the App's read, or answers it without an id."""

    def __init__(self, checks, refuse=True):
        super().__init__(checks)
        self.refuse = refuse

    def get(self, path, missing=False):
        if path == "/apps/github-actions":
            if self.refuse:
                raise doctor.NotVerified("read refused (HTTP 404)")
            return {"slug": "github-actions"}
        return super().get(path, missing)


@pytest.mark.parametrize("refuse", [True, False])
def test_g4_unread_app_is_not_verified_never_a_match_for_any_source(refuse):
    with pytest.raises(doctor.NotVerified, match="GitHub Actions App"):
        doctor.CHECKS["G4"](Unread([{"context": job} for job in doctor.JOBS], refuse=refuse))


def test_settings_with_the_app_refused_writes_any_source_and_the_note_survives_apply():
    calls, notes = settings.plan(Unread([]), {"G4"})
    [(_, _, _, body)] = calls
    [rule] = [rule for rule in body["rules"] if rule["type"] == "required_status_checks"]
    assert all("integration_id" not in check for check in rule["parameters"]["required_status_checks"])
    kept = settings.applied_notes(notes)
    assert any("GitHub Actions App was not read" in note for note in kept), kept
    assert not any("never seen run" in note for note in kept), kept


@pytest.mark.parametrize("path", ["/apps/github-actions"])
def test_the_client_reads_an_app_from_the_api_root(path, monkeypatch):
    seen = []

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, *args):
            return b'{"id": 1}'

    def urlopen(request, timeout):
        seen.append(request.full_url)
        return Response()

    monkeypatch.setattr(doctor.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(doctor.json, "load", lambda response: {"id": 1})
    doctor.GitHub("acme/demo", "t", "https://api.github.com").get(path)
    assert seen == ["https://api.github.com/apps/github-actions"], seen


def test_local_checks_required_from_any_source_is_said_never_a_gap(capsys):
    """#670, step 4: `nstack / local checks` names one expected source at most. Pinned where one
    identity attests; where several do, any source stays — the status is no stronger than the record,
    whose notes anyone with contents: write pushes (ADR-0006). Said as information, never a gap."""
    from napkinstack import attest
    assert doctor.LOCAL_CHECKS == attest.CONTEXT
    doctor._local_checks_source(Branch([{"context": attest.CONTEXT}]))
    out = capsys.readouterr().out
    assert "information, not a gap" in out and "any source" in out and "one identity" in out, out
    doctor._local_checks_source(Branch([{"context": attest.CONTEXT, "integration_id": 7}]))
    assert "pinned" in capsys.readouterr().out
    doctor._local_checks_source(Branch([]))
    assert capsys.readouterr().out == "", "not required: nothing to say"
