"""A friction with nstack itself, reported upstream (#723, PDR-0032).

`nstack feedback draft`, run by the project's agent or a person, builds the report: the sections of
the upstream Request form, filled by the reporter; the engine adds the versions and `doctor`'s
findings, searches the open and closed issues for one that already says it, and checks the whole for
what must not leave the workstation — addresses, local paths, the project's names, secrets. The
draft is written to an outbox of this workstation, kept per project, never in a repository.

The project's `upstream_feedback` setting says how a draft leaves. `auto`: at once, by whoever drafted
it — an agent with its own gh (its App under `nstack agent run`, as a program sends its own
diagnosis), a person with theirs; where the forge refuses or no gh is logged in, the draft waits
for a person. `ask`, the default: a person runs `nstack feedback send` at their terminal and is
asked before each — an agent's session, or no terminal, is refused (a guard against a slip, not a
wall, as for `nstack settings --apply`); without a GitHub CLI the upstream form opens pre-filled
in their browser. `off`: nothing is drafted or sent.

With no forge, no GitHub CLI and no browser, the draft is a file, and the link says where it goes.
"""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

import yaml

from napkinstack import __version__, config, project

UPSTREAM = project.REPOSITORY
FORM = "01-request.yml"
# The upstream Request form's fields, by id, and the headings a draft writes them under.
FIELDS = (("need", "Who asks, and what they cannot do today"),
          ("evidence", "Evidence"),
          ("cost-of-nothing", "What happens if nothing is done"))
PROPOSAL = "Proposal"  # the reporter's, labelled as such; sent inside the evidence field
# A comment on an open upstream issue (#732): what it adds, and its evidence; the environment is added.
COMMENT_FIELDS = ("What is new", "Evidence")
ADDED = ("Environment", "Possibly related")  # written by the engine, sent inside the evidence field
URL_LIMIT = 7000  # characters a pre-filled link may carry before the forge refuses it (HTTP 414)
SECRETS = re.compile(r"(gh[opsur]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-(?:ant-)?[A-Za-z0-9_-]{20,}"
                     r"|AKIA[0-9A-Z]{16}|xox[abprs]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
                     r"|glpat-[\w-]{20,}|AIza[\w-]{35}|eyJ[\w-]+\.eyJ[\w-]+\.[\w-]+|npm_[A-Za-z0-9]{36}"
                     r"|(?i:(?:password|passwd|secret|token|api[_-]?key)\s*[:=]\s*\S{8,}))")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PUBLIC_EMAIL = re.compile(r"^(no-?reply@.+|.+@users\.noreply\.github\.com|.+@example\.(com|org|net))$", re.I)
HOME_PATH = re.compile(r"(/home/[^/\s]+|/Users/[^/\s]+|[A-Za-z]:\\Users\\[^\\\s]+)")
STOP = {"the", "and", "for", "with", "that", "this", "from", "when", "what", "nstack", "does", "not",
        "into", "its", "are", "can", "cannot", "has", "have", "was", "one", "only", "every", "after"}
# Words a team, a folder or a machine is often named that any report also uses: never a project's
# name on their own (a team acme/maintainers would refuse "the maintainers answer").
COMMON = {"app", "api", "web", "core", "dev", "docs", "doc", "main", "team", "teams", "maintainers", "project",
          "projects", "site", "home", "work", "workspace", "localhost", "server", "client", "admin", "platform",
          "src", "code", "repo", "repos", "frontend", "backend", "infra", "ops", "devops", "engineering"}


def _api() -> str:
    return (os.environ.get("GITHUB_API_URL") or "https://api.github.com").rstrip("/")


def _web() -> str:
    return (os.environ.get("GITHUB_SERVER_URL") or "https://github.com").rstrip("/")


def outbox() -> Path:
    """The workstation's outbox — a person's drafts, and every draft once sent: the user's
    configuration, beside the agents' folders, never a repository."""
    if given := os.environ.get("NSTACK_FEEDBACK_HOME"):
        return Path(given)
    if os.name == "nt" and os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"]) / "nstack" / "feedback"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "nstack" / "feedback"


