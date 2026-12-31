"""
The plan shown on the forge, one way (PDR-0016, ADR-0008).

The cycle files are the plan; this command shows them on GitHub — a milestone per accepted,
closed or stopped cycle, an issue per deliverable — and keeps the display equal to them. A dry
run also previews what a proposed cycle's acceptance would create, and makes none of it. Its own
objects carry a marker in their body; an object without one is never touched — but a person's open
issue a deliverable names as taken up (`issues:`), closed once as a duplicate of the deliverable's
issue and reopened if the deliverable is cut (ADR-0008 decision 12, #776). What the forge
holds decides nothing but whether the display must be rewritten. Two runs at once — one by hand
beside the workflow's — each make what the other has not yet: the next run keeps the oldest of
each, closes the other issues and says a second milestone (D253).

Usage :  nstack board [--root ROOT] [--dry-run]
Output:  0 whatever the forge answers — what was made, updated or not shown is said.
"""

from __future__ import annotations

import datetime
import os
import re
import time
import unicodedata
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path

from napkinstack.fitness import plan
from napkinstack.pull_request import delivered

SHOWN = {"accepted", "closed", "stopped"}  # a proposed cycle decides nothing yet
OPEN_STATES = {"proposed", "ready", "in-progress"}
DONE_STATES = {"accepted", "delivered"}  # delivered: computed from a record, never written (PDR-0022)
LABEL = "deliverable"
STATE_LABEL = "state: {}"
EDITED_THERE = "Generated from {path}: the plan is edited there, in a pull request — an edit made here is undone."
PACE = 1.0  # seconds between two writes: GitHub's advice for content-creating requests
NUMBER = re.compile(r"^(\d+)")
HEADING = re.compile(r"^#\s+(.+?)\s*$", re.M)


def marker(kind: str, key: str) -> str:
    return f"<!-- nstack:{kind} {key} -->"


MARKER = re.compile(r"<!-- nstack:(cycle|deliverable) (\S+) -->")
# On an issue a deliverable takes up (#776): the board's own comment, the last of which says whether
# the board closed it (took) or gave it back (released). A person's reopening is never undone.
TOOK = re.compile(r"<!-- nstack:(took|released) (D[1-9][0-9]*) -->")
# Who may make the display's issues: whoever may write the plan (#709). Anyone may open an issue on a
# public repository and write a marker in it; only an App installed on the repository — the workflow's
# token among them —, its owner, a member of its organisation or a collaborator makes one of these.
# MEMBER is every member, read access only included: membership is the boundary, and a team's writer
# reads MEMBER (ADR-0008 decision 5, D374).
WRITERS = {"OWNER", "MEMBER", "COLLABORATOR"}


def _by_a_writer(issue: dict) -> bool:
    return (issue.get("user") or {}).get("type") == "Bot" or issue.get("author_association") in WRITERS


@dataclass
class Shown:
    """What the files call for, for one forge object."""

    kind: str  # cycle | deliverable
    key: str  # the cycle's number, or the deliverable's identifier
    title: str
    body: str
    state: str  # open | closed
    reason: str | None = None  # an issue's state_reason when closed
    due: str | None = None  # a milestone's due date, ISO
    cycle: str | None = None  # a deliverable's cycle number
    labels: list[str] = field(default_factory=list)
    assignee: str | None = None
    start: datetime.date | None = None  # a cycle's start: how far back pull requests are read
    takes: list[int] = field(default_factory=list)  # the open issues a deliverable takes up (#776)


def _handle(person: str) -> str | None:
    """A GitHub login from a hold's person, when it names one: a handle, or a noreply address."""
    found = re.fullmatch(r"\s*@?([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))\s*", person)
    if found:
        return found[1]
    noreply = re.search(r"<(?:\d+\+)?([A-Za-z0-9-]+)@users\.noreply\.github\.com>", person)
    return noreply[1] if noreply else None


