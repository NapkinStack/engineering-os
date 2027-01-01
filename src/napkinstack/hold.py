"""
Who holds a deliverable (PDR-0015, ADR-0007).

A hold is a branch `nstack/hold/<cycle>/<id>` whose empty commits are its events — claim, renew,
take-over, release — each naming the person accountable and the agent's session as trailers.
The shared remote takes the first of two claims and refuses the second, which does not descend
from it: the refusal is git's, on any forge. A hold is never merged; its work is on branches
`d<n>-…`, whose newest commit says when it was last worked on.

Usage :  nstack claim D<n> [--session S] [--person P] [--take-over]
         nstack claim '#<issue>' [...]   — work no cycle plans (D216)
         nstack unclaim D<n> | '#<issue>' [--session S] [--person P]
         nstack deliver D<n> --held '#12' [--held '2=#13'] [--session S] [--person P]
         nstack deliver --write-states
Output:  0 when the hold is taken, renewed or released; 1 when refused — saying who holds it.

An issue — work no cycle plans: a bug found in review, a flaky test, a follow-up — is held the
same way, on `nstack/hold/issues/issue-<n>`, its work on branches `issue-<n>-…`, in a framed project or
not (D216, #385). A forge's assignee says who works on an issue and refuses nobody; the hold does.

Two sessions of one person are two holders (D181, D185): a session renews only a hold it is on; a
person's other session takes it with --take-over, on that person's word. An agent restarted under a
new session is the same holder: its own App's identity committed every event that put a session on
the hold, and it renews, said and recorded with the session it leaves (#498): two live sessions of
one agent are one holder. A person with no session
has nothing to tell apart, and their name answers.

A `deliver` event records a delivery, criterion by criterion (PDR-0022): a rule refuses it with no
merge of the deliverable on the default branch. `delivered` is computed from it and from those
merges, and never written in the cycle file until its closure.
"""

from __future__ import annotations

import base64
import datetime
import http.client
import json
import os
import re
import shlex
import subprocess
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from napkinstack.attest import _remote
from napkinstack.fitness import lots, plan
from napkinstack.project import ANSWERS
from napkinstack.purpose import NEXT

PREFIX = "nstack/hold"
PAUSE = ".nstack/playbooks/pause-and-resume.md"
RESUME = Path(".nstack/local/resume.md")  # the note a session leaves in its clone: an agent writes it, never nstack (D282)
MIRROR = "refs/nstack-remote"  # what the remote holds, as last fetched: holds, and work branches
LIMIT = 7  # days without work before a hold is stale, unless the project's answer hold_days says otherwise
DAY = 86400
TAKEABLE = {"ready", "in-progress"}
GROWN = 10  # merges past which a deliverable still open is said to have grown (#839): most take one, a split one a few
ISSUES = "issues"  # the hold's namespace for issues, in place of a cycle's name
_NOREPLY = re.compile(r"(?:\d+\+)?(?P<login>[^@<>\s]+)@users\.noreply\.github\.com", re.I)  # as pull_request.NOREPLY
ISSUE = re.compile(r"(?:#|issue-)?([1-9][0-9]{0,8})", re.I)  # #12, 12 or issue-12: # starts a shell comment


@dataclass
class Hold:
    tip: str | None = None
    event: str | None = None  # the last one; None when the deliverable was never held
    person: str = ""
    sessions: list[str] = field(default_factory=list)
    identities: set[str] = field(default_factory=set)  # who committed the events that put its sessions on it
    since: int = 0
    worked: int = 0  # the newest of its last event and its work branches' tips
    criteria: list[str] = field(default_factory=list)  # what a `deliver` event says holds each criterion
    merged: list[str] = field(default_factory=list)  # the merges a `deliver` event named with --merged (#666)

    @property
    def held(self) -> bool:
        return self.event not in (None, "release", "deliver")

    @property
    def recorded(self) -> bool:
        """A delivery is on record; whether it still stands is `delivered`'s to say."""
        return self.event == "deliver" and bool(self.criteria)  # with none, no rule ever ran on it


def _git(root: Path, *args: str, check: bool = False, stdin: str | None = None,
         timeout: int | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, errors="replace", check=check, input=stdin,
                          timeout=timeout,
                          # A remote asking for a password is unreachable, not a wait.
                          env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})


def remote(root: Path) -> str | None:
    return _remote(root)


class Unreachable(Exception):
    """The remote could not be read: nothing about its holds is known."""


def _then(error: Exception, action: str) -> str:
    """The Action line a caller adds, unless the error already says its own."""
    return "" if "Action:" in str(error) else f"\n      Action: {action}"


def fetch(root: Path, again: bool = False) -> str | None:
    """Brings the remote's holds, work branches and default branch in, as they are now; returns
    the remote's name. `again`: the read after a refused push, which must see the hold that won."""
    name = remote(root)
    if name is not None:
        try:
            got = _git(root, *_ci_credential(root, name), "fetch", "--quiet", "--prune", "--no-tags", name, f"+HEAD:{MIRROR}/base",
                       f"+refs/heads/{PREFIX}/*:{MIRROR}/hold/*", f"+refs/heads/d*:{MIRROR}/work/d*",
                       f"+refs/heads/issue-*:{MIRROR}/work/issue-*",
                       timeout=60)
        except subprocess.TimeoutExpired:
            raise Unreachable(f"no answer from {name} within a minute") from None
        if got.returncode != 0:
            raise Unreachable(got.stderr.strip().splitlines()[0] if got.stderr.strip() else f"{name} refused the fetch")
        _not_a_clone(root, name)
    return name


def _not_a_clone(root: Path, name: str) -> None:
    """A local remote that is somebody's working clone — a verifier's `git clone --shared` of a
    clone — is no shared remote: a hold pushed there is seen by nobody else, and the holds it
    fetched are not its own branches (D256, #505). Refused, and said. A local hub — a bare
    repository, or a working tree that is itself nobody's clone — stays a shared remote."""
    url = _git(root, "remote", "get-url", name).stdout.strip()
    if not url.startswith("file://"):
        if re.match(r"[A-Za-z][A-Za-z0-9+.-]*://", url):
            return
        if re.match(r"[^/\\]+:", url) and not re.match(r"[A-Za-z]:[/\\]", url):
            return  # user@host:path, never a local path; a Windows drive letter is one
    path = Path(urllib.request.url2pathname(urllib.parse.urlparse(url).path)) if url.startswith("file://") else root / url
    if not path.is_dir():
        return
    if (_git(path, "rev-parse", "--is-bare-repository").stdout.strip() == "false"
            and _git(path, "remote").stdout.strip()):
        raise Unreachable(f"{name} is a working clone ({url}), not the shared remote: a hold pushed there is seen by "
                          f"nobody else, and the holds it fetched are not its own.\n      Action: point {name} at the "
                          f"shared remote (git remote set-url {name} <its address>), or run this where the remote is "
                          "the shared one")


def _ci_credential(root: Path, name: str) -> list[str]:
    """In GitHub Actions, the job's token for this one command: the checkout keeps no credential
    (`persist-credentials: false`), and a private repository's holds are read with it (ADR-0008).
    Never on a workstation, and never to another host."""
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    url = _git(root, "config", f"remote.{name}.url").stdout.strip()
    if os.environ.get("GITHUB_ACTIONS") != "true" or not token or not url.startswith("https://github.com/"):
        return []
    secret = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    print(f"::add-mask::{secret}", flush=True)  # never printed in clear by the runner, as actions/checkout does
    return ["-c", f"http.https://github.com/.extraheader=AUTHORIZATION: basic {secret}"]


def _hold_ref(root: Path, cycle: str, ident: str) -> str:
    return f"{MIRROR}/hold/{cycle}/{ident}" if remote(root) else f"refs/heads/{PREFIX}/{cycle}/{ident}"


def _work_refs(root: Path, ident: str) -> str:
    return f"{MIRROR}/work/{ident.lower()}-*" if remote(root) else f"refs/heads/{ident.lower()}-*"


NOREPLY = re.compile(r"(?:\d+\+)?(?P<login>[^@]+)@users\.noreply\.github\.com", re.I)


def _names(person: str) -> set[str]:
    """What names a person: a handle without its @, or a git identity's email and its local
    part — a GitHub noreply address naming its account. Never a display name: anyone may carry it."""
    found = re.fullmatch(r"\s*(.*?)\s*<([^>]*)>\s*", person)
    if not found:
        return {person.strip().lstrip("@").lower()} - {""}
    email = found[2].strip().lower()
    noreply = NOREPLY.fullmatch(email)
    return {email, noreply["login"] if noreply else email.split("@")[0]} - {""}


def same(one: str, other: str) -> bool:
    """One person, whether named by a handle (@alice) or by git (Alice <alice@example.org>). Said,
    not proven: whoever may push may name anyone, as an attested record."""
    return bool(_names(one) & _names(other))


def read(root: Path, cycle: str, ident: str) -> Hold:
    """The hold as its events say, oldest first — its sessions ordered by their latest event; its last
    work from the deliverable's branches."""
    found = Hold()
    ref = _hold_ref(root, cycle, ident)
    log = _git(root, "log", "--reverse", "--format=%H%x1f%ct%x1f%ce%x1f"
               "%(trailers:key=Hold-Event,valueonly,separator=)%x1f"
               "%(trailers:key=Hold-Person,valueonly,separator=)%x1f"
               "%(trailers:key=Agent-Session,valueonly,separator=)%x1f"
               "%(trailers:key=Hold-Criterion,valueonly,separator=%x1d)%x1f"
               "%(trailers:key=Hold-Merged,valueonly,separator=%x1d)%x1e", ref)
    if log.returncode != 0:
        return found
    for entry in filter(str.strip, log.stdout.split("\x1e")):
        sha, at, committer, event, person, session, criteria, merged = (part.strip() for part in entry.split("\x1f"))
        found.tip, found.event = sha, event
        if event in ("claim", "take-over", "deliver"):  # a record names who said it, whoever held it
            found.person, found.sessions, found.identities, found.since = person, [], set(), int(at)
        if event in ("claim", "take-over", "renew", "deliver") and session:
            found.identities.add(committer.casefold())
            # the latest event's session is the current one (#746); sessions compare casefolded, as K5 does
            found.sessions = [one for one in found.sessions if one.casefold() != session.casefold()] + [session]
        found.criteria = [one.strip() for one in criteria.split("\x1d") if one.strip()] if event == "deliver" else []
        # "<full sha> #<n>": the commit, then the pull request its subject names, when it names one (#666)
        found.merged = [one.split()[0] for one in merged.split("\x1d") if one.strip()] if event == "deliver" else []
        found.worked = int(at)
    tips = _git(root, "for-each-ref", "--format=%(committerdate:unix)", _work_refs(root, ident)).stdout.split()
    found.worked = max([found.worked, *map(int, tips)])
    return found


def limit(root: Path) -> int:
    try:
        answers = yaml.safe_load((root / ANSWERS).read_text(encoding="utf-8")) or {}
        return int(answers.get("hold_days", LIMIT))
    except (OSError, yaml.YAMLError, TypeError, ValueError):
        return LIMIT


