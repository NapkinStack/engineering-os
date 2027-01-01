"""The tokens of "Who did what": which sessions are counted, what of a transcript is read, what is shown."""

import json
import os
import re
import subprocess
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

import page_builders as build
import pytest
from page_html import plain

from napkinstack.status_page import command
from napkinstack.status_page import read as read_module
from napkinstack.status_page.model import Ledger, Tokens, Unread
from napkinstack.status_page.read import ForgeAnswer, _read_ledger
from napkinstack.status_page.render import render
from napkinstack.status_page.sources import git as git_module
from napkinstack.status_page.sources import sessions as sessions_module
from napkinstack.status_page.sources.git import read_trailers
from napkinstack.status_page.sources.plan import Hold, Plan
from napkinstack.status_page.sources.plan_cycles import Cycle
from napkinstack.status_page.sources.sessions import read_sessions
from napkinstack.status_page.who_tab import who_tab

NOW = datetime(2026, 1, 7, 12, tzinfo=UTC)
MODEL = Tokens("acme-1", 5, 1, 0, 0)


@pytest.fixture
def logs(tmp_path, monkeypatch):
    """Claude Code's folder, as its variable names it: never the one of whoever runs the tests."""
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    folder = tmp_path / "claude/projects/some-project"
    folder.mkdir(parents=True)
    return folder


def line(ident, model="acme-1", output=1, **usage):
    counts = {"input_tokens": 5, "output_tokens": output, **usage}
    return json.dumps({"type": "assistant", "cwd": "/SECRET",
                       "message": {"model": model, "id": ident, "usage": counts, "content": "SECRET"}}) + "\n"


def transcript(path, *lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(lines), encoding="utf-8")


# What is read of a transcript.


def test_each_message_counts_once_in_its_fullest_copy(logs):
    """A message is written again as it grows, and copied into the session that resumes it."""
    transcript(logs / "s-1.jsonl", line("m1", output=2), line("m1", output=9), line("m2", "acme-2", 3))
    transcript(logs / "s-2.jsonl", line("m1", output=4), line("m3", output=1))
    read = read_sessions({"s-1", "s-2"})
    assert (read.found, read.unreadable) == (2, 0)
    assert read.tokens == (Tokens("acme-1", 10, 10, 0, 0), Tokens("acme-2", 5, 3, 0, 0))


def test_the_cache_is_counted_apart(logs):
    transcript(logs / "s-1.jsonl", line("m1", cache_read_input_tokens=7, cache_creation_input_tokens=3))
    assert read_sessions({"s-1"}).tokens == (Tokens("acme-1", 5, 1, 7, 3),)


def test_the_agents_a_session_started_count_with_it(logs):
    transcript(logs / "s-1.jsonl", line("m1"))
    transcript(logs / "s-1/subagents/agent-a.jsonl", line("m2"))
    transcript(logs / "s-1/subagents/deeper/agent-b.jsonl", line("m3"))
    read = read_sessions({"s-1"})
    assert (read.found, read.tokens) == (1, (Tokens("acme-1", 15, 3, 0, 0),))


def test_a_session_kept_under_two_projects_is_one_session(logs):
    transcript(logs / "s-1.jsonl", line("m1"))
    transcript(logs.parent / "other/s-1.jsonl", line("m2"))
    read = read_sessions({"s-1"})
    assert (read.found, read.tokens) == (1, (Tokens("acme-1", 10, 2, 0, 0),))


def test_lines_that_count_nothing_are_passed_over(logs):
    transcript(logs / "s-1.jsonl", '{"type": "user", "message": "assistant"}\n', "[]\n", line("m0", "<synthetic>"),
               line("m1"), '{"type": "assistant", "mess')
    assert read_sessions({"s-1"}).tokens == (MODEL,)