def _reason(state: str) -> str:
    return "completed" if state in DONE_STATES else "not_planned"


def _same(title: str) -> str:
    """A title as two are compared: whole, whatever its script, but for its case and spaces."""
    return " ".join(unicodedata.normalize("NFKC", title).casefold().split())


def desired(root: Path, holders: dict[str, str] | None = None, pulls: dict[str, list[int]] | None = None,
            today: datetime.date | None = None, delivered: set[str] | None = None,
            statuses: set[str] = SHOWN) -> tuple[list[Shown], list[str]]:
    """The display the cycle files call for, and what cannot be shown and why. `holders`:
    deliverable identifier to the hold's person; `pulls`: identifier to the pull requests whose
    description names it."""
    holders, pulls, delivered = holders or {}, pulls or {}, delivered or set()
    cycles: dict[str, list[tuple[Path, dict]]] = {}
    for path in plan.cycle_files(root):
        data = plan.read_front_matter(path)[0]
        found = NUMBER.match(path.stem)
        if data and plan.one_of(data.get("status"), statuses) and found:
            cycles.setdefault(found[1], []).append((path, data))
    said = [f"cycle {number} not shown: {len(files)} cycle files carry its number "
            f"({', '.join(path.name for path, _ in files)})" for number, files in cycles.items() if len(files) > 1]
    seen: dict[str, list[str]] = {}
    kept: set[tuple[str, str]] = set()  # (cycle, identifier) that cycle accepted, or still runs
    titles: dict[str, set[str]] = {}
    for number, files in sorted(cycles.items(), key=lambda entry: int(entry[0])):
        items = files[0][1].get("deliverables") if len(files) == 1 else None
        for item in items if isinstance(items, list) else []:
            if isinstance(item, dict) and item.get("id"):
                seen.setdefault(str(item["id"]), []).append(number)
                titles.setdefault(str(item["id"]), set()).add(_same(str(item.get("title") or "")))
                # A preview: the running cycle is closed by the time the proposed one is accepted (C5).
                over = files[0][1].get("status") in ("closed", "stopped") or "proposed" in statuses
                if plan.one_of(item.get("state"), DONE_STATES) or not over:
                    kept.add((number, str(item["id"])))
    # Left unaccepted by its earlier cycles, a deliverable comes back under its id (framing.md §4): shown in
    # the latest, its issue moved there (D411, #793). Under another title it is other work:
    # identifiers may restart at D1 each cycle. Any identifier used twice otherwise is two deliverables.
    twice = {ident for ident, numbers in seen.items()
             if len(set(numbers)) < len(numbers) or len(titles[ident]) > 1 or any((number, ident) in kept for number in numbers[:-1])}
    for ident in sorted(twice):
        within = sorted({number for number in seen[ident] if seen[ident].count(number) > 1}, key=int)
        why = (f"twice or more in cycle {', '.join(within)}:" if within
               else f"in cycles {', '.join(seen[ident])}"
               + (" under several titles: carried over, it keeps the same title;" if len(titles[ident]) > 1
                  else ", one of which accepted it or still runs:"))
        said.append(f"{ident} not shown: its identifier is used {why} other work takes an identifier of its own")
    shown: list[Shown] = []
    for number, files in sorted(cycles.items()):
        if len(files) > 1:
            continue
        path, data = files[0]
        relative = path.relative_to(root).as_posix()
        closed = data.get("status") not in ("accepted", "proposed")  # proposed: only ever previewed
        text = path.read_text(encoding="utf-8", errors="replace")
        front = plan.FRONT_MATTER.match(text)
        heading = HEADING.search(text[front.end():] if front else text)
        title = heading[1] if heading and heading[1].lower().startswith("cycle") else f"Cycle {path.stem}"
        goal = str(data.get("goal") or "").strip()
        end = plan.as_date(data.get("end"))
        shown.append(Shown(
            kind="cycle", key=number, title=title, state="closed" if closed else "open",
            body="\n\n".join(part for part in (goal, plan.progress_of(path, data, today, appetite=False, delivered=set() if closed else delivered),
                                               EDITED_THERE.format(path=relative), marker("cycle", number)) if part),
            due=str(end) if end else None, start=plan.as_date(data.get("start"))))
        items = data.get("deliverables")
        for item in items if isinstance(items, list) else []:
            if (not isinstance(item, dict) or not item.get("id") or str(item["id"]) in twice
                    or seen[str(item["id"])][-1] != number):
                continue
            ident, state = str(item["id"]), str(item.get("state") or "")
            state = "delivered" if ident in delivered and not closed else state
            listed = item.get("acceptance")
            criteria = [f"- [{'x' if state in DONE_STATES else ' '}] {line}"
                        for line in (listed if isinstance(listed, list) else [listed] if isinstance(listed, str) else [])
                        if isinstance(line, str)]
            person = holders.get(ident)
            lines = [f"**Module**: `{item.get('module')}`" if item.get("module") else "",
                     f"**State**: {state}" + (f" · **held by** {person}" if person else ""),
                     "**Acceptance criteria**\n\n" + "\n".join(criteria) if criteria else "",
                     "**Pull requests**: " + ", ".join(f"#{n}" for n in pulls.get(ident, [])[:10]) if pulls.get(ident) else "",
                     EDITED_THERE.format(path=relative), marker("deliverable", ident)]
            shut = closed or state not in OPEN_STATES  # a closed cycle's unfinished work closes with it
            shown.append(Shown(
                kind="deliverable", key=ident, title=f"{ident} — {item.get('title') or ident}",
                body="\n\n".join(line for line in lines if line), cycle=number,
                state="closed" if shut else "open", reason=_reason(state) if shut else None,
                labels=[LABEL, STATE_LABEL.format(state)], assignee=_handle(person) if person else None,
                takes=plan.taken(item)))
    return shown, said