def when(at: int) -> str:
    return datetime.datetime.fromtimestamp(at, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def latest(sessions: list[str]) -> str:
    """The session of the hold's latest event, and how many earlier ones it keeps (#746): an agent
    restarted at every merge renews from a new session each time; the hold keeps them all for K5."""
    earlier = f" (+{len(sessions) - 1} earlier)" if len(sessions) > 1 else ""
    return f"{sessions[-1]}{earlier}" if sessions else ""


def agents(found: Hold) -> list[str]:
    """The agents a hold's events were committed as (#767): the GitHub App accounts among its identities —
    `<slug>[bot]`, from their noreply address. A person's own address names no agent, and is not said."""
    return sorted({match["login"] for identity in found.identities
                   if (match := _NOREPLY.fullmatch(identity)) and match["login"].endswith("[bot]")})


def said(found: Hold) -> str:
    agent = f", agent {' and '.join(agents(found))}" if agents(found) else ""
    sessions = f", session {latest(found.sessions)}" if found.sessions else ""
    return f"held by {found.person}{agent}{sessions}, since {when(found.since)}, last worked on {when(found.worked)}"


def _deliverable(root: Path, ident: str, name: str | None = None) -> tuple[str, str] | str:
    """The accepted cycle's name and the deliverable's title, or why it cannot be taken. With a
    remote, the cycle is the one on its default branch, just fetched — where the hold lives (#505):
    a checkout behind it, or ahead of it, never decides what may be taken."""
    base = f"{MIRROR}/base"
    shared = bool(name) and _git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}").returncode == 0
    cycle = _accepted_cycle_at(root, base) if shared else plan.accepted_cycle(root)
    where = f" on {name}'s default branch" if shared else ""
    if cycle is None:
        return (f"no accepted cycle{where}: a deliverable is taken from the cycle in progress.\n"
                "      Action: the decider accepts a cycle (.nstack/playbooks/framing.md).")
    path, data = cycle
    items = {str(item.get("id")): item for item in (data.get("deliverables") if isinstance(data.get("deliverables"), list) else []) if isinstance(item, dict)}

    def differs() -> str:
        return ("\n      This checkout's cycle says otherwise: it differs from the default branch — behind it, "
                "or a change not merged yet." if shared and not isinstance(_deliverable(root, ident), str) else "")
    if ident not in items:
        return (f"{ident} is not in {path.stem}{where}.\n      Action: name one of {', '.join(items) or 'its deliverables'}."
                + differs())
    state = items[ident].get("state")
    if not plan.one_of(state, TAKEABLE):
        return (f"{ident} is '{state}'{where}: work starts on a ready deliverable (definition of ready).\n"
                "      Action: take a ready one — nstack plan lists them." + differs())
    return path.stem, str(items[ident].get("title") or ident)


def _accepted_cycle_at(root: Path, ref: str) -> tuple[Path, dict] | None:
    """`plan.accepted_cycle`, read at a commit instead of the working tree."""
    folder = plan.CYCLES.as_posix()
    listed = _git(root, "ls-tree", "-z", "--name-only", f"{ref}:{folder}")
    for entry in sorted(listed.stdout.split("\0")) if listed.returncode == 0 else []:
        if not entry.endswith(".md") or entry.startswith("_"):
            continue
        found = plan.FRONT_MATTER.match(_git(root, "show", f"{ref}:{folder}/{entry}").stdout)
        try:
            data = yaml.safe_load(found[1]) if found else None
        except (yaml.YAMLError, ValueError):  # a date no calendar holds, as plan.read_front_matter (#268)
            data = None
        if isinstance(data, dict) and data.get("status") == "accepted":
            return plan.CYCLES / entry, data
    return None


def issue(ident: str) -> str | None:
    """The issue's number when `ident` names one — `#12`, `12`, `issue-12`; None for a deliverable."""
    found = ISSUE.fullmatch(ident.strip())
    return found[1] if found else None


def _issue_title(root: Path, name: str | None, number: str) -> str:
    """The issue's title on the forge, for its work branch's name; `work` when it cannot be read."""
    forge = _forge(root, name)
    if forge is None:
        return "work"
    try:
        found = _call(forge, "GET", f"/issues/{number}")
    except Refused:
        return "work"
    return str(found.get("title") or "work") if isinstance(found, dict) else "work"


def _person(root: Path, given: str | None) -> str:
    if given:
        return given
    ident = _git(root, "var", "GIT_AUTHOR_IDENT").stdout.strip()
    return ident.rsplit(" ", 2)[0] if ident.count(" ") >= 2 else ident


def _event(root: Path, parent: str | None, ident: str, event: str, person: str, session: str | None,
           previous: Hold | None = None, criteria: list[str] | None = None, merged: list[str] | None = None) -> str:
    trailers = [f"Hold-Event: {event}", f"Hold-Person: {person}"]
    trailers += [f"Hold-Criterion: {one}" for one in criteria or []]
    trailers += [f"Hold-Merged: {one}" for one in merged or []]
    if session:
        trailers.append(f"Agent-Session: {session}")
    if previous is not None:
        sessions = f" ({', '.join(previous.sessions)})" if previous.sessions else ""
        trailers.append(f"Hold-Previous: {previous.person}{sessions}")
    trailers.append(f"Hold-Id: {os.urandom(4).hex()}")  # two runs in one second are two claims
    message = f"Hold {ident}: {event}\n\n" + "\n".join(trailers) + "\n"
    tree = _git(root, "mktree", stdin="", check=True).stdout.strip()
    parents = ["-p", parent] if parent else []
    return _git(root, "commit-tree", tree, *parents, stdin=message, check=True).stdout.strip()


def _record(root: Path, name: str | None, cycle: str, ident: str, sha: str) -> tuple[bool, str]:
    """Pushes the event; never forced, so a hold that moved meanwhile refuses it."""
    branch = f"{PREFIX}/{cycle}/{ident}"
    if name is None:
        _git(root, "update-ref", f"refs/heads/{branch}", sha, check=True)
        return True, "local only: no remote, nobody else sees it"
    pushed = _git(root, "push", "--quiet", name, f"{sha}:refs/heads/{branch}")
    if pushed.returncode != 0:  # a hook may give its reason on either stream (#427)
        return False, "\n      ".join(line for line in (pushed.stdout + pushed.stderr).strip().splitlines() if line.strip())
    _git(root, "update-ref", f"{MIRROR}/hold/{cycle}/{ident}", sha, check=True)
    return True, f"pushed to {name}"


def _after_refusal(root: Path, cycle: str, ident: str, before: str | None, sha: str) -> str:
    """After a refused push, what the remote holds now (#427): "recorded" when it has this event
    after all (git failed after the remote took it), "moved" when another event came first, "same"
    when nothing moved — the push itself was refused —, "unknown" when it cannot be read again."""
    try:
        fetch(root, again=True)
    except Unreachable:
        return "unknown"
    tip = read(root, cycle, ident).tip
    return "recorded" if tip == sha else "same" if tip == before else "moved"


def _refusal(command: str, ident: str, where: str, state: str) -> str | None:
    """What a refused push is said as; None when the event is on the remote after all."""
    if state == "recorded":
        return None
    if state == "moved":
        return f"FAIL [{command}] {ident}'s hold moved meanwhile: {where}\n      Action: run nstack plan, then again."
    said = ("and the hold did not move: nothing was recorded" if state == "same"
            else "and the remote cannot be read again: whether the hold moved is not known")
    # A hook, a protection or a credential said no: running `nstack plan` again changes none of it.
    return (f"FAIL [{command}] {ident}: the push was refused, {said}.\n      {where}\n"
            "      Action: fix what the refusal above names (the clone's own pre-push hook, a protection "
            "of the remote, its credentials), then again.")


def slug(title: str) -> str:
    """A branch name from a title: its first words, never a word cut."""
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    words = re.sub(r"[^a-z0-9]+", " ", plain.lower()).split()
    kept = []
    for word in words:
        if kept and len("-".join([*kept, word])) > 40:
            break
        kept.append(word)
    return "-".join(kept)[:40] or "work"


def _empty(root: Path, ref: str, base: str) -> bool:
    """One commit off the default branch, with its parent's tree: nothing was worked on it."""
    return (_git(root, "rev-list", "--count", f"{base}..{ref}").stdout.strip() == "1"
            and _git(root, "rev-parse", f"{ref}^{{tree}}").stdout == _git(root, "rev-parse", f"{ref}~1^{{tree}}").stdout)


def _started_for_another(root: Path, ref: str, base: str, ident: str, title: str) -> bool:
    """An empty start `claim` made for another title: a branch with work stays the deliverable's,
    whatever its title has become since."""
    subject = _git(root, "log", "-1", "--format=%s", ref).stdout.strip()
    start = f"Start {ident} — "
    return subject.startswith(start) and subject != start + title and _empty(root, ref, base)


def _work_branch(root: Path, name: str | None, ident: str, title: str, session: str | None,
                 renew: bool = False) -> tuple[str, str | None, set[str]]:
    """The deliverable's first work branch, from the default branch, unless it exists: what is
    said, the branch when it was made and pushed, and the earlier cycles' branches of the same id
    set aside. A renewed hold says nothing of a branch that exists, and starts none once the
    cycle's default branch has merged the deliverable."""
    branch = f"{ident.lower()}-{slug(title)}"
    # Any d<n>-… branch is the deliverable's work, as the hold's freshness reads it: the one checked
    # out first, then the remote's, then this checkout's — never a second one beside it (#232).
    # An empty branch `claim` started for another title of the same id is an earlier cycle's, never this one's.
    current = _git(root, "branch", "--show-current").stdout.strip()
    pattern = f"{ident.lower()}-*"
    base = f"{MIRROR}/base" if name else "refs/heads/main"
    # An issue's number never comes back: any issue-<n>-… branch is its work, whatever its title.
    # Ids restart every cycle: a branch titled otherwise whose own work all predates the day the
    # cycle before closed is that cycle's deliverable — named, never taken nor deleted (#629). The
    # closure, not this cycle's start: a cycle accepted early may be worked before its start.
    ended = [day for path in plan.cycle_files(root)
             if (day := plan.as_date((plan.read_front_matter(path)[0] or {}).get("ended_on")))]
    closed = max(ended) if ended else None
    since = datetime.datetime(closed.year, closed.month, closed.day, tzinfo=datetime.timezone.utc).timestamp() if closed else None
    here = set(_git(root, "for-each-ref", "--format=%(refname:short)", f"refs/heads/{pattern}").stdout.split())
    there = set(_git(root, "for-each-ref", "--format=%(refname:lstrip=3)", f"{MIRROR}/work/{pattern}").stdout.split()) if name else set()

    def older(one: str) -> bool:
        """Every copy of the branch, here and on the remote, holds only work from before the closure."""
        if since is None or one in (branch, current):
            return False
        copies = [ref for ref, held in ((f"refs/heads/{one}", one in here), (f"{MIRROR}/work/{one}", one in there)) if held]
        lasts = [_git(root, "log", "-1", "--format=%ct", f"{base}..{ref}").stdout.strip() for ref in copies]  # its own work only
        return bool(lasts) and all(last.isdigit() and int(last) < since for last in lasts)

    kept = set() if ident.startswith("issue-") else {one for one in here | there if older(one)}
    another = (lambda ref, short: False) if ident.startswith("issue-") else \
        (lambda ref, short: short in kept or _started_for_another(root, ref, base, ident, title))
    shared = [one for one in sorted(there) if not another(f"{MIRROR}/work/{one}", one)]
    local = [one for one in _git(root, "for-each-ref", "--format=%(refname:short)", f"refs/heads/{pattern}").stdout.split()
             if not another(f"refs/heads/{one}", one)]
    def tip(ref: str) -> str:
        return _git(root, "rev-parse", "--verify", "--quiet", ref).stdout.strip()

    def way_out(one: str) -> str:
        moved = f"git push {name} {MIRROR}/work/{one}:refs/heads/archive/{one} :refs/heads/{one}"  # the remote's own copy
        if one not in here:
            return moved
        if one not in there:
            return f"git branch -m {one} archive/{one}"
        if tip(f"refs/heads/{one}") != tip(f"{MIRROR}/work/{one}"):  # diverged: neither copy replaces the other
            return f"{moved}, then git branch -m {one} archive/{one}"
        return f"git branch -m {one} archive/{one}, then git push {name} archive/{one} :{one}"

    aside = "".join(f"\n      {one} is an earlier cycle's {ident}, its work all before the last closure: not taken."
                    " If it is this deliverable carried over, work on it instead: "
                    + (f"git switch {one}" if one in here else f"git switch -c {one} {MIRROR}/work/{one}") + ".\n"
                    f"      Action, to keep its commits out of the way: {way_out(one)}"
                    for one in sorted(kept))
    existing = [current] if current in local else shared + [one for one in local if one not in shared]
    if existing and renew:
        return "", None, kept
    if existing:
        found = existing[0]
        if name and found not in shared:
            return (f"work continues on {found}, which exists here only: no other branch is made.\n"
                    f"      Next: git push {name} {found} — the hold stays fresh with the remote's work{aside}"), None, kept
        return f"work continues on {found}, which exists: no other branch is made{aside}", None, kept
    if renew and not ident.startswith("issue-") and (cycle := _cycle_held(root, name)):
        if ident in _read_merges(root, name, cycle[1], cycle[0]).live:
            return "", None, kept
    if _git(root, "rev-parse", "--verify", "--quiet", base).returncode != 0:
        return "no work branch created: the default branch cannot be read.\n      Next: create d<n>-… yourself.", None, kept
    tree = _git(root, "rev-parse", f"{base}^{{tree}}", check=True).stdout.strip()
    message = f"Start {ident} — {title}\n" + (f"\nAgent-Session: {session}\n" if session else "")
    start = _git(root, "commit-tree", tree, "-p", base, stdin=message, check=True).stdout.strip()
    _git(root, "branch", branch, start, check=True)
    if name:
        pushed = _git(root, "push", "--quiet", name, f"{branch}:refs/heads/{branch}")
        if pushed.returncode != 0:
            return (f"work branch {branch} created here, NOT pushed: {pushed.stderr.strip()}\n"
                    f"      Next: git push {name} {branch}"), None, kept
        _git(root, "update-ref", f"{MIRROR}/work/{branch}", start)
    return f"work branch {branch} created.\n      Next: git switch {branch}{aside}", branch if name else None, kept


