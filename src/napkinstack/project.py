"""
Creating and updating a project (PDR-0001), through Copier (ADR-0001).

Copier is driven by its API, never in "unsafe" mode. Its refusals arrive before any
change and are translated into messages naming the rule, the place and the action (P6).

An update starts from a committed state on the default branch and lays the target version,
merged with the project's adaptations, on the branch nstack/update-<version>. A conflict is never
committed: it stays marked in the file for the team, and both the check-merge-conflict
hook and CI reject any remaining marker.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import yaml

from napkinstack import __version__

REPOSITORY = "NapkinStack/napkinstack"
FORMER = "NapkinStack/engineering-os"  # its name until the rename (D431): recorded by every project made before
SOURCE = f"https://github.com/{REPOSITORY}.git"
ANSWERS = ".copier-answers.yml"
DOWNGRADE = re.compile(r"You are downgrading from (\S+) to (\S+)\.")
# The forms of a GitHub source Copier records, from which a release page can be named.
GITHUB = re.compile(r"^(?:https://github\.com/|git@github\.com:|gh:)(?P<repo>[^/]+/[^/]+?)(?:\.git)?/?$")


# The former address as Copier takes it, on github.com alone: a mirror, or another host, is the project's choice.
FORMER_SOURCE = re.compile(r"((?:git\+)?(?:https?://(?:[^@/?#]+@)?github\.com/|git://github\.com/|ssh://(?:[^@/?#]+@)?github\.com/)"
                           rf"|(?:git\+)?git@github\.com:|gh:/?){re.escape(FORMER)}((?:\.git)?/?)", re.I)


class AddressError(ValueError):
    """The framework's new address could not be recorded for the merge: refused by git, or, `line`, written in a
    way the engine does not rewrite."""

    def __init__(self, text: str, line: bool = False):
        super().__init__(text)
        self.line = line


class HeadError(ValueError):
    """HEAD could not be put back after the merge; `back` is the command that returns the project to its commit."""

    def __init__(self, text: str, back: str):
        super().__init__(text)
        self.back = back


def official(source: str) -> str:
    """The framework's address as it is now, in the form the project recorded, where it recorded the former
    one; any other source as it is. Nothing the engine reads then rests on the forge's redirection."""
    found = FORMER_SOURCE.fullmatch(source.strip())
    return f"{found[1]}{REPOSITORY}{found[2]}" if found else source