# --- the forge -------------------------------------------------------------------------------

def _pages(forge, path: str, stop=lambda item: False) -> list[dict]:
    """Every object a listing returns, page after page — or until `stop` says the rest is older."""
    from napkinstack.hold import Refused, _call

    found, page = [], 1
    while True:
        answer = _call(forge, "GET", f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        if not isinstance(answer, list):  # never read as an empty listing
            raise Refused("the answer is not a list")
        if not answer:
            return found
        for item in answer:
            if not isinstance(item, dict):
                raise Refused("an entry of the answer is not an object")
            if stop(item):
                return found
            found.append(item)
        if len(answer) < 100:
            return found
        page += 1


def _own(objects: list[dict], field_name: str, kind: str) -> dict[str, dict]:
    """The display's own objects, by the key their marker carries — the oldest where two runs at
    once made two (D253); others are never touched."""
    own: dict[str, dict] = {}
    for item in sorted(objects, key=lambda item: int(item.get("number") or 0)):
        found = MARKER.search(str(item.get(field_name) or ""))
        if found and found[1] == kind:
            own.setdefault(found[2], item)
    return own


def _seconds(objects: list[dict], field_name: str, kind: str) -> list[tuple[str, dict]]:
    """The display's own objects that `_own` does not keep: a second one of the same key, made by a
    run beside another — by hand while the workflow ran (D253)."""
    kept = {id(item) for item in _own(objects, field_name, kind).values()}
    return [(found[2], item) for item in objects
            if (found := MARKER.search(str(item.get(field_name) or ""))) and found[1] == kind and id(item) not in kept]


def _holders(root: Path, idents: list[tuple[str, str]]) -> dict[str, str] | None:
    """The person holding each open deliverable, or None when the holds cannot be read."""
    from napkinstack import hold

    try:
        hold.fetch(root)
    except hold.Unreachable:
        return None
    stems = {NUMBER.match(path.stem)[1]: path.stem for path in plan.cycle_files(root) if NUMBER.match(path.stem)}
    holders = {}
    for number, ident in idents:
        found = hold.read(root, stems.get(number, number), ident)
        if found.held:
            holders[ident] = found.person
    return holders


def _pulls(forge, since: datetime.date | None) -> dict[str, list[int]]:
    """The pull requests whose description names a deliverable, newest first, back to the
    earliest start of a shown cycle — read with the rule K3 reads."""
    def older(item: dict) -> bool:
        created = str(item.get("created_at") or "")[:10]
        return bool(since and created and created < since.isoformat())

    pulls: dict[str, list[int]] = {}
    for item in _pages(forge, "/pulls?state=all&sort=created&direction=desc", older):
        for ident in delivered(str(item.get("body") or "")) if item.get("number") else []:
            pulls.setdefault(ident, []).append(int(item["number"]))
    return pulls


def _clean(text) -> str:
    return "\n".join(line.rstrip() for line in str(text or "").replace("\r\n", "\n").strip().split("\n"))


def run(root: Path, dry_run: bool = False, today: datetime.date | None = None) -> int:
    from napkinstack import hold

    if dry_run:
        _preview(root, today)
    first, said = desired(root, today=today)
    if not first:
        _tell(said, "Plan on the forge: nothing to show — no accepted, closed or stopped cycle")
        return 0
    forge = hold._forge(root, hold.remote(root))
    if forge is None:
        _tell([hold.unshown(root)], "Plan on the forge")
        return 0
    lines = list(said)
    try:
        open_ones = [(item.cycle, item.key) for item in first if item.kind == "deliverable" and item.state == "open"]
        holders = _holders(root, open_ones)
        if holders is None:
            lines.append("holders not shown: the holds cannot be read — assignees left as they are")
        starts = [item.start for item in first if item.kind == "cycle" and item.start]
        cycle = plan.accepted_cycle(root)
        done = plan.delivered_in(root, *cycle) if cycle and holders is not None else set()
        shown, _ = desired(root, holders or {}, _pulls(forge, min(starts) if starts else None), today, done)
        milestones = _pages(forge, "/milestones?state=all")
        # Every issue, not those carrying the label: a label removed by hand leaves the marker. An
        # issue a writer did not make is a person's, marker or not: never the display (#709).
        issues = [item for item in _pages(forge, "/issues?state=all")
                  if "pull_request" not in item and _by_a_writer(item)]
        taking = _taking(shown)
        if holders is None:  # the records unread too: one failed fetch reopens nothing they closed
            # Closed only where every issue of the deliverable is: a second, open one made by two runs
            # at once is not a record the holds closed (D253).
            states: dict[str, set] = {}
            for item in issues:
                if (found := MARKER.search(str(item.get("body") or ""))) and found[1] == "deliverable":
                    states.setdefault(found[2], set()).add(item.get("state"))
            closed_ones = {key for key, seen in states.items() if seen == {"closed"}}
            shown = [item for item in shown if not (item.kind == "deliverable" and item.state == "open" and item.key in closed_ones)]
        def holder(number: int) -> str | None:  # who holds an issue out of cycle (D216), when holds were read
            found = hold.read(root, hold.ISSUES, f"issue-{number}") if holders is not None else None
            return found.person if found and found.held else None

        lines += _apply(forge, shown, milestones, issues, dry_run, keep_assignees=holders is None, holder=holder,
                        taking=taking)
    except hold.Refused as error:
        limited = re.search(r"HTTP 429|rate limit", str(error), re.I)
        lines.append(f"not shown further: {error}" + (" — partially shown, the rest at the next run" if limited else ""))
    except Exception as error:  # an answer nobody foresaw: said, never a failed merge
        lines.append(f"not shown further: {type(error).__name__}: {error}")
    _tell(lines, f"Plan on the forge ({forge[1]})" + (" — dry run, nothing applied" if dry_run else ""))
    return 0


def _preview(root: Path, today: datetime.date | None) -> None:
    """What a proposed cycle's acceptance would create, said on a dry run and never made (#372): the
    decider reviews the breakdown as the board will show it, before the acceptance decides it."""
    numbers, idents = set(), set()
    for path in plan.cycle_files(root):
        data = plan.read_front_matter(path)[0]
        found = NUMBER.match(path.stem)
        if data and data.get("status") == "proposed" and found:
            numbers.add(found[1])
            items = data.get("deliverables")
            idents |= {str(item["id"]) for item in items if isinstance(item, dict) and item.get("id")} \
                if isinstance(items, list) else set()
    if not numbers:
        return
    # Read beside the cycles already shown: what their acceptance would collide with is said too.
    every, said = desired(root, today=today, statuses=SHOWN | {"proposed"})
    for number in sorted(numbers):
        cycle = next((item for item in every if item.kind == "cycle" and item.key == number), None)
        if cycle is None:
            continue
        print(f"On acceptance of cycle {number} — previewed, nothing made:\n"
              f"  milestone {cycle.title}, ends {cycle.due or 'with no end date'}")
        for item in every:
            if item.kind == "deliverable" and item.cycle == number:
                state = item.labels[-1].removeprefix("state: ") if item.labels else ""
                print(f"  issue {item.title} — {state}" + (", shown closed" if item.state == "closed" else ""))
                if _live(item):
                    for taken in item.takes:
                        print(f"  would close #{taken} as a duplicate of {item.key}'s issue (taken up)")
    for line in said:
        if any(re.search(rf"\b{re.escape(key)}\b", line) for key in numbers | idents):
            print(f"  NOTE on acceptance: {line}")


def _tell(lines: list[str], head: str) -> None:
    """Said in the output; in GitHub Actions, also in the job's summary, and what was not shown as
    a warning a person sees on the run."""
    print(f"{head}:")
    print("\n".join(f"  {line}" for line in lines) or "  in step with the cycle files: nothing to change")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as out:
            out.write(f"### {head}\n\n" + ("\n".join(f"- {line}" for line in lines) or "In step: nothing to change.") + "\n")
    if os.environ.get("GITHUB_ACTIONS") == "true":
        for line in lines:
            if "not shown" in line:
                print(f"::warning title=Plan on the forge::{line}")


def _apply(forge, shown: list[Shown], milestones: list[dict], issues: list[dict], dry_run: bool,
           keep_assignees: bool = False, holder=lambda number: None,
           taking: dict[str, set[int]] | None = None) -> list[str]:
    from napkinstack.hold import Refused, _call

    said: list[str] = []

    def call(*args):
        if dry_run:
            return {}
        answer = _call(forge, *args)
        time.sleep(PACE)
        return answer

    own_milestones, own_issues = _own(milestones, "description", "cycle"), _own(issues, "body", "deliverable")
    foreign_titles = {item.get("title") for item in milestones if not MARKER.search(str(item.get("description") or ""))}
    present = {str(label.get("name") or "").lower() for label in _pages(forge, "/labels")}  # one name, any case
    for name in sorted(label for label in {label for item in shown for label in item.labels} if label.lower() not in present):
        call("POST", "/labels", {"name": name, "color": "1d76db" if name == LABEL else "c5def5",
                                 "description": "Shown from the cycle files by nstack board"})
        said.append(f"made label {name}")

    numbers: dict[str, int | None] = {}
    for item in (entry for entry in shown if entry.kind == "cycle"):
        # Noon, UTC: GitHub keeps a due date as midnight, Pacific time, of the day it receives —
        # sent at midnight UTC, it would read the day before.
        want = {"title": item.title, "description": item.body, "state": item.state,
                **({"due_on": f"{item.due}T12:00:00Z"} if item.due else {})}
        have = own_milestones.get(item.key)
        if have is None:
            if item.title in foreign_titles:
                said.append(f"cycle {item.key} not shown: a milestone titled '{item.title}' exists that the display "
                            "did not make — rename it, or put the marker back")
                numbers[item.key] = None
                continue
            made = call("POST", "/milestones", want)
            numbers[item.key] = made.get("number") if isinstance(made, dict) else None
            said.append(f"made milestone {item.title}")
            continue
        numbers[item.key] = have.get("number")
        if not have.get("number"):
            continue
        changed = [name for name in ("title", "state") if have.get(name) != want[name]]
        if _clean(have.get("description")) != _clean(want["description"]):
            changed.append("description")
        if item.due and str(have.get("due_on") or "")[:10] != item.due:
            changed.append("due date")
        if changed:
            call("PATCH", f"/milestones/{have['number']}", want)
            said.append(f"updated milestone {item.title}: {', '.join(changed)}")
        ours = sum(1 for issue in own_issues.values()
                   if isinstance(issue.get("milestone"), dict) and issue["milestone"].get("number") == have.get("number"))
        theirs = int(have.get("open_issues") or 0) + int(have.get("closed_issues") or 0) - ours
        if theirs > 0:
            said.append(f"{theirs} item(s) in {item.title} not from the plan: GitHub's bar counts them, the "
                        "description's line does not")

    assignable: dict[str, bool] = {}

    def can_assign(login: str) -> bool:
        if login not in assignable:
            try:
                _call(forge, "GET", f"/assignees/{urllib.parse.quote(login)}")
                assignable[login] = True
            except Refused:
                assignable[login] = False
        return assignable[login]

    issue_of: dict[str, int] = {}  # each deliverable's issue number, a new one's included
    for item in (entry for entry in shown if entry.kind == "deliverable"):
        have = own_issues.get(item.key)
        if have is not None and not have.get("number"):
            continue
        if have is not None:
            issue_of[item.key] = int(have["number"])
        assignees = [item.assignee] if item.assignee and can_assign(item.assignee) else []
        if keep_assignees and have is not None:
            assignees = sorted(a.get("login") for a in have.get("assignees") or [] if isinstance(a, dict))
        want = {"title": item.title, "body": item.body, "labels": item.labels,
                "milestone": numbers.get(item.cycle), "assignees": assignees}
        if have is None:
            made = call("POST", "/issues", want)
            if isinstance(made, dict) and made.get("number"):
                issue_of[item.key] = int(made["number"])
            if item.state == "closed" and isinstance(made, dict) and made.get("number"):
                call("PATCH", f"/issues/{made['number']}", {"state": "closed", "state_reason": item.reason})
            said.append(f"made issue {item.title}")
            continue
        changed = ["title"] if have.get("title") != want["title"] else []
        if _clean(have.get("body")) != _clean(want["body"]):
            changed.append("body")
        if ({str(label.get("name") or "").lower() for label in have.get("labels") or [] if isinstance(label, dict)}
                != {label.lower() for label in item.labels}):
            changed.append("labels")
        milestone = have.get("milestone")
        if (milestone.get("number") if isinstance(milestone, dict) else None) != want["milestone"]:
            changed.append("milestone")
        if {a.get("login") for a in have.get("assignees") or [] if isinstance(a, dict)} != set(assignees):
            changed.append("assignees")
        if have.get("state") != item.state:
            changed.append("state")
            want.update(state=item.state, state_reason=item.reason or "reopened")
        elif item.state == "closed" and have.get("state_reason") != item.reason:
            changed.append("state reason")
            want.update(state="closed", state_reason=item.reason)
        if changed:
            call("PATCH", f"/issues/{have['number']}", want)
            said.append(f"updated issue {item.title}: {', '.join(changed)}")

    # Two runs at once each made what the other had not yet (D253): the oldest is the display, the
    # others are closed — objects the display made, never one without its marker.
    for key, extra in _seconds(issues, "body", "deliverable"):
        if extra.get("number") and (extra.get("state") == "open" or extra.get("milestone") or extra.get("labels")):
            kept = own_issues[key].get("number")
            # Out of the milestone and the labels too: its bar and its views count the display's issue once.
            call("PATCH", f"/issues/{extra['number']}", {"state": "closed", "state_reason": "not_planned",
                                                        "milestone": None, "labels": []})
            said.append(f"closed issue #{extra['number']}: a second issue of {key}, made by two runs at once — "
                        f"#{kept} shows it")
    for key, extra in _seconds(milestones, "description", "cycle"):
        said.append(f"milestone #{extra.get('number')} is a second one of cycle {key}, made by two runs at once: "
                    f"#{own_milestones[key].get('number')} shows it — delete #{extra.get('number')} on the forge: the "
                    "display's issues are on the first already")

    # An issue a live deliverable takes up stays closed, whichever other deliverable is cut; read from
    # every live deliverable, those a failed holds fetch keeps off the display included.
    taking = taking if taking is not None else _taking(shown)
    for item in (entry for entry in shown if entry.kind == "deliverable" and entry.takes):
        said += _take(forge, call, item, issue_of.get(item.key), set(issue_of.values()), dry_run, holder, taking)

    wanted = {item.key for item in shown if item.kind == "deliverable"}
    for key, have in own_issues.items():
        if key not in wanted and have.get("state") == "open" and have.get("number"):
            call("PATCH", f"/issues/{have['number']}", {"state": "closed", "state_reason": "not_planned"})
            said.append(f"closed issue {have.get('title')}: its deliverable is no longer in a shown cycle")
    if any(line.startswith("updated ") for line in said):
        # The run cannot tell the plan moving from a hand edit; it says what either means.
        said.append("an update follows the cycle files and the pull requests, and undoes a change made here by "
                    "hand: the plan is edited in the cycle files, in a pull request")
    return said


def _live(item: Shown) -> bool:
    """A deliverable still planned, or done: the issues it takes up stay closed. Dropped, deferred, or
    left unfinished by its cycle's end — closed `not_planned` — it gives them back (#776)."""
    return item.state == "open" or item.reason == "completed"


def _taking(shown: list[Shown]) -> dict[str, set[int]]:
    """The issues each live deliverable takes up, by deliverable."""
    return {item.key: set(item.takes) for item in shown if item.kind == "deliverable" and _live(item)}


def _take(forge, call, item: Shown, shown: int | None, display: set[int], dry_run: bool,
          holder=lambda number: None, taking: dict[str, set[int]] | None = None) -> list[str]:
    """Close each issue a deliverable takes up as a duplicate of its issue, once, with a comment linking
    the two; reopen the ones it closed when the deliverable is cut (ADR-0008 decision 12, #776). Only a
    person's open issue is taken; the board's last marker comment on the issue, by a writer and whichever
    deliverable wrote it, is the memory: a person's reopening after any deliverable took it is left alone."""
    from napkinstack.hold import Refused, _call

    taking = taking or {}
    said: list[str] = []
    link = f"#{shown}" if shown else f"{item.key}'s issue"
    for number in item.takes:
        try:
            issue = _call(forge, "GET", f"/issues/{number}")
        except Refused as error:
            said.append(f"#{number} not taken up by {item.key}: the forge did not give it ({error})")
            continue
        if not isinstance(issue, dict) or "pull_request" in issue or number in display or MARKER.search(
                str(issue.get("body") or "")):
            said.append(f"#{number} not taken up by {item.key}: a pull request or the display's own issue, "
                        "never closed — name a person's issue in the cycle file")
            continue
        marks = [found for comment in _pages(forge, f"/issues/{number}/comments") if _by_a_writer(comment)
                 for found in TOOK.finditer(str(comment.get("body") or ""))]
        last, by = (marks[-1][1], marks[-1][2]) if marks else (None, None)
        board_closed = issue.get("state") == "closed" and issue.get("state_reason") in ("duplicate", "not_planned", None)
        person = holder(number)
        # A hold on the issue (D216) is not moved — the board writes no hold —: its holder is told.
        moved = f"; it is held by {person}: the work goes on as {item.key} — nstack claim {item.key}" if person else ""
        if _live(item) and last == "took" and by != item.key and number not in taking.get(by, ()) and board_closed:
            # Handed over: the deliverable that took it is cut, or names it no more, and this one carries
            # the work on — the usual case, carried-over work under a new id. Already closed: linked only.
            if dry_run:
                said.append(f"would link #{number} to {link} ({item.key}): {by}, which took it up, no longer does{moved}")
                continue
            try:
                call("POST", f"/issues/{number}/comments", {"body": (
                    f"Duplicate of {link} — now taken up by {item.key}, cycle {item.cycle}, after {by}: the work "
                    f"is tracked there, from the cycle file{moved}. Reopened by a person, this issue is left open.\n\n"
                    f"<!-- nstack:took {item.key} -->")})
            except Refused as error:
                said.append(f"#{number} not linked to {item.key}: the forge refused ({error}) — the next run tries again")
                continue
            said.append(f"linked #{number} to {link} ({item.key}): {by}, which took it up, no longer does{moved}")
        elif _live(item) and last != "took":
            if issue.get("state") != "open":
                continue  # closed by a person before the board took it: theirs
            if dry_run:
                said.append(f"would close #{number} as a duplicate of {link} ({item.key}){moved}")
                continue
            # Closed first: a close refused leaves no comment saying it was taken, and the next run tries again.
            try:
                try:
                    call("PATCH", f"/issues/{number}", {"state": "closed", "state_reason": "duplicate"})
                except Refused:  # a forge that knows no duplicate reason
                    call("PATCH", f"/issues/{number}", {"state": "closed", "state_reason": "not_planned"})
            except Refused as error:
                said.append(f"#{number} not closed for {item.key}: the forge refused ({error}) — the next run tries again")
                continue
            try:
                call("POST", f"/issues/{number}/comments", {"body": (
                    f"Duplicate of {link} — taken up by {item.key}, cycle {item.cycle}: the work is tracked there, "
                    f"from the cycle file{moved}. Reopened by a person, this issue is left open.\n\n"
                    f"<!-- nstack:took {item.key} -->")})
            except Refused as error:  # closed with no marker: from now on it reads as a person's close
                said.append(f"closed #{number} for {item.key}, but the forge refused its comment ({error}): no link "
                            f"is written, and cutting {item.key} will not reopen it — link the two by hand")
                continue
            said.append(f"closed #{number} as a duplicate of {link} ({item.key}){moved}")
        elif (not _live(item) and last == "took" and by == item.key and board_closed
              and not any(number in numbers for numbers in taking.values())):
            # Closed another way — completed — a person closed it after reopening it: theirs. A forge that
            # gives no reason (None) is read as the board's close.
            why = "dropped" if "state: dropped" in item.labels else "deferred" if "state: deferred" in item.labels \
                else "left unfinished by its cycle"
            if dry_run:
                said.append(f"would reopen #{number}: {item.key} is {why}")
                continue
            # Reopened first: a reopen refused leaves the marker on "took", and the next run tries again.
            try:
                call("PATCH", f"/issues/{number}", {"state": "open", "state_reason": "reopened"})
            except Refused as error:
                said.append(f"#{number} not reopened for {item.key}: the forge refused ({error}) — the next run tries again")
                continue
            try:
                call("POST", f"/issues/{number}/comments", {"body": (
                    f"Open again: {item.key}, which took this issue up, is {why}.\n\n"
                    f"<!-- nstack:released {item.key} -->")})
            except Refused as error:  # open, its marker still "took": read as a person's reopen, left alone
                said.append(f"reopened #{number}: {item.key} is {why}; the forge refused its comment ({error})")
                continue
            said.append(f"reopened #{number}: {item.key} is {why}")
    return said