def _forge(root: Path, name: str | None, token: str | None = None) -> tuple[str, str, str] | None:
    """(API, owner/name, token) when the project is on GitHub, its remote is there and a token is
    set, or given; else None. The remote's URL as configured, before any rewriting: on github.com, or one
    naming the project's `github_repo` — GitHub Enterprise Server, its API in GITHUB_API_URL. A
    clone of a checkout names neither, and never writes to the project's forge (ADR-0010 §4)."""
    from napkinstack import project
    from napkinstack.doctor import ON_GITHUB

    token = token or os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token or not name or project.forge(root) != "github":
        return None
    # As configured, and as git rewrites it (an `insteadOf` alias): github.com in either.
    urls = [_git(root, "config", f"remote.{name}.url").stdout.strip(), _git(root, "remote", "get-url", name).stdout.strip()]
    api = os.environ.get("GITHUB_API_URL")
    for url in urls:
        if found := ON_GITHUB.search(url):
            return (api or "https://api.github.com").rstrip("/"), found.group(1), token
    # A server of the company's own: its API named, and a remote with a host — never a path, a
    # file:// URL nor a public forge — whose path is exactly `github_repo`, as GitHub compares
    # names, without case.
    repo = str(project.answer(root, "github_repo") or "")
    for url in urls if api and repo else []:
        host = SERVER.fullmatch(url)
        if host and (host["host"] or host["scp"]).lower() not in project.KNOWN_HOSTS and host["path"].lower() == repo.lower():
            return api.rstrip("/"), repo, token
    return None


# A remote with a host: scheme://[user@]host[:port]/path, or scp-like user@host:path.
SERVER = re.compile(r"(?:(?:https?|ssh|git)://(?:[^@/?#]+@)?(?P<host>[^/:?#@]+)(?::\d+)?/|[^/@:]+@(?P<scp>[^/:]+):)"
                    r"(?P<path>[^/]+/[^/]+?)(?:\.git)?/?")


def unshown(root: Path) -> str:
    """Why the forge shows nothing: its name off GitHub, else a remote or a token missing."""
    from napkinstack import project

    name = project.forge(root)
    return f"not shown — forge {name}" if name != "github" else "not shown on a forge (no GitHub remote, or no token)"


class Refused(Exception):
    """The forge did not do what was asked: the reason, as it says it."""