@pytest.mark.parametrize("bad", [
    '{"type": "assistant"}\n',
    line("m2", input_tokens=-1),
    line("m2", input_tokens="5"),
    line("m2", cache_read_input_tokens=None),
    line(""),
    line("m2", model=""),
    line("m2", model="\ud800"),
])
def test_a_session_whose_shape_is_not_known_is_unreadable_never_counted_in_part(logs, bad):
    transcript(logs / "s-1.jsonl", line("m1"), bad)
    transcript(logs / "s-2.jsonl", line("m3"))
    read = read_sessions({"s-1", "s-2"})
    assert (read.found, read.unreadable, read.tokens) == (2, 1, (MODEL,))


def test_a_transcript_that_cannot_be_opened_is_unreadable(logs, monkeypatch):
    transcript(logs / "s-1.jsonl", line("m1"))

    def refuse(path):
        raise PermissionError(13, "no")

    monkeypatch.setattr(sessions_module, "_read_file", refuse)
    read = read_sessions({"s-1"})
    assert (read.found, read.unreadable) == (1, 1)


def test_a_name_that_is_no_file_name_is_never_looked_for(logs):
    transcript(logs.parent / "escape.jsonl", line("m1"))
    assert read_sessions({"../escape", "*", "alice d30", ""}).found == 0


def test_without_the_tool_nothing_is_found(tmp_path, monkeypatch):
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    assert read_sessions({"s-1"}).found == 0
    transcript(tmp_path / ".claude/projects/p/s-1.jsonl", line("m1"))
    assert read_sessions({"s-1"}).found == 1


def test_a_transcript_is_read_again_only_once_it_has_changed(logs, monkeypatch):
    """The live page reads every few seconds, and transcripts weigh hundreds of megabytes."""
    opened = []
    real = sessions_module._read_file
    monkeypatch.setattr(sessions_module, "_read_file", lambda path: opened.append(path.stem) or real(path))
    transcript(logs / "s-1.jsonl", line("m1"))
    transcript(logs / "s-2.jsonl", line("m2"))
    kept = {}
    read_sessions({"s-1", "s-2"}, kept)
    with (logs / "s-2.jsonl").open("a", encoding="utf-8") as file:
        file.write(line("m3"))
    assert read_sessions({"s-1", "s-2"}, kept).tokens == (Tokens("acme-1", 15, 3, 0, 0),)
    assert sorted(opened) == ["s-1", "s-2", "s-2"]


# Which sessions are counted.


def git(root, *args, day="2026-01-06"):
    when = f"{day}T12:00:00+00:00"
    return subprocess.run(
        ["git", "-C", str(root), "-c", "user.name=Invented Tester", "-c", "user.email=invented@example.invalid",
         "-c", "commit.gpgsign=false", *args],
        check=True, capture_output=True, text=True,
        env={**os.environ, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when},
    ).stdout.strip()


@pytest.fixture
def root(tmp_path):
    folder = tmp_path / "acme"
    folder.mkdir()
    git(folder, "init", "-q", "-b", "main")
    return folder


def commit(root, *named, day="2026-01-06"):
    message = ["-m", "\n".join(f"Agent-Session: {one}" for one in named)] if named else []
    git(root, "commit", "-q", "--allow-empty", "-m", "Work", *message, day=day)


def test_the_commits_of_the_cycle_name_its_sessions(root):
    for day, name in (("2026-01-04", "before"), ("2026-01-05", "first"), ("2026-01-09", "last"), ("2026-01-10", "after")):
        commit(root, name, day=day)
    commit(root, "a", "b")
    commit(root)
    squash = "* One\n\nAgent-Session: s-1\n\n* Two\n\nagent-session: s-2\n\nCo-authored-by: Ada <ada@example.invalid>"
    git(root, "commit", "-q", "--allow-empty", "-m", squash)
    git(root, "commit", "-q", "--allow-empty", "-m", "It names `Agent-Session: no-one` in a sentence")
    first = date(2026, 1, 5)
    assert read_trailers(root, first, date(2026, 1, 9), UTC) == ({"first", "last", "a", "b", "s-1", "s-2"}, None)
    assert read_trailers(root, first, None, UTC)[0] == {"first", "last", "a", "b", "s-1", "s-2", "after"}