def _drafts_here() -> Path:
    """Where this session writes a draft: an agent's in its own cache folder, which its sandbox
    lets it write and no other project's agent shares; a person's in the workstation's outbox."""
    from napkinstack import agent

    name = os.environ.get("NSTACK_AGENT")
    return agent.home() / name / "cache" / "feedback" / "drafts" if name else outbox() / "drafts"


def _all_drafts() -> list[Path]:
    """Every draft on this workstation: the person's outbox and each agent's."""
    from napkinstack import agent

    found = list((outbox() / "drafts").glob("*.md"))
    if agent.home().is_dir():
        found += agent.home().glob("*/cache/feedback/drafts/*.md")
    return sorted(found, key=lambda one: one.name)


def _say(message: str, out=None) -> None:
    print(message, file=out or sys.stdout, flush=True)


def _project_key(root: Path) -> str:
    """Which project a draft belongs to, on this workstation alone: its repository, else its folder."""
    return str(project.answer(root, "github_repo") or project.answer(root, "repository") or root.resolve())


def _mode(root: Path) -> str:
    try:
        said, _ = config.value(root, "upstream_feedback")
    except config.Unreadable:
        return "ask"
    if said is False:  # `off` written by hand, unquoted: YAML reads a boolean
        return "off"
    return said if said in ("ask", "auto", "off") else "ask"


def _sections(text: str) -> dict[str, str]:
    """The `## ` sections of a body, by heading."""
    found: dict[str, str] = {}
    heading = None
    for line in text.splitlines():
        if line.startswith("## "):
            heading = line[3:].strip()
            found[heading] = ""
        elif heading is not None:
            found[heading] += line + "\n"
    return {key: value.strip() for key, value in found.items()}


def _heading(sections: dict[str, str], wanted: str) -> str | None:
    """The section whose heading starts as wanted, case ignored: 'Proposal (mine)' is the proposal."""
    for key, value in sections.items():
        if key.lower().startswith(wanted.lower()):
            return value
    return None


def _private_names(root: Path) -> list[str]:
    """What names this project, this workstation or its person: never sent upstream."""
    names: list[str] = []
    for key in ("github_repo", "repository", "project_name", "owner_team"):
        said = project.answer(root, key)
        if isinstance(said, str) and said.strip():
            names.append(said.strip())
            if key in ("github_repo", "repository"):  # the owner and the repository's name; a team's slug alone is no name
                names.extend(re.split(r"[/:]", said.strip().removesuffix(".git"))[-2:])
    for key in ("user.name", "user.email"):
        names.append(_git(root, "config", key))
    origin = _git(root, "remote", "get-url", "origin")
    from napkinstack import agent  # the forge's own reading of a remote: the framework's clone names no project (#736)
    if (agent._github_repository(origin) or "").lower() not in (UPSTREAM.lower(), project.FORMER.lower()):
        names.append(origin)
    names += [socket.gethostname(), root.resolve().name]
    upstream = {part.lower() for part in ("napkinstack", "engineering-os", "nstack")}
    return sorted({name for name in names if len(name) > 2 and name.lower() not in upstream | COMMON | STOP},
                  key=len, reverse=True)


def _git(root: Path, *args: str) -> str:
    try:
        done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    except OSError:  # no git on this workstation: nothing it would name
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def leaks(text: str, root: Path) -> list[str]:
    """Each line that must not leave the workstation, and why."""
    found: list[str] = []
    names = _private_names(root)
    for number, line in enumerate(text.splitlines(), 1):
        if SECRETS.search(line):
            found.append(f"line {number}: what looks like a secret")
        for address in EMAIL.findall(line):
            if not PUBLIC_EMAIL.search(address):
                found.append(f"line {number}: an address, {address}")
        if HOME_PATH.search(line):
            found.append(f"line {number}: a path in a home folder — write it relative to the project")
        for name in names:
            if re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", line, re.I):
                found.append(f"line {number}: this project's or this workstation's name, {name}")
                break
    if gitleaks := shutil.which("gitleaks"):  # the established scanner, where the workstation has it
        # On standard input: no copy of the draft written anywhere, nothing an agent's sandbox refuses.
        try:
            done = subprocess.run([gitleaks, "stdin", "--no-banner", "--redact", "--exit-code", "3"], input=text,
                                  capture_output=True, text=True, timeout=60)
            code, said = done.returncode, (done.stderr.strip().splitlines() or [""])[-1]
        except (OSError, subprocess.TimeoutExpired) as error:
            code, said = -1, str(error)
        if code == 3:
            found.append("gitleaks: a secret, by its rules (gitleaks stdin < <the draft> says where)")
        elif code:
            found.append(f"gitleaks could not scan it ({said}): fix gitleaks, or take it off the PATH")
    return found