def organisation_owner(owner: str, command: str, instead: str) -> bool:
    """True, with the refusal printed, when a bare handle written as a code owner on GitHub names an
    organisation (#382): GitHub takes a user, or a team as organisation/team — never an organisation
    by its name, and every CODEOWNERS line naming it would have no valid owner. A team needs no
    asking; a forge that does not answer lets the owner pass, said: `nstack doctor` reads the file as
    GitHub validates it (L10). A token is sent when there is one: a server in private mode answers
    no one without it."""
    import http.client
    import urllib.error

    if "/" in owner:
        return False
    api = (os.environ.get("GITHUB_API_URL") or "https://api.github.com").rstrip("/")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": f"nstack/{__version__}"}
    if token := os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(f"{api}/users/{urllib.parse.quote(owner, safe='')}", headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            kind = (json.load(response) or {}).get("type")
    except urllib.error.HTTPError as error:
        kind = "unknown" if error.code == 404 else None
    except (OSError, ValueError, AttributeError, http.client.HTTPException):
        kind = None
    if kind == "unknown":
        print(f"NOTE [{command}] GitHub knows no user or organisation '{owner}': written as given — check the "
              "spelling; nstack doctor reads the file as GitHub validates it.")
        return False
    if kind == "Organization":
        print(f"FAIL [{command}] '{owner}' is an organisation: GitHub takes as a code owner a user, or a team "
              f"written organisation/team — never an organisation by its name. Every CODEOWNERS line naming "
              f"it would name no valid owner.\n      Action: pass {instead} — a team of {owner} with write "
              "access to the repository — or a user (.nstack/handbook/07-governance.md §7).")
        return True
    if kind is None:
        print(f"NOTE [{command}] GitHub did not say what '{owner}' names: written as given. A code owner is a "
              "user or organisation/team, never an organisation's name; nstack doctor reads the file as GitHub "
              "validates it.")
    return False


def default_ref() -> str:
    """The skeleton of the engine version: they move up together (PDR-0001 R2)."""
    return f"v{__version__}"


def release_notes(source: str, previous: str, current: str) -> str:
    """Where to read what a version changes, before taking it. The published package carries
    the engine and not the skeleton, so comparing two releases of it cannot show what an update
    merges (D63): the notes are the only channel, and the command that brings the change names
    them (D62).

    It names the whole distance travelled, never the target alone (D66). One `nstack update`
    can cross several versions, and the change that conflicts with the project's own files may
    come from any of them: a release page holds one version and cannot answer for the others.
    The CHANGELOG at the tag holds them all."""
    source = official(source)
    found = GITHUB.match(source.strip())
    if found:
        # An unpublished version is recorded as git describes it, vX.Y.Z-N-g<commit>: a
        # description, not a name the forge knows. The commit inside it is one (D86).
        described = re.fullmatch(r".+-\d+-g([0-9a-f]{7,40})", current)
        at = described[1] if described else current
        return (f"https://github.com/{found['repo']}/blob/{at}/CHANGELOG.md"
                f" — every section above {previous}")
    return f"CHANGELOG.md, every section above {previous}, in {source}"


# The heads a version's section of the CHANGELOG is cut by, each opening its line.
_PARTS = re.compile(r"^\*\*(In the engine|In your project|In this repository only|Migration|Legend)\b\.?\*\*\.?[ \t]*", re.M)
# The framework's own records, (D437) or (D283, #522): a project's D437 is a deliverable, its #522 an issue.
_RECORDS = re.compile(r"[ \t]*\((?:(?:D|#|ADR-|PDR-)\d+(?:,\s+|\s+and\s+|\s+to\s+)?)+\)")


def sections(changelog: str) -> Iterator[tuple[str, str, dict[str, str]]]:
    """Each version of a CHANGELOG, the newest first: its title, what comes before the first head, and the
    text under each head."""
    for section in re.split(r"^## (?=v\d)", changelog, flags=re.M)[1:]:
        title, _, body = section.partition("\n")
        lead, *cut = _PARTS.split(body)
        yield title.strip(), lead.strip(), {head: text.strip().removesuffix("---").strip().lstrip("—: ")
                                            for head, text in zip(cut[::2], cut[1::2])}


def without_records(text: str) -> str:
    """A text of the CHANGELOG without the framework's own records, which mean nothing in a project."""
    return _RECORDS.sub("", text)


def changes(changelog: str, previous: str) -> str:
    """What the versions above `previous` change in a project's files and leave it to do: each one's
    *In your project* and *Migration*, the oldest first, as the steps are taken; "" where the file has no
    section for `previous`, or none above it. Written for a commit message, where a forge reads what the
    CHANGELOG only shows: the framework's own records are left out, and `@name` notifies nobody."""
    crossed, found = [], re.match(r"(v[^-\s]+)(?:-\d+-g[0-9a-f]+)?$", previous)
    for title, _, parts in sections(changelog):
        if found and title.split()[0] == found[1]:
            break
        said = [f"{head}:\n{parts[head]}" for head in ("In your project", "Migration") if parts.get(head)]
        crossed.append("\n\n".join([title, *(said or ["Nothing in your project."])]))
    else:
        return ""
    return re.sub(r"(?<![\w/.])@(\w[\w-]*)(?![\w-]*\.md)", r"@<\1>", without_records("\n\n".join(reversed(crossed))))


def _changelog(source: str, ref: str) -> str | None:
    """The framework's CHANGELOG at `ref`, read as Copier has just read the skeleton — same source, a mirror
    or a folder included, same access, same cache —: the one in the package stops at the engine's version (D475).
    None when it cannot be read: an update already merged never fails for its notes."""
    import warnings

    try:
        from copier._template import Template  # Copier is pinned: the update's own reader, not a second one

        template = Template(url=source, ref=ref)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # a shallow source: the merge has just said it
            try:
                return (template.local_abspath / "CHANGELOG.md").read_text(encoding="utf-8")
            finally:
                template._cleanup()
    except Exception:  # whatever stops the reading, the address of the notes is said instead
        return None


def _git(root: Path, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, encoding="utf-8", input=stdin)


def _answers(root: Path) -> dict:
    return yaml.safe_load((root / ANSWERS).read_text(encoding="utf-8")) or {}


def _explain(exc: Exception, command: str, where: Path, source: str, ref: str) -> str:
    """Translates a Copier refusal (P6)."""
    from copier.errors import UnsafeTemplateError

    text = str(exc).strip()
    action = "      Action: "
    if isinstance(exc, HeadError):
        return (f"FAIL [{command}] git could not put HEAD back where the run started: {text}.\n{action}clear what git "
                "names — a HEAD.lock no running git holds is deleted —, then run the line below, and the command again. "
                "It discards every uncommitted change and untracked file there: this run's, and anything added "
                f"since.\n      {exc.back}")
    if isinstance(exc, AddressError):
        return (f"FAIL [{command}] The framework's repository was renamed, and its new address could not be recorded: "
                f"{text}.\n{action}" + (f"write the line _src_path: {source} in {ANSWERS} in place of the former "
                "address, commit it, then run again." if exc.line else "fix what git says, then run again."))
    if isinstance(exc, UnsafeTemplateError):
        return (f"FAIL [{command}] Template {source} runs code ({text.splitlines()[0]}): "
                f"refused.\n{action}check --source; NapkinStack never enables those features.")
    if text.startswith("Validation error for question '"):
        question, _, detail = text.removeprefix("Validation error for question '").partition("': ")
        return (f"FAIL [{command}] Answer rejected for {question}: {detail.strip()}\n"
                f"{action}run again with a valid value.")
    if text.startswith("Destination repository is dirty"):
        return (f"FAIL [{command}] Working tree modified in {where}: an update starts from a "
                f"committed state.\n{action}commit or stash (git stash), then run again.")
    if match := DOWNGRADE.search(text):
        # The action is a command, not a description of one: an install pinned to an exact
        # version is not moved by `uv tool upgrade`, which is what a reader tries first.
        return (f"FAIL [{command}] Target version {match[2]} older than the project version ({match[1]}): "
                f"no going back.\n{action}move this workstation forward first — "
                'uv tool install "napkinstack@latest" --refresh-package napkinstack --with-executables-from pre-commit — '
                f"or pin the version you want, {match[1]} or newer.")
    if text.startswith("Updating is only supported in git-tracked subprojects"):
        return (f"FAIL [{command}] {where} is not a git repository: the merge relies on "
                f"history.\n{action}git init, commit, then run again.")
    if text.startswith("Cannot update: version from last update not detected"):
        return (f"FAIL [{command}] The project does not come from a published version (_commit in {ANSWERS}): "
                f"no merge base.\n{action}create the project from a vX.Y.Z tag.")
    # An OSError carrying an errno is the filesystem answering, not the template being out of
    # reach: a full disk, a read-only path, a directory an interrupted run left behind. Calling
    # it "unreachable" sends the reader to --source, --ref and the network, none of which can
    # help (D65). The OSErrors Copier raises for a template it could not read carry no errno.
    if isinstance(exc, OSError) and exc.errno:
        return (f"FAIL [{command}] {command} stopped on a local filesystem error: {text}\n"
                f"{action}read the error above and fix what it names \u2014 space, permissions, or "
                "something left behind by an interrupted run. The template and the network are "
                "not in question.")
    if isinstance(exc, OSError) or text == "Local template must be a directory.":
        lines = [line.split("|", 1)[-1].strip() for line in text.splitlines() if line.strip()]
        # git writes the cause on an `error:` line and the outcome on a `fatal:` one; keeping
        # the last line alone drops the only one that says what happened (D54).
        detail = " — ".join(line for line in lines if line.startswith(("error:", "fatal:"))) or lines[-1]
        # A git `error:` line means git refused something local, and git has already named it:
        # a file of the template's uncommitted state, which Copier copies into its clone, or
        # anything else it could not open. The action points at that line rather than guessing
        # which of the two it was (D55).
        local = ("git named what it could not handle above: fix that file, or, when the "
                 "template's working tree is uncommitted, commit or stash it — Copier copies it "
                 "as it is.")
        remote = "check --source and --ref (a vX.Y.Z tag), and network access."
        return (f"FAIL [{command}] Template {source} at version {ref} unreachable: {detail}\n"
                + action + (local if detail.startswith("error:") else remote))
    return (f"FAIL [{command}] Copier: {text}\n{action}fix what it names, then run again; when it names nothing of "
            "yours, report it: nstack feedback draft.")


FORGES = ("github", "gitlab", "forgejo", "gitea", "other", "none")
OWNERSHIP = (Path(".github") / "CODEOWNERS", Path("CODEOWNERS"), Path("docs") / "CODEOWNERS")


# Public forges by host: a remote there is that forge's, never a GitHub server of a company's own.
KNOWN_HOSTS = {"github.com": "github", "gitlab.com": "gitlab", "codeberg.org": "forgejo", "gitea.com": "gitea"}


def answer(root: Path, key: str):
    """One answer of the project's answers file; None without the file, without the answer, or
    when the file is not a mapping YAML can read — never a traceback for a command that only asks."""
    try:
        answers = _answers(root) if (root / ANSWERS).is_file() else None
    except (OSError, yaml.YAMLError):
        return None
    return answers.get(key) if isinstance(answers, dict) else None


def forge(root: Path) -> str:
    """The project's forge, as its answers file says it (PDR-0018): GitHub where it says none."""
    value = answer(root, "forge")
    return str(value) if value in FORGES else "github"


def ownership(root: Path) -> Path:
    """The ownership file the forge reads: the first that exists, else where this forge's goes."""
    found = next((root / path for path in OWNERSHIP if (root / path).is_file()), None)
    if found is not None:
        return found
    return root / (OWNERSHIP[0] if forge(root) == "github" else OWNERSHIP[1])


# Where each forge reads the pull request form (ADR-0010 §2): the file that says which forge a
# project's files were written for.
FORMS = {"github": ".github/pull_request_template.md", "gitlab": ".gitlab/merge_request_templates/Default.md",
         "forgejo": ".gitea/pull_request_template.md", "gitea": ".gitea/pull_request_template.md",
         "other": "docs/pull_request_template.md", "none": "docs/pull_request_template.md"}


def written_for(root: Path) -> str | None:
    """The forge the project's files were written for, when they contradict its answer: the
    answer edited by hand, which Copier would then read as the old copy's (ADR-0010 §3). None
    when they agree, or when no form says either way."""
    named = forge(root)
    if (root / FORMS[named]).is_file():
        # other and none share a form; only other names a repository at a forge.
        if named == "none" and answer(root, "repository"):
            return "other"
        if named == "other" and not answer(root, "repository"):
            return "none"
        return None
    found = [name for name, path in FORMS.items() if (root / path).is_file()]
    return found[0] if found else None


def remote_forge(root: Path) -> tuple[str, str] | None:
    """(host, forge) when the remote `origin` is on a known public forge that is not the answer's:
    said, never judged — a mirror is a choice (ADR-0010 §4)."""
    url = _git(root, "config", "remote.origin.url").stdout.strip()
    host = re.search(r"^(?:[a-z+]+://)?(?:[^@/]+@)?([^/:]+)", url)
    found = KNOWN_HOSTS.get(host.group(1).lower()) if host else None
    kin = {"forgejo", "gitea"}  # one family: Codeberg runs Forgejo, a Gitea answer reads the same files
    if not found or found == forge(root) or {found, forge(root)} <= kin:
        return None
    return host.group(1).lower(), found


def settle_checks(root: Path, given: dict) -> None:
    """A forge chosen at Copier's prompt is unknown before the copy: off GitHub, where no CI is
    shipped, `checks` is attested unless the caller gave it (PDR-0018)."""
    path = root / ANSWERS
    if "checks" in given or not path.is_file() or forge(root) == "github":
        return
    text = path.read_text(encoding="utf-8")
    path.write_text(re.sub(r"^checks: forge$", "checks: attested", text, flags=re.M), encoding="utf-8")


def init(destination: Path, answers: dict[str, str | None], source: str, ref: str) -> int:
    import copier
    from copier.errors import CopierError

    from napkinstack.doctor import CHECKLIST, unasked

    destination = destination.resolve()
    if destination.exists() and not destination.is_dir():
        print(f"FAIL [init] {destination} is a file, not a folder: nstack init creates a new "
              "project.\n      Action: pick a folder that is missing or empty.")
        return 1
    # Naming what fills the folder: it is usually hidden — an editor's, an agent's — and a
    # reader told only "not empty" goes hunting for it (D56).
    entries = sorted(entry.name for entry in destination.iterdir()) if destination.exists() else []
    if entries:
        listed = ", ".join(entries[:4]) + (f", and {len(entries) - 4} more" if len(entries) > 4 else "")
        print(f"FAIL [init] {destination} is not empty: it holds {listed}.\n"
              "      Action: pick a folder that is missing or empty, or create the project in a "
              f"folder inside it — nstack init {destination}/<project>.")
        return 1
    data = {question: value for question, value in answers.items() if value is not None}
    if "github_repo" in data:
        data.setdefault("forge", "github")  # a GitHub repository named: the forge needs no asking
    named = data.get("forge", "github")
    if named in ("github", "none") and data.get("repository"):
        print(f"FAIL [init] --repository names a repository at another forge, and this project's forge is "
              f"{named}.\n      Action: " + ("give --github-repo instead." if named == "github" else "leave it out: "
              "with no forge there is no repository but this folder."))
        return 1
    if named != "github" and data.get("github_repo"):
        print(f"FAIL [init] github_repo is GitHub's answer, and this project's forge is {named}.\n"
              "      Action: give its repository at that forge with --repository, or choose --forge github.")
        return 1
    # Not asked at init (Copier would ask): a project on GitHub starts on its CI; elsewhere no CI
    # is shipped, and its checks are attested (PDR-0018) — settled after the copy when the forge
    # was asked by Copier itself.
    # Asked by Copier instead — the owner, or the forge —, the owner is read by nstack doctor (L10):
    # a prompt cannot ask the forge.
    owner = str(data.get("owner_team") or "")
    if data.get("forge") == "github" and owner and organisation_owner(owner, "init", f"--owner-team {owner}/<team>"):
        return 1
    # The decider's settings are not asked at init: each starts at its default, from the one table
    # `nstack config` reads (#529) — the forge's CI on GitHub, a week's hold (ADR-0007), a human code
    # owner (PDR-0021), no Unix socket in an agent's sandbox (D212), a budget of 400 lines and 15 files.
    from napkinstack import agents, config

    for key, setting in config.SETTINGS.items():
        if key != "agents":  # the one setting asked at init (ADR-0014): Copier asks it at a terminal
            data.setdefault(key, setting.default({"forge": named}))
    if "agents" in data:
        data["agents"] = agents.shown(data["agents"])
    # No terminal — an agent's run, a script —, no question: Copier's own refusal names no flag.
    if not sys.stdin.isatty():
        data.setdefault("agents", "")  # not decided: every skills folder, no adapter
        flags = {"--project-name": "project_name", "--owner-team": "owner_team"}
        if named != "none":  # --github-repo alone settles the forge as GitHub; another forge is named with --forge
            flags["--github-repo" if named == "github" else "--repository"] = "github_repo" if named == "github" else "repository"
        missing = [flag for flag, key in flags.items() if not data.get(key)]
        if missing:
            print(f"FAIL [init] No terminal to ask the questions, and {', '.join(missing)} not given.\n"
                  f"      Action: run again with {' '.join(f'{flag} <answer>' for flag in missing)} "
                  "(nstack init --help says each)"
                  + ("; with no repository at a forge yet, --forge none in place of --github-repo."
                     if "--github-repo" in missing else "."))
            return 1
    existed = destination.exists()
    try:
        copier.run_copy(source, destination, data=data, vcs_ref=ref, quiet=True, unsafe=False)
    except (CopierError, ValueError, OSError) as exc:
        print(_explain(exc, "init", destination, source, ref))
        return 1

    settle_checks(destination, given=data)
    _normalise_agents(destination)  # asked by Copier at a terminal: written as the engine reads it
    skilled, skills_said = _generate_skills(destination)  # committed with the project: a fresh clone's agent has them
    created = _answers(destination)
    version = created.get("_commit", ref)
    for args in (("init", "--quiet", "--initial-branch=main"), ("add", "--all"),
                 ("commit", "--quiet", "--message", f"Project created, NapkinStack {version}")):
        result = _git(destination, *args)
        if result.returncode:
            # Undone, not left half made: a rerun is then the whole answer, for init and for what
            # runs after it (nstack adopt start records its source only once the project exists).
            shutil.rmtree(destination)
            if existed:
                destination.mkdir()
            print(f"FAIL [init] `git {args[0]}` failed, and nothing is left in {destination}:\n"
                  f"      {result.stderr.strip()}\n"
                  "      Action: fix it — with no identity, git config --global user.name and user.email, or "
                  "GIT_AUTHOR_NAME, GIT_AUTHOR_EMAIL, GIT_COMMITTER_NAME and GIT_COMMITTER_EMAIL for this run "
                  "— then run again.")
            return 1

    # Who git made the commit as: outside an agent's run, a person's own identity (#510).
    who = _git(destination, "log", "-1", "--format=%an <%ae>").stdout.strip()
    print(f"Project created in {destination}, NapkinStack {version}, initial commit on main, by {who}.")
    address = who.rpartition("<")[2].rstrip(">").strip().lower()
    if str(created.get("forge") or "github") == "github" and not address.endswith("@users.noreply.github.com"):
        print(f"WARNING [init] the first push publishes {address or 'this address'} with the commit, on GitHub.\n"
              "      Action: if it is to stay private, before that push: git config user.email "
              "<id>+<login>@users.noreply.github.com && git commit --amend --no-edit --reset-author "
              "(GitHub, Settings, Emails, shows that address; GIT_AUTHOR_EMAIL or GIT_COMMITTER_EMAIL, if set, "
              "wins over it: unset them first).")
    if skills_said:
        print(("WARNING: the skills were not generated:\n" if not skilled else "") + skills_said
              + ("\n      Action: fix what it says, then nstack skills, and commit them." if not skilled else ""))
    print("\nNext steps:")
    print(f"  1. cd {destination} && pre-commit install")
    named = str(created.get("forge") or "github")
    if named == "github":
        print(f"  2. Create the GitHub repository {created.get('github_repo')}, push main to it, then apply "
              "these settings — nstack settings prints the calls, nstack settings --apply makes them under "
              "your own credential (.nstack/handbook/INSTALL.md):")
        for rule, setting, _ in CHECKLIST:
            if not unasked(rule, created):  # G21 on `approval: agent` alone
                print(f"     - [ ] {setting}")
        print("  3. Check the workstation and GitHub, read-only: nstack doctor (token: see .nstack/handbook/INSTALL.md)")
        print(_approval_step(created))
        return 0
    where = (f"Create the repository {created.get('repository')} at {named}, push main to it"
             if named != "none" else "No forge: the repository is this folder")
    print(f"  2. {where}. No CI is shipped for {named}: a change's checks are attested where the team "
          "works — nstack attest — and the repository is unguarded: nothing at the forge refuses a merge "
          "(.nstack/handbook/07-governance.md).")
    print("  3. Check the workstation, read-only: nstack doctor")
    print(_approval_step(created))
    return 0


def _approval_step(created: dict) -> str:
    """Who approves a change, said at the start (D277): the default is not asked at init (PDR-0021), and
    a solo project whose agents could approve each other would otherwise meet it at its first merge."""
    where = "(.nstack/handbook/07-governance.md, *Agents and approval*)"
    if str(created.get("approval") or "human") == "agent":
        return ("  4. Approval: a change to a prototype or standard module may be approved by another agent, under an "
                "identity that is neither its author's nor its last pusher's (approval: agent); everything else, by "
                f"a human code owner — enforced by the forge only where nstack doctor does not say unguarded {where}.")
    return ("  4. Approval: a human code owner must approve every change (approval: human) — enforced by the forge "
            "only where nstack doctor does not say unguarded. For agents to approve each other's prototype and "
            "standard modules, the decider runs nstack config approval agent: it lays the answer and the code "
            f"owners file on a branch, for a pull request a human approves {where}.")


def _default_branch(root: Path) -> str | None:
    """The branch an update starts from: the remote's default, else the `main` that `init`
    creates. None when neither can be read — then nothing is refused on a guess."""
    remote = _git(root, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    if remote.returncode == 0 and "/" in remote.stdout.strip():
        return remote.stdout.strip().split("/", 1)[1]
    if _git(root, "rev-parse", "--verify", "--quiet", "refs/heads/main").returncode == 0:
        return "main"
    return None


def _elsewhere(root: Path, default: str | None) -> str | None:
    """What is checked out, when an update would not start from the default branch's tip: a
    feature branch carries its commits into the update's (D74). A HEAD detached exactly at that
    tip — a worktree of its own, beside a checkout that holds the branch — carries none (#261)."""
    current = _git(root, "branch", "--show-current").stdout.strip()
    if not default or current == default:
        return None
    if not current:
        head = _git(root, "rev-parse", "HEAD").stdout.strip()
        tips = {_git(root, "rev-parse", "--verify", "--quiet", ref).stdout.strip()
                for ref in (f"refs/heads/{default}", f"refs/remotes/origin/{default}")}
        if head and head in tips:
            return None
    return current or "a detached HEAD"


def _start_from(default: str, what: str) -> str:
    """The way back to where the command starts (D313, #589): it makes its own branch, which a person
    who made one first, as for any change, did not expect; a worktree beside main's cannot switch to it."""
    return (f"Action: git switch {default}, then run again — or, in a worktree beside the one that holds {default}, "
            f"git switch --detach {default}. {what} makes its own branch: make none before.")


def _held(root: Path, command: str, default: str | None) -> str | None:
    """Why the working tree cannot take an update, naming what holds it; None when it is clean.
    Copier reads an untracked file as a change too, and `git stash` leaves one in place (#261)."""
    lines = [line for line in _git(root, "status", "--porcelain", "--untracked-files=all").stdout.splitlines() if line]
    if not lines:
        return None
    untracked = [line[3:] for line in lines if line.startswith("?? ")]
    modified = [line[3:] for line in lines if not line.startswith("?? ")]

    def named(paths: list[str]) -> str:
        return ", ".join(paths[:5]) + (f" and {len(paths) - 5} more" if len(paths) > 5 else "")

    worktree = (f"or update from a worktree at the default branch's tip: git worktree add --detach "
                f"../{root.resolve().name}-update {default or 'main'}, then run nstack {command} there")
    if modified:
        also = f"; untracked: {named(untracked)}" if untracked else ""
        return (f"FAIL [{command}] Working tree modified in {root}: {named(modified)}{also} — an update starts "
                f"from a committed state.\n      Action: commit them, or set them aside with "
                f"{'git stash -u' if untracked else 'git stash'} and run again, {worktree}.")
    return (f"FAIL [{command}] Untracked file(s) in {root}: {named(untracked)} — the merge takes a clean "
            f"tree, and would count them as the project's change.\n      Action: git stash -u, run again, "
            f"then git stash pop — {worktree}.")


def _undo(root: Path, base: str) -> None:
    """What a merge wrote before it stopped, undone: the tree was clean when it began (`_held`), so the
    project is back at its commit, not between two versions. The ignored files are left alone."""
    _git(root, "reset", "--quiet", "--hard", base)
    _git(root, "clean", "-fdq")


def _way_back(root: Path, branch: str, base: str) -> str:
    """The command that returns the project to where a run started. It names the folder, for a shell may stand in
    another checkout, and no commit to reset to, which would move a branch the person has gone on with."""
    git = f"git -C {shlex.quote(str(root.resolve()))}"
    to = shlex.quote(branch.removeprefix("refs/heads/")) if branch else f"--detach {base}"
    return f"{git} reset --hard && {git} clean -fd && {git} switch {to}"


@contextlib.contextmanager
def _readdressed(root: Path):
    """The former address of the framework replaced before Copier reads it (D431). Copier takes the source
    from the answers file alone, in a clean tree: the new address stands in a commit no branch holds, for
    the time of the merge, and HEAD is then put back where it was — the change is in the update's own commit.
    A run killed meanwhile leaves HEAD detached there, the default branch untouched: the next one says git switch."""
    text = (root / ANSWERS).read_text(encoding="utf-8")
    recorded = str((yaml.safe_load(text) or {}).get("_src_path") or "")
    if official(recorded) == recorded:
        yield
        return
    branch = _git(root, "symbolic-ref", "--quiet", "HEAD").stdout.strip()
    base = _git(root, "rev-parse", "HEAD").stdout.strip()

    def restore(stopped: BaseException | None = None) -> None:
        done = _git(root, *(("symbolic-ref", "HEAD", branch) if branch else ("update-ref", "--no-deref", "HEAD", base)))
        there = _git(root, "symbolic-ref", "--quiet", "HEAD") if branch else _git(root, "rev-parse", "HEAD")
        if done.returncode and there.stdout.strip() != (branch or base):  # else it never moved: what stopped it is said
            first = f" (the merge had stopped first: {type(stopped).__name__} {stopped})" if stopped else ""
            raise HeadError(done.stderr.strip() + first, _way_back(root, branch, base)) from stopped

    def step(*args: str) -> str:
        done = _git(root, *args)
        if done.returncode:
            raise AddressError(done.stderr.strip() or f"git {args[0]} failed")
        return done.stdout.strip()

    try:
        (root / ANSWERS).write_text(re.sub(r"^_src_path:.*$", lambda line: line[0].replace(recorded, official(recorded)),
                                           text, flags=re.M), encoding="utf-8")
        if _answers(root).get("_src_path") != official(recorded):
            raise AddressError("_src_path is not one plain line", line=True)
        step("add", "--", ANSWERS)
        step("update-ref", "--no-deref", "HEAD",
             step("-c", "user.name=nstack", "-c", "user.email=nstack@localhost",  # held by no branch: nobody's commit
                  "commit-tree", step("write-tree"), "-p", base, "-m", "The framework's new address"))
        yield
    except BaseException as stopped:
        restore(stopped)
        raise
    restore()


def _renamed(recorded: str) -> str:
    """What a change of the project says when it also followed the framework's new address; "" otherwise."""
    return "" if official(recorded) == recorded else (
        "The framework's repository was renamed: the address this project reads it from follows, in "
        f"{ANSWERS} —\n  _src_path: {recorded} -> {official(recorded)}")


def _merge(**update) -> None:
    """Copier's update, without its "Make sure Git >= 2.24" line: it prints it when a diff option
    newer gits reject fails, falls back, and merges all the same — not a broken workstation."""
    import io

    import copier

    said = io.StringIO()
    try:
        with contextlib.redirect_stderr(said), _readdressed(Path(update["dst_path"])):
            copier.run_update(**update)
    finally:
        kept = [line for line in said.getvalue().splitlines(keepends=True) if "Make sure Git >= 2.24" not in line]
        sys.stderr.write("".join(kept))


# Where the framework's files went when they were gathered under one folder (PDR-0012). A
# rename in a template is a deletion and an addition to the tool that merges it: what a project
# had adapted in the old place is dropped with the old file, without a conflict and without a
# word. Found on the pilot, which had added one line to a page that moved.
MOVED_FOLDERS = {"playbooks/": ".nstack/playbooks/", "docs/os/": ".nstack/handbook/"}
MOVED_FILES = {
    "docs/project/README.md": ".nstack/handbook/project.md",
    "docs/tooling-profile.md": ".nstack/tooling-profile.md",
    "docs/adr/_TEMPLATE.md": ".nstack/forms/adr.md",
    "docs/pdr/_TEMPLATE.md": ".nstack/forms/pdr.md",
    "docs/project/_CHARTER_TEMPLATE.md": ".nstack/forms/charter.md",
    "docs/project/_DISCOVERY_TEMPLATE.md": ".nstack/forms/discovery.md",
    "docs/project/cycles/_TEMPLATE.md": ".nstack/forms/cycle.md",
    "docs/project/rules/_TEMPLATE.md": ".nstack/forms/rules.md",
}


def _moved(path: str) -> str | None:
    if path in MOVED_FILES:
        return MOVED_FILES[path]
    return next((new + path[len(old):] for old, new in MOVED_FOLDERS.items() if path.startswith(old)), None)


def _carry(root: Path, base: str, previous: str, moved=_moved) -> tuple[list[str], list[str]]:
    """After an update that moved files: each one the project had adapted in its old place is
    merged — the project's change against what the framework wrote there — into its new place.
    Returns what was carried and what conflicted, as "old -> new". Nothing is carried, and the
    older skeleton is not even fetched, when no file of the project sat in an old place.
    `moved` names a file's new place: the framework's moves, or a forge change's (ADR-0010 §3)."""
    import copier

    held = [path for path in _git(root, "ls-tree", "-r", "--name-only", "-z", base).stdout.split("\0")
            if path and moved(path) and (root / moved(path)).is_file() and not (root / path).exists()]
    if not held:
        return [], []
    answers = yaml.safe_load(_git(root, "show", f"{base}:{ANSWERS}").stdout) or {}
    data = {key: value for key, value in answers.items() if not key.startswith("_")}
    carried: list[str] = []
    conflicted: list[str] = []
    with tempfile.TemporaryDirectory() as scratch:
        before = Path(scratch) / "before"  # the skeleton as the project received it last
        copier.run_copy(official(str(answers.get("_src_path"))), before, data=data, vcs_ref=previous,
                        quiet=True, unsafe=False, defaults=True)
        for path in held:
            mine = _git(root, "show", f"{base}:{path}").stdout
            theirs = before / path
            if not theirs.is_file() or theirs.read_text(encoding="utf-8", errors="replace") == mine:
                continue  # never adapted: the new file is already the right one
            own = Path(scratch) / "mine"
            own.write_text(mine, encoding="utf-8")
            new = root / moved(path)
            merged = subprocess.run(["git", "merge-file", "-p", "-L", "the framework's new version",
                                     "-L", "the framework's old version", "-L", "the project's adaptation",
                                     str(new), str(theirs), str(own)], capture_output=True, text=True)
            if merged.returncode < 0 or merged.returncode > 127:
                continue  # the merge itself failed: the new file is left as the framework wrote it
            new.write_text(merged.stdout, encoding="utf-8")
            (conflicted if merged.returncode else carried).append(f"{path} -> {moved(path)}")
    return carried, conflicted


# The contracts module left the skeleton: it is created by the first contract (PDR-0012). A
# project that already holds a contract must keep the module the skeleton gave it — the merge
# would otherwise take its manifest and its owner from under the contracts the project wrote.
CONTRACTS_SCAFFOLD = {"contracts/AGENTS.md", "contracts/MANIFEST.yaml", "contracts/README.md",
                      "contracts/docs/runbook.md", "contracts/tests/.gitkeep", "contracts/.gitkeep"}


def _keep_contracts(root: Path, base: str) -> bool:
    """Restores the contracts module's own files, and its line among the code owners, when the
    project held anything in `contracts/` beyond what the skeleton had put there. True when
    something was restored."""
    held = [path for path in _git(root, "ls-tree", "-r", "--name-only", "-z", base, "--", "contracts").stdout.split("\0") if path]
    if not any(path not in CONTRACTS_SCAFFOLD for path in held):
        return False
    lost = [path for path in held if path in CONTRACTS_SCAFFOLD and not (root / path).exists()]
    for path in lost:
        _git(root, "checkout", base, "--", path)
    owners = ownership(root)  # where the project's forge reads it (ADR-0010)
    before = [line for path in OWNERSHIP for line in _git(root, "show", f"{base}:{path.as_posix()}").stdout.splitlines()
              if line.split()[:1] == ["/contracts/"]]
    if before and owners.is_file():
        content = owners.read_text(encoding="utf-8")
        if not any(line.split()[:1] == ["/contracts/"] for line in content.splitlines()):
            owners.write_text(content.rstrip("\n") + "\n\n# Contracts: the most critical boundary in the "
                              f"system, never orphaned.\n{before[0]}\n", encoding="utf-8")
            return True
    return bool(lost)


OLD_ADDRESS = re.compile(r"(?<![\w./-])(?:" + "|".join(
    [re.escape(path) for path in MOVED_FILES] + [re.escape(folder) + r"[\w./-]*" for folder in MOVED_FOLDERS]) + ")")
LINK = re.compile(r"(\]\()([^)\s#]+)")


def _readdress(root: Path) -> tuple[list[str], list[str]]:
    """What the project wrote about the pages that moved, in files no update touches — its
    front page, its decisions, a module's manifest — is rewritten to their new addresses: a
    path named from the root, and a relative link, resolved from the file that holds it. Only
    an address that was the framework's is changed, and only when its new place exists.
    A module's code is left as written and named (D88): changing it changes that module, and
    the update's pull request would owe what a change of every such module owes.
    Returns the files rewritten, and the files left."""
    from napkinstack.fitness.manifests import find_manifests, is_description

    modules = [manifest.parent.relative_to(root).as_posix() + "/" for manifest in find_manifests(root)]
    rewritten: list[str] = []
    left: list[str] = []
    tracked = [path for path in _git(root, "ls-files", "-z").stdout.split("\0") if path]
    for name in tracked:
        if name.startswith((".nstack/", ".git/")) or name == ANSWERS:
            continue
        file = root / name
        try:
            text = file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        def link(match: re.Match) -> str:
            target = match[2]
            if "://" in target or target.startswith(("/", "mailto:")):
                return match[0]
            old = os.path.normpath(os.path.join(os.path.dirname(name), target)).replace(os.sep, "/")
            new = _moved(old) or (_moved(old + "/") if target.endswith("/") else None)
            if not new or not (root / new).exists():
                return match[0]
            return match[1] + os.path.relpath(new, os.path.dirname(name) or ".").replace(os.sep, "/")

        def address(match: re.Match) -> str:
            new = _moved(match[0])
            return new if new and (root / new).exists() else match[0]

        changed = OLD_ADDRESS.sub(address, LINK.sub(link, text))
        # A link whose text was the old file's bare name — [`_TEMPLATE.md`](./_TEMPLATE.md) —
        # would keep a label naming a file that no longer exists.
        changed = re.sub(r"\[`_TEMPLATE\.md`\]\(([^)\s]*\.nstack/forms/(\w+)\.md)\)", r"[`.nstack/forms/\2.md`](\1)", changed)
        if changed == text:
            continue
        if any(name.startswith(folder) and not is_description(name[len(folder):]) for folder in modules):
            left.append(name)
            continue
        file.write_text(changed, encoding="utf-8")
        rewritten.append(name)
    return rewritten, left


def update(root: Path, ref: str, session: str | None = None) -> int:
    import copier
    from copier.errors import CopierError

    if not (root / ANSWERS).is_file():
        print(f"FAIL [update] {ANSWERS} not found in {root}: this folder is not a project "
              "created by nstack init.\n      Action: run the command at the project root, "
              "or pass --root.")
        return 1
    previous = str(_answers(root).get("_commit"))
    if (refused := _by_hand(root, "update")) is not None:
        return refused
    recorded = str(_answers(root).get("_src_path") or "")
    if previous == ref and official(recorded) == recorded:
        print(f"Already up to date: NapkinStack {ref}.")
        return 0
    branch = f"nstack/update-{ref}"
    if _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0:
        print(f"FAIL [update] Branch {branch} already exists in {root}.\n"
              "      Action: merge it or delete it (git branch -D), then run again.")
        return 1
    from napkinstack import attest

    if (closed := attest.sandboxed(root, "update", "the update", f"nstack update --ref {ref}")) is not None:
        print(closed)
        return 1
    default = _default_branch(root)
    if (held := _held(root, "update", default)) is not None:
        print(held)
        return 1
    # D74: the update branch is created where HEAD stands. From a feature branch it carries that
    # branch's commits, and the pull request that should hold the framework alone does not.
    if (where := _elsewhere(root, default)) is not None:
        print(f"FAIL [update] {where} is checked out, not {default}: the update branch would "
              f"carry its commits.\n      {_start_from(default, 'nstack update')}")
        return 1
    base = _git(root, "rev-parse", "HEAD").stdout.strip()
    try:
        _merge(dst_path=root, vcs_ref=ref, overwrite=True, skip_answered=True, defaults=True,
               conflict="inline", quiet=True, unsafe=False)
        carried, moved_conflicts = _carry(root, base, previous)
        # Only a project that crosses the move: one already in the new layout holds no file
        # in an old place, and its own files are not read.
        crossed = any(_moved(path) for path in _git(root, "ls-tree", "-r", "--name-only", "-z", base).stdout.split("\0") if path)
        # Before the addresses: a contracts module the merge took away is no module, and its
        # contracts would be rewritten as if they were nobody's.
        contracts_kept = _keep_contracts(root, base)
        readdressed, left = _readdress(root) if crossed else ([], [])
    except (CopierError, ValueError, OSError) as exc:
        said = _explain(exc, "update", root, official(str(_answers(root).get("_src_path"))), ref)
        _undo(root, base)
        print(said)
        return 1

    if not _git(root, "status", "--porcelain").stdout.strip():
        print(f"Already up to date: nothing changes between NapkinStack {previous} and {ref}.")
        return 0
    current = str(_answers(root).get("_commit"))
    switch = _git(root, "switch", "--create", branch)
    if switch.returncode:
        print(f"FAIL [update] Branch {branch} could not be created: {switch.stderr.strip()}\n"
              "      Action: the changes stay in the working tree; create the branch "
              "by hand, then commit.")
        return 1
    conflicts = [path for path in _git(root, "diff", "--name-only", "-z", "--diff-filter=U").stdout.split("\0") if path]
    conflicts += [pair.split(" -> ")[1] for pair in moved_conflicts]
    source = str(_answers(root).get("_src_path") or "")
    crossed = changes(_changelog(source, ref) or "", previous)
    notes = f"What {previous} -> {current} changes, engine and project apart: {release_notes(source, previous, current)}"
    # An agent's update carries the kernel's trailer, as every commit it makes (D135).
    message = "\n\n".join([f"NapkinStack {previous} -> {current}",
                           *([f"{CROSSED}\n\n{RESTART[0].upper()}{RESTART[1:]}.", crossed] if crossed else []), notes,
                           *([f"Agent-Session: {session}"] if session else [])])
    if crossed:  # before the result, which stays the last thing said
        print(f"{CROSSED}\n\n{crossed}\n")
    if conflicts:
        print(f"FAIL [update] NapkinStack {previous} -> {current}: conflicts with the project's "
              f"adaptations, marked on branch {branch} in:")
        for path in conflicts:
            print(f"  - {path}")
        print("      Action: in each file, keep the right version between <<<<<<< and >>>>>>>, "
              f"then bash .nstack/install-engine.sh — the engine at {current}, which the rest and the push need —, "
              f"then nstack skills — the skills follow the playbooks —, then {_commit_steps(root, _by_file(root, message))}.\n"
              "      The check-merge-conflict hook and CI reject any remaining marker.")
        print(notes)
        print(after_merge(root, current))  # the update is made once the conflicts are resolved: the same steps
        return 1
    refreshed = _refresh_skills(root)  # in the update's own commit (D252), beside the playbooks it follows
    if (failed := _commit_update(root, message)) is not None:
        print(f"FAIL [update] Update laid on {branch}, but {failed}\n"
              f"      Action: fix it, then {_commit_steps(root, _by_file(root, message))}.")
        print(notes)
        print(before_push(current))
        print(after_merge(root, current))
        return 1

    print(f"Branch {branch}: NapkinStack {previous} -> {current}, merged with the project's "
          "adaptations.")
    if renamed := _renamed(recorded):
        print(renamed)
    if carried:
        print("The framework's files moved, and what the project had adapted in them moved with it:")
        for pair in carried:
            print(f"  - {pair}")
    if contracts_kept:
        print("contracts/ kept: the skeleton no longer creates that module, and this project holds a "
              "contract in it — its manifest, its owner and its pages stay.")
    if readdressed:
        print("The project's own files named pages that moved: old addresses rewritten, to review in the "
              "pull request, in:")
        for name in readdressed:
            print(f"  - {name}")
    if left:
        print("A module's code is its owner's: an old address is left as written, for a pull request of "
              "that module, in:")
        for name in left:
            print(f"  - {name}")
    print(notes)
    if note := _not_yet_published(current):
        print(note)
    if refreshed:
        print(refreshed)
    print(f"\n{before_push(current)}")
    print(next_step(root, branch))
    print(after_merge(root, current))
    return 0


def _normalise_agents(root: Path) -> None:
    """The `agents` answer as `nstack config` would write it, when Copier stored it as typed."""
    from napkinstack import agents

    path = root / ANSWERS
    text = path.read_text(encoding="utf-8")
    said = (yaml.safe_load(text) or {}).get("agents")
    if isinstance(said, str) and said != agents.shown(said):
        lines = [f"agents: {yaml.safe_dump(agents.shown(said)).splitlines()[0]}" if line.startswith("agents:") else line
                 for line in text.splitlines()]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _generate_skills(root: Path) -> tuple[bool, str]:
    """The skills generated from the playbooks, quietly: whether it succeeded, and what the generator
    said that a person must read — its failure, or a folder git ignores."""
    import contextlib
    import io

    from napkinstack import skills

    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = skills.run(root)
    if code:
        return False, said.getvalue()
    lines = said.getvalue().splitlines()
    return True, "\n".join(line for number, line in enumerate(lines)
                           if line.startswith("WARNING:") or (number and lines[number - 1].startswith("WARNING:")))


def _sparse(root: Path) -> bool:
    """An agent's clone: a sparse checkout that leaves the skills out of the working tree (D261)."""
    return _git(root, "config", "--bool", "core.sparseCheckout").stdout.strip() == "true"


def _commit_steps(root: Path, commit: str = "") -> str:
    """The commit a person finishes by hand, as `_commit_update` makes it: in a sparse clone, staged
    with --sparse (said only there: an older git lacks it) and the skills left out again after it."""
    if _sparse(root):
        return f"git add --all --sparse && git commit{commit} && git sparse-checkout reapply"
    return f"git add --all && git commit{commit}"


def _by_file(root: Path, message: str) -> str:
    """The option a person's own commit takes to carry the update's message, kept in git's folder: written by
    hand, it would lose what the update changes. "" when git's folder cannot be written."""
    path = Path(_git(root, "rev-parse", "--path-format=absolute", "--git-path", "nstack-update-message").stdout.strip())
    try:
        path.write_text(message + "\n", encoding="utf-8")
    except OSError:
        return ""
    return f" --file {shlex.quote(str(path))}"


def _commit_update(root: Path, message: str) -> str | None:
    """The one commit of an update, a forge change or a setting; None once made, else what failed. In an
    agent's clone the skills are outside a sparse checkout (D261): `git add --all` skips what was
    regenerated there, so it is staged with --sparse, then left out of the working tree again by
    reapply, as the sandbox needs (#734)."""
    sparse = _sparse(root)
    steps = [("add", "--all", "--sparse") if sparse else ("add", "--all"), ("commit", "--quiet", "--file", "-")]
    for args in steps:
        result = _git(root, *args, stdin=message)  # from a file: many versions crossed would pass an argument's limit
        if result.returncode:
            said = (result.stdout + result.stderr).strip()
            if "--sparse" in args and ("unknown option" in said or "usage:" in said):
                said += "\n      git 2.37 or later stages a sparse checkout's skills: upgrade git first."
            return f"`git {' '.join(args[:2])}` failed:\n      {said}"
    if sparse and (left := _git(root, "sparse-checkout", "reapply")).returncode:
        # Committed, but the skills stay in the working tree: the agent's sandbox would mask them as deleted.
        print(f"WARNING: committed, but `git sparse-checkout reapply` failed: {(left.stdout + left.stderr).strip()}\n"
              "      Action: fix what it says, then git sparse-checkout reapply.")
    return None


def _refresh_skills(root: Path) -> str | None:
    """D220, D252: the skills are generated from the playbooks and committed beside them, so the
    update regenerates them before its commit — a project that never committed them gets them
    there. None where the project declares no skills."""
    from napkinstack import skills

    if not (root / skills.MAPPING).is_file():
        return None
    done, said = _generate_skills(root)
    if done and not said:
        return ("Skills regenerated from the updated playbooks, in the folders the declared agent tools read, in "
                "the update's commit.")
    if done:  # generated, but git ignores a folder: the commit left it out
        return "Skills regenerated from the updated playbooks, but not all in the update's commit:\n" + said
    return ("The skills could not be regenerated from the updated playbooks:\n"
            + "".join(f"  {line}\n" for line in said.splitlines())
            + "      Action: fix what it says, then nstack skills, and commit them.")


def _not_yet_published(ref: str) -> str | None:
    """D201: the project's CI installs a published version from the registry. Updated to one it does
    not list yet — an engine run from its sources is ahead of the release — the pull request's
    checks fail with uv's "No solution found" until it is published. Said only when the registry
    answered: update reads the network already, through Copier."""
    from napkinstack import doctor

    if not doctor.PUBLISHED.fullmatch(ref) or doctor.listed(ref.removeprefix("v")) is not False:
        return None
    return (f"NOTE: {ref} is not on PyPI yet: this project's CI installs its engine from there, and its checks "
            "fail until the release is published.\n"
            f"      Action: open the pull request once {doctor.registry()}/project/napkinstack/"
            f"{ref.removeprefix('v')}/ answers, or run its checks again then.")


def _by_hand(root: Path, command: str, wanted: str | None = None) -> int | None:
    """1, said, when the answers name a forge the files were not written for; else None."""
    written = written_for(root)
    if written is None:
        return None
    print(f"FAIL [{command}] {ANSWERS} says `forge: {forge(root)}`, and the project's files are written for "
          f"{written}: the answer was changed by hand, and Copier would read the old files as {forge(root)}'s.\n"
          f"      Action: put back `forge: {written}` in {ANSWERS}, commit it, then nstack update --forge "
          f"{wanted or forge(root)}, which moves the files and carries the project's lines.")
    return 1


def _contact(root: Path, old: str, new: str, answers: dict, github_repo: str | None) -> bool:
    """The contracts module's contact follows the forge, as `new-contract` writes it (ADR-0010 §2):
    the discussions on GitHub, the module's owner elsewhere. Only the value the engine wrote is
    changed; one the project chose is the project's. True when rewritten."""
    manifest = root / "contracts" / "MANIFEST.yaml"
    if not manifest.is_file():
        return False
    text = manifest.read_text(encoding="utf-8")
    try:
        data = yaml.safe_load(text) or {}
        owner = str((data.get("module") or {}).get("owner") or data.get("owner") or "")
    except (yaml.YAMLError, AttributeError):
        return False
    discussions = f"https://github.com/{answers.get('github_repo')}/discussions"
    before, after = (discussions, f"@{owner}") if old == "github" else (f"@{owner}", f"https://github.com/{github_repo}/discussions")
    if not owner or (old != "github" and new != "github") or f'contact: "{before}"' not in text:
        return False
    manifest.write_text(text.replace(f'contact: "{before}"', f'contact: "{after}"'), encoding="utf-8")
    return True


SEATS = ("SECURITY.md",)  # a seat Copier never rewrites, whose words follow the forge


def _reseat(root: Path, base: str) -> tuple[list[str], list[str]]:
    """After a forge change: each seat in SEATS is merged — the project's text against what the
    framework wrote there for the old forge — into what it writes for the new one, as `_carry`
    merges a moved file. Returns what was rewritten and what conflicted."""
    import copier

    before_answers = yaml.safe_load(_git(root, "show", f"{base}:{ANSWERS}").stdout) or {}
    after_answers = _answers(root)
    rewritten: list[str] = []
    conflicted: list[str] = []
    with tempfile.TemporaryDirectory() as scratch:
        renders = {}
        for name, answers in (("before", before_answers), ("after", after_answers)):
            renders[name] = Path(scratch) / name
            copier.run_copy(official(str(answers.get("_src_path"))), renders[name], vcs_ref=str(answers.get("_commit")),
                            data={key: value for key, value in answers.items() if not key.startswith("_")},
                            quiet=True, unsafe=False, defaults=True, exclude=["*", *(f"!{seat}" for seat in SEATS)])
        for seat in SEATS:
            mine, old, new = root / seat, renders["before"] / seat, renders["after"] / seat
            if not (mine.is_file() and old.is_file() and new.is_file()):
                continue
            if old.read_bytes() == new.read_bytes() or mine.read_bytes() == new.read_bytes():
                continue
            merged = subprocess.run(["git", "merge-file", "-p", "-L", "the framework's text for the new forge",
                                     "-L", "the framework's text for the old forge", "-L", "the project's text",
                                     str(new), str(old), str(mine)], capture_output=True, text=True)
            if merged.returncode < 0 or merged.returncode > 127:
                continue  # the merge itself failed: the project's text is left as it is
            mine.write_text(merged.stdout, encoding="utf-8")
            (conflicted if merged.returncode else rewritten).append(seat)
    return rewritten, conflicted


def change_forge(root: Path, new: str, github_repo: str | None = None, repository: str | None = None,
                 session: str | None = None) -> int:
    """Moves the project to another forge at its own version (ADR-0010 §3): Copier renders the old
    copy with the forge its files were written for and the new one with `new`; the ownership file
    and the pull request form are carried as the framework's moves are. On a branch, for review;
    a conflict is never committed."""
    import copier
    from copier.errors import CopierError

    if not (root / ANSWERS).is_file():
        print(f"FAIL [update] {ANSWERS} not found in {root}: this folder is not a project "
              "created by nstack init.\n      Action: run the command at the project root, "
              "or pass --root.")
        return 1
    if (refused := _by_hand(root, "update", new)) is not None:
        return refused
    old, answers = forge(root), _answers(root)
    data: dict[str, str] = {"forge": new}
    if new == "github":
        if repository:
            print("FAIL [update] --repository names a repository at another forge, and the forge asked is "
                  "github.\n      Action: give --github-repo <owner/name> instead.")
            return 1
        github_repo = github_repo or answers.get("github_repo")
        if not github_repo:
            print("FAIL [update] On GitHub the project needs its repository.\n      Action: give "
                  "--github-repo <owner/name>.")
            return 1
        data["github_repo"] = str(github_repo)
    elif github_repo:
        print(f"FAIL [update] github_repo is GitHub's answer, and the forge asked is {new}.\n      Action: "
              + ("leave it out." if new == "none" else "give its repository at that forge with --repository."))
        return 1
    elif new == "none":
        if repository:
            print("FAIL [update] --repository names a repository at a forge, and the forge asked is none.\n"
                  "      Action: leave it out: with no forge there is no repository but this folder.")
            return 1
    else:
        repository = repository or answers.get("repository")
        if not repository:
            print(f"FAIL [update] On {new} the project needs its repository's path.\n      Action: give "
                  "--repository <group/name> or <group/subgroup/name>.")
            return 1
        data["repository"] = str(repository)
    if new == old and all(answers.get(key) == value for key, value in data.items()):
        print(f"The project is already on forge {new}: nothing to change.")
        return 0
    # No CI is shipped off GitHub: a project whose checks were the forge's would have none run.
    settled = new != "github" and answers.get("checks") == "forge"
    if settled:
        data["checks"] = "attested"
    branch = f"nstack/forge-{new}"
    if _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0:
        print(f"FAIL [update] Branch {branch} already exists in {root}.\n"
              "      Action: merge it or delete it (git branch -D), then run again.")
        return 1
    from napkinstack import attest

    asked = " ".join([f"nstack update --forge {new}"] + [f"--{key.replace('_', '-')} {data[key]}"
                                                         for key in ("github_repo", "repository") if key in data])
    if (closed := attest.sandboxed(root, "update", "the change of forge", asked)) is not None:
        print(closed)
        return 1
    default = _default_branch(root)
    if (held := _held(root, "update", default)) is not None:
        print(held)
        return 1
    if (where := _elsewhere(root, default)) is not None:
        print(f"FAIL [update] {where} is checked out, not {default}: the "
              f"change's branch would carry its commits.\n      {_start_from(default, 'nstack update --forge')}")
        return 1
    version = str(answers.get("_commit"))
    base = _git(root, "rev-parse", "HEAD").stdout.strip()
    moves = {FORMS[old]: FORMS[new], ownership(root).relative_to(root).as_posix():
             (OWNERSHIP[0] if new == "github" else OWNERSHIP[1]).as_posix()}
    moves = {before: after for before, after in moves.items() if before != after}
    try:
        _merge(dst_path=root, vcs_ref=version, data=data, overwrite=True, skip_answered=True, defaults=True,
                          conflict="inline", quiet=True, unsafe=False)
        if _answers(root).get("forge") != new:
            # A version from before the question renders the answer away: nothing would move, and the
            # branch would say otherwise. The tree was clean — Copier refuses one that is not.
            _git(root, "reset", "--quiet", "--hard", base)
            _git(root, "clean", "-fdq")
            print(f"FAIL [update] NapkinStack {version} does not know the forge question: a change of forge "
                  "needs a version that writes each forge's files.\n      Action: nstack update to the "
                  "latest version first, merge it, then run this again.")
            return 1
        carried, moved_conflicts = _carry(root, base, version, moved=moves.get)
        reseated, seat_conflicts = _reseat(root, base)
        contact = _contact(root, old, new, answers, data.get("github_repo"))
    except (CopierError, ValueError, OSError) as exc:
        said = _explain(exc, "update", root, official(str(answers.get("_src_path"))), version)
        _undo(root, base)
        print(said)
        return 1
    switch = _git(root, "switch", "--create", branch)
    if switch.returncode:
        print(f"FAIL [update] Branch {branch} could not be created: {switch.stderr.strip()}\n"
              "      Action: the changes stay in the working tree; create the branch by hand, then commit.")
        return 1
    conflicts = [path for path in _git(root, "diff", "--name-only", "-z", "--diff-filter=U").stdout.split("\0") if path]
    marked = [path for path in _git(root, "grep", "-l", "-z", "--untracked", "-e", "^<<<<<<< ").stdout.split("\0") if path]
    conflicts = sorted(set(conflicts) | set(marked) | set(seat_conflicts)
                       | {pair.split(" -> ")[1] for pair in moved_conflicts})
    if conflicts:
        print(f"FAIL [update] forge {old} -> {new} laid on {branch}, with conflicts — the project had changed "
              "these files where the forge's version differs; <<<<<<< marks each one:")
        for path in conflicts:
            print(f"  - {path}")
        print("      Action: in each file, keep the right version between <<<<<<< and >>>>>>>, then "
              f"{_commit_steps(root)}.\n      The check-merge-conflict hook and CI reject any remaining marker.")
        return 1
    message = f"NapkinStack: forge {old} -> {new}" + (f"\n\nAgent-Session: {session}" if session else "")
    if (failed := _commit_update(root, message)) is not None:
        print(f"FAIL [update] The change laid on {branch}, but {failed}\n"
              f"      Action: fix it, then {_commit_steps(root)}.")
        return 1
    print(f"Branch {branch}: forge {old} -> {new}, at NapkinStack {version}.")
    if renamed := _renamed(str(answers.get("_src_path") or "")):
        print(renamed)
    if carried:
        print("What the project had written in the files that moved moved with them:")
        for pair in carried:
            print(f"  - {pair}")
    for seat in reseated:
        print(f"{seat}: the framework's text follows the forge, the project's own lines kept — to review in "
              "the pull request.")
    if contact:
        print("contracts/MANIFEST.yaml: the contact follows the forge — "
              + ("the module's owner." if new != "github" else "the project's discussions on GitHub."))
    if settled:
        print("checks: attested — no CI is shipped off GitHub; each change's checks are run and recorded by "
              "nstack attest. The decider's answer: nstack config checks changes it, in a pull request.")
    elif new == "github" and _answers(root).get("checks") == "attested":
        print("checks: attested, kept — the decider's answer. GitHub's CI judges once it is `checks: forge`: "
              "nstack config checks forge, in a pull request.")
    print(f"\n{next_step(root, branch)}")
    return 0


def change_answer(root: Path, name: str, wanted: object, was: str, session: str | None = None) -> int:
    """Changes one of the decider's settings at the project's own version (#529): Copier renders the
    project again with the new answer, so the files written from it follow and the project's own
    lines are kept. On a branch, for a pull request a human approves; a conflict is never committed."""
    from copier.errors import CopierError

    if (refused := _by_hand(root, "config")) is not None:
        return refused
    shown = str(wanted).lower() if isinstance(wanted, bool) else str(wanted)
    branch = f"nstack/config-{name.replace('_', '-')}"
    if _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0:
        print(f"FAIL [config] Branch {branch} already exists in {root}.\n"
              "      Action: merge it or delete it (git branch -D), then run again.")
        return 1
    from napkinstack import attest

    if (closed := attest.sandboxed(root, "config", "the change of setting", f"nstack config {name} {shown}")) is not None:
        print(closed)
        return 1
    default = _default_branch(root)
    if (held := _held(root, "config", default)) is not None:
        print(held)
        return 1
    if (where := _elsewhere(root, default)) is not None:
        print(f"FAIL [config] {where} is checked out, not {default}: the change's branch would carry its "
              f"commits.\n      {_start_from(default, 'nstack config')}")
        return 1
    answers = _answers(root)
    version = str(answers.get("_commit"))
    base = _git(root, "rev-parse", "HEAD").stdout.strip()
    clean = not _git(root, "status", "--porcelain").stdout.strip()
    try:
        _merge(dst_path=root, vcs_ref=version, data={name: wanted}, overwrite=True, skip_answered=True,
               defaults=True, conflict="inline", quiet=True, unsafe=False)
    except (CopierError, ValueError, OSError) as exc:
        if clean:  # what Copier wrote before it stopped is undone; a tree it found dirty is left as it was
            _git(root, "reset", "--quiet", "--hard", base)
            _git(root, "clean", "-fdq")
        said = _explain(exc, "config", root, official(str(answers.get("_src_path"))), version)
        refused = str(exc).strip().removeprefix("Validation error for question '").partition("'")[0]
        if str(exc).strip().startswith("Validation error for question '") and refused != name:
            said = (said.partition("\n")[0] + f"\n      The answer refused is {refused}, already in {ANSWERS}, "
                    f"not {name}.\n      Action: nstack config {refused} <a valid value> first, merged, then "
                    "run this again.")
        print(said)
        return 1
    if _answers(root).get(name) != wanted:
        # A version from before the question renders the answer away: the branch would say otherwise.
        _git(root, "reset", "--quiet", "--hard", base)
        _git(root, "clean", "-fdq")
        print(f"FAIL [config] NapkinStack {version} does not know the setting {name}: it needs a version "
              "that asks it.\n      Action: nstack update to the latest version first, merge it, then run "
              "this again.")
        return 1
    switch = _git(root, "switch", "--create", branch)
    if switch.returncode:
        print(f"FAIL [config] Branch {branch} could not be created: {switch.stderr.strip()}\n"
              "      Action: the change stays in the working tree; create the branch by hand, then commit.")
        return 1
    conflicts = [path for path in _git(root, "diff", "--name-only", "-z", "--diff-filter=U").stdout.split("\0") if path]
    marked = [path for path in _git(root, "grep", "-l", "-z", "--untracked", "-e", "^<<<<<<< ").stdout.split("\0") if path]
    if conflicts := sorted(set(conflicts) | set(marked)):
        print(f"FAIL [config] {name} {was} -> {shown} laid on {branch}, with conflicts — the project had "
              "changed these files where the setting writes them; <<<<<<< marks each one:")
        for path in conflicts:
            print(f"  - {path}")
        trailer = f' --trailer "Agent-Session: {session}"' if session else ""
        commit = f" -m 'NapkinStack: {name} {was} -> {shown}'{trailer}"
        print("      Action: in each file, keep the right version between <<<<<<< and >>>>>>>, then "
              f"{_commit_steps(root, commit)}.")
        return 1
    if name == "agents" and (root / ".nstack" / "skills.yaml").is_file():
        # The skills follow the declared tools (ADR-0014), in the same commit: S3 reads the same answer.
        done, said = _generate_skills(root)
        if not done or said:
            print(f"WARNING: the skills could not all be written for the new answer:\n{said}"
                  "      Action: fix what it says, then nstack skills, and commit them on this branch.")
    changed = [path for path in _git(root, "status", "--porcelain").stdout.splitlines() if path]
    message = f"NapkinStack: {name} {was} -> {shown}" + (f"\n\nAgent-Session: {session}" if session else "")
    if (failed := _commit_update(root, message)) is not None:
        print(f"FAIL [config] The change laid on {branch}, but {failed}\n"
              f"      Action: fix it, then {_commit_steps(root)}.")
        return 1
    print(f"Branch {branch}: {name} {was} -> {shown}, at NapkinStack {version} — "
          f"{len(changed)} file(s), the answers file among them. The decider's word: a pull request a human "
          "approves.")
    if renamed := _renamed(str(answers.get("_src_path") or "")):
        print(renamed)
    print(f"\n{next_step(root, branch)}")
    return 0


def before_push(current: str) -> str:
    """The engine of the workstation that pushes the update, due before the merge, not after it (D427): an update
    may be laid by another engine than the one installed (`uvx`, a newer tag), which attest would record and
    pre-push refuse."""
    return (f"Before nstack attest or the push, on this workstation: bash .nstack/install-engine.sh — the engine at "
            f"{current}, unless it is the one installed: a record names the engine that judged, and pre-push "
            "refuses an older version.")


CROSSED = "What this update changes in the project, and what it leaves to do, the oldest version first:"
RESTART = ("each agent session already open keeps the rules it read when it opened: it stops at its next work boundary, "
           "and a new session takes over (.nstack/playbooks/pause-and-resume.md)")


def after_merge(root: Path, current: str) -> str:
    """What an update leaves to people once it is merged (D307, #574): each other workstation's engine, which
    pre-push refuses behind the version the project records, and — on GitHub — the settings a version
    may add (a label, a rule), which only the person's own credential makes (ADR-0004) — and to the sessions
    already open, which hold the former rules (D461). Said by the command that makes them due, every time,
    never done by it."""
    steps = [f"on each other workstation, bash .nstack/install-engine.sh — the engine at {current}, which the project "
             "now records: pre-push refuses one behind it"]
    if forge(root) == "github":
        steps.append(f"on the forge, nstack settings — it prints what the repository lacks for {current} (a "
                     "label, a rule); nstack settings --apply makes it, under your own credential")
    steps.append(RESTART)
    return "After the merge: " + "; ".join(steps) + "."


def next_step(root: Path, branch: str) -> str:
    """Who checks the update's branch: the forge's CI on GitHub with `checks: forge`; elsewhere a
    record made on this workstation (ADR-0010 §9)."""
    if forge(root) == "github" and answer(root, "checks") != "attested":
        return f"Next step: git push -u origin {branch}, then open the PR; CI validates it."
    if forge(root) == "none":
        return f"Next step: on {branch}, run nstack attest, then merge it as the project merges its changes."
    return f"Next step: on {branch}, run nstack attest, then git push -u origin {branch} and open the pull request."