def test_a_day_is_the_reader_s_and_the_commit_s_not_its_author_s(root):
    env = {**os.environ, "GIT_AUTHOR_DATE": "2026-01-01T12:00:00+00:00", "GIT_COMMITTER_DATE": "2026-01-05T23:30:00+00:00"}
    subprocess.run(["git", "-C", str(root), "-c", "user.name=T", "-c", "user.email=t@example.invalid", "-c",
                    "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", "x\n\nAgent-Session: a"],
                   check=True, env=env)
    fifth, sixth = date(2026, 1, 5), date(2026, 1, 6)
    east = timezone(timedelta(hours=2))
    assert read_trailers(root, fifth, fifth, UTC)[0] == {"a"}
    assert read_trailers(root, fifth, fifth, east)[0] == set()
    assert read_trailers(root, sixth, sixth, east)[0] == {"a"}


def test_the_default_branch_is_read_not_the_one_checked_out(root):
    commit(root, "merged")
    git(root, "switch", "-q", "-c", "work")
    commit(root, "not-merged")
    assert read_trailers(root, date(2026, 1, 5), None, UTC)[0] == {"merged"}


def test_what_git_cannot_say_is_said_and_never_raised(root, monkeypatch):
    commit(root, "a")
    real = git_module._run

    def answers(log):
        def run(where, *args):
            if args[0] != "log":
                return real(where, *args)
            if isinstance(log, Exception):
                raise log
            return subprocess.CompletedProcess(args, *log)
        return run

    for log in (subprocess.TimeoutExpired("git", 30), (1, "", ""), (0, "gpg: Signature made", ""),
                (0, f"{10 ** 15}\nx\n\nAgent-Session: a\0", "")):
        monkeypatch.setattr(git_module, "_run", answers(log))
        named, unread = read_trailers(root, date(2026, 1, 5), None, UTC)
        assert named == set() and unread is not None and unread.reason == "commit trailers not read"


def test_signatures_shown_by_the_person_s_own_git_change_nothing(root):
    commit(root, "a")
    git(root, "config", "log.showSignature", "true")
    seen = []
    real = git_module._run
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(git_module, "_run", lambda where, *args: seen.append(args) or real(where, *args))
        assert read_trailers(root, date(2026, 1, 5), None, UTC) == ({"a"}, None)
    assert any("--no-show-signature" in args for args in seen)


def test_a_repository_without_a_commit_names_none(root):
    assert read_trailers(root, date(2026, 1, 5), None, UTC) == (set(), None)


def test_a_shallow_clone_says_that_commits_are_missing(root, tmp_path):
    commit(root, "a")
    commit(root, "b")
    git(tmp_path, "clone", "-q", "--depth", "1", root.as_uri(), "shallow")
    named, unread = read_trailers(tmp_path / "shallow", date(2026, 1, 5), None, UTC)
    assert named == {"b"}
    assert unread is not None and "shallow" in unread.reason


def planned(number, status, start, **more):
    return Cycle(number, f"{number}-name", f"Cycle {number} — Name {number}", None, status, start,
                 start + timedelta(days=7), more.pop("ended_on", None), None, (), (), None, **more)


def plan(*cycles, holds=()):
    opened = next((one.name for one in cycles if one.status == "accepted"), None)
    return Plan(opened, cycles, None, holds, True, ())


def ledger(root, said, kept=None):
    return _read_ledger(root, said, NOW, {} if kept is None else kept)


def test_the_open_cycle_counts_its_commits_and_the_holds_in_progress(root, logs):
    commit(root, "done", day="2026-01-03")  # accepted before its start: its work could begin
    for name in ("done", "held"):
        transcript(logs / f"{name}.jsonl", line(name))
    holds = tuple(Hold(ident, state, None, (), None, sessions=(name,)) for ident, state, name in
                  (("D1", "held", "held"), ("D2", "stale", "gone"), ("D3", "free", "no"), ("D4", "delivered", "nor")))
    found = ledger(root, plan(planned(2, "accepted", date(2026, 1, 5), accepted_on=date(2026, 1, 2)), holds=holds))
    assert (found.name, found.first, found.live) == ("Name 2", date(2026, 1, 2), True)
    assert (found.wanted, found.found, found.tokens) == (3, 2, (Tokens("acme-1", 10, 2, 0, 0),))


