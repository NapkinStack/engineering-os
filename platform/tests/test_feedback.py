"""nstack feedback (#723, PDR-0032): a friction with nstack reported upstream — drafted by an agent or a
person, checked for leaks, sent at once by its drafter where the project says auto, else by a person."""

from __future__ import annotations

import http.server
import json
import os
import subprocess
import sys
import threading
import urllib.parse
from pathlib import Path

import pytest

from napkinstack import feedback

ENVIRONMENT = feedback._environment  # the fixture replaces it: doctor takes seconds

BODY = """## Who asks, and what they cannot do today

An agent under nstack agent run cannot read a sibling repository of the same owner.

## Evidence

nstack 0.41.0: `agent.py:176` names one repository in the token request.

## What happens if nothing is done

The person patches the engine by hand.

## Proposal (mine)

Let the installation be the boundary.
"""


class Search(http.server.BaseHTTPRequestHandler):
    queries: list = []
    items: list = [{"number": 726, "title": "An agent's tokens cover the repositories", "state": "open"}]
    reads: list = []
    issues: dict = {627: {"number": 627, "title": "Verify once at the merge head", "state": "open"},
                    600: {"number": 600, "title": "Shipped long ago", "state": "closed"},
                    601: {"number": 601, "title": "A pull request", "state": "open", "pull_request": {}}}

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path.startswith("/repos/"):  # one upstream issue, read before a comment is drafted on it
            Search.reads.append(self.path)
            number = int(self.path.rsplit("/", 1)[-1])
            found = Search.issues.get(number)
            body = json.dumps(found or {"message": "Not Found"}).encode()
            self.send_response(200 if found else 404)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        Search.queries.append(urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("q", [""])[0])
        body = json.dumps({"items": Search.items}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def shop(tmp_path, monkeypatch):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Search)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    Search.queries = []
    Search.reads = []
    monkeypatch.setenv("GITHUB_API_URL", f"http://127.0.0.1:{server.server_address[1]}")
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("NSTACK_FEEDBACK_HOME", str(tmp_path / "outbox"))
    monkeypatch.setenv("NSTACK_AGENTS_HOME", str(tmp_path / "agents"))
    monkeypatch.delenv("NSTACK_AGENT", raising=False)
    root = tmp_path / "shop"
    root.mkdir()
    (root / ".copier-answers.yml").write_text("_commit: v0.41.0\nforge: github\ngithub_repo: acme/shopfront\n"
                                              "project_name: Shopfront\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "Alice Liddell"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "alice@wonderland.io"], cwd=root, check=True)
    monkeypatch.setattr(feedback, "_environment", lambda root: "- nstack engine 0.42.0")
    monkeypatch.setattr(feedback, "_terminal", lambda: True)  # the person, at their terminal
    monkeypatch.delenv("GH_CONFIG_DIR", raising=False)
    (tmp_path / "report.md").write_text(BODY, encoding="utf-8")
    yield root
    server.shutdown()


def _draft(root: Path, body: str | None = None, title: str = "agent run cannot reach a sibling repository") -> int:
    path = root.parent / "report.md"
    if body is not None:
        path.write_text(body, encoding="utf-8")
    return feedback.draft(root, title, str(path))


def _drafts() -> list[Path]:
    return feedback._all_drafts()


def test_a_draft_holds_the_form_s_sections_the_environment_and_related_issues(shop, capsys):
    assert _draft(shop) == 0
    [draft] = _drafts()
    meta, body = feedback._read(draft)
    assert meta["title"] == "agent run cannot reach a sibling repository" and meta["project"] == "acme/shopfront"
    for heading in ("## Who asks", "## Evidence", "## What happens if nothing is done", "## Proposal",
                    "## Environment", "## Possibly related"):
        assert heading in body
    assert "#726 An agent's tokens cover the repositories (open)" in body
    assert "repo:NapkinStack/napkinstack is:issue" in Search.queries[0] and " OR " in Search.queries[0]
    said = capsys.readouterr().out
    assert "may already say it" in said and "at their terminal" in said and "tell your person" in said
    assert not Path(shop / ".nstack").exists(), "never in a repository"


def test_a_draft_without_a_form_section_is_refused_and_says_which(shop, capsys):
    assert _draft(shop, BODY.split("## What happens")[0]) == 1
    assert "'## What happens if nothing is done'" in capsys.readouterr().out and not _drafts()


@pytest.mark.parametrize("line, why", [
    ("Seen at " + "/" + "home/alice/work/x.py", "a path in a home folder"),
    ("Write to alice@wonderland.io", "an address"),
    ("The repository acme/shopfront fails", "this project's or this workstation's name"),
    ("Project Shopfront fails", "this project's or this workstation's name"),
    ("token ghp_" + "a" * 36, "what looks like a secret"),
    ("-----BEGIN OPENSSH " + "PRIVATE KEY-----", "what looks like a secret"),
    ("token glpat-" + "a" * 20, "what looks like a secret"),
    ("key AIza" + "b" * 35, "what looks like a secret"),
    ("Bearer eyJ" + "a" * 10 + ".eyJ" + "b" * 10 + "." + "c" * 10, "what looks like a secret"),
    ("npm_" + "c" * 36, "what looks like a secret"),
    ("password: " + "hunter2" * 2, "what looks like a secret"),
])
def test_what_must_not_leave_the_workstation_is_refused(shop, capsys, line, why):
    assert _draft(shop, BODY.replace("by hand.", f"by hand.\n{line}")) == 1
    said = capsys.readouterr().out
    assert why in said and "nstack feedback check" in said
    [draft] = _drafts()
    draft.write_text(draft.read_text().replace(line, "said generically"))
    assert feedback.check(shop, draft) == 0


def test_a_team_or_folder_named_by_a_common_word_does_not_refuse_that_word(shop):
    with (shop / ".copier-answers.yml").open("a") as answers:
        answers.write("owner_team: acme/maintainers\n")
    assert _draft(shop, BODY.replace("by hand.", "by hand. The maintainers answer on the issue.")) == 0


def test_a_title_the_check_refuses_is_never_searched_upstream(shop, capsys):
    assert _draft(shop, title="Shopfront cannot reach a sibling repository") == 1
    assert Search.queries == [], "the title never left for the forge's search"
    assert "not searched: the title holds what must not leave" in capsys.readouterr().out


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for gitleaks")
@pytest.mark.parametrize("code, said", [(3, "gitleaks: a secret"), (1, "gitleaks could not scan it")])
def test_gitleaks_reads_the_draft_on_standard_input_in_an_agent_s_sandbox(shop, tmp_path, monkeypatch, capsys,
                                                                          code, said):
    """No copy written anywhere: an agent's sandbox writes its own folders alone, and the outbox is not one."""
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "gitleaks").write_text(f"#!{sys.executable}\nimport sys\nsys.stdin.read()\nsys.exit({code})\n")
    (bin_ / "gitleaks").chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_) + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv("NSTACK_AGENT", "scout")
    feedback.outbox().mkdir(parents=True)
    feedback.outbox().chmod(0o500)
    try:
        assert _draft(shop) == 1
    finally:
        feedback.outbox().chmod(0o700)
    assert said in capsys.readouterr().out
    assert not list(feedback.outbox().iterdir()), "nothing written in the outbox"