def _call(forge: tuple[str, str, str], method: str, path: str, body: dict | None = None):
    """One call, as doctor makes them; any failure — a status, the network, an answer that is not
    JSON — is Refused, with the forge's own message when it gives one. Python's message on a
    malformed header or address repeats it, token or password included: never said."""
    from napkinstack import __version__
    from napkinstack.doctor import API_VERSION

    api, repo, token = forge
    headers = {"Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}",
               "X-GitHub-Api-Version": API_VERSION, "User-Agent": f"nstack/{__version__}"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    data = json.dumps(body).encode() if body is not None else None
    malformed = "the token or GITHUB_API_URL is malformed"
    if not re.match(r"https?://", api, re.I):  # a token pasted there would be named as the scheme
        raise Refused(malformed)
    try:
        request = urllib.request.Request(f"{api}/repos/{repo}{path}", method=method, headers=headers, data=data)
        with urllib.request.urlopen(request, timeout=10) as answer:
            text = answer.read()
    except urllib.error.HTTPError as error:
        try:
            reason = json.loads(error.read() or b"{}").get("message")
        except Exception:  # a cut body, or one that is not JSON: the status alone is said
            reason = None
        raise Refused(f"HTTP {error.code}" + (f": {reason}" if reason else f": {error.reason}")) from None
    except (ValueError, http.client.InvalidURL):
        raise Refused(malformed) from None
    except Exception as error:  # the network, a cut answer: never past the hold
        raise Refused(str(error) or type(error).__name__) from None
    try:
        return json.loads(text or b"null")
    except (ValueError, RecursionError):
        raise Refused("the answer is not JSON") from None


def _open_pulls(root: Path, forge: tuple[str, str, str], ident: str, kept: set[str] = frozenset()) -> list[int]:
    """The open pull requests from this repository's work branches of the deliverable — asked
    branch by branch, so that a fork's branch of the same name is never one; an earlier cycle's
    branch set aside is never one."""
    owner = forge[1].split("/")[0]
    branches = _git(root, "for-each-ref", "--format=%(refname:lstrip=3)", f"{MIRROR}/work/{ident.lower()}-*").stdout.split()
    numbers = []
    for branch in (one for one in branches if one not in kept):
        answer = _call(forge, "GET", f"/pulls?state=open&head={urllib.parse.quote(f'{owner}:{branch}')}")
        numbers += [pull["number"] for pull in answer if isinstance(pull, dict) and "number" in pull] \
            if isinstance(answer, list) else []
    return numbers


def _show(root: Path, name: str | None, ident: str, title: str, person: str, branch: str | None,
          previous: Hold | None, kept: set[str] = frozenset()) -> str:
    """The hold where people look: a draft pull request from its first work branch made now; else
    a comment on the open pull requests of its work branches, saying who holds it now. Never a
    judgement: the hold is git's, and stands whatever the forge answers."""
    forge = _forge(root, name)
    if forge is None:
        return f"{unshown(root)}; nstack plan shows who holds what"  # on any forge: the hold is git's (D263)
    said: list[str] = []
    try:
        if branch is None:
            since = (f" from {previous.person}, last worked on {when(previous.worked)}"
                     if previous is not None else "")
            for number in _open_pulls(root, forge, ident, kept):
                _call(forge, "POST", f"/issues/{number}/comments", {"body": (
                    f"{ident} is now held by {person}{since} (nstack claim). This branch is kept; its "
                    "work may be carried on from it.")})
                said.append(f"#{number} told")
        else:
            repository = _call(forge, "GET", "")
            base = (repository.get("default_branch") if isinstance(repository, dict) else None) or "main"
            opened = _call(forge, "POST", "/pulls", {
                "title": f"{ident} — {title}", "head": branch, "base": base, "draft": True,
                "body": (f"Deliverable: {ident}\n\nHeld by {person} (nstack claim). A draft until the work "
                         "is done: its description is completed before it is marked ready for review.")})
            said.append(f"draft pull request {opened.get('html_url') if isinstance(opened, dict) else 'opened'}")
    except Refused as error:
        return ("shown on GitHub: " + ", ".join(said) + "; then " if said else "") + f"not shown on GitHub ({error})"
    return "shown on GitHub: " + ", ".join(said) if said else "nothing to show on GitHub: no open pull request of its branches"


def claim(root: Path, ident: str, session: str | None = None, person: str | None = None,
          take_over: bool = False) -> int:
    number = issue(ident)
    named = bool(person)
    person, session = _person(root, person), (session or "").strip() or None
    if any(not value.isprintable() for value in (person, session or "")):
        print("FAIL [hold] a person or a session holds a line break or a control character: it would "
              "write the record's lines.\n      Action: name them on one line.")
        return 1
    try:
        name = fetch(root)
    except Unreachable as error:
        print(f"FAIL [hold] the remote cannot be read: nothing is known of {ident}'s hold.\n"
              f"      {error}{_then(error, 'check the network and the remote, then again.')}")
        return 1
    found = (ISSUES, "") if number else _deliverable(root, ident, name)
    if isinstance(found, str):
        print(f"FAIL [hold] {found}")
        return 1
    cycle, title = found
    ident = f"issue-{number}" if number else ident
    current = read(root, cycle, ident)
    title = _issue_title(root, name, number) if number else title
    at = None if number else _cycle_held(root, name)
    if _stands(root, name, cycle, ident, current, at=at and at[:2]):
        print(f"FAIL [hold] {ident} is already delivered: {_recorded_said(current)}.\n      Action: take another "
              f"ready deliverable — nstack plan lists them; a record found wrong is withdrawn with nstack unclaim {ident}.")
        return 1
    days = limit(root)
    stale_at = current.worked + days * DAY
    previous = None
    mine = same(current.person, person)
    other_session = _another_session(current, session)
    agent = _same_agent(root, current) if mine and other_session and not take_over else None
    if not current.held:
        event = "claim"
    elif mine and not other_session:
        event = "renew"
    elif agent:
        event, previous = "renew", current  # the same agent restarted: the session it leaves is recorded
    elif take_over and (mine or time.time() >= stale_at):  # a person moves their own hold on their word
        event, previous = "take-over", current
    elif take_over:
        print(f"FAIL [hold] {ident} is {said(current)}: it is not stale — work on it is younger than "
              f"{days} days (hold_days).\n      It will be stale from {when(stale_at)}, if nobody works on it.\n      Action: take another "
              "deliverable (nstack plan lists them), or ask its holder to give it back with nstack unclaim.")
        return 1
    else:
        stale = time.time() >= stale_at
        again = shlex.join(["nstack", "claim", ident, "--take-over", *(["--person", person] if person else []),
                            *(["--session", session] if session else [])])
        unnamed = ("" if named or mine else f"\n      No --person was given: git's user, {person}, was read. If you "
                   f"work for {current.person}, run again with --person {shlex.quote(current.person)}.")
        print(f"FAIL [hold] {ident} is {said(current)}" + (f" — stale, no work for {days} days." if stale else ".")
              + (f"\n      Action: {again} — recorded, with its previous holder."
                 if stale else "\n      Action: take another " + ("issue" if number else "ready deliverable")
                               + " — nstack plan lists them; "
                               "or ask its holder to give it back (nstack unclaim)." + unnamed
                               + (f"\n      Another session of the same person holds it: only if that person asks, "
                                  f"{again} — recorded, with the session it leaves." if mine else "")))
        return 1
    sha = _event(root, current.tip, ident, event, person, session, previous)
    ok, where = _record(root, name, cycle, ident, sha)
    if not ok:
        state = _after_refusal(root, cycle, ident, current.tip, sha)
        if state == "moved":
            winner = read(root, cycle, ident)
            print(f"FAIL [hold] {ident} was taken first: "
                  f"{said(winner) if winner.held else 'given back meanwhile'}.\n"
                  "      Action: take another ready deliverable — nstack plan lists them; or run again.")
            return 1
        if refused := _refusal("hold", ident, where, state):
            print(refused)
            return 1
        where = f"pushed to {name}"  # git failed after the remote took it: the event is on record
    left = f"{previous.person}, session {latest(previous.sessions)}" if previous and previous.sessions \
        else (previous.person if previous else "")
    done = {"claim": "taken", "renew": "renewed", "take-over": f"taken over from {left}"}
    print(f"{ident} {done[event]}: held by {person}" + (f", session {session}" if session else "")
          + (f" — the same agent identity {agent} as session {latest(current.sessions)}"
             if agent and event == "renew" else "")
          + f"; {where}.")
    if at and (grouped := lots.mates(lots.of_cycle(root, at[1])[0], ident)) and grouped[1]:
        others = {mate: read(root, cycle, mate) for mate in grouped[1]}
        print(f"Lot {grouped[0]}, one pull request: with " + ", ".join(
            f"{mate} ({said(other) if other.held else 'delivered' if _stands(root, name, cycle, mate, other, at=at[:2]) else 'held by nobody'})"
            for mate, other in others.items()) + ".")
    if event != "renew":
        made, branch, kept = _work_branch(root, name, ident, title, session)
        print(made)
        print((_show_issue(root, name, number, person, session) if number else
               _show(root, name, ident, title, person, branch, previous, kept)) + ".")
    else:
        made, branch, kept = _work_branch(root, name, ident, title, session, renew=True)
        if made:
            print(made)
        if branch and not number:
            print(_show(root, name, ident, title, person, branch, previous, kept) + ".")
    return 0


def _show_issue(root: Path, name: str | None, number: str, person: str, session: str | None) -> str:
    """The hold where people look for an issue's: a comment on the issue, as a person says « I take
    it » — the forge's assignee is left to the person, who may set it; the hold is git's."""
    forge = _forge(root, name)
    if forge is None:
        return unshown(root)
    try:
        _call(forge, "POST", f"/issues/{number}/comments", {"body": (
            f"Held by {re.sub(r'\s*<[^>]*>', '', person) or 'a contributor'}"  # a public comment: never an address
            + (f", session {session}" if session else "")
            + f" (nstack claim '#{number}'): work on branches issue-{number}-….")})
    except Refused as error:
        return f"not shown on GitHub ({error})"
    return f"shown on GitHub: #{number} told"


def _same_agent(root: Path, current: Hold) -> str | None:
    """In an agent's session (nstack agent run), the identity it commits with — its own App's — when
    every event that put a session on the hold was committed under it: the same agent, restarted
    under a new session (#498). A person's own sessions share one identity that tells none apart,
    and another agent of that person commits under another (#315)."""
    if not os.environ.get("NSTACK_AGENT") or not current.identities:
        return None
    ident = _git(root, "var", "GIT_COMMITTER_IDENT").stdout
    found = re.search(r"<([^<>]+)>", ident)
    mine = found.group(1).strip().casefold() if found else ""
    own = _git(root, "config", "--global", "user.email").stdout.strip().casefold()  # the agent's own, not a clone's
    return mine if mine and mine == own and current.identities == {mine} else None


def _another_session(current: Hold, session: str | None) -> bool:
    """Named, and on none of the hold's events. A person with no session has nothing to tell apart."""
    named = (session or "").strip().casefold()
    return bool(named and current.sessions and named not in {held.casefold() for held in current.sessions})


def _ended(root: Path, ident: str, current: str | None) -> str | None:
    """Where a hold of an ended cycle is still open: a hold lasts its cycle (#280). Nothing it
    guarded can be delivered any more, and a new cycle's hold is a branch of its own."""
    for path in plan.cycle_files(root):
        status = (plan.read_front_matter(path)[0] or {}).get("status")
        if path.stem != current and plan.one_of(status, plan.OUTCOMES) and read(root, path.stem, ident).held:
            return (f"{ident}'s hold ended with {path.stem} ({status}): a hold lasts its cycle, nothing to release. "
                    f"Its branch {PREFIX}/{path.stem}/{ident} is kept, the hold's record.")
    return None


def release(root: Path, ident: str, session: str | None = None, person: str | None = None) -> int:
    number = issue(ident)
    ident = f"issue-{number}" if number else ident
    named = bool(person)
    person, session = _person(root, person), (session or "").strip() or None
    if any(not value.isprintable() for value in (person, session or "")):
        print("FAIL [hold] a person or a session holds a line break or a control character.\n"
              "      Action: name them on one line.")
        return 1
    try:
        name = fetch(root)
    except Unreachable as error:
        print(f"FAIL [hold] the remote cannot be read.\n      {error}{_then(error, 'check it, then again.')}")
        return 1
    # The cycle a claim is taken in, the default branch's (D422), unless this checkout says it ended.
    cycle = None if number else _cycle_held(root, name)
    if cycle and any(path.name == cycle[0].name and plan.one_of(
            (plan.read_front_matter(path)[0] or {}).get("status"), plan.OUTCOMES) for path in plan.cycle_files(root)):
        cycle = None
    stem = ISSUES if number else (cycle[0].stem if cycle else None)
    current = read(root, stem, ident) if stem else Hold()
    if not named and session and session.casefold() in {one.casefold() for one in current.sessions}:
        person = current.person  # the holding session gives it back for its person, never git's user
    if not current.held and not current.recorded:
        ended = None if number else _ended(root, ident, stem)
        if ended:
            print(ended)
            return 0
        print(f"FAIL [hold] {ident} is not held: nothing to release.\n      Action: none if you meant to free it; nstack plan "
              "shows what is held, and by whom." if stem else
              "FAIL [hold] no accepted cycle: there is no hold to release.\n      Action: none for a deliverable, its hold lasts its "
              "cycle; an issue's is given back by its number, nstack unclaim '#<n>'.")
        return 1
    charter = plan.read_front_matter(root / plan.CHARTER)[0] if (root / plan.CHARTER).is_file() else None
    decider = str((charter or {}).get("decider") or "")
    stale = not current.recorded and time.time() >= current.worked + limit(root) * DAY  # a record never goes stale
    is_decider = bool(decider and same(decider, person))
    if current.recorded and not (same(current.person, person) or is_decider):
        print(f"FAIL [hold] {ident} is {_recorded_said(current)}: only who recorded it or the decider "
              f"({decider or 'none named'}) withdraws a record.\n      Action: ask them.")
        return 1
    if (not current.recorded and same(current.person, person) and _another_session(current, session)
            and not stale and not is_decider and not _same_agent(root, current)):
        print(f"FAIL [hold] {ident} is {said(current)}: another session of the same person does not give it "
              f"back.\n      Action: only if that person asks, "
              f"{shlex.join(['nstack', 'claim', ident, '--take-over', '--person', person, '--session', session or ''])}."
              + ("" if os.environ.get("NSTACK_AGENT") else
                 "\n      An agent restarted under a new session gives back its own hold from it, in nstack agent run."))
        return 1
    if not (same(current.person, person) or is_decider or stale):
        unnamed = ("" if named else f"\n      No --person was given: git's user, {person}, was read. If you work for "
                   f"{current.person}, run again with --person {shlex.quote(current.person)}"
                   + (", or with the session that holds it." if current.sessions else "."))
        print(f"FAIL [hold] {ident} is {said(current)}: only its holder or the decider ({decider or 'none named'}) "
              f"releases a hold that is not stale.{unnamed}\n      Action: ask them.")
        return 1
    sha = _event(root, current.tip, ident, "release", person, session)
    ok, where = _record(root, name, stem, ident, sha)
    if not ok and (refused := _refusal("hold", ident, where, _after_refusal(root, stem, ident, current.tip, sha))):
        print(refused)
        return 1
    where = where if ok else f"pushed to {name}"
    # An issue meets no deliver: its empty start branch goes as it is given back (#827).
    starts = {branch: places for branch, places in _empty_start_branches(root, name, []).items()
              if branch.startswith(f"{ident}-")} if number else {}
    print(f"{ident} released by {person}; {where}. Its branches {'holding work ' if starts else ''}are kept.")
    removed, kept = _remove_starts(root, name, starts)
    for line in removed:
        print(line)
    if kept:
        print("WARNING [hold] its empty start branch is not removed:\n" + "\n".join(kept)
              + "\n      Action: nstack plan --prune, once what is said here is settled.")
    return 0


_fetched: dict[Path, "str | None | Unreachable"] = {}  # what `refresh` just read, for `show` to say


_NOT_READ = object()


def refresh(root: Path) -> int:
    """Brings the holds in before `nstack plan` counts them; what cannot be read `show` says."""
    try:
        _fetched[root] = fetch(root)
    except Unreachable as error:
        _fetched[root] = error
    return 0


def entry(ident: str | int, state: str, found: Hold, said_as: str) -> dict:
    """One deliverable's or issue's hold as data, for `nstack plan --json`: what its line says."""
    return {"id": ident, "state": state, "person": found.person or None, "agents": agents(found),
            "sessions": list(found.sessions), "since": _iso(found.since), "last_worked": _iso(found.worked),
            "said": said_as}


def _iso(at: int) -> str | None:
    return datetime.datetime.fromtimestamp(at, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if at else None


def _cycle_held(root: Path, name: str | None) -> tuple[Path, dict, str | None] | None:
    """The accepted cycle its holds are judged by, and why this checkout's own is not it, or None. With a
    remote it is the default branch's, just fetched, as `claim` reads it: a checkout behind said a hold just
    taken had ended (D418). Where that branch has none, the checkout's own is shown, and said."""
    here = plan.accepted_cycle(root)
    there = _accepted_cycle_at(root, f"{MIRROR}/base") if name else None
    if there:
        same_cycle = here and (here[0].name, here[1]) == (there[0].name, there[1])
        return root / there[0], there[1], None if same_cycle else (
            f"the holds follow the cycle on {name}'s default branch, and this checkout's is not the same: "
            "it is behind, or changes the cycle in a branch not merged yet")
    return here and (*here, f"{name}'s default branch has no accepted cycle: this one is the checkout's own, which is "
                     "behind, or not merged there yet; nothing in it can be claimed" if name else None)


def holds(root: Path, just_read=_NOT_READ) -> dict | None:
    """Who holds what in the accepted cycle, as data — `show` prints it, `nstack plan --json` gives it;
    None when no cycle is accepted. `unread`: why the holds could not be read, else None; `differs`: why the
    checkout's cycle is not the one they follow, else None (D418)."""
    unread = None
    try:
        name = fetch(root) if just_read is _NOT_READ else just_read
        if isinstance(name, Unreachable):
            raise name
    except Unreachable as error:
        name, unread = None, str(error)
    cycle = _cycle_held(root, name)
    if cycle is None:
        return None
    path, data, differs = cycle
    days = limit(root)
    found_all = {"cycle": path.stem, "remote": None, "stale_after_days": days, "unread": unread, "differs": differs, "held": 0, "stale": 0,
                 "deliverables": [], "merged": [], "shallow": False, "empty_starts": []}
    if unread:
        return found_all
    found_all["remote"] = name
    items = data.get("deliverables")
    # a merge a person named with `deliver --merged` is read with the others
    named: dict[str, set[str]] = {}
    for item in items if isinstance(items, list) else []:
        if isinstance(item, dict) and item.get("id"):
            for sha in read(root, path.stem, str(item["id"])).merged:
                named.setdefault(sha, set()).add(str(item["id"]).upper())
    read_merges = _read_merges(root, name, data, path, named)
    merges = read_merges.live
    rows = found_all["deliverables"]
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        ident, state = str(item.get("id")), item.get("state")
        found = read(root, path.stem, ident)
        if found.recorded and plan.one_of(state, TAKEABLE):
            if _stands(root, name, path.stem, ident, found, read_merges, (path, data)):
                rows.append(entry(ident, "delivered", found, _recorded_said(found)))
            else:
                rows.append(entry(ident, "free", Hold(), "free — delivered, then a merge it names was reverted: back in work"))
            continue
        if not found.held and not plan.one_of(state, TAKEABLE):
            continue
        if not found.held:
            rows.append(entry(ident, "free", Hold(), "free"))
        elif not plan.one_of(state, TAKEABLE):
            rows.append(entry(ident, "ended", found, f"ended — {state}; was {said(found)}"))
        elif time.time() >= found.worked + days * DAY:
            found_all["held"], found_all["stale"] = found_all["held"] + 1, found_all["stale"] + 1
            rows.append(entry(ident, "stale", found, f"STALE — {said(found)}: its holder renews (nstack claim {ident}); "
                              f"anyone else may nstack claim {ident} --take-over"
                              + (f"; its work is merged: nstack deliver {ident} once its criteria hold"
                                 if ident in merges else "")))
        else:
            found_all["held"] += 1
            rows.append(entry(ident, "held", found, said(found)))
    # The issues a deliverable takes up, beside it (#776): where the subject filed before the cycle went.
    written = {str(item.get("id")): item for item in (items if isinstance(items, list) else []) if isinstance(item, dict)}
    # What each still waits for (`after`, D423): said, never a refusal.
    done = {ident for ident, item in written.items() if item.get("state") == "accepted"} | {
        row["id"] for row in rows if row["state"] == "delivered"}
    found_all["shallow"] = _shallow(root)
    line = f"{MIRROR}/base" if name else "refs/heads/main"  # the one `_read_merges` reads
    known = (not found_all["shallow"] and plan.as_date(data.get("start")) is not None
             and _git(root, "rev-parse", "--verify", "--quiet", line).returncode == 0)
    planned = lots.of_cycle(root, data)[0]
    for row in rows:
        item = written.get(row["id"])
        row["takes"] = plan.taken(item)
        grouped = lots.mates(planned, row["id"])
        row["lot"] = grouped[0] if grouped else None
        if grouped and row["state"] not in ("delivered", "ended"):
            row["said"] += f" · lot {grouped[0]}" + (f", with {', '.join(grouped[1])}" if grouped[1] else "")
        row["waits_for"] = [] if row["state"] in ("delivered", "ended") else [
            ident for ident in plan.after(item) if ident not in done]
        if row["waits_for"]:
            row["said"] += " · after " + ", ".join(
                ident + (f" ({state})" if (state := written.get(ident, {}).get("state")) in ("dropped", "deferred") else "")
                for ident in row["waits_for"])
        row["merges"] = [{"commit": sha, "pull_request": int(pull) if pull else None}
                         for sha, pull in merges.get(row["id"].upper(), [])] if known else None
    found_all["merged"] = [] if found_all["shallow"] else [one.strip() for one in _merged(path.stem, root, merges, items)]
    found_all["empty_starts"] = [one.strip() for one in _empty_starts(root, name, items if isinstance(items, list) else [])]
    return found_all


def show(root: Path) -> int:
    """Who holds what in the accepted cycle, for `nstack plan`: said, never a failure."""
    just_read = _fetched.pop(root, _NOT_READ)
    lines = [f"  #{one['id']}  {one['said']}" for one in issues(root, just_read)]
    if lines:
        print(f"\nIssues held ({len(lines)}):")
        print("\n".join(lines))
    found = holds(root, just_read)
    if found is None:  # no cycle in progress: what the closed ones and the issues left is said all the same (#827)
        _show_left(left(root, just_read, None))
        return 0
    if found["unread"]:
        print(f"\nHolds in {found['cycle']}: holds not read — the remote cannot be read.\n      {found['unread']}")
        return 0
    where = f"from {found['remote']}" if found["remote"] else "local only: no remote"
    print(f"\nHolds in {found['cycle']}: {found['held']} held, of which {found['stale']} stale ({where}; "
          f"stale after {found['stale_after_days']} days without work):")
    print("\n".join(f"  {one['id']}  {one['said']}"
                    + (" · takes " + ", ".join(f"#{n}" for n in one["takes"]) if one["takes"] else "")
                    for one in found["deliverables"]) or "  no ready deliverable")
    if found["differs"]:
        print(f"  NOTE: {found['differs']}.")
    if found["merged"]:
        print("\nMerged, not recorded as delivered — read from commit titles, no approval checked; once every "
              "criterion holds: nstack deliver D<n> --held '#<pull request>':")
        print("\n".join(f"  {one}" for one in found["merged"]))
    grown = [one for one in found["deliverables"]
             if one["state"] not in ("delivered", "ended") and len(one["merges"] or []) > GROWN]
    if grown:
        print(f"\nGrown past {GROWN} merges, still open — information, never a failure:")
        print("\n".join(f"  {one['id']}  {len(one['merges'])} merges" for one in grown))
        print("      Action: tell the decider now, not at the cycle's end: make what is left a deliverable of its own, or "
              "agree what the cycle drops (.nstack/playbooks/framing.md §4).")
    if found["shallow"]:
        print("\nA shallow clone: merges not read, so what is merged is not said here.\n      Action: git fetch --unshallow.")
    _show_left(left(root, just_read, found))
    return 0


def left(root: Path, just_read=_NOT_READ, found: dict | None = None) -> dict:
    """What finished work leaves on the remote, a cycle in progress or not, as data: `empty_starts`, the
    branches `nstack plan --prune` removes (#827), and `finished_holds`, how many hold branches belong to
    a closed cycle (#828). Each null when the remote cannot be read. `found`: what `holds` just read."""
    try:
        name = fetch(root) if just_read is _NOT_READ else just_read
    except Unreachable as error:
        name = error
    if isinstance(name, Unreachable):
        return {"empty_starts": None, "finished_holds": None}
    return {"empty_starts": found["empty_starts"] if found else [one.strip() for one in _empty_starts(root, name, [])],
            "finished_holds": _finished_holds(root, found["cycle"] if found else None)}


def _show_left(found: dict) -> None:
    if found["empty_starts"] is None:
        print("\nHolds and empty start branches not read — the remote cannot be read.")
    if found["empty_starts"]:
        print("\nEmpty start branches left — one empty commit each, nothing to lose; nstack plan --prune removes them:")
        print("\n".join(f"  {one}" for one in found["empty_starts"]))
    if found["finished_holds"]:
        print(f"\nHold branches of closed cycles: {found['finished_holds']}, {PREFIX}/<cycle>/… — finished, kept as the "
              "record of who held what: nothing to clean.")


def _closed_cycles(root: Path) -> set[str]:
    return {path.stem for path in plan.cycle_files(root)
            if plan.one_of((plan.read_front_matter(path)[0] or {}).get("status"), plan.OUTCOMES)}


def _finished_holds(root: Path, followed: str | None) -> int:
    """How many hold branches belong to a cycle this checkout has closed; an issue's belongs to none. Never
    those of the cycle the holds follow, the default branch's: a closure not merged yet has ended nothing."""
    prefix = f"{MIRROR}/hold" if remote(root) else f"refs/heads/{PREFIX}"
    closed = _closed_cycles(root) - {followed}
    return sum(ref.split("/")[-2] in closed
               for ref in _git(root, "for-each-ref", "--format=%(refname)", f"{prefix}/").stdout.split())


def issues(root: Path, just_read=_NOT_READ) -> list[dict]:
    """Each issue held, as data: none when the holds were not read (`holds` says why)."""
    if just_read is _NOT_READ or isinstance(just_read, Unreachable):
        return []
    base = f"{MIRROR}/hold/{ISSUES}/" if remote(root) else f"refs/heads/{PREFIX}/{ISSUES}/"
    names = _git(root, "for-each-ref", "--format=%(refname:lstrip=-1)", base).stdout.split()
    numbers = sorted((name.removeprefix("issue-") for name in names if re.fullmatch(r"issue-[0-9]+", name)), key=int)
    days, found_all = limit(root), []
    for number in numbers:
        found = read(root, ISSUES, f"issue-{number}")
        if found.held:
            stale = time.time() >= found.worked + days * DAY
            found_all.append(entry(int(number), "stale" if stale else "held", found, ("STALE — " if stale else "") + said(found)
                                   + (f": anyone may nstack claim '#{number}' --take-over" if stale else "")))
    return found_all


def _empty_starts(root: Path, name: str | None, items: list) -> list[str]:
    """Each empty start branch its deliverable or issue no longer needs (#316, #827), and where; `nstack plan --prune`
    removes them, never a bare delete that would take work pushed since (#516)."""
    return [f"  {branch}  ({', '.join(sorted(places))})"
            for branch, places in sorted(_empty_start_branches(root, name, items).items())]


def _remove_starts(root: Path, name: str | None, branches: dict[str, set[str]]) -> tuple[list[str], list[str]]:
    """Removes empty start branches, on the remote only while it still holds the empty commit read —
    a push since keeps its branch (#516). Returns what was removed and what could not be, said."""
    removed, kept = [], []
    current = _git(root, "branch", "--show-current").stdout.strip()
    for branch, places in sorted(branches.items()):
        done, why = [], []
        if "remote" in places and name:
            seen = _git(root, "rev-parse", f"{MIRROR}/work/{branch}").stdout.strip()
            pushed = _git(root, "push", "--quiet", f"--force-with-lease=refs/heads/{branch}:{seen}", name,
                          f":refs/heads/{branch}")
            if pushed.returncode == 0:
                _git(root, "update-ref", "-d", f"{MIRROR}/work/{branch}")
                done.append(name)
            elif (_git(root, "ls-remote", name, f"refs/heads/{branch}").stdout.split() or [""])[0] != seen:
                removed.append(f"Empty start branch {branch} kept on {name}: it was pushed to since — work, never removed.")
            else:
                why.append(f"{name} refused its removal: {_first_line(pushed)}: someone who may delete branches there "
                           "runs nstack plan --prune")
        if "local" in places:
            if branch != current and _git(root, "branch", "-D", branch).returncode == 0:
                done.append("here")
            else:
                why.append("checked out here or in a worktree: switch away from it, then nstack plan --prune")
        if done:
            removed.append(f"Empty start branch {branch} removed ({', '.join(done)}): one empty commit, nothing lost.")
        if why:
            kept.append(f"  {branch}  " + "; ".join(why))
    return removed, kept


def _first_line(done: subprocess.CompletedProcess) -> str:
    return next((line.strip() for line in (done.stderr + done.stdout).splitlines() if line.strip()), "no reason given")


def prune_starts(root: Path) -> int:
    """`nstack plan --prune` (#516): removes every empty start branch `nstack plan` names — the ones no
    delivery meets, a deliverable deferred or of another cycle, an issue given back (#827), and those left before
    deliver removed them."""
    try:
        name = fetch(root)
    except Unreachable as error:
        print(f"FAIL [hold] the remote cannot be read.\n      {error}{_then(error, 'check it, then again.')}")
        return 1
    cycle = _cycle_held(root, name)
    items = (cycle[1].get("deliverables") if cycle else None) or []
    removed, kept = _remove_starts(root, name, _empty_start_branches(root, name, items if isinstance(items, list) else []))
    if removed or not kept:
        print("\n".join(removed) or "No empty start branch to remove.")
    if kept:
        print("FAIL [hold] these empty start branches are not removed:\n" + "\n".join(kept)
              + "\n      Action: as each line says; until then they do no harm, each holds one empty commit.")
        return 1
    return 0


def _empty_start_branches(root: Path, name: str | None, items: list) -> dict[str, set[str]]:
    """Each branch `claim` started that its deliverable no longer needs (#316), and where: its
    state moved on, or its work landed from other branches — the default branch names it since —
    or it belongs to another cycle. An id no cycle here knows may be newer than this checkout, and
    is left alone. An issue's, once its hold is given back (#827): the forge, which knows it closed, is
    optional. Only such a branch: the claim's own subject, one empty commit on the default branch, here
    or on the remote."""
    states = {str(item.get("id")).lower(): item.get("state") for item in items if isinstance(item, dict)}
    known = set()
    for path in plan.cycle_files(root):
        listed = (plan.read_front_matter(path)[0] or {}).get("deliverables")
        known |= {str(item.get("id")).lower() for item in (listed if isinstance(listed, list) else []) if isinstance(item, dict)}
    base = f"{MIRROR}/base" if name else "refs/heads/main"
    branches: dict[str, set[str]] = {}
    delivered: dict[str, set[str]] = {}  # the main line's commits to the ids each delivers, read once for every branch
    for where, prefix, strip in (("remote", f"{MIRROR}/work", 3), ("local", "refs/heads", 2)):
        if where == "remote" and not name:
            continue
        shown = _git(root, "for-each-ref", f"--format=%(refname:lstrip={strip})%09%(refname)%09%(subject)", f"{prefix}/d*", f"{prefix}/issue-*").stdout
        for line in shown.splitlines():
            branch, ref, subject = (line.split("\t", 2) + ["", ""])[:3]
            if number := re.match(r"issue-([1-9][0-9]*)-", branch):
                ident = f"issue-{number[1]}"
                if (subject.startswith(f"Start {ident} — ") and read(root, ISSUES, ident).event == "release"
                        and _empty(root, ref, base)):
                    branches.setdefault(branch, set()).add(where)
                continue
            ident = branch.split("-")[0]
            if (ident not in known or not subject.startswith(f"Start {ident.upper()} — ")
                    or not _empty(root, ref, base)):
                continue
            if ident in states and plan.one_of(states[ident], TAKEABLE) and not _landed(root, ident, ref, base, delivered):
                continue
            if ident not in states and _held_in_a_live_cycle(root, ident.upper()):
                continue
            branches.setdefault(branch, set()).add(where)
    return branches


_ID = r"D[1-9][0-9]*"
# A deliverable done in several pull requests may mark each part with one letter, "D125a —", "(D125b)":
# an id never carries one, so the part is D125's (D300, #560)
_PART = r"[a-z]?"
# D314 (#588): or with a part marked after it — a number, "-1", " 3c", " 2" — or, opening a title, one
# letter in parentheses: "D126 3c —", "D122b-1:", "D123 (a) —". Words there are no part, and a part takes
# no scope after it: "D12 is next —", "D7 (wip) —", "D12 3 files:" name nothing.
_SUB = r"(?:-[0-9]+)?(?: [0-9]+[a-z]?)?"
_TITLED = re.compile(rf"\(({_ID}{_PART}{_SUB}(?:, *{_ID}{_PART}{_SUB})*)(?:,[^()]*)?\)(?: *\(#[0-9]+\))?$")  # "… (D47, second of three) (#12)"
# the id opening the title, then a dash, a colon, or one word and a colon as a scope reads: "D120 export: …"
# #666: or a part counted after it, "D145 (1/2) —"; a scope before the id stays unread ("fix D12:" is a mention)
_OPENED = re.compile(rf"^({_ID}){_PART}(?:{_SUB}(?: \([a-z]\)| \([0-9]+/[0-9]+\))?(?: [—–-]|:)| [\w./-]+:)")
_NAMED = re.compile(rf"^Deliverable:[ \t]*({_ID})\b", re.I | re.M)  # as pr-check K3 reads it
_PULL = re.compile(r"\(#([0-9]+)\)$")
_MERGED = re.compile(r"^Merge pull request #([0-9]+)\b")  # the forge's merge commit: the title is the body's first line
_REVERTS = re.compile(r"^This reverts commit ([0-9a-f]{7,40})", re.M)
_REVERTS_PULL = re.compile(r"^Reverts [\w./-]*#([0-9]+)\s*$", re.M)  # the forge's revert button
_ANSWER = re.compile(r"(?:(?P<criterion>[0-9]+)=)?(?P<answer>#[0-9]+|[0-9a-f]{7,40})")


def _delivers(subject: str, body: str) -> set[str]:
    """The deliverables a commit on the default branch delivers: its title, as a squash leaves it, or
    the `Deliverable:` line a pull request's description keeps. A mention elsewhere names nothing."""
    titled, opened = _TITLED.search(subject), _OPENED.match(subject)
    return ({part.upper() for part in re.findall(_ID, titled[1])} if titled else set()) \
        | ({opened[1].upper()} if opened else set()) | {found.upper() for found in _NAMED.findall(body)}


def _as_read(subject: str, body: str) -> str:
    """A commit's subject as the main line's readers read it: a forge's merge commit, "Merge pull request
    #5 from …", carries its title on the body's first line, unless that line is a trailer."""
    merged = _MERGED.match(subject)
    if not merged:
        return subject
    title = body.partition("\n")[0].strip()
    return f"#{merged[1]}" if not title or _NAMED.match(title) else f"{title} (#{merged[1]})"


@dataclass
class Merges:
    """What the default branch's main line says of the deliverables, each change alive or undone."""
    live: dict[str, list[tuple[str, str | None]]] = field(default_factory=dict)  # this cycle's: id to (commit, pull request)
    citable: dict[str, list[tuple[str, str | None]]] = field(default_factory=dict)  # the same, with what reapplied them
    reverted: dict[str, list[tuple[str, str | None]]] = field(default_factory=dict)
    earlier: set[str] = field(default_factory=set)  # alive, merged before the cycle: an id carried over


@dataclass
class _Change:
    sha: str
    pull: str | None
    subject: str
    idents: set[str]
    before: bool  # merged before the cycle started
    alive: bool = True
    also: list[tuple[str, str | None]] = field(default_factory=list)  # the commits that reapplied it
    undid: set[str] = field(default_factory=set)  # the commits that reverted it


def _plain(subject: str) -> str:
    return _PULL.sub("", subject).strip()


def _chain(subject: str) -> tuple[str, str | None, int]:
    """A title's innermost title, that title's pull request, and how many reverts wrap it: `Revert` is
    one, `Reapply` two. Odd, the change is gone; even, it is back."""
    depth, pull = 0, None
    while True:
        found = _PULL.search(subject)
        pull = found[1] if found else None
        subject = _PULL.sub("", subject).strip()
        wrapped = re.fullmatch(r'(Revert|Reapply) "(.*)"', subject, re.S)
        if not wrapped:
            break
        depth, subject = depth + (1 if wrapped[1] == "Revert" else 2), wrapped[2]
    merged = _MERGED.match(subject)
    return subject, merged[1] if merged else pull, depth


def _accepted_at(root: Path, base: str, path: Path, since: float) -> str | None:
    """The default branch's commit that made the cycle `accepted` — added so, or changed to it —
    when it lies on the start day beginning at `since`; else None."""
    relative = path.resolve().relative_to(root.resolve()).as_posix()
    touched = _git(root, "log", "--first-parent", "--reverse", "--format=%H %ct", base, "--", relative).stdout.split()
    was = False
    for sha, at in zip(touched[::2], touched[1::2]):
        shown = _git(root, "show", f"{sha}:{relative}")
        front = plan.FRONT_MATTER.match(shown.stdout) if shown.returncode == 0 else None
        try:
            data = yaml.safe_load(front[1]) if front else None
        except (yaml.YAMLError, ValueError):
            data = None
        now = isinstance(data, dict) and data.get("status") == "accepted"
        if now and not was:
            return sha if since <= int(at) < since + 86400 else None
        was = now
    return None


def _read_merges(root: Path, name: str | None, data: dict, path: Path | None = None,
                 named: dict[str, set[str]] | None = None) -> Merges:
    """Every change of the whole main line, whatever its date (`--since` stops at the first older
    commit, and reads the date in the machine's timezone), alive or undone; those since the cycle
    started, in UTC, are its merges (#328), an id carried over answering for its own alone.

    A revert acts on what its body names — `This reverts commit`, `Reverts …#<n>` — and on nothing
    else if it names any, however they end: an unknown commit changes nothing. Otherwise its title
    names one, by number or words. A commit is a merge of what its title names as well as what its
    body reverts. Not read: a revert in words alone, another forge's merge commit.

    A cycle accepted on its start day — by the closure, often — counts that day's merges from the
    commit that accepted it on the default branch: the morning's are the cycle before's (#631).
    Accepted on another day, its start alone bounds it.

    `named` — a full commit to its deliverables — is what a person named with `deliver --merged` (#666):
    that commit is read as a merge of it, as if its title said so."""
    named = named or {}
    found, start = Merges(), plan.as_date(data.get("start"))
    if start is None:
        return found
    base = f"{MIRROR}/base" if name else "refs/heads/main"
    since = datetime.datetime(start.year, start.month, start.day, tzinfo=datetime.timezone.utc).timestamp()
    framed = _accepted_at(root, base, path, since) if path is not None else None
    changes: list[_Change] = []
    log = _git(root, "log", "--first-parent", "--reverse", "--format=%H%x00%ct%x00%s%x00%b%x01", base).stdout
    for entry in log.split("\x01"):
        fields = entry.strip().split("\0")
        if len(fields) != 4:
            continue
        sha, before, subject, body = fields[0], int(fields[1]) < since, fields[2], fields[3]
        if framed:
            before = True
            if sha == framed:
                framed = None
        merged = _MERGED.match(subject)
        subject = _as_read(subject, body)
        own = _PULL.search(subject)
        own = own[1] if own else merged[1] if merged else None
        inner, inner_pull, depth = _chain(subject)
        shas, pulls = _REVERTS.findall(body), _REVERTS_PULL.findall(body)
        targets = [change for change in changes if any(change.sha.startswith(one) or
                                                       any(also[0].startswith(one) for also in change.also) or
                                                       any(undid.startswith(one) for undid in change.undid) for one in shas)
                   or change.pull in pulls]
        back = {id(change) for change in targets if any(undid.startswith(one) for undid in change.undid for one in shas)}
        if not depth:
            for change in targets:
                change.alive = id(change) in back
                if not change.alive:
                    change.undid.add(sha)
            idents = _delivers(subject, body) | named.get(sha, set())
            if idents:
                changes.append(_Change(sha, own, _plain(subject), idents, before))
            continue
        if not shas and not pulls:
            wanted = depth % 2 == 1  # a revert undoes what is alive, a reapply brings back what is not
            for change in reversed(changes):
                if change.alive == wanted and ((change.pull == inner_pull) if inner_pull else (change.subject == _plain(inner))):
                    targets = [change]
                    break
        for change in targets:
            change.alive = depth % 2 == 0
            if change.alive:
                change.also.append((sha, own))
            else:
                change.undid.add(sha)
        if not targets and depth % 2 == 0 and not shas and not pulls:  # reapplied, never seen reverted: a merge
            idents = _delivers(inner, body)
            if idents:
                changes.append(_Change(sha, own, _plain(inner), idents, before))
    for change in changes:
        for ident in change.idents:
            if not change.alive:
                found.reverted.setdefault(ident, []).extend([(change.sha, change.pull), *change.also])
            elif change.before:
                found.earlier.add(ident)
            else:
                found.live.setdefault(ident, []).append((change.sha, change.pull))
                found.citable.setdefault(ident, []).extend([(change.sha, change.pull), *change.also])
    return found



def _merged(cycle: str, root: Path, merges: dict, items) -> list[str]:
    """The open deliverables with merges and no record: what `nstack deliver` is owed."""
    lines = []
    for item in items if isinstance(items, list) else []:
        if isinstance(item, dict) and plan.one_of(item.get("state"), TAKEABLE):
            ident = str(item.get("id")).upper()
            if merges.get(ident) and not read(root, cycle, ident).recorded:
                lines.append(f"  {ident}  {len(merges[ident])} merge" + ("" if len(merges[ident]) == 1 else "s"))
    return lines


def _shallow(root: Path) -> bool:
    return _git(root, "rev-parse", "--is-shallow-repository").stdout.strip() == "true"


def _stands(root: Path, name: str | None, cycle: str, ident: str, found: Hold, merges: Merges | None = None,
            at: tuple[Path, dict] | None = None) -> bool:
    """A record stands until a merge it names is seen reverted, or every merge of the deliverable is;
    only what is seen takes it down: a shallow clone, a `start` moved or removed never do. `at`: the cycle, where
    it is not the checkout's."""
    if not found.recorded:
        return False
    if _shallow(root):
        return True
    if merges is None or found.merged:  # a merge named with --merged is read only with its name
        path = at[0] if at else next((one for one in plan.cycle_files(root) if one.stem == cycle), None)
        merges = _read_merges(root, name, at[1] if at else plan.read_front_matter(path)[0] or {}, path,
                              {sha: {ident.upper()} for sha in found.merged}) if path else Merges()
    ident = ident.upper()
    live, gone = merges.live.get(ident, []), merges.reverted.get(ident, [])
    if not gone:
        return True
    if ident in merges.earlier:
        live = live or [("", None)]
    answers = {answer for one in found.criteria for answer in one.split()[1:]}  # a criterion may name several
    answers |= set(found.merged)  # a merge named with --merged is cited: its revert takes the record down (#666)
    def cited(merge: tuple[str, str | None]) -> bool:
        return any(answer == f"#{merge[1]}" or merge[0].startswith(answer) for answer in answers)
    return bool(live) and not any(cited(merge) for merge in gone)


def deliveries(root: Path) -> dict[tuple[str, str], dict]:
    """(cycle, deliverable) to who recorded its delivery and when, closed cycles included (#831): the hold's
    latest event, as last fetched, read in one command however many holds there are. Whether a delivery
    still stands is `delivered`'s to say; who held it before is in the branch's own log."""
    prefix = f"{MIRROR}/hold" if remote(root) else f"refs/heads/{PREFIX}"
    # NUL between the fields: the one character no commit message holds, so nobody's text passes for a field
    listed = _git(root, "for-each-ref", "--format=%(refname)%00%(committerdate:unix)%00" + "".join(
        f"%(trailers:key={key},valueonly,separator=%20)%00" for key in ("Hold-Event", "Hold-Criterion", "Hold-Person")),
        f"{prefix}/")
    fields = [field.strip() for field in listed.stdout.split("\0")] if listed.returncode == 0 else []
    found = {}
    for ref, at, event, criteria, person in zip(*(fields[place::5] for place in range(5))):
        cycle, _, ident = ref.removeprefix(f"{prefix}/").partition("/")
        if cycle == ISSUES or "/" in ident or not Hold(event=event, criteria=[criteria] if criteria else []).recorded:
            continue
        try:
            found[cycle, ident] = {"at": _iso(int(at)), "person": person or None}
        except (ValueError, OverflowError, OSError):
            continue  # a date no calendar holds, pushed by hand: this record is not read, the others are
    return found


def delivered(root: Path, path: Path, data: dict) -> set[str]:
    """The cycle's deliverables a record says are delivered, the one answer everything reads
    (PDR-0022): as last fetched, with no network. An unreadable hold is none."""
    items = data.get("deliverables")
    open_ones = [str(item.get("id")) for item in (items if isinstance(items, list) else [])
                 if isinstance(item, dict) and plan.one_of(item.get("state"), TAKEABLE)]
    found = {ident: read(root, path.stem, ident) for ident in open_ones}
    recorded = [ident for ident, one in found.items() if one.recorded]
    if not recorded:
        return set()
    name = remote(root)
    merges = _read_merges(root, name, data, path)
    return {ident for ident in recorded if _stands(root, name, path.stem, ident, found[ident], merges)}


def _recorded_said(found: Hold) -> str:
    sessions = f", session {latest(found.sessions)}" if found.sessions else ""
    held = "; ".join(found.criteria)
    return f"delivered by {found.person}{sessions}, on {when(found.worked)}" + (f" — {held}" if held else "")


def _answers(item: dict, given: list[str]) -> dict[int, list[str]] | str:
    """Each criterion's answers, or why not. `#12` answers every criterion; `2=#12` the second; a criterion
    given more than once keeps each answer, in the order given, once (#346)."""
    listed = item.get("acceptance")
    criteria = listed if isinstance(listed, list) else [listed] if isinstance(listed, str) else []
    answers: dict[int, list[str]] = {}
    for one in given:
        found = _ANSWER.fullmatch(one.strip())
        if not found:
            return f"'{one.strip()}' names no pull request or commit.\n      Action: --held '#12', or --held '2=#12' for the second criterion."
        numbers = [int(found["criterion"])] if found["criterion"] else range(1, len(criteria) + 1)
        for number in numbers:
            if not 1 <= number <= len(criteria):
                return (f"criterion {number} does not exist: the deliverable has {len(criteria)}.\n"
                        "      Action: number them as the cycle lists them, from 1.")
            if found["answer"] not in answers.setdefault(number, []):
                answers[number].append(found["answer"])
    missing = [number for number in range(1, len(criteria) + 1) if number not in answers]
    if missing:
        told = "\n".join(f"      criterion {number}: {criteria[number - 1]}" for number in missing)
        return f"nothing says what holds:\n{told}\n      Action: --held '{missing[0]}=#<pull request>'; one only a person can try waits for their answer."
    return answers


def deliver(root: Path, ident: str, given: list[str], session: str | None = None, person: str | None = None,
            merged: list[str] | None = None) -> int:
    """Records a delivery on the hold's branch: no pull request, nothing under docs/ (PDR-0022). The cycle is
    the default branch's, as `claim` and `plan` read it; the checkout's own where that branch has none (D422)."""
    person, session = _person(root, person), (session or "").strip() or None
    if any(not value.isprintable() for value in (person, session or "")):
        print("FAIL [deliver] a person or a session holds a line break or a control character.\n      Action: name them on one line.")
        return 1
    try:
        name = fetch(root)
    except Unreachable as error:
        print(f"FAIL [deliver] the remote cannot be read.\n      {error}{_then(error, 'check it, then again.')}")
        return 1
    shared = _accepted_cycle_at(root, f"{MIRROR}/base") if name else None
    found = _deliverable(root, ident, name if shared else None)
    if isinstance(found, str):
        print(f"FAIL [deliver] {found}")
        return 1
    cycle, _ = found
    path, data = (root / shared[0], shared[1]) if shared else plan.accepted_cycle(root)
    text = (_git(root, "show", f"{MIRROR}/base:{shared[0].as_posix()}").stdout if shared
            else path.read_text(encoding="utf-8"))
    # The file a refusal names, and where a line added to it counts: a checkout's own edit is not read (D422).
    plan_file = path.name + (f" on {name}'s default branch" if shared else "")
    again = ", once merged there, then again" if shared else ", then again"
    if _shallow(root):
        print(f"FAIL [deliver] a shallow clone cannot read {ident}'s merges.\n      Action: git fetch --unshallow, then again.")
        return 1
    base = f"{MIRROR}/base" if name else "refs/heads/main"
    claimed = _named_merges(root, base, ident, merged or [])
    if isinstance(claimed, str):
        print(f"FAIL [deliver] {claimed}")
        return 1
    current, seen = read(root, cycle, ident), _read_merges(root, name, data, path, {sha: {one} for sha, one in claimed.items()})
    merges = seen.live
    for sha in claimed:  # each named merge is one of this cycle's, alive (#666)
        if any(one[0] == sha for one in seen.reverted.get(ident, [])):
            print(f"FAIL [deliver] {sha[:9]} is reverted on the default branch: it delivers nothing.\n"
                  f"      Action: name a merge that is alive, or merge the work again, its title opening {ident} —.")
            return 1
        if not any(one[0] == sha for one in merges.get(ident, [])):
            print(f"FAIL [deliver] {sha[:9]} was merged before the cycle started: it is no merge of this cycle.\n"
                  f"      Action: name a merge of this cycle, or carry {ident} over as the cycle file says.")
            return 1
    pulls = {sha: _pull_of(root, sha) for sha in claimed}
    for other in (str(item.get("id")).upper() for item in data["deliverables"] if isinstance(item, dict)):
        if other == ident or not claimed:
            continue
        taken = set(read(root, cycle, other).merged) & set(claimed)
        for sha in sorted(taken):  # one merge named for two deliverables: only as the cycle says (#598)
            if not (pulls[sha] and re.search(rf"#{pulls[sha]}\b", _named_for(text, ident))):
                print(f"FAIL [deliver] {sha[:9]} is named already as a merge of {other} (its record's --merged): it is not "
                      f"{ident}'s too unless {plan_file} says so.\n      Action: if it delivers {ident} too, the cycle file names "
                      f"{'#' + pulls[sha] if pulls[sha] else 'its pull request'} for {ident} — in its section (### {ident}), beside its "
                      f"state, or on a table's row with its id —{again}; else name another merge.")
                return 1
    if _stands(root, name, cycle, ident, current, seen, (path, data)):
        print(f"{ident} is already delivered: {_recorded_said(current)}."
              + (" The merges named with --merged are not added to that record." if claimed else ""))
        return 0
    charter = plan.read_front_matter(root / plan.CHARTER)[0] if (root / plan.CHARTER).is_file() else None
    decider = str((charter or {}).get("decider") or "")
    on_hold = bool(session) and session.casefold() in {one.casefold() for one in current.sessions}
    if current.held and not on_hold and not same(current.person, person) and not (decider and same(decider, person)):
        print(f"FAIL [deliver] {ident} is {said(current)}: only a session on the hold, its person or the decider ({decider or 'none named'}) records "
              f"its delivery.\n      Action: ask them; a stale hold is taken over first, with nstack claim {ident} --take-over.")
        return 1
    carried = not merges.get(ident) and ident in seen.earlier
    if not merges.get(ident) and not carried:
        print(f"FAIL [deliver] the default branch records no merge of {ident} since the cycle started: nothing is "
              f"delivered yet, or every merge was reverted.\n{_unread(root, base, ident, data)}"
              f"      Action: merge its work, its title opening {ident} — or ending ({ident}), then again. "
              "A spike whose product is a record, not shipped code, has no merge to record: it is a spike outside the code, "
              "`module: null` — on an accepted cycle, a re-framing on the decider's word —, and the closure accepts it from "
              "its line (.nstack/playbooks/framing.md §2, §4).")
        return 1
    items = {str(item.get("id")): item for item in data["deliverables"] if isinstance(item, dict)}
    if not items[ident].get("acceptance"):
        print(f"FAIL [deliver] {ident} has no acceptance criteria: nothing can be held.\n      Action: the cycle lists them (C4).")
        return 1
    answers = _answers(items[ident], given)
    if isinstance(answers, str):
        print(f"FAIL [deliver] {ident}: {answers}")
        return 1
    named = _named_for(text, ident)
    mine = seen.citable.get(ident, [])  # carried over, merged in an earlier cycle: only a person's answer is left to name
    for number, answer in ((number, one) for number, ones in answers.items() for one in ones):
        pull = answer[1:] if answer.startswith("#") else None
        known = any(one[1] == pull for one in mine) or bool(re.search(rf"#{pull}\b", named)) if pull else \
            any(one[0].startswith(answer) for one in mine)
        others = sorted(other for other, ones in seen.citable.items() if any(one[1] == pull for one in ones)) \
            if pull and not known else []
        if others:  # #598: another deliverable's merge may hold this criterion too, once the cycle says so
            print(f"FAIL [deliver] {ident}, criterion {number}: {answer} is a merge of {', '.join(others)}, not of {ident}, "
                  f"and {plan_file} does not name it for {ident}.\n"
                  f"      Action: if it holds this criterion too, the cycle file names {answer} for {ident} — in its section "
                  f"(### {ident}), beside its state, or on a table's row with its id —{again}; "
                  f"else name one of {', '.join('#' + one[1] if one[1] else one[0][:9] for one in mine) or 'none'}.")
            return 1
        if not known:
            print(f"FAIL [deliver] {ident}, criterion {number}: {answer} is no merge of {ident}, nor named in {plan_file}.\n"
                  f"{_unread(root, base, ident, data)}"
                  f"      Action: name one of {', '.join('#' + one[1] if one[1] else one[0][:9] for one in mine) or 'none'}, "
                  f"or the acceptance issue named beside its state, in its section, or in a table's row with its id{again}.")
            return 1
    sha = _event(root, current.tip, ident, "deliver", person, session,
                 criteria=[f"{number} {' '.join(answers[number])}" for number in sorted(answers)],
                 merged=[f"{sha} #{pulls[sha]}" if pulls[sha] else sha for sha in claimed])
    ok, where = _record(root, name, cycle, ident, sha)
    if not ok and (refused := _refusal("deliver", ident, where, _after_refusal(root, cycle, ident, current.tip, sha))):
        print(refused)
        return 1
    where = where if ok else f"pushed to {name}"
    print(f"{ident} delivered, on record; {where}. No pull request: nstack plan says it, and the closure writes the state.")
    # Its empty start branch, the framework's own, goes with it: an agent may not delete a branch (#516).
    starts = {branch: places for branch, places in _empty_start_branches(
        root, name, data.get("deliverables") if isinstance(data.get("deliverables"), list) else []).items()
        if branch.split("-", 1)[0] == ident.lower()}
    removed, kept = _remove_starts(root, name, starts)
    for line in removed:
        print(line)
    if kept:
        print("WARNING [deliver] its empty start branch is not removed:\n" + "\n".join(kept))
    _, together = lots.mates(lots.of_cycle(root, data)[0], ident) or (None, [])
    items = {str(item.get("id")): item.get("state") for item in data["deliverables"] if isinstance(item, dict)}
    left = [mate for mate in together if plan.one_of(items.get(mate), TAKEABLE | {"proposed"}) and not _stands(root, name, cycle, mate, read(root, cycle, mate), seen, (path, data))]
    left = [f"{mate}, still proposed" if not plan.one_of(items.get(mate), TAKEABLE) else
            f"{mate} has a merge, to record once each criterion holds: nstack deliver {mate} --held …" if merges.get(mate) else
            f"{mate} to deliver" for mate in left]
    print(f"Its lot is not whole yet: {'; '.join(left)}." if left else
          f"This is a work boundary: {PAUSE} says when to restart and what to note. "
          f"What follows: {NEXT['deliver']}.")
    return 0


def _named_merges(root: Path, base: str, ident: str, given: list[str]) -> dict[str, str] | str:
    """The merges a person names with --merged, each a commit of the default branch's main line that
    names this deliverable or no other — a lot's names each of its own (#753): full commit to the
    deliverable, or why one is refused (#666)."""
    line = set(_git(root, "rev-list", "--first-parent", base).stdout.split()) if given else set()
    named: dict[str, str] = {}
    for one in given:
        if not re.fullmatch(r"[0-9a-fA-F]{7,40}", one):
            return (f"--merged {one} is no commit id: a branch or a tag moves, the merge does not.\n"
                    "      Action: name the commit, 7 to 40 hexadecimal characters (git log --first-parent --oneline).")
        found = _git(root, "rev-parse", "--verify", f"{one}^{{commit}}", check=False)
        sha = found.stdout.strip() if found.returncode == 0 else ""
        if not sha:
            why = "is ambiguous: several commits start so" if "ambiguous" in found.stderr else "names no commit this clone holds"
            return (f"--merged {one} {why}.\n      Action: git fetch, then name the commit with more of its characters.")
        if sha not in line:
            return (f"--merged {one} is not on the default branch's line: only a merge there delivers.\n"
                    "      Action: name the commit its squash or merge left on the default branch (git log --first-parent).")
        subject, _, body = _git(root, "log", "-1", "--format=%s%x00%b", sha).stdout.partition("\0")
        subject = _as_read(subject, body)  # as _read_merges reads it
        if subject.startswith(("Revert \"", "Reapply \"")):
            return (f"--merged {one} is a revert or a reapply ({subject[:60]}): it delivers nothing of its own.\n"
                    "      Action: name the merge that brought the work.")
        names = _delivers(subject, body)
        if names and ident not in names:  # a lot's merge names each of its deliverables (#753)
            return (f"--merged {one} is a merge of {', '.join(sorted(names))}, as its message says: it is not {ident}'s "
                    "to claim.\n      Action: name a merge whose message names no other deliverable, or names this one.")
        named[sha] = ident
    return named


def _pull_of(root: Path, sha: str) -> str | None:
    """The pull request a merge's subject names — a squash's "(#12)", a merge commit's "#12" —, or None."""
    subject = _git(root, "log", "-1", "--format=%s", sha).stdout.strip()
    found = _PULL.search(subject) or _MERGED.match(subject)
    return found[1] if found else None


def _unread(root: Path, base: str, ident: str, data: dict) -> str:
    """The cycle's merges that mention the deliverable in words deliver does not read: a hint, with the
    gesture that names one (#666). Nothing is read from them unless a person names them."""
    start = plan.as_date(data.get("start"))
    if start is None:
        return ""
    log = _git(root, "log", "--first-parent", f"--since={start.isoformat()}T00:00:00Z", "--format=%H%x00%s",
               "--regexp-ignore-case", "--extended-regexp", f"--grep=(^|[^A-Za-z0-9]){ident}([^0-9]|$)", base).stdout
    found = [line.split("\0", 1) for line in log.splitlines() if "\0" in line]
    # An update's commit quotes the framework's CHANGELOG, whose examples name a D1 of nobody's (D461).
    found = [one for one in found if not re.match(r"NapkinStack \S+ -> ", one[1])]
    if not found:
        return ""
    return ("      Merged since the cycle started, mentioning it in words deliver does not read:\n"
            + "".join(f"        {sha[:9]} {subject}\n" for sha, subject in found)
            + f"      If one delivered it: nstack deliver {ident} --merged {found[0][0][:9]} --held … (each merge, once).\n")


def resume_note(root: Path) -> int:
    """`nstack plan` says a note is there, for a session that starts without having been told (D467)."""
    try:
        at = when(int((root / RESUME).stat().st_mtime)) if (root / RESUME).is_file() else None
    except (OSError, OverflowError, ValueError):  # unreadable, or a date no calendar holds
        at = None
    if at is not None:
        print(f"A session here left a note, {at}: when you start, {RESUME.as_posix()} says where it stopped, {PAUSE} how to resume.")
    return 0


def deliver_command(root: Path, ident: str | None, given: list[str], session: str | None, person: str | None, states: bool,
                    merged: list[str] | None = None) -> int:
    """One deliverable, or the states at a closure: never both, never neither."""
    if states and (ident or given or merged):
        print("FAIL [deliver] --write-states takes no deliverable, no --held and no --merged.\n"
              "      Action: nstack deliver --write-states.")
        return 1
    if states:
        return write_states(root)
    if not ident:
        print("FAIL [deliver] no deliverable named.\n      Action: nstack deliver D<n> --held '#<pull request>', or --write-states at a closure.")
        return 1
    return deliver(root, ident, given, session, person, merged)


def _named_for(text: str, ident: str) -> str:
    """Where a cycle names a deliverable's acceptance issue: beside its state, in its section, or on
    a table's row with its id in a cell, as what needs a person — never elsewhere in the file,
    where any number may stand."""
    front = plan.FRONT_MATTER.match(text)
    body = text[front.end():] if front else text
    heading = re.search(rf"^(#{{2,4}}) +{re.escape(ident)}\b", body, re.M)
    section = ""
    if heading:
        rest = body[heading.end():]
        ended = re.search(rf"^#{{1,{len(heading[1])}}} ", rest, re.M)
        section = rest[:ended.start()] if ended else rest
    # A row of a table naming it, as `| D38, D39 on a Mac | … | #426 |`: a sentence mentioning it answers nothing.
    lines = [line for line in body.splitlines() if re.search(rf"^\s*\|.*\b{re.escape(ident)}\b(?!-).*\|", line)]
    block = re.search(rf"^[ \t]*-[ \t]*id:[ \t]*[\"']?{re.escape(ident)}[\"']?\b.*?(?=^[ \t]*-[ \t]*id:|\Z)", front[1] if front else "", re.S | re.M)
    state = re.search(r"^[ \t]*state:.*$", block[0], re.M) if block else None
    return "\n".join([state[0] if state else "", section, *lines])


def _with_state(front: str, ident: str) -> str | None:
    """The front matter with this deliverable's state accepted, or None when its lines are not the
    form a cycle file takes: `- id: D1`, then `state:` at that key's indent."""
    lines = front.split("\n")
    for index, line in enumerate(lines):
        found = re.fullmatch(rf"([ \t]*)-([ \t]+)id:[ \t]*[\"']?{re.escape(ident)}[\"']?[ \t]*(?:#.*)?\r?", line)
        if not found:
            continue
        key = " " * (len(found[1]) + 1 + len(found[2]))
        for at in range(index + 1, len(lines)):
            if re.match(rf"{re.escape(found[1])}-[ \t]", lines[at]):
                return None
            state = re.fullmatch(rf"({key}state:[ \t]*)(\S+)([ \t]*(?:#.*)?\r?)", lines[at])
            if state:
                lines[at] = f"{state[1]}accepted{state[3]}"
                return "\n".join(lines)
    return None


def write_states(root: Path) -> int:
    """At a closure, what the records say goes in the cycle file, for its one pull request."""
    cycle = plan.accepted_cycle(root)
    if cycle is None:
        print("FAIL [deliver] no accepted cycle: there is no state to write.\n      Action: none when no cycle is in progress, or "
              "its closure is merged; in a closure not merged yet, run it before the cycle's status changes.")
        return 1
    path, data = cycle
    try:
        fetch(root)
    except Unreachable as error:
        print(f"FAIL [deliver] the remote cannot be read: nothing is known of the records.\n      {error}"
              f"{_then(error, 'check it, then again.')}")
        return 1
    if _shallow(root):
        print("FAIL [deliver] a shallow clone cannot tell whether a record still stands.\n      Action: git fetch --unshallow, then again.")
        return 1
    done = sorted(delivered(root, path, data))
    with open(path, encoding="utf-8", newline="") as handle:  # a CRLF file stays one, its diff one line
        text = handle.read()
    matter = re.match(r"\A---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    front = matter[1] if matter else ""
    for ident in done:
        written = _with_state(front, ident)
        if written is None:
            print(f"FAIL [deliver] {ident}'s state could not be found in {path.name}: nothing written.\n      Action: write the states by hand.")
            return 1
        front = written
    wanted = {str(item.get("id")): {**item, "state": "accepted"} if str(item.get("id")) in done else item
              for item in data.get("deliverables") or [] if isinstance(item, dict)}
    try:
        reread = yaml.safe_load(front) or {}
    except yaml.YAMLError:
        reread = {}
    now = {str(item.get("id")): item for item in reread.get("deliverables") or [] if isinstance(item, dict)}
    if done and now != wanted:  # read back: anything else changed is a refusal, never a success
        print(f"FAIL [deliver] writing the states would change more than they in {path.name}: nothing written.\n      Action: write them by hand.")
        return 1
    if done:
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(text[:matter.start(1)] + front + text[matter.end(1):])
    print(f"{path.name}: {', '.join(done)} accepted, from their records; commit it in the closure's pull request." if done
          else f"{path.name}: no record to write.")
    return 0


def _landed(root: Path, ident: str, ref: str, base: str, read: dict[str, set[str]]) -> bool:
    """The default branch's main line records the deliverable's delivery since the start branch left
    it, as `deliver` reads a merge: every id a lot's title or `Deliverable:` lines name (#753) — a
    commit merely speaking of it, or one inside a merged branch, is no delivery, and a live hold's
    branch is not named for it. `read` keeps the main line's reading across branches."""
    if not read:
        log = _git(root, "log", "--first-parent", "--format=%H%x00%s%x00%b%x01", base).stdout
        for entry in log.split("\x01"):
            fields = entry.strip("\n").split("\0")
            if len(fields) == 3:
                read[fields[0]] = _delivers(_as_read(fields[1], fields[2]), fields[2])
    since = _git(root, "rev-list", "--first-parent", f"{ref}~1..{base}").stdout.split()
    return any(ident.upper() in read.get(sha, set()) for sha in since)


def _held_in_a_live_cycle(root: Path, ident: str) -> bool:
    """A hold on the remote this checkout's cycle files do not explain: its id moved on a commit not
    pulled here. A hold of a closed cycle ended with it."""
    prefix = f"{MIRROR}/hold" if remote(root) else f"refs/heads/{PREFIX}"
    closed = _closed_cycles(root)
    cycles = _git(root, "for-each-ref", "--format=%(refname)", f"{prefix}/*/{ident}").stdout.split()
    return any(ref.split("/")[-2] not in closed and read(root, ref.split("/")[-2], ident).held for ref in cycles)


def judge(root: Path, ident: str) -> Hold | str | None:
    """The hold of a deliverable of the accepted cycle for `pr-check`: None when nobody holds
    it, the reason when it cannot be read."""
    cycle = plan.accepted_cycle(root)
    if cycle is None:
        return None
    try:
        fetch(root)
    except Unreachable as error:
        return str(error)
    found = read(root, cycle[0].stem, ident)
    return found if found.held else None