def _environment(root: Path) -> str:
    """The versions and doctor's findings, with the home folder and the project's folder said generically."""
    template = project.answer(root, "_commit") or "unknown"
    lines = [f"- nstack engine {__version__}; project files at {template}; forge "
             f"{project.answer(root, 'forge') or 'github'}",
             f"- Python {platform.python_version()} on {platform.system()} {platform.release()}"]
    try:
        done = subprocess.run([sys.executable, "-m", "napkinstack", "doctor", "--root", str(root)],
                              capture_output=True, text=True, timeout=120)
        output = done.stdout + done.stderr
    except subprocess.TimeoutExpired:
        output = None
    findings = [line.strip() for line in (output or "").splitlines() if line.strip().startswith(("FAIL", "WARN"))]
    lines.append("- doctor: " + ("did not finish in two minutes" if output is None else
                                 "nothing failed or warned" if not findings else f"{len(findings)} finding(s)"))
    lines += [f"  - {line}" for line in findings[:12]]
    text = "\n".join(lines).replace(str(root.resolve()), "<project>").replace(str(Path.home()), "~")
    for name in _private_names(root):  # doctor names the project's repository: said generically
        text = re.sub(rf"(?<![\w-]){re.escape(name)}(?![\w-])", "<project>", text, flags=re.I)
    return text


def _related(title: str) -> tuple[list[str], str | None]:
    """Upstream issues that may already say it: the forge's search, anonymous, five at most."""
    words = [word for word in re.findall(r"[A-Za-z][A-Za-z0-9-]{2,}", title) if word.lower() not in STOP]
    words = sorted(set(words), key=len, reverse=True)[:5]
    if not words:
        return [], "no word to search on in the title"
    query = f"repo:{UPSTREAM} is:issue " + " OR ".join(words)
    url = f"{_api()}/search/issues?per_page=5&q={urllib.parse.quote(query)}"
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                                   "User-Agent": f"nstack/{__version__}"})
    try:
        with urllib.request.urlopen(request, timeout=15) as answer:
            items = json.loads(answer.read().decode()).get("items") or []
    except (OSError, ValueError, urllib.error.URLError) as error:
        return [], f"the forge's search did not answer ({error}): search by hand before sending"
    return [f"- #{item['number']} {item['title']} ({item['state']})" for item in items
            if isinstance(item, dict) and "number" in item], None


def _target(number: int) -> str | None:
    """Why an upstream issue cannot take a comment, "" when it is open, None when the forge did not
    answer: read anonymously; an unanswered read is said, never taken for a refusal."""
    request = urllib.request.Request(f"{_api()}/repos/{UPSTREAM}/issues/{number}",
                                     headers={"Accept": "application/vnd.github+json",
                                              "User-Agent": f"nstack/{__version__}"})
    try:
        with urllib.request.urlopen(request, timeout=15) as answer:
            issue = json.loads(answer.read().decode())
    except urllib.error.HTTPError as error:
        return f"there is no issue #{number} upstream" if error.code in (404, 410) else None
    except (OSError, ValueError):
        return None
    if "pull_request" in issue:
        return f"#{number} is a pull request, not an issue"
    if issue.get("state") != "open":
        return f"#{number} is closed"
    return ""


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:48] or "report"