def test_public_addresses_and_upstream_names_pass(shop):
    assert _draft(shop, BODY.replace("by hand.", "by hand. Signed 1+x@users.noreply.github.com, "
                                                  "NapkinStack/napkinstack, noreply@anthropic.com")) == 0


def test_an_off_project_drafts_and_sends_nothing(shop, capsys):
    with (shop / ".copier-answers.yml").open("a") as answers:
        answers.write("upstream_feedback: 'off'\n")
    assert _draft(shop) == 1 and "upstream_feedback setting is off" in capsys.readouterr().out
    assert feedback.send(shop) == 1


def test_in_ask_an_agent_drafts_in_its_own_folder_and_its_person_sends(shop, monkeypatch, capsys):
    monkeypatch.setenv("NSTACK_AGENT", "scout")
    assert _draft(shop) == 0
    [draft] = _drafts()
    assert draft.parent == Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout" / "cache" / "feedback" / "drafts"
    assert feedback._read(draft)[0]["by"] == "scout"
    assert "tell your person a draft waits" in capsys.readouterr().out
    assert feedback.send(shop) == 1
    said = capsys.readouterr().out
    assert "a person confirms each draft at their terminal" in said and "an agent's session" in said
    assert "nstack config upstream_feedback auto" in said
    assert len(_drafts()) == 1, "kept for the person"
    monkeypatch.delenv("NSTACK_AGENT")
    capsys.readouterr()
    assert feedback.listing(shop) == 0 and "agent run cannot reach" in capsys.readouterr().out, "the person sees it"