def test_with_none_open_the_last_ended_cycle_counts_to_its_last_day(root, logs):
    for day, name in (("2026-01-02", "in"), ("2026-01-04", "out")):
        commit(root, name, day=day)
        transcript(logs / f"{name}.jsonl", line(name))
    found = ledger(root, plan(planned(1, "closed", date(2025, 12, 20)),
                              planned(2, "closed", date(2026, 1, 1), ended_on=date(2026, 1, 3))))
    assert (found.name, found.last, found.live) == ("Name 2", date(2026, 1, 3), False)
    assert (found.wanted, found.found) == (1, 1)


def test_a_cycle_that_ends_keeps_the_sessions_it_showed(root, logs):
    commit(root, "early", day="2026-01-03")
    for status, more in (("accepted", {}), ("closed", {"ended_on": date(2026, 1, 9)})):
        found = ledger(root, plan(planned(2, status, date(2026, 1, 5), accepted_on=date(2026, 1, 2), **more)))
        assert (found.first, found.wanted) == (date(2026, 1, 2), 1)


@pytest.mark.parametrize("said", [None, plan(), plan(planned(1, "proposed", date(2026, 1, 5)))])
def test_a_project_without_a_cycle_open_or_ended_counts_nothing(root, logs, said):
    commit(root, "a")
    transcript(logs / "a.jsonl", line("m1"))
    assert ledger(root, said) is None


def test_the_page_carries_the_tokens_and_nothing_else_of_a_session(root, logs):
    commit(root, "s-1", "s-2")
    transcript(logs / "s-1.jsonl", line("m1"))
    said = plan(planned(2, "accepted", date(2026, 1, 5)))
    page = read_module.read_page(root, NOW, ((said, None), ForgeAnswer()))
    html = who_tab(page)
    assert "<h3>Tokens</h3>" in html and "acme-1" in html
    for secret in ("s-1", "s-2", "SECRET", str(logs)):
        assert secret not in html


def test_what_git_could_not_say_reaches_the_ledger(root, logs, monkeypatch):
    lost = Unread("git", "invented")
    monkeypatch.setattr(read_module, "read_trailers", lambda *args: (set(), lost))
    assert ledger(root, plan(planned(2, "accepted", date(2026, 1, 5)))).unread == (lost,)


def test_the_live_page_keeps_what_it_read_of_the_transcripts(monkeypatch, tmp_path):
    given = []

    class Once:
        def __init__(self, ask_plan, ask_forge, draw, now):
            for _ in range(2):
                draw((None, None), ForgeAnswer(), ())

    monkeypatch.setattr(command, "Live", Once)
    monkeypatch.setattr(command, "serve", lambda *args: None)
    monkeypatch.setattr(command, "render", lambda page, live: "")
    real = read_module._read_ledger
    monkeypatch.setattr(read_module, "_read_ledger", lambda *args: given.append(args[-1]) or real(*args))
    monkeypatch.setattr(command.signal, "signal", lambda *args: None)
    assert command.run(tmp_path, None, False, live=True) == 0
    assert len(given) == 2 and given[0] is not None and given[0] is given[1]


# What is shown.


def page(ledger):
    return build.page(project=build.project(read_at=datetime(2026, 1, 7, 12)), ledger=ledger)


def counted(*tokens, wanted=3, found=2, unreadable=0, live=True, unread=()):
    return Ledger("Alpha", date(2026, 1, 5), date(2026, 1, 11), live, wanted, found, unreadable, tokens, unread)


@pytest.mark.parametrize("none", [
    None, counted(wanted=0, found=0), counted(found=0), counted(found=0, unread=(Unread("git", "shallow"),)),
    counted(found=1),
])
def test_what_is_not_found_is_not_said(none):
    """The counts come from one tool's files: a project without that tool has no gap to read about."""
    assert who_tab(page(none)) == '<p class="none">No work recorded.</p>'