def _read(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    if text.startswith("---\n") and "\n---\n" in text[4:]:
        head, body = text[4:].split("\n---\n", 1)
        return yaml.safe_load(head) or {}, body.lstrip("\n")
    return {}, text


def _write(path: Path, meta: dict, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\n" + yaml.safe_dump(meta, sort_keys=False, allow_unicode=True) + "---\n\n" + body,
                    encoding="utf-8")


def _fields(body: str) -> dict[str, str]:
    """The upstream form's fields from a draft: the proposal, the environment and the related issues
    go in the evidence field, under their own headings."""
    sections = _sections(body)
    fields = {key: _heading(sections, heading) or "" for key, heading in FIELDS}
    extra = []
    proposal = _heading(sections, PROPOSAL)
    if proposal:
        extra.append(f"**Proposal (the reporter's, to be judged)**\n\n{proposal}")
    for heading in ADDED:
        if said := _heading(sections, heading):
            extra.append(f"**{heading}**\n\n{said}")
    fields["evidence"] = "\n\n".join([fields["evidence"], *extra]).strip()
    return fields


def _issue_body(body: str) -> str:
    """The body as the upstream form renders its fields."""
    fields = _fields(body)
    return "\n\n".join(f"### {heading}\n\n{fields[key]}" for key, heading in FIELDS) + "\n"


def _comment_body(body: str) -> str:
    """A comment as posted: its sections, the environment last."""
    sections = _sections(body)
    parts = [f"### {heading}\n\n{_heading(sections, heading) or ''}" for heading in COMMENT_FIELDS]
    if environment := _heading(sections, "Environment"):
        parts.append(f"**Environment**\n\n{environment}")
    return "\n\n".join(parts) + "\n"


def link(title: str, body: str) -> tuple[str, bool]:
    """The upstream form, pre-filled, and whether the whole draft fits in it: the person reads it in
    their browser before submitting; past the forge's limit the link carries the title alone."""
    fields = _fields(body)
    url = f"{_web()}/{UPSTREAM}/issues/new?" + urllib.parse.urlencode({"template": FORM, "title": title, **fields})
    if len(url) <= URL_LIMIT:
        return url, True
    return f"{_web()}/{UPSTREAM}/issues/new?" + urllib.parse.urlencode({"template": FORM, "title": title}), False


def draft(root: Path, title: str, body_file: str, agent: str | None = None, on: int | None = None) -> int:
    """Builds a report from the reporter's sections and writes it to the outbox — or, `on` an open upstream
    issue, a comment on it (#732), with the same checks."""
    if _mode(root) == "off":
        _say("FAIL [feedback] this project reports nothing upstream: its upstream_feedback setting is off.\n"
             "      Action: the decider changes it — nstack config upstream_feedback ask")
        return 1
    if on is not None:
        return _draft_comment(root, title, body_file, agent, on)
    if not title.strip():
        _say("FAIL [feedback] a report needs a title: what is wrong or missing, in one line.\n"
             '      Action: nstack feedback draft --title "<one line>" --body-file <file>')
        return 1
    text = _read_body(body_file)
    if text is None:
        return 1
    sections = _sections(text)
    missing = [heading for _, heading in FIELDS if not _heading(sections, heading)]
    if missing:
        _say("FAIL [feedback] the body lacks " + ", ".join(f"'## {one}'" for one in missing) + ".\n"
             "      Each is a field of the upstream Request form: who is blocked and on what; evidence — "
             "command, output, file:line, version; what happens if nothing is done. '## Proposal' is optional, "
             "and sent labelled as the reporter's.\n"
             "      Action: add them to the body, then run the command again.")
        return 1
    if leaks(title, root):  # the search sends the title to the forge: never what the check refuses
        related, unsearched = [], "the title holds what must not leave this workstation"
    else:
        related, unsearched = _related(title)
    body = "\n\n".join(
        [f"## {heading}\n\n{_heading(sections, heading)}" for _, heading in FIELDS]
        + ([f"## {PROPOSAL}\n\n{_heading(sections, PROPOSAL)}"] if _heading(sections, PROPOSAL) else [])
        + [f"## Environment\n\n{_environment(root)}",
           "## Possibly related\n\n" + ("\n".join(related) if related else f"- none found{f': {unsearched}' if unsearched else ''}")]
    ) + "\n"
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = _drafts_here() / f"{stamp}-{_slug(title)}.md"
    meta = {"title": title.strip(), "project": _project_key(root), "created": time.strftime("%Y-%m-%d %H:%M"),
            "by": agent or os.environ.get("NSTACK_AGENT") or "a person"}
    _write(path, meta, body)
    _say(f"Draft written: {path}\n"
         f"  - for {UPSTREAM}, the Request form; kept on this workstation, never in a repository.")
    if related:
        _say("  - upstream issues that may already say it — read them; a comment there may serve better: "
             "nstack feedback draft --on <issue> --body-file <file>, then nstack feedback drop " + str(path) + "\n    "
             + "\n    ".join(related))
    elif unsearched:
        _say(f"  - not searched: {unsearched}")
    return _checked(root, path, title, body)


def _read_body(body_file: str) -> str | None:
    try:
        return sys.stdin.read() if body_file == "-" else Path(body_file).read_text(encoding="utf-8")
    except OSError as error:
        _say(f"FAIL [feedback] the body could not be read: {error}.\n"
             "      Action: write it in a file, or pass it on standard input with --body-file -")
        return None


def _draft_comment(root: Path, title: str, body_file: str, agent: str | None, on: int) -> int:
    """A comment on an open upstream issue: what it adds and its evidence, the environment added; the issue
    is read first, never searched for — the reporter named it."""
    if on < 1:
        _say(f"FAIL [feedback] no comment on #{on}: an issue's number is 1 or more.\n"
             "      Action: --on with the number the related issues listed, e.g. --on 627")
        return 1
    text = _read_body(body_file)
    if text is None:
        return 1
    sections = _sections(text)
    missing = [heading for heading in COMMENT_FIELDS if not _heading(sections, heading)]
    if missing:
        _say("FAIL [feedback] the comment lacks " + ", ".join(f"'## {one}'" for one in missing) + ".\n"
             "      What it adds to the issue, and its evidence — command, output, file:line, version.\n"
             "      Action: add them to the body, then run the command again.")
        return 1
    why = _target(on)
    if why:
        _say(f"FAIL [feedback] no comment on #{on}: {why}.\n"
             f"      Action: a new report that names it — nstack feedback draft --title \"<one line>\" "
             f"--body-file <file>, its evidence citing #{on}")
        return 1
    title = title.strip() or f"Comment on #{on}"
    body = "\n\n".join([f"## {heading}\n\n{_heading(sections, heading)}" for heading in COMMENT_FIELDS]
                       + [f"## Environment\n\n{_environment(root)}"]) + "\n"
    path = _drafts_here() / f"{time.strftime('%Y%m%d-%H%M%S')}-on-{on}.md"
    _write(path, {"title": title, "on": on, "project": _project_key(root), "created": time.strftime("%Y-%m-%d %H:%M"),
                  "by": agent or os.environ.get("NSTACK_AGENT") or "a person"}, body)
    _say(f"Draft written: {path}\n  - for {UPSTREAM}, a comment on #{on}; kept on this workstation, never in a "
         "repository." + ("" if why == "" else f"\n  - #{on} not read: the forge did not answer — check it is open "
                                              "before sending."))
    return _checked(root, path, title, body)


def _checked(root: Path, path: Path, title: str, body: str) -> int:
    """The leak check on a draft just written, then how it leaves."""
    found = leaks(f"{title}\n{body}", root)
    if found:
        _say("FAIL [feedback] the draft holds what must not leave this workstation:\n      "
             + "\n      ".join(found)
             + f"\n      Action: edit {path} — say it generically — then nstack feedback check {path}")
        return 1
    _say("  - checked: no address, home path, secret or name of this project.")
    if _mode(root) == "auto":  # the decider let drafts go alone: sent now, as a program sends its own diagnosis
        return send(root, path, at_once=True)
    _say("  - in this project a person confirms each draft at their terminal: tell your person a draft waits — "
         "nstack feedback send.")
    return 0


def check(root: Path, path: Path) -> int:
    """The leak check again, after an edit."""
    if not path.is_file():
        _say(f"FAIL [feedback] no draft at {path}.\n      Action: nstack feedback list")
        return 1
    meta, body = _read(path)
    found = leaks(f"{meta.get('title', '')}\n{body}", root)
    if found:
        _say("FAIL [feedback] the draft holds what must not leave this workstation:\n      " + "\n      ".join(found)
             + f"\n      Action: edit {path}, then check it again.")
        return 1
    _say(f"{path}: checked — no address, home path, secret or name of this project.")
    return 0


def _pending(root: Path, everywhere: bool) -> list[Path]:
    key = _project_key(root)
    return [one for one in _all_drafts() if everywhere or _read(one)[0].get("project") == key]


def listing(root: Path, everywhere: bool = False) -> int:
    """The drafts waiting to be sent: this project's, or every project's with --all."""
    drafts = _pending(root, everywhere)
    if not drafts:
        _say("No draft waiting" + ("" if everywhere else " for this project") + ".")
        return 0
    for one in drafts:
        meta, _ = _read(one)
        target = f" (a comment on #{meta['on']})" if meta.get("on") else ""
        _say(f"  {one.name}: {meta.get('title')}{target} — by {meta.get('by')}, {meta.get('created')}")
    _say("Send them: nstack feedback send" + (" — they go with the GitHub CLI of whoever runs it."
         if _mode(root) == "auto" else ", in your own terminal."))
    return 0


GH_TIMEOUT = 120  # seconds: under `nstack agent run` each call mints a token over the network


def _gh() -> str | None:
    """The GitHub CLI of whoever runs nstack, logged in: a person's own, or an agent's shim under
    `nstack agent run`, which mints its App's token."""
    real = shutil.which("gh")
    if not real:
        return None
    try:
        done = subprocess.run([real, "auth", "status", "--hostname", urllib.parse.urlsplit(_web()).netloc],
                              capture_output=True, text=True, timeout=GH_TIMEOUT)
    except (subprocess.TimeoutExpired, OSError):
        return None
    return real if done.returncode == 0 else None


def _terminal() -> bool:
    return sys.stdin.isatty()


def _agent_s_gh() -> bool:
    """gh configured from an agent's folder: the agent's shim, whatever the environment says."""
    from napkinstack import agent

    given = os.environ.get("GH_CONFIG_DIR")
    return bool(given) and Path(given).resolve().is_relative_to(agent.home().resolve())


def send(root: Path, path: Path | None = None, browser=webbrowser, ask=input, at_once: bool = False) -> int:
    """Sends this project's drafts upstream, each checked again first: `draft` in `auto` sends at once, an
    agent with its own gh, a person with theirs; otherwise a person at their terminal is asked each —
    in `ask` always, in `auto` for what waits; an agent in `auto` retries what waits without asking."""
    mode = _mode(root)
    if mode == "off":
        _say("FAIL [feedback] this project reports nothing upstream: its upstream_feedback setting is off.\n"
             "      Action: the decider changes it — nstack config upstream_feedback ask")
        return 1
    agent = bool(os.environ.get("NSTACK_AGENT")) or _agent_s_gh()
    at_terminal = _terminal() and not agent
    if mode == "ask" and not at_terminal:
        _say("FAIL [feedback] in this project a person confirms each draft at their terminal (upstream_feedback "
             "ask), and this is " + ("an agent's session" if agent else "no terminal") + ": nothing was sent.\n"
             "      Action: tell your person a draft waits — they run nstack feedback send in a terminal of their "
             "own, outside any agent's session (a command typed through an agent's tool has no terminal); "
             "or the decider lets drafts go alone: nstack config upstream_feedback auto")
        return 1
    if path and not path.is_file():
        _say(f"FAIL [feedback] no draft at {path}.\n      Action: nstack feedback list")
        return 1
    if path and _read(path)[0].get("project") != _project_key(root):
        _say(f"FAIL [feedback] {path} is another project's draft: it is checked against that project's names.\n"
             "      Action: run nstack feedback send at that project's root.")
        return 1
    drafts = [path] if path else _pending(root, False)
    if not drafts:
        _say("No draft waiting for this project: nstack feedback draft writes one.")
        return 0
    gh = _gh()
    waits = ("      Action: tell your person a report waits for them — they run nstack feedback send in their "
             "own terminal, read it and confirm it; without a GitHub CLI the issue form opens pre-filled.")
    failed = 0
    for one in drafts:
        meta, body = _read(one)
        title = str(meta.get("title") or "")
        _say(f"\n=== {title}\n{body}")
        if found := leaks(f"{title}\n{body}", root):
            _say("FAIL [feedback] not sent — it holds what must not leave this workstation:\n      " + "\n      ".join(found)
                 + f"\n      Action: edit {one}, then nstack feedback send again.")
            failed += 1
            continue
        if mode == "ask" or (at_terminal and not at_once):  # a person validates what they send
            on = meta.get("on")
            what = f"as a comment on #{on}" if on else "as an issue"
            channel = (f"{what} — as you, with gh, to {UPSTREAM}" if gh else
                       f"in your browser, #{on} opened for you to paste it" if on else
                       f"in your browser, the {UPSTREAM} form pre-filled")
            try:
                answer = ask(f"Send it {channel}? [y]es, [s]kip: ").strip().lower()
            except EOFError:
                answer = ""
            if answer not in ("y", "yes"):
                _say(f"Skipped: still in {one}.")
                continue
        if gh:
            try:
                command = ([gh, "issue", "comment", str(meta["on"]), "--repo", UPSTREAM, "--body-file", "-"]
                           if meta.get("on") else
                           [gh, "issue", "create", "--repo", UPSTREAM, "--title", title, "--body-file", "-"])
                done = subprocess.run(command, input=_comment_body(body) if meta.get("on") else _issue_body(body),
                                      capture_output=True, text=True, timeout=GH_TIMEOUT)
            except (subprocess.TimeoutExpired, OSError) as error:
                done = subprocess.CompletedProcess([], 1, "", f"no answer from the GitHub CLI: {error}")
            if done.returncode:
                _say(f"FAIL [feedback] the forge refused it: {done.stderr.strip()}\n      The draft is kept in {one}.\n"
                     + (waits if agent else "      Action: check gh auth status, then nstack feedback send again."))
                failed += 1
                continue
            sent = done.stdout.strip().splitlines()[-1] if done.stdout.strip() else "sent"
        elif not at_terminal:
            _say(f"Not sent: no GitHub CLI logged in here, and no person at a terminal to submit the form. The draft "
                 f"is kept in {one}.\n" + waits)
            failed += 1
            continue
        elif meta.get("on"):  # no link pre-fills a comment: the issue opens, the person pastes it
            url = f"{_web()}/{UPSTREAM}/issues/{meta['on']}"
            if not browser.open(url):
                _say(f"No browser here: open {url}")
            _say(f"Opened, not sent: paste the comment shown above, from {one}, on #{meta['on']} and submit it; "
                 f"then nstack feedback drop {one}; until then nstack feedback list shows it.")
            continue
        else:
            url, whole = link(title, body)
            if not browser.open(url):
                _say(f"No browser here: open this link, read the form, then submit it —\n{url}")
            if not whole:
                _say(f"The draft is too long for a link: paste its sections from {one} into the form.")
            _say(f"Opened, not sent: the form is pre-filled in your browser, and submitting it is yours. Once it is "
                 f"submitted, nstack feedback drop {one}; until then nstack feedback list shows it.")
            continue
        _write(one.parent.parent / "sent" / one.name, {**meta, "sent": sent, "sent_at": time.strftime("%Y-%m-%d %H:%M")},
               body)  # beside the drafts: an agent's sandbox writes its own folder alone
        one.unlink()
        _say(f"Sent: {sent}\n  - the maintainers answer on the issue: taken, reframed or declined; "
             "it is closed when a version publishes the fix, and your project confirms on that version.")
    return 1 if failed else 0


def drop(root: Path, path: Path) -> int:
    """Withdraws a draft — one that repeats an open issue, or that is not worth sending — set aside in a
    `dropped` folder beside the drafts, never deleted without a trace (#732)."""
    if not path.is_file():
        _say(f"FAIL [feedback] no draft at {path}.\n      Action: nstack feedback list")
        return 1
    if path.resolve() not in {one.resolve() for one in _all_drafts()}:
        _say(f"FAIL [feedback] {path} is not a draft of this workstation: nothing was moved.\n"
             "      Action: nstack feedback list --all names each draft")
        return 1
    meta, body = _read(path)
    _write(path.parent.parent / "dropped" / path.name, {**meta, "dropped": time.strftime("%Y-%m-%d %H:%M")}, body)
    path.unlink()
    _say(f"Dropped: {path.name} — kept in {path.parent.parent / 'dropped'}, never sent.")
    return 0