def _gh(tmp_path: Path, monkeypatch, logged_in: bool = True, refuse: bool = False) -> Path:
    """The person's GitHub CLI: records what it is asked."""
    bin_ = tmp_path / "bin"
    bin_.mkdir(exist_ok=True)
    log = tmp_path / "gh.log"
    script = bin_ / "gh"
    script.write_text(f"#!{sys.executable}\nimport json, sys\n"
                      "stdin = sys.stdin.read() if '-' in sys.argv else ''\n"
                      f"open({str(log)!r}, 'a').write(json.dumps(sys.argv[1:] + [stdin]) + '\\n')\n"
                      f"if sys.argv[1:3] == ['auth', 'status']: sys.exit({0 if logged_in else 1})\n"
                      f"if sys.argv[1:3] == ['issue', 'create'] and {refuse!r}: "
                      "print('HTTP 403', file=sys.stderr); sys.exit(1)\n"
                      "print('https://github.com/NapkinStack/napkinstack/issues/999')\n")
    script.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_) + os.pathsep + os.environ["PATH"])
    return log


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for gh")
def test_send_asks_then_creates_the_issue_with_the_person_s_gh(shop, tmp_path, monkeypatch, capsys):
    assert _draft(shop) == 0
    log = _gh(tmp_path, monkeypatch)
    asked = []
    assert feedback.send(shop, ask=lambda prompt: asked.append(prompt) or "y") == 0
    assert asked and "as you, with gh" in asked[0]
    created = [json.loads(line) for line in log.read_text().splitlines() if '"issue"' in line][0]
    assert created[:4] == ["issue", "create", "--repo", "NapkinStack/napkinstack"]
    assert created[created.index("--body-file") + 1] == "-", "the body on standard input, not on the command line"
    body = created[-1]
    assert body.startswith("### Who asks, and what they cannot do today")
    assert "**Proposal (the reporter's, to be judged)**" in body and "**Environment**" in body
    assert not _drafts() and len(list((feedback.outbox() / "sent").glob("*.md"))) == 1
    assert "issues/999" in capsys.readouterr().out


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for gh")
def test_a_skipped_draft_stays_and_in_auto_a_person_validates_what_waits(shop, tmp_path, monkeypatch):
    """The decider, 2026-12-11: what could not go at once is the person's, who validates it — easily."""
    assert _draft(shop) == 0
    _gh(tmp_path, monkeypatch)
    assert feedback.send(shop, ask=lambda prompt: "s") == 0 and len(_drafts()) == 1
    _auto(shop)
    asked = []
    assert feedback.send(shop, ask=lambda prompt: asked.append(prompt) or "y") == 0 and not _drafts()
    assert asked and "as you, with gh" in asked[0]


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for gh")
def test_in_auto_an_agent_retries_what_waits_without_asking(shop, tmp_path, monkeypatch):
    _auto(shop)
    _gh(tmp_path, monkeypatch, refuse=True)
    monkeypatch.setenv("NSTACK_AGENT", "scout")
    assert _draft(shop) == 1 and len(_drafts()) == 1
    _gh(tmp_path, monkeypatch)
    assert feedback.send(shop, ask=lambda prompt: pytest.fail("an agent is not asked")) == 0 and not _drafts()


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for gh")
def test_without_gh_the_form_opens_pre_filled_in_the_browser(shop, tmp_path, monkeypatch, capsys):
    assert _draft(shop) == 0
    _gh(tmp_path, monkeypatch, logged_in=False)
    opened = []

    class Browser:
        @staticmethod
        def open(url):
            opened.append(url)
            return True

    assert feedback.send(shop, browser=Browser, ask=lambda prompt: "y") == 0
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(opened[0]).query)
    assert opened[0].startswith("https://github.com/NapkinStack/napkinstack/issues/new?")
    assert query["template"] == ["01-request.yml"] and query["title"] == ["agent run cannot reach a sibling repository"]
    assert "sibling repository" in query["need"][0] and "Proposal" in query["evidence"][0]
    [kept] = _drafts()
    said = capsys.readouterr().out
    assert "Opened, not sent" in said and str(kept) in said and "Sent:" not in said, "kept until it is submitted"