def test_the_cycle_and_how_many_sessions_were_found_are_said():
    said = plain(who_tab(page(counted(MODEL))))
    assert "Alpha, 5 Jan to 11 Jan, in progress. Its commits and holds name 3 sessions" in said
    assert "Claude Code's files on this machine hold 2 of them." in said
    ended = plain(who_tab(page(counted(MODEL, wanted=1, found=1, live=False))))
    assert "Alpha, 5 Jan to 11 Jan. Its commits name 1 session" in ended


def test_what_could_not_be_read_is_said_beside_the_counts_alone():
    said = plain(who_tab(page(counted(unreadable=2, unread=(Unread("git", "shallow clone"), Unread("x", "<i>"))))))
    assert "&lt;i&gt;" in said and "<i>" not in said
    assert "2 of them could not be read" in said
    assert "Not read: git, shallow clone." in said
    assert "<table" not in said


def test_between_two_cycles_the_page_shows_those_of_the_last_one():
    html = plain(render(replace(page(counted(MODEL, live=False)), cycle=None)))
    assert "No cycle is open." in html and "<h3>Tokens</h3>" in html and "acme-1" in html


def told(html):
    line = re.search(r'<p class="tokens-line"><a href="#tokens">(.*?)</a></p>', html)
    return line and line[1]


OTHER = Tokens("acme-2", 1, 1, 0, 0)


@pytest.mark.parametrize(("ledger", "said"), [
    (counted(MODEL, OTHER, wanted=3, found=3), "Tokens: 2 models, 3 sessions"),
    (counted(MODEL, wanted=1, found=1), "Tokens: 1 model, 1 session"),
    (counted(MODEL, wanted=9, found=7, unreadable=1), "Tokens: 1 model, 6 of 9 sessions read"),
    (counted(MODEL, wanted=3, found=3, unreadable=1), "Tokens: 1 model, 2 of 3 sessions read"),
    (counted(MODEL, wanted=1, found=1, unread=(Unread("git", "shallow"),)), "Tokens: 1 model, 1 session, some commits not read"),
    (counted(unreadable=2), "Tokens: not read"),
    (None, None),
    (counted(found=0), None),
])
def test_overview_says_in_one_line_what_was_found_and_leads_to_the_table(ledger, said):
    html = render(replace(page(ledger), cycle=build.cycle()))
    assert told(html) == said
    assert html.count('id="tokens"') == (said is not None)
    if said:
        assert html.index('<p class="dates">') < html.index('<p class="tokens-line">') < html.index('<section id="plan"')


def test_with_no_cycle_open_the_line_names_the_cycle_it_counts():
    html = render(replace(page(replace(counted(MODEL, wanted=2, live=False), name="<i>")), cycle=None))
    assert told(html) == "Tokens of the last cycle, &lt;i&gt;: 1 model, 2 sessions"
    assert html.index("No cycle is open.") < html.index('<p class="tokens-line">') < html.index('<section id="plan"')


def test_the_guide_lists_what_the_tokens_miss_once_they_are_shown():
    lost = (Unread("git", "shallow clone"),)
    assert "git: shallow clone" in render(page(counted(MODEL, unread=lost)))
    assert "Every source was read." in render(page(counted(found=0, unread=lost)))


def test_a_cycle_s_name_is_escaped():
    html = who_tab(page(replace(counted(MODEL), name="<i>")))
    assert "&lt;i&gt;, 5 Jan" in html and "<i>" not in html


def test_one_row_for_each_model_each_column_on_its_own_scale_and_no_total():
    html = plain(who_tab(page(counted(Tokens("<b>", 1234567, 10, 0, 1), Tokens("z", 617283, 40, 0, 1)))))
    assert re.findall(r'<span class="figure">([^<]*)</span>', html) == ["1,234,567", "10", "0", "1", "617,283", "40", "0", "1"]
    assert re.findall(r'<rect width="([\d.]+)%"', html) == ["100", "25", "0", "100", "50", "100", "0", "100"]
    assert "&lt;b&gt;" in html and "<b>" not in html
    assert "total" not in html.lower() and "style=" not in html