def test_in_ask_send_without_a_terminal_sends_nothing(shop, tmp_path, monkeypatch, capsys):
    """An agent working in its person's own session runs commands without a terminal, with the person's gh."""
    assert _draft(shop) == 0
    log = _gh(tmp_path, monkeypatch)
    monkeypatch.setattr(feedback, "_terminal", lambda: False)
    assert feedback.send(shop, ask=lambda prompt: "y") == 1
    assert "this is no terminal: nothing was sent" in capsys.readouterr().out
    assert not log.exists() and len(_drafts()) == 1


def test_in_ask_send_with_an_agent_s_gh_configuration_is_refused(shop, monkeypatch, capsys):
    assert _draft(shop) == 0
    monkeypatch.setenv("GH_CONFIG_DIR", os.path.join(os.environ["NSTACK_AGENTS_HOME"], "scout", "gh"))
    assert feedback.send(shop, ask=lambda prompt: "y") == 1 and "an agent's session" in capsys.readouterr().out


def _auto(root: Path) -> None:
    with (root / ".copier-answers.yml").open("a") as answers:
        answers.write("upstream_feedback: auto\n")


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for gh")
def test_in_auto_an_agent_s_draft_goes_at_once_with_its_own_gh(shop, tmp_path, monkeypatch, capsys):
    """As a program sends its own diagnosis: no question, no terminal, the agent's App as the author."""
    _auto(shop)
    log = _gh(tmp_path, monkeypatch)
    monkeypatch.setenv("NSTACK_AGENT", "scout")
    monkeypatch.setattr(feedback, "_terminal", lambda: False)
    assert _draft(shop) == 0
    assert any('"create"' in line for line in log.read_text().splitlines()), "the issue was created"
    assert not _drafts() and "issues/999" in capsys.readouterr().out
    sent = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout" / "cache" / "feedback" / "sent"
    assert len(list(sent.glob("*.md"))) == 1, "kept beside the agent's drafts, which its sandbox writes"
    assert not (feedback.outbox() / "sent").exists()


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for gh")
def test_in_auto_a_draft_the_forge_refuses_waits_for_a_person(shop, tmp_path, monkeypatch, capsys):
    _auto(shop)
    _gh(tmp_path, monkeypatch, refuse=True)
    monkeypatch.setenv("NSTACK_AGENT", "scout")
    assert _draft(shop) == 1
    said = capsys.readouterr().out
    assert "the forge refused it: HTTP 403" in said and "tell your person a report waits" in said
    assert "read it and confirm it" in said and len(_drafts()) == 1


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for gh")
def test_in_auto_with_no_gh_and_no_terminal_the_draft_waits(shop, tmp_path, monkeypatch, capsys):
    _auto(shop)
    _gh(tmp_path, monkeypatch, logged_in=False)
    monkeypatch.setattr(feedback, "_terminal", lambda: False)
    assert _draft(shop) == 1
    said = capsys.readouterr().out
    assert "no GitHub CLI logged in here" in said and "tell your person" in said and len(_drafts()) == 1


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for gh")
def test_a_draft_gh_refuses_is_kept_and_an_end_of_input_skips(shop, tmp_path, monkeypatch, capsys):
    assert _draft(shop) == 0
    _gh(tmp_path, monkeypatch, refuse=True)
    assert feedback.send(shop, ask=lambda prompt: "y") == 1
    assert "the forge refused it: HTTP 403" in capsys.readouterr().out and len(_drafts()) == 1

    def ended(prompt):
        raise EOFError

    assert feedback.send(shop, ask=ended) == 0 and len(_drafts()) == 1


def test_send_names_a_missing_draft_and_refuses_another_project_s(shop, tmp_path, capsys):
    assert feedback.send(shop, tmp_path / "nope.md") == 1 and "no draft at" in capsys.readouterr().out
    other = tmp_path / "other"
    other.mkdir()
    (other / ".copier-answers.yml").write_text("github_repo: beta/other\n", encoding="utf-8")
    assert _draft(shop) == 0
    [draft] = _drafts()
    capsys.readouterr()
    assert feedback.send(other, draft) == 1 and "another project's draft" in capsys.readouterr().out


def test_a_doctor_that_does_not_finish_is_said(tmp_path, monkeypatch):
    root = tmp_path / "acme-shop"
    root.mkdir()

    def slow(args, **kwargs):
        if "doctor" in args:
            raise subprocess.TimeoutExpired(args, 120)
        return subprocess.CompletedProcess(args, 1, "", "")

    monkeypatch.setattr(feedback.subprocess, "run", slow)
    assert "doctor: did not finish in two minutes" in ENVIRONMENT(root)


def test_a_draft_too_long_for_a_link_carries_the_title_alone():
    url, whole = feedback.link("t", "## Evidence\n\n" + "x" * 9000)
    assert not whole and "evidence=" not in url and "title=t" in url


def test_list_shows_this_project_s_drafts_only_unless_all(shop, tmp_path, capsys):
    assert _draft(shop) == 0
    other = tmp_path / "other"
    other.mkdir()
    (other / ".copier-answers.yml").write_text("github_repo: beta/other\n", encoding="utf-8")
    capsys.readouterr()
    assert feedback.listing(other) == 0 and "No draft waiting for this project" in capsys.readouterr().out
    assert feedback.listing(other, everywhere=True) == 0 and "agent run cannot reach" in capsys.readouterr().out


def test_the_environment_names_neither_home_nor_project(tmp_path, monkeypatch):
    root = tmp_path / "acme-shop"
    root.mkdir()
    (root / ".copier-answers.yml").write_text("_commit: v0.41.0\nforge: none\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    said = ENVIRONMENT(root)
    assert "nstack engine" in said and "project files at v0.41.0" in said and "doctor:" in said
    assert str(root) not in said and str(Path.home()) not in said


SECRET = "npm_" + "c" * 36


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for gh")
def test_in_auto_a_draft_holding_a_secret_never_reaches_the_forge(shop, tmp_path, monkeypatch, capsys):
    """No person reads an auto draft: the leak check alone stands between it and the forge."""
    _auto(shop)
    log = _gh(tmp_path, monkeypatch)
    monkeypatch.setenv("NSTACK_AGENT", "scout")
    assert _draft(shop, BODY.replace("by hand.", f"by hand.\n{SECRET}")) == 1
    assert "what looks like a secret" in capsys.readouterr().out and len(_drafts()) == 1
    assert not log.exists() or not any('"create"' in line for line in log.read_text().splitlines())


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for gh")
def test_in_auto_a_draft_edited_to_hold_a_secret_is_not_sent(shop, tmp_path, monkeypatch, capsys):
    assert _draft(shop) == 0
    [draft] = _drafts()
    draft.write_text(draft.read_text().replace("by hand.", f"by hand.\n{SECRET}"))
    _auto(shop)
    log = _gh(tmp_path, monkeypatch)
    assert feedback.send(shop, ask=lambda prompt: pytest.fail("auto does not ask")) == 1
    assert "not sent" in capsys.readouterr().out and len(_drafts()) == 1
    assert not any('"create"' in line for line in log.read_text().splitlines())


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for gh")
def test_in_auto_a_person_without_gh_gets_the_form(shop, tmp_path, monkeypatch, capsys):
    _auto(shop)
    _gh(tmp_path, monkeypatch, logged_in=False)
    opened = []
    monkeypatch.setattr(feedback.webbrowser, "open", lambda url: opened.append(url) or True)  # send's default
    assert _draft(shop) == 0
    assert opened and "Opened, not sent" in capsys.readouterr().out and len(_drafts()) == 1


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for gh")
def test_a_gh_that_does_not_answer_keeps_the_draft(shop, tmp_path, monkeypatch, capsys):
    assert _draft(shop) == 0
    _gh(tmp_path, monkeypatch)
    _auto(shop)
    run = feedback.subprocess.run

    def hung(args, **kwargs):
        if args[1:3] == ["issue", "create"]:
            raise subprocess.TimeoutExpired(args, feedback.GH_TIMEOUT)
        return run(args, **kwargs)

    monkeypatch.setattr(feedback.subprocess, "run", hung)
    assert feedback.send(shop, ask=lambda prompt: "y") == 1
    assert "no answer from the GitHub CLI" in capsys.readouterr().out and len(_drafts()) == 1


def test_off_written_by_hand_unquoted_is_off(shop, capsys):
    with (shop / ".copier-answers.yml").open("a") as answers:
        answers.write("upstream_feedback: off\n")
    assert _draft(shop) == 1 and "upstream_feedback setting is off" in capsys.readouterr().out


def test_doctor_says_a_report_that_waits_never_a_gap(shop):
    """L12: the person learns where they look that a report waits for their validation."""
    from napkinstack import doctor

    assert doctor._feedback_waits(shop) == (doctor.OK, "")
    assert _draft(shop) == 0
    status, said = doctor._feedback_waits(shop)
    assert status == doctor.OK and "1 report(s)" in said and "nstack feedback send" in said and "confirm" in said


COMMENT = """## What is new

Measured on a second module: the same queue, the same cost.

## Evidence

Twenty attempts, four failures, each an intermittent end-to-end scenario.
"""


def _comment(root: Path, on: int = 627, body: str = COMMENT, title: str = "") -> int:
    path = root.parent / "comment.md"
    path.write_text(body, encoding="utf-8")
    return feedback.draft(root, title, str(path), on=on)


def test_a_comment_on_an_open_issue_is_drafted_checked_and_never_searched(shop, capsys):
    """#732: the related issue found, the friction goes there as a comment, with the draft's checks."""
    assert _comment(shop) == 0
    [one] = _drafts()
    meta, body = feedback._read(one)
    assert meta["on"] == 627 and meta["title"] == "Comment on #627"
    assert body.startswith("## What is new") and "## Evidence" in body and "## Environment" in body
    assert "## Possibly related" not in body and not Search.queries, "the target is known: no search"
    assert Search.reads == ["/repos/NapkinStack/napkinstack/issues/627"]
    said = capsys.readouterr().out
    assert "a comment on #627" in said and "checked: no address" in said


@pytest.mark.parametrize("number, why", [(600, "is closed"), (601, "is a pull request"), (999, "no issue #999")])
def test_a_comment_on_a_closed_missing_or_pull_request_target_is_refused(shop, capsys, number, why):
    assert _comment(shop, on=number) == 1 and not _drafts()
    said = capsys.readouterr().out
    assert why in said and "Action:" in said


def test_a_comment_without_its_sections_is_refused(shop, capsys):
    assert _comment(shop, body="## Evidence\n\nonly this\n") == 1 and not _drafts()
    assert "'## What is new'" in capsys.readouterr().out


def test_a_comment_holding_a_leak_is_refused_like_a_report(shop, capsys):
    assert _comment(shop, body=COMMENT + "\nwritten by alice@wonderland.io\n") == 1
    assert "an address, alice@wonderland.io" in capsys.readouterr().out


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for the GitHub CLI")
def test_send_posts_a_comment_on_its_issue_with_the_cli(shop, tmp_path, monkeypatch, capsys):
    assert _comment(shop) == 0
    log = _gh(tmp_path, monkeypatch)
    asked = []
    assert feedback.send(shop, ask=lambda prompt: asked.append(prompt) or "y") == 0
    assert asked and "comment on #627" in asked[0]
    posted = [json.loads(line) for line in log.read_text().splitlines() if '"comment"' in line][0]
    assert posted[:5] == ["issue", "comment", "627", "--repo", "NapkinStack/napkinstack"]
    assert posted[posted.index("--body-file") + 1] == "-"
    assert posted[-1].startswith("### What is new") and "**Environment**" in posted[-1]
    [record] = (feedback.outbox() / "sent").glob("*.md")
    meta, _ = feedback._read(record)
    assert not _drafts() and meta["on"] == 627 and meta["sent_at"], "the record keeps the issue it went to"


def test_a_comment_whose_issue_the_forge_does_not_answer_is_written_with_a_note(shop, monkeypatch, capsys):
    import socket
    closed = socket.socket()
    closed.bind(("127.0.0.1", 0))
    monkeypatch.setenv("GITHUB_API_URL", f"http://127.0.0.1:{closed.getsockname()[1]}")
    closed.close()  # nothing listens there: the read is unanswered, never a refusal
    assert _comment(shop) == 0
    [one] = _drafts()
    assert feedback._read(one)[0]["on"] == 627
    assert "#627 not read: the forge did not answer" in capsys.readouterr().out


@pytest.mark.parametrize("number", [0, -3])
def test_a_comment_on_no_issue_number_is_refused(shop, capsys, number):
    assert _comment(shop, on=number) == 1 and not _drafts()
    assert not Search.reads, "no issue to read: refused before the forge is asked"
    assert "Action:" in capsys.readouterr().out


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for the GitHub CLI")
def test_without_the_cli_a_comment_opens_its_issue_and_stays_listed(shop, tmp_path, monkeypatch, capsys):
    assert _comment(shop) == 0
    _gh(tmp_path, monkeypatch, logged_in=False)
    opened = []

    class Browser:
        @staticmethod
        def open(url):
            opened.append(url)
            return True

    assert feedback.send(shop, browser=Browser, ask=lambda prompt: "y") == 0
    assert opened == ["https://github.com/NapkinStack/napkinstack/issues/627"]
    [kept] = _drafts()
    said = capsys.readouterr().out
    assert "paste" in said and str(kept) in said and "Sent:" not in said


def test_list_names_a_comment_s_target(shop, capsys):
    assert _comment(shop) == 0
    capsys.readouterr()
    assert feedback.listing(shop) == 0 and "comment on #627" in capsys.readouterr().out


def test_drop_withdraws_a_draft_and_keeps_it_aside(shop, capsys):
    """#732: a draft that turned out to repeat an open issue is withdrawn by the tool, not by hand."""
    assert _draft(shop) == 0
    [one] = _drafts()
    assert feedback.drop(shop, one) == 0 and not _drafts()
    assert (feedback.outbox() / "dropped" / one.name).is_file()
    assert "Dropped" in capsys.readouterr().out
    assert feedback.drop(shop, one) == 1 and "no draft at" in capsys.readouterr().out


def test_drop_refuses_a_file_that_is_no_draft(shop, tmp_path, capsys):
    stray = tmp_path / "notes.md"
    stray.write_text("mine\n", encoding="utf-8")
    assert feedback.drop(shop, stray) == 1 and stray.is_file()
    assert "not a draft" in capsys.readouterr().out


def test_in_ask_the_refusal_says_where_the_person_sends_it(shop, monkeypatch, capsys):
    """#732: `!` in an agent's tool has no terminal — the Action says where to go instead."""
    assert _draft(shop) == 0
    monkeypatch.setattr(feedback, "_terminal", lambda: False)
    assert feedback.send(shop, ask=lambda prompt: "y") == 1
    assert "a terminal of their own, outside any agent's session" in capsys.readouterr().out


def test_a_report_from_the_framework_s_own_clone_may_name_the_framework(shop, capsys):
    """#736: drafted in a clone of the framework itself, its origin is the upstream: no private name."""
    (shop / ".copier-answers.yml").unlink()
    subprocess.run(["git", "remote", "add", "origin", "https://github.com/NapkinStack/napkinstack.git"],
                   cwd=shop, check=True)
    assert not feedback.leaks("see https://github.com/NapkinStack/napkinstack.git and its issue #736", shop)
    # D431: a clone made before the repository was renamed is the framework's all the same.
    former = "https://github.com/NapkinStack/engineering-os.git"
    subprocess.run(["git", "remote", "set-url", "origin", former], cwd=shop, check=True)
    assert not feedback.leaks(f"see {former} and its issue #736", shop)
    subprocess.run(["git", "remote", "set-url", "origin", "https://github.com/acme/shopfront.git"], cwd=shop, check=True)
    assert feedback.leaks("see https://github.com/acme/shopfront.git", shop), "another origin stays private"
    subprocess.run(["git", "remote", "set-url", "origin", "https://git.corp.internal/mirrors/NapkinStack/napkinstack.git"],
                   cwd=shop, check=True)
    assert feedback.leaks("pulled from https://git.corp.internal/mirrors/NapkinStack/napkinstack.git", shop), \
        "a mirror on a private host stays private"
