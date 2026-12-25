"""An agent's identity in one command (PDR-0022 §8, ADR-0004).

`nstack agent add <name>`, run by a person in their own terminal, beside their browser:

1. creates the agent's GitHub App from a manifest — the forge asks the person for one click;
2. keeps the App's key in a folder of the agent's own, outside any repository;
3. sends the person to the App's installation page — their second click, on this repository;
4. clones the repository beside the project, configured to act as the App and as nothing else.

Then `nstack agent run <name> -- <the agent's command>` starts the agent in that clone, with none
of the person's credentials in its environment. Git and gh get the App's tokens, minted per call
for the repositories the App is installed on — the project's alone, as `add` installs it — or for
those a run names with `--repo`, valid one hour, never written to disk.

What it cannot do: keep an agent that wants them away from the person's files. Removing the
credentials from its environment is not a sandbox (ADR-0004: a sandbox, a container or a
dedicated system user).
"""

from __future__ import annotations

import html
import io
import http.server
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

import yaml

from napkinstack import __version__

POLL = 3.0  # seconds between two reads of the installation
NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,24}$")
PERMISSIONS = {"contents": "write", "pull_requests": "write", "issues": "write",
               "actions": "read", "checks": "read", "metadata": "read",
               "statuses": "write"}  # `nstack / local checks`, posted with the record (D221)
# What would let the agent's environment act as the person: their tokens, their SSH agent and
# commands, git configuration their shell injects, and the variables that point gh at another host.
PERSONAL = ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN", "GH_HOST",
            "SSH_AUTH_SOCK", "GIT_ASKPASS", "SSH_ASKPASS", "GIT_SSH", "GIT_SSH_COMMAND", "GIT_PROXY_COMMAND",
            "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT",  # without the count, git reads no GIT_CONFIG_KEY_n
            # who the person commits as: they override every configuration (#456)
            "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL", "EMAIL")
REFUSED_AUTH = {"login", "logout", "refresh", "setup-git", "switch"}  # what would keep or change a login
PERSON_GESTURES = ("merge", "review")  # `gh pr <verb>`: a person's by the method, said when made as the App (#724)
CI_LOGS = "results-receiver.actions.githubusercontent.com"  # where github.com serves a run's logs
# The repositories a run narrows its tokens to, beside the agent's own (`nstack agent run --repo`):
# read by every mint of the run — git's helper and the gh shim inherit it. A guard against a
# mistake, not a boundary: the installation is the boundary, the person chooses it on the forge.
REPOS = "NSTACK_AGENT_REPOS"
# What `nstack agent run` sets beside its shim on PATH (`_environment`). SESSION makes nstack and gh act
# as the agent: outside_session() takes it back for a suite that must not run as the session it is
# started in (#741). GIT_KEPT is git's configuration without the person's: kept, so no test commits
# under the person's own identity or signing setup.
SESSION = ("NSTACK_AGENT", REPOS, "GH_CONFIG_DIR")
GIT_KEPT = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM")


def _api() -> str:
    return (os.environ.get("GITHUB_API_URL") or "https://api.github.com").rstrip("/")


def _web() -> str:
    return (os.environ.get("GITHUB_SERVER_URL") or "https://github.com").rstrip("/")


def remote(repo: str) -> str:
    """Where the agent's clone is made from: HTTPS, where git asks the credential helper. The user
    is named in the address, so that git never takes one from the person's ~/.netrc."""
    web = urllib.parse.urlsplit(_web())
    return f"{web.scheme}://x-access-token@{web.netloc}{web.path}/{repo}.git"


def home() -> Path:
    """The agents' folders: the user's configuration, never a repository."""
    if given := os.environ.get("NSTACK_AGENTS_HOME"):
        return Path(given)
    if os.name == "nt" and os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"]) / "nstack" / "agents"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "nstack" / "agents"


def _say(message: str, out=None) -> None:
    print(message, file=out or sys.stdout, flush=True)


def _call(method: str, path: str, token: str | None = None, body: dict | None = None) -> tuple[int, object]:
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": f"nstack/{__version__}"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(f"{_api()}{path}", data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, None
    except (OSError, ValueError):
        return 0, None


def _app_token(app: dict) -> str:
    """The App's own token, a JWT signed with its key: it reads the App's installations, nothing else."""
    import jwt

    now = int(time.time())
    key = (home() / app["name"] / "key.pem").read_text(encoding="utf-8")
    return jwt.encode({"iat": now - 60, "exp": now + 540, "iss": str(app["id"])}, key, algorithm="RS256")


def _signs(app: dict, out=None) -> bool:
    """Whether this session can sign with the App's key; if not, says it. A sandbox shows a denied file as
    missing, empty or refused (D406). An App that exists gets no new key from `nstack agent add`."""
    import jwt

    try:
        _app_token(app)
    except (OSError, ValueError, TypeError, AttributeError, jwt.PyJWTError):  # the last three: no plain private key
        _say(f"FAIL [agent] the key of {app['name']} cannot be used here: {home() / app['name'] / 'key.pem'}\n"
             "      Action: from another agent's session this is meant, its settings deny it: a person runs the command "
             "in a terminal of their own. There too? The file is refused, missing or damaged: give it back to your "
             f"user (mode 600), or, on {_web()}/apps/{app['slug']}, App settings, Generate a private key, and save it "
             "there.", out)
        return False
    return True


def _load(name: str) -> dict | None:
    path = home() / name / "app.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _save(app: dict) -> None:
    (home() / app["name"] / "app.json").write_text(json.dumps(app, indent=2) + "\n", encoding="utf-8")


def _installation(app: dict) -> tuple[int, int | None]:
    status, data = _call("GET", f"/repos/{app['repo']}/installation", _app_token(app))
    return status, (data or {}).get("id") if status == 200 and isinstance(data, dict) else None


def _unanswered(app: dict, status: int, out=None, then: str = "try again in a moment") -> bool:
    """Whether the forge failed to answer — network, server, or too many requests (429) — and says it: that
    tells nothing of the App or its repository, so no advice on either (D416, #800)."""
    if 0 < status < 500 and status != 429:
        return False
    _say(f"FAIL [agent] the forge gave no answer{f' but HTTP {status}' if status else ''} at {_api()}, asked about "
         f"{app['slug']} on {app['repo']}.\n"
         f"      Action: {then}. If it lasts, check this machine's network, its proxy or the "
         "sandbox it runs in, then the forge's status page.", out)
    return True


def _narrowed() -> list[str] | None:
    """The repositories this run narrows its tokens to, beside the agent's own; None: not narrowed."""
    said = os.environ.get(REPOS)
    return None if said is None else [one for one in said.split(",") if one]


def mint(name: str, out=None, preflight: bool = False) -> str | None:
    """A token of the App's installation, valid one hour: for every repository the installation
    reaches, or, in a run that names some (`--repo`), for the agent's and those alone. Checked before
    a run starts (`preflight`), an unreachable forge is said and gives "", not a failure."""
    app = _load(name)
    if app is None:
        _say(f"FAIL [agent] no agent named {name} on this workstation.\n"
             f"      Action: a person runs nstack agent add {name} at the project's root.", out)
        return None
    if not _signs(app, out):
        return None
    if not app.get("installation"):
        status, installation = _installation(app)
        if preflight and status == 0:  # offline: the run starts, as it did before the check existed
            _say("  - not checked: the forge is unreachable — the agent's tokens are minted when it reaches it.", sys.stderr)
            return ""
        if not installation:
            if _unanswered(app, status, out):
                return None
            _say(f"FAIL [agent] the App {app['slug']} is not installed on {app['repo']} (HTTP {status}).\n"
                 f"      Action: a person runs nstack agent add {name} again, and installs it.", out)
            return None
        app["installation"] = installation
        _save(app)
    narrowed = _narrowed()
    status, token = _scoped(app, narrowed)
    if not token and narrowed is not None and status in (404, 422) and (moved := _renamed(app)):
        status, token = _scoped({**app, "repo": moved}, narrowed)
        if token:  # stored only once the forge mints for it: never a name the installation does not hold
            stale = app.get("clone") and _project(Path(app["clone"])) == app["repo"]
            answered = app.get("clone") and (Path(app["clone"]) / ".copier-answers.yml").is_file()
            _say(f"  - agent: {app['repo']} is now {moved} on the forge, renamed: followed, and written in "
                 f"{home() / name / 'app.json'}."
                 + ("" if not stale else
                    f" The project's answers still name {app['repo']} (github_repo in .copier-answers.yml): "
                    f"until a pull request renames it, nstack agent status does not list this agent." if answered else
                    f" The clone's origin still names {app['repo']}: until git remote set-url origin names the new "
                    f"one, nstack agent status does not list this agent."),
                 out)
            app["repo"] = moved
            _save(app)
    if not token and preflight and status == 0:
        _say("  - not checked: the forge is unreachable — the agent's tokens are minted when it reaches it.", sys.stderr)
        return ""
    if not token:
        if _unanswered(app, status, out):
            return None
        origin = ""
        if app.get("clone"):
            try:
                origin = subprocess.run(["git", "-C", str(app["clone"]), "remote", "get-url", "origin"],
                                        capture_output=True, text=True).stdout.strip()
            except OSError:
                pass
        _say(f"FAIL [agent] the forge minted no token for {app['slug']} on {app['repo']} (HTTP {status}).\n"
             + (f"      This clone's origin is {origin}: a repository moved to another owner, or renamed where "
                f"the forge redirects nothing, takes an agent of its own — a person runs nstack agent add "
                f"{name}-<repository> from it.\n" if origin else "")
             + (f"      This run narrows its tokens to {', '.join(_owned(app, _others(app, narrowed)))} beside {app['repo']} "
                f"(--repo): each must be a repository the App is installed on.\n"
                f"      Action: install the App on it ({_web()}/apps/{app['slug']}/installations/new), "
                f"or leave it out of --repo.\n" if narrowed and _others(app, narrowed) else "")
             + f"      Action: check the App is still installed on {app['repo']}: nstack agent add {name} says so.",
             out)
        return None
    return token


def _others(app: dict, names: list[str]) -> list[str]:
    """The names a run narrows to, the agent's own repository left out."""
    own = app["repo"].split("/", 1)[1].lower()
    return [one for one in names if one.lower() != own]


def _owned(app: dict, names: list[str]) -> list[str]:
    """Each name as owner/name, the agent's owner's."""
    owner = app["repo"].split("/", 1)[0]
    return [f"{owner}/{one}" for one in names]


def _scoped(app: dict, narrowed: list[str] | None = None) -> tuple[int, str | None]:
    """(status, token) of the installation: every repository it reaches, or, narrowed, the agent's
    repository, named as stored, and those named."""
    own = app["repo"].split("/", 1)[1]
    body = {} if narrowed is None else {"repositories": [own, *(one for one in narrowed if one.lower() != own.lower())]}
    status, data = _call("POST", f"/app/installations/{app['installation']}/access_tokens", _app_token(app), body)
    return status, str(data["token"]) if status == 201 and isinstance(data, dict) and data.get("token") else None


def _renamed(app: dict) -> str | None:
    """The repository's full name now, when the forge redirects the stored one to another of the same
    owner (#559): the token request takes names and refuses a renamed one, the repository endpoint
    follows the rename. Read with a token of the installation used for that read alone, then revoked."""
    status, data = _call("POST", f"/app/installations/{app['installation']}/access_tokens", _app_token(app),
                         {"permissions": {"metadata": "read"}})  # reads the repository's name, nothing more
    if status != 201 or not isinstance(data, dict) or not data.get("token"):
        return None
    status, found = _call("GET", f"/repos/{app['repo']}", str(data["token"]))
    _call("DELETE", "/installation/token", str(data["token"]))  # revoked: it served that read alone
    name = found.get("full_name") if status == 200 and isinstance(found, dict) else None
    owner = app["repo"].split("/", 1)[0].lower()
    # a transfer to another owner is another installation: nstack agent add, not followed here
    return name if isinstance(name, str) and name.lower() != app["repo"].lower() \
        and name.split("/", 1)[0].lower() == owner and "/" in name else None


def credential(name: str, action: str) -> int:
    """git's credential helper: the App's token for the forge's host, nothing for any other."""
    if action != "get":
        return 0
    asked = dict(line.split("=", 1) for line in sys.stdin.read().splitlines() if "=" in line)
    if asked.get("host") != urllib.parse.urlsplit(_web()).netloc:
        return 0
    token = mint(name, out=sys.stderr)
    if token is None:
        return 1
    print(f"username=x-access-token\npassword={token}", flush=True)
    return 0


def token(name: str) -> int:
    """Prints a token, for a tool that takes one from its environment."""
    minted = mint(name, out=sys.stderr)
    if minted is None:
        return 1
    print(minted)
    return 0


def _engine() -> str:
    """How git and the shim call this engine back: the interpreter running it, by its absolute
    path — never the `nstack` the PATH finds, which may be another version."""
    return f'"{Path(sys.executable).as_posix()}" -m napkinstack'


def _disposable(executable: str | None = None) -> str | None:
    """Why the interpreter running this engine will not outlive the command, or None (#739). uvx
    keeps its environment in uv's cache, which `uv cache clean` or `prune` removes, and `--no-cache`
    removes at exit; pipx run keeps its own for 14 days."""
    path = Path(executable or sys.executable)
    parts = path.parts
    if any(re.fullmatch(r"(archive|builds)-v\d+", part) for part in parts):
        return "uvx (uv's cache)"
    caches = {".cache", "cache", "caches"}  # Linux, Windows' pipx\Cache, macOS' Library/Caches/pipx
    pairs = {frozenset((one.casefold(), two.casefold())) for one, two in zip(parts, parts[1:])}
    # pipx writes pipx_expiry at the root of every environment it runs, wherever PIPX_HOME puts it
    if any(pair <= {"pipx", *caches} and "pipx" in pair and len(pair) == 2 for pair in pairs) \
            or (path.parent.parent / "pipx_expiry").is_file():
        return "pipx run (pipx's cache)"
    return None


REPAIR = (f'uv tool install "napkinstack=={__version__}" --with-executables-from pre-commit, '
          "then nstack agent add {name}")  # the hooks fall back to the pre-commit installed beside the engine


def _runs(python: str) -> bool:
    """The interpreter a shim, a helper or a hook calls exists and may run: what the shim tests."""
    return Path(python).is_file() and os.access(python, os.X_OK)


def _cmd_echo(text: str) -> str:
    """Text an `echo` inside a .cmd block prints as it is: cmd ends a block at `)` and a command at `&`."""
    text = text.replace("^", "^^").replace("%", "%%")
    return re.sub(r"([&|<>()])", r"^\1", text)


def _gone(name: str, python: str) -> str:
    """What the shim and the helper say when the interpreter they call is gone: one line, no parentheses
    (a Windows .cmd block would end at one)."""
    return (f"nstack: agent {name}'s engine is gone, {python} no longer exists or cannot run. Action: a person "
            f"runs {REPAIR.format(name=name)} - the App is kept.")


def _helper(name: str) -> str:
    """git's credential helper for the agent: the engine's, or one line naming the repair when its
    interpreter is gone (#739) — never a shell error naming a temporary path."""
    import shlex

    python = Path(sys.executable).as_posix()
    return (f'!f() {{ test -x "{python}" || {{ echo {shlex.quote(_gone(name, python))} >&2; exit 1; }}; '
            f'{_engine()} agent credential {name} "$@"; }}; f')


def _netrc() -> str | None:
    """A ~/.netrc entry git would hand the forge in the agent's clone: libcurl reads it whatever
    git's configuration, and some versions send its password under the address's own user. None
    when there is none; else what to say."""
    host = urllib.parse.urlsplit(_web()).hostname or ""
    paths = [Path(os.environ["NETRC"])] if os.environ.get("NETRC") else []
    paths += [Path.home() / ".netrc", Path.home() / "_netrc"]
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if re.search(rf"(^|\s)(machine\s+{re.escape(host)}|default)(\s|$)", text):
            return (f"FAIL [agent] {path} holds a login for {host}: git hands it to the forge in the agent's "
                    "clone, before the App's token and whatever the clone's configuration — the agent would "
                    "act as you.\n"
                    f"      Action: remove that entry from {path.name} (a credential helper of yours can replace "
                    "it), or run the agent in a sandbox with a home of its own.")
    return None


def _environment(name: str, repos: list[str] | None = None) -> dict[str, str]:
    """The agent's environment: none of the person's credentials, git without their configuration,
    gh with a folder of its own and a token minted per call — narrowed to `repos` when named."""
    folder = home() / name
    env = {key: value for key, value in os.environ.items() if key not in PERSONAL and key != REPOS}
    if repos is not None:
        env[REPOS] = ",".join(repos)
    env.update({"GIT_CONFIG_GLOBAL": str(folder / "gitconfig"), "GIT_CONFIG_NOSYSTEM": "1",
                "GH_CONFIG_DIR": str(folder / "gh"), "NSTACK_AGENT": name,
                "PATH": str(folder / "bin") + os.pathsep + env.get("PATH", "")})
    return env


def outside_session(environ: dict[str, str] | os._Environ) -> dict[str, str]:
    """`environ` without the agent session it comes from: what makes nstack and gh act as the agent
    taken back, its shim off PATH. Git's configuration stays the agent's, and the person's credentials
    the session removed stay removed. Outside a session,
    `environ` unchanged. The framework's test suite runs inside its maintaining agent's session and
    must see what it sees anywhere else (#741)."""
    name = environ.get("NSTACK_AGENT")
    if not name:
        return dict(environ)
    given = environ.get("NSTACK_AGENTS_HOME")  # the session's own folders, whatever this process reads
    shim = (Path(given) if given else home()) / name / "bin"
    env = {key: value for key, value in environ.items() if key not in SESSION}
    env["PATH"] = os.pathsep.join(entry for entry in environ.get("PATH", "").split(os.pathsep)
                                  if entry and Path(entry) != shim)
    return env


def outside_session_shell(environ: dict[str, str] | os._Environ) -> str:
    """outside_session() as a POSIX shell's lines, for a script to eval; empty outside a session.
    POSIX only: under Git Bash on Windows, Python's PATH is in Windows form."""
    if not environ.get("NSTACK_AGENT"):
        return ""
    import shlex

    return (f"unset {' '.join(SESSION)}\n"
            f"export PATH={shlex.quote(outside_session(environ)['PATH'])}")


def _shim(name: str) -> bool:
    """gh, as the App: a token minted per call, `gh auth` refused so no login is ever kept."""
    folder = home() / name
    real = shutil.which("gh", path=os.pathsep.join(p for p in os.environ.get("PATH", "").split(os.pathsep)
                                                    if Path(p) != folder / "bin"))
    if not real:
        return False
    (folder / "bin").mkdir(exist_ok=True)
    engine = _engine()
    # #724: a person's `!` in the agent's session runs here too — a gesture the method gives a person
    # says whose App the forge records it as; never refused, an agent may merge where the project says so.
    said = (f"gh: this {{}} is recorded at the forge as agent {name}'s App, not a person's; "
            "a person's own gesture is made in their own terminal, outside the agent's session")
    if os.name == "nt":
        refuse = "".join(f'if "%1"=="auth" if "%2"=="{verb}" (echo gh: auth {verb} refused, this agent\'s token '
                         "is minted per call 1>&2 & exit /b 2)\r\n" for verb in sorted(REFUSED_AUTH))
        refuse += "".join(f'if "%1"=="pr" if "%2"=="{verb}" echo {said.format(verb)} 1>&2\r\n'
                          for verb in PERSON_GESTURES)
        (folder / "bin" / "gh.cmd").write_text(
            "@echo off\r\nsetlocal\r\n"
            + f'if not exist "{sys.executable}" (echo {_cmd_echo(_gone(name, sys.executable))} 1>&2 & exit /b 1)\r\n' + refuse
            + f"for /f \"delims=\" %%t in ('{engine} agent token {name}') do set GH_TOKEN=%%t\r\n"
            f'set GITHUB_TOKEN=\r\nset GH_CONFIG_DIR={folder / "gh"}\r\n"{real}" %*\r\n', encoding="utf-8")
        return True
    import shlex

    shim = folder / "bin" / "gh"
    python = Path(sys.executable).as_posix()
    shim.write_text(
        "#!/bin/sh\n"
        f"# gh as the App of agent {name}: a token minted per call, never kept (nstack agent).\n"
        f"if [ ! -x {shlex.quote(python)} ]; then echo {shlex.quote(_gone(name, python))} >&2; exit 1; fi\n"
        f'if [ "$1" = auth ]; then case "$2" in {"|".join(sorted(REFUSED_AUTH))})\n'
        '  echo "gh: auth $2 refused - this agent\'s token is minted per call" >&2; exit 2;; esac; fi\n'
        f'if [ "$1" = pr ]; then case "$2" in {"|".join(PERSON_GESTURES)})\n'
        f'  echo "{said.format("$2")}" >&2;; esac; fi\n'
        f"GH_TOKEN=\"$({engine} agent token {name})\" || exit 1\n"
        "unset GITHUB_TOKEN GH_ENTERPRISE_TOKEN GITHUB_ENTERPRISE_TOKEN GH_HOST\n"
        f"GH_CONFIG_DIR={shlex.quote(str(folder / 'gh'))}\nexport GH_TOKEN GH_CONFIG_DIR\n"
        f"exec {shlex.quote(real)} \"$@\"\n", encoding="utf-8")
    shim.chmod(0o755)
    return True


def _create(owner: str, personal: bool, manifest: dict, browser, wait: float) -> tuple[dict | None, str]:
    """The manifest flow: a page on this machine posts the manifest to the forge, the person
    clicks, the forge comes back with a code this engine exchanges for the App and its key."""
    state = secrets.token_urlsafe(24)
    target = f"{_web()}/settings/apps/new" if personal else f"{_web()}/organizations/{owner}/settings/apps/new"
    result: dict = {}
    ignored: list[str] = []

    class Page(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _reply(self, status: int, text: str) -> None:
            body = text.encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.headers.get("Host") != f"127.0.0.1:{port}":  # a page of another site, by DNS rebinding
                return self._reply(400, "Refused")
            url = urllib.parse.urlsplit(self.path)
            if url.path == "/":
                return self._reply(200, (
                    "<!DOCTYPE html><html><body>"
                    f'<form method="post" action="{html.escape(target + "?state=" + state)}">'
                    f'<input type="hidden" name="manifest" value="{html.escape(json.dumps(manifest))}">'
                    "<p>nstack: creating your agent's GitHub App.</p>"
                    '<button type="submit">Continue to GitHub</button></form>'
                    "<script>document.forms[0].submit()</script></body></html>"))
            if url.path != "/created":
                return self._reply(404, "Not found")
            query = urllib.parse.parse_qs(url.query)
            code = (query.get("code") or [""])[0]
            if not secrets.compare_digest((query.get("state") or [""])[0].encode(), state.encode()) or not code:
                ignored.append("an answer without this run's state came, and was ignored: a page of another run, or forged")
                return self._reply(400, "<p>Refused: not this run's answer. Nothing was kept.</p>")
            status, data = _call("POST", f"/app-manifests/{urllib.parse.quote(code, safe='')}/conversions")
            if status != 201 or not isinstance(data, dict) or not data.get("pem"):
                result["refused"] = f"the forge did not hand over the App (HTTP {status}); the code lasts one hour"
                return self._reply(502, "<p>The forge did not hand over the App. See the terminal.</p>")
            result["app"] = data
            self._reply(200, "<p>App created. Install it on the repository on the page that opens next; "
                             "this tab can be closed.</p>")

    server = http.server.HTTPServer(("127.0.0.1", 0), Page)
    server.timeout = 0.2
    port = server.server_address[1]
    manifest["redirect_url"] = f"http://127.0.0.1:{port}/created"
    page = f"http://127.0.0.1:{port}/"
    _say(f"Opening {page} — it sends you to GitHub. Check the App's name and permissions, then click "
         "Create GitHub App. (No browser here? Open that address on this machine.)")
    browser(page)
    deadline = time.monotonic() + wait
    try:
        while not result and time.monotonic() < deadline:
            server.handle_request()
    finally:
        server.server_close()
    if "app" in result:
        return result["app"], ""
    return None, result.get("refused") or (ignored[-1] if ignored else f"no answer from the forge within {int(wait)} s")


def _git(*args: str, cwd: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True)


def _identity(name: str, user: str, email: str) -> str | None:
    """The agent's identity in its own git configuration, the one `nstack agent run` hands git
    (#456): every repository the agent works in commits as the App, its clone or any other — and
    user.useConfigOnly refuses a commit where none is set, never one git makes up from the machine."""
    config = home() / name / "gitconfig"
    for key, value in (("user.name", user), ("user.email", email), ("user.useConfigOnly", "true")):
        if _git("config", "--file", str(config), key, value).returncode:
            return f"git could not write {key} into {config}"
    return None


def _declared(name: str) -> str:
    """The address the agent's own git configuration declares, with its name and useConfigOnly;
    empty when any of the three is missing — a partial write or a hand edit."""
    config = str(home() / name / "gitconfig")
    found = {key: _git("config", "--file", config, key).stdout.strip()
             for key in ("user.name", "user.email", "user.useConfigOnly")}
    return found["user.email"] if found["user.name"] and found["user.useConfigOnly"] == "true" else ""


def _clone(app: dict, clone: Path, bot: dict) -> str | None:
    """Clones the repository, or takes the agent's clone made before; configures it to act as the
    App: its name, its address, its credential helper — and git's other helpers emptied first."""
    env = _environment(app["name"])
    helper = _helper(app["name"])
    if clone.exists() and not clone.is_dir():
        return f"{clone} is a file"
    if clone.exists():
        if _git("config", "--local", "nstack.agent", cwd=clone).stdout.strip() != app["name"]:
            return f"{clone} exists and is not this agent's clone"
    else:
        made = _git("-c", "credential.helper=", "-c", f"credential.helper={helper}", "clone", "-q",
                    remote(app["repo"]), str(clone), env=env)
        if made.returncode:
            return f"git clone failed: {made.stderr.strip().splitlines()[-1] if made.stderr.strip() else made.returncode}"
    login = f"{app['slug']}[bot]"
    _git("config", "--local", "--unset-all", "credential.helper", cwd=clone)
    for args in (("user.name", login), ("user.email", f"{bot['id']}+{login}@users.noreply.github.com"),
                 ("nstack.agent", app["name"]), ("--add", "credential.helper", ""),
                 ("--add", "credential.helper", helper)):
        if _git("config", "--local", *args, cwd=clone).returncode:
            return f"git could not configure {clone}: {' '.join(args[:-1])}"
    if _git("remote", "set-url", "origin", remote(app["repo"]), cwd=clone).returncode:
        return f"{clone} has no remote origin to point at {app['repo']}"
    return _identity(app["name"], login, f"{bot['id']}+{login}@users.noreply.github.com")


def _hooks(name: str, clone: Path) -> str | None:
    """Installs the project's hooks in the clone (D198) — gitleaks among them in a project nstack
    made — with the engine's own pre-commit and the agent's environment: the person's git
    configuration, and a core.hooksPath in it, are not read. None when done; else why not."""
    done = subprocess.run([sys.executable, "-m", "pre_commit", "install"], cwd=clone, env=_environment(name),
                          capture_output=True, text=True)
    if done.returncode:
        said = (done.stdout + done.stderr).strip().splitlines()
        return " ".join(said[-2:]) if said else f"pre-commit exited with {done.returncode}"
    return None


def add(root: Path, name: str, mine: bool = False, workflows: bool = False, clone: Path | None = None,
        browser=webbrowser.open, wait: float = 900) -> int:
    """`nstack agent add`: the App, its key, its installation and its clone, in one command."""
    if os.environ.get("NSTACK_AGENT"):
        _say("FAIL [agent] this session is agent " + os.environ["NSTACK_AGENT"] + "'s: a person runs it, "
             "in their own terminal — the forge asks them to create and install the App.\n"
             f"      Action: give your person the command: nstack agent add {name}")
        return 1
    if not NAME.match(name):
        _say(f"FAIL [agent] {name!r} is not a name: lowercase letters, digits and dashes, 25 at most.\n"
             "      Action: nstack agent add scout")
        return 1
    if why := _disposable():
        _say(f"FAIL [agent] this engine runs from {why}: {Path(sys.executable).as_posix()} may be removed once the "
             f"command ends, and the agent's gh, its git credential helper and its hooks call the engine back by it (#739).\n"
             f"      Action: install the engine, then run it again: {REPAIR.format(name=name)} — or uv run nstack agent add {name} "
             "in a synced checkout of the engine's sources.")
        return 1
    if said := _netrc():
        _say(said)
        return 1
    answers_file = root / ".copier-answers.yml"
    if not answers_file.is_file():  # a repository nstack init did not make — the framework's own (#736)
        origin = _origin(root)
        repo = _github_repository(origin)
        if not repo:
            _say(f"FAIL [agent] no .copier-answers.yml here, and origin ({origin or 'none'}) names no repository on "
                 f"{_web()}: the agent's identity is a GitHub App on one repository.\n"
                 "      Action: run it at the root of a project nstack init made for GitHub, or of a clone whose "
                 "origin is the repository on GitHub, or pass --root.")
            return 1
    else:
        answers = yaml.safe_load(answers_file.read_text(encoding="utf-8"))
        if not isinstance(answers, dict) or answers.get("forge", "github") != "github" or not answers.get("github_repo"):
            _say("FAIL [agent] this is not a project on GitHub: the agent's identity is a GitHub App: .nstack/handbook/INSTALL.md says why.\n"
                 "      Action: run it at the root of a project nstack init made for GitHub, or pass --root.")
            return 1
        repo = str(answers["github_repo"])
    owner = repo.split("/", 1)[0]
    folder = home() / name
    app = _load(name)
    if app and app["repo"] != repo:
        _say(f"FAIL [agent] agent {name} already works on {app['repo']} on this workstation.\n"
             f"      Action: another name for this project: nstack agent add {name}-{repo.split('/', 1)[1]}")
        return 1

    if app is None:
        status, account = _call("GET", f"/users/{urllib.parse.quote(owner)}")
        if status != 200 or not isinstance(account, dict):
            _say(f"FAIL [agent] could not read who owns {repo} (HTTP {status}).\n"
                 "      Action: check the network, then run it again.")
            return 1
        personal = mine or account.get("type") != "Organization"
        permissions = dict(PERMISSIONS, **({"workflows": "write"} if workflows else {}))
        manifest = {"name": f"{repo.split('/', 1)[1]}-{name}"[:34], "url": f"{_web()}/{repo}",
                    "public": bool(mine), "default_permissions": permissions, "default_events": [],
                    "hook_attributes": {"url": f"{_web()}/{repo}", "active": False}}
        made, why = _create(owner, personal, manifest, browser, wait)
        if made is None:
            _say(f"FAIL [agent] the App was not created: {why}. Nothing was kept.\n"
                 f"      Action: nstack agent add {name} again; an App half made at the forge is deleted there, "
                 "under Settings → Developer settings → GitHub Apps.")
            return 1
        folder.mkdir(parents=True, exist_ok=True)
        if os.name == "posix":
            folder.chmod(0o700)
        key = folder / "key.pem"
        descriptor = os.open(key, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        if os.name == "posix":
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as written:
            written.write(str(made["pem"]))
        (folder / "gitconfig").touch()
        app = {"name": name, "repo": repo, "id": made["id"], "slug": made["slug"],
               "owner": (made.get("owner") or {}).get("login"), "public": bool(mine)}
        _save(app)
        _say(f"App {app['slug']} created; its key is in {key}" + (", readable by you alone." if os.name == "posix" else "."))
        install = f"{_web()}/apps/{app['slug']}/installations/new"
        _say(f"Opening {install} — choose Only select repositories, {repo}, then Install."
             + (" The organisation's owner approves the request: this waits for it." if mine else ""))
        browser(install)
    else:
        if not _signs(app):
            return 1
        status, installation = _installation(app)
        if not installation:
            if _unanswered(app, status):
                return 1
            install = f"{_web()}/apps/{app['slug']}/installations/new"
            _say(f"App {app['slug']} exists; not installed on {repo} yet. Opening {install}.")
            browser(install)

    deadline = time.monotonic() + wait
    installation = None
    while True:
        status, installation = _installation(app)
        if installation or status not in (404, 200) or time.monotonic() >= deadline:
            break
        time.sleep(POLL)
    if not installation:
        if _unanswered(app, status, then=f"the App is kept: once it is installed, run nstack agent add {name} again"):
            return 1
        _say(f"FAIL [agent] App {app['slug']} not installed on {repo} (HTTP {status}).\n"
             f"      Action: install it on {_web()}/apps/{app['slug']}/installations/new — or have the owner of "
             f"{owner} approve its request — then run nstack agent add {name} again: the App is kept.")
        return 1
    app["installation"] = installation
    _save(app)

    status, bot = _call("GET", f"/users/{urllib.parse.quote(app['slug'] + '[bot]', safe='')}")
    if status != 200 or not isinstance(bot, dict) or "id" not in bot:
        _say(f"FAIL [agent] could not read the App's account {app['slug']}[bot] (HTTP {status}).\n"
             f"      Action: run nstack agent add {name} again.")
        return 1
    target = (clone or Path(app.get("clone") or root.resolve().parent / f"{root.resolve().name}-{name}")).resolve()
    (folder / "gitconfig").touch()
    if refused := _clone(app, target, bot):
        _say(f"FAIL [agent] {refused}.\n      Action: name another folder: nstack agent add {name} --clone <path>")
        return 1
    app["clone"] = str(target)
    _save(app)
    hooked = (target / ".pre-commit-config.yaml").is_file()  # without it, pre-commit refuses every commit
    if hooked and (refused := _hooks(name, target)):
        _say(f"FAIL [agent] the project's hooks could not be installed in {target}: {refused}\n"
             "      Action: fix what pre-commit says in that clone, then run nstack agent add "
             f"{name} again — an agent does not commit without them.")
        return 1
    shim = _shim(name)
    # Who pushes, not what: --no-verify, or a pre-push hook judging the agent's unpushed work
    # would read as a refused identity.
    proof = _git("push", "--dry-run", "--no-verify", "-q", "origin", "HEAD:refs/heads/nstack-identity-check",
                 cwd=target, env=_environment(name))
    if proof.returncode:
        _say(f"FAIL [agent] the clone cannot push as the App: {proof.stderr.strip()}\n"
             f"      Action: check the App's installation on {repo} gives Contents: write.")
        return 1
    _say(f"Agent {name}: {app['slug']}[bot], on {repo}, in {target}.\n"
         "  - git: commits as the App, pushes with its token, minted per call; the person's git configuration "
         "and helpers are not read.\n"
         + ("  - hooks: the project's, run on every commit, installed by this engine's pre-commit.\n" if hooked else
            "  - hooks: none, the project has no .pre-commit-config.yaml.\n")
         + ("  - gh: as the App, from the agent's own folder; gh auth refused; pr merge and pr review say the "
            "forge records the agent — a person's gesture is made in their own terminal.\n" if shim else
            "  - gh: not found on this workstation; once installed, run this command again.\n")
         + "  - a push to the repository, tried without writing: accepted.\n"
         + "  - the person's: dispatching a workflow run" + ("" if workflows else ", and a change under .github/workflows/")
         + " — the App has no permission for it; the agent hands over the literal command, never asks another session.\n"
         f"Start your agent there, always this way:\n  nstack agent run {name} -- <your agent's command>\n"
         "It removes your tokens and SSH agent from its environment; it is not a sandbox.")
    return 0


def _hosts() -> list[str]:
    """What the agent reaches: the forge's web and API hosts, and on github.com the host of a run's
    logs (D200) — the API sends `gh run view --log` there. A job's own log goes to Azure blob
    storage, left closed: opening it would open every Azure account to the agent."""
    hosts = {host for host in (urllib.parse.urlsplit(_web()).hostname, urllib.parse.urlsplit(_api()).hostname) if host}
    if "github.com" in hosts:
        hosts.add(CI_LOGS)
    return sorted(hosts)


def _sockets(clone: Path) -> bool:
    """The project's answer `agent_sockets` (D212), read from the default branch as last fetched —
    the project's merged word, not the agent's own copy of the answers file."""
    shown = _git("show", "origin/HEAD:.copier-answers.yml", cwd=clone)
    try:
        answers = yaml.safe_load(shown.stdout) if shown.returncode == 0 else None
    except yaml.YAMLError:
        return False
    return isinstance(answers, dict) and answers.get("agent_sockets") is True


CLAUDE_SKILLS = ".claude/skills"
# The plugin the skills are laid as (D310): its name is their prefix in the session, project:<skill>.
PLUGIN = "project"


def _skills_member(member: tarfile.TarInfo, dest: str) -> tarfile.TarInfo | None:
    """A member of the archive of `.claude/skills/`, its path made relative to that folder."""
    if not member.name.startswith(CLAUDE_SKILLS + "/"):
        return None
    return tarfile.data_filter(member.replace(name=member.name[len(CLAUDE_SKILLS) + 1:], deep=False), dest)


def _skills_beside(name: str, clone: Path) -> tuple[list[str], str | None]:
    """D261: Claude Code's sandbox write-protects `.claude/skills/` — an agent may not rewrite its own
    instructions —, so git cannot write the committed skills there either: a merge or a checkout
    bringing new ones stops. Run outside the sandbox, this leaves that folder out of the clone's
    working tree (a sparse checkout: still in every commit, never written) and lays the skills of
    the default branch, as last fetched, in a folder of the agent's own, given to Claude Code as a
    plugin of the session (--plugin-dir): a folder given by --add-dir asks Claude Code's trust question
    at every start, which an unattended agent cannot answer (D310). Nothing where the project commits
    no Claude Code skill. Returns (arguments, what to say)."""
    if _git("rev-parse", "--verify", "-q", "origin/HEAD", cwd=clone).returncode:
        return [], ("  - skills: the clone does not know its remote's default branch (origin/HEAD), so its committed "
                    "Claude Code skills are not read.\n      Action: git remote set-head origin --auto, in the clone.")
    if _git("rev-parse", "--verify", "-q", f"origin/HEAD:{CLAUDE_SKILLS}", cwd=clone).returncode:
        return [], None
    patterns = ["/*", f"!/{CLAUDE_SKILLS}/"]
    sparse = _git("config", "--bool", "core.sparseCheckout", cwd=clone).stdout.strip() == "true"
    if not sparse:
        made = _git("sparse-checkout", "set", "--no-cone", *patterns, cwd=clone)
        if made.returncode:
            return [], (f"  - skills: {CLAUDE_SKILLS}/ could not be left out of the clone: "
                        f"{(made.stderr or made.stdout).strip()}\n"
                        "      In the sandbox, a merge or a checkout that changes the skills will stop.")
    elif _git("sparse-checkout", "list", cwd=clone).stdout.split() != patterns:
        return [], (f"  - skills: the clone is already a sparse checkout of someone else's patterns: left as is. "
                    f"In the sandbox, a merge or a checkout that changes {CLAUDE_SKILLS}/ will stop.")
    else:
        # D311 (#584): the patterns stay, but a skill can lose its skip-worktree bit (git clears it
        # whenever the file is present); git then sees it deleted, and pre-commit's stash, writing it
        # back into the sandbox's mask, stops the commit. A skill absent from the working tree gets
        # its bit back, in the index alone: git's reapply leaves it where the sandbox's placeholder
        # stands. One the working tree holds, or a merge left in conflict (M), stays, said kept.
        absent = [line[2:] for line in _git("ls-files", "-v", "-z", "--", CLAUDE_SKILLS, cwd=clone).stdout.split("\0")
                  if line[:2] == "H " and not os.path.lexists(clone / line[2:])]
        if absent:
            _git("update-index", "--skip-worktree", "--", *absent, cwd=clone)
    kept = [line[2:] for line in _git("ls-files", "-v", "--", CLAUDE_SKILLS, cwd=clone).stdout.splitlines()
            if not line.startswith("S ")]
    left = (f"  - skills: {CLAUDE_SKILLS}/ left out of the clone's working tree, which the sandbox write-protects"
            if not kept else
            f"  - skills: {CLAUDE_SKILLS}/ NOT left out of the clone: changed there, kept by git ({', '.join(kept[:3])}). "
            f"In the sandbox, a merge that changes them will stop.\n"
            f"      Action: commit or restore them, then nstack agent run {name} again")
    folder = home() / name / "skills"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    archive = subprocess.run(["git", "archive", "origin/HEAD", CLAUDE_SKILLS], cwd=clone, capture_output=True)
    try:
        if archive.returncode:
            raise OSError(archive.stderr.decode(errors="replace").strip())
        empty = OSError("the archive holds no skill: an export-ignore in .gitattributes?")
        skills = folder / "skills"
        try:
            tar = tarfile.open(fileobj=io.BytesIO(archive.stdout))
        except tarfile.ReadError:
            raise empty from None  # git's archive of nothing is a header alone, which tarfile cannot open
        with tar:
            # Laid straight where the plugin reads them, the prefix stripped: the data filter then
            # holds every link inside skills/, never up into the agent's own folder and its key.
            tar.extractall(skills, filter=_skills_member)
        if not skills.is_dir() or not any(skills.iterdir()):
            raise empty
        (folder / ".claude-plugin").mkdir()
        (folder / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": PLUGIN}) + "\n", encoding="utf-8")
    except (tarfile.TarError, OSError) as exc:
        return [], f"{left}.\n  - skills: the default branch's could not be laid for the agent ({exc}): it starts without them."
    return ["--plugin-dir", str(folder)], (
        f"{left}; the default branch's, as last fetched, in {folder} (--plugin-dir), laid again at each run: "
        f"a change there lasts one session and reaches no one. In the session they are named {PLUGIN}:<skill>.")


def _mapping(value: object) -> dict:
    """A JSON object read from a file a person may edit: anything else counts as empty."""
    return dict(value) if isinstance(value, dict) else {}


def _claude_settings(name: str, sockets: bool = False) -> Path:
    """Claude Code's settings of the agent's own, added to the person's (D199): their sandbox, when
    on, cuts the forge — the agent's git and gh go nowhere — and lets it write nowhere outside its
    clone, gh's folder included. This opens the agent's hosts, that folder and a cache of its own
    where builds and tests write (D212); Unix sockets only on the project's answer. It denies reading
    each sibling agent's key and gh folder, never their caches (D406, #780). It never turns
    the sandbox off, nor touches a hook or a permission rule of theirs elsewhere. In the file, it owns
    `sandbox.network`, `sandbox.filesystem.allowWrite`, the `Read` denials under the agents'
    folder (`permissions.deny`) and the `env` keys it sets, laid again at each run; any other key — `model`,
    `effortLevel`, a hook — is the person's and kept (D299, #561)."""
    folder = home() / name
    cache = folder / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    network = {"allowedDomains": _hosts(), **({"allowAllUnixSockets": True} if sockets else {})}
    # uv and pre-commit keep the person's warm caches: the sandbox opens no package index to fill new ones
    person = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    # git behind the sandbox's proxy fails "Proxy CONNECT aborted" without it
    env = {"GIT_HTTP_PROXY_AUTHMETHOD": "basic", "XDG_CACHE_HOME": str(cache),
           "UV_CACHE_DIR": os.environ.get("UV_CACHE_DIR") or str(person / "uv"),
           "PRE_COMMIT_HOME": os.environ.get("PRE_COMMIT_HOME") or str(person / "pre-commit")}
    path = folder / "claude-settings.json"
    try:
        read = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        read = {}
    except (OSError, ValueError):
        read = None
    if not isinstance(read, dict):  # the person's keys are not lost in silence: kept beside, and said
        path.replace(path.with_name(path.name + ".bak"))
        _say(f"  - claude: {path} was not a JSON object: written again from nstack's keys alone; "
             f"yours are in {path.name}.bak, to copy back.", sys.stderr)
        read = {}
    settings = read
    sandbox = settings["sandbox"] = _mapping(settings.get("sandbox"))
    sandbox["network"] = network  # whole: a socket answer turned to no drops allowAllUnixSockets
    sandbox["filesystem"] = {**_mapping(sandbox.get("filesystem")), "allowWrite": [str(folder / "gh"), str(cache)]}
    # Its siblings' keys and gh folders, never their caches, where a coordinator reads a resume note (D406,
    # #780). As Read rules, which bind the tool's file tools and its sandbox both: denyRead binds the
    # sandbox's commands alone. `//` is the filesystem's root in a rule.
    agents = Path(os.path.abspath(home()))
    owned = f"Read(/{agents}{os.sep}"
    given = settings.get("permissions", {})
    permissions = _mapping(given)
    deny = permissions.get("deny", [])
    if not isinstance(given, dict) or not isinstance(deny, list):  # as above: never lost in silence
        path.replace(path.with_name(path.name + ".bak"))
        _say(f"  - claude: permissions in {path} was not in the tool's form (an object, deny a list): what was not "
             f"is left out; yours is in {path.name}.bak, to copy back.", sys.stderr)
        deny = deny if isinstance(deny, list) else []
        settings.pop("permissions")
    deny = [rule for rule in deny if not (isinstance(rule, str) and rule.startswith(owned))]
    deny += [f"{owned}{path.parent.name}/{part})" for path in sorted(agents.glob("*/key.pem"))
             if path.parent.name != name for part in ("key.pem", "gh/**")]
    if deny or permissions:
        settings["permissions"] = {**permissions, "deny": deny}
    settings["env"] = {**_mapping(settings.get("env")), **env}
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    return path


def _who_commits(agents: list[str]) -> str:
    """Who a session without NSTACK_AGENT commits as (D202, #352): an App made by hand commits as a
    bot, and an agent told it is the person may do what a person may — approve, own the code."""
    found = {key: subprocess.run(["git", "config", key], capture_output=True, text=True).stdout.strip()
             for key in ("user.name", "user.email")}
    bot = next((value for value in found.values() if re.search(r"\[bot\](@|$)", value)), None)
    if bot is None:
        return "yours, not an agent's (NSTACK_AGENT is not set)"
    for one in agents:
        mine = f"{(_load(one) or {}).get('slug')}[bot]"
        if bot == mine or f"+{mine}@" in bot:
            return (f"commits as {bot}, agent {one}'s App, without nstack agent run: its gh here is not the agent's; "
                    f"start it with nstack agent run {one} -- <command>")
    return (f"commits as {bot}, an App not made by nstack agent add: nstack cannot say what its gh and hooks do; "
            "it is an agent, never the person")


def _origin(root: Path) -> str:
    try:
        done = subprocess.run(["git", "-C", str(root), "remote", "get-url", "origin"], capture_output=True, text=True)
    except OSError:
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def _github_repository(url: str) -> str | None:
    """OWNER/NAME where a remote's URL is a repository on this forge's host — https, ssh or scp-like,
    as the GitHub CLI reads its remotes; None for any other host, a local path or a deeper path."""
    host = urllib.parse.urlsplit(_web()).hostname
    if scp := re.fullmatch(r"(?:[^@/:]+@)?([^/:]+):(?!//)([^/]+/[^/]+?)(?:\.git)?/?", url):
        found_host, path = scp[1], scp[2]
    else:
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in ("https", "http", "ssh", "git"):
            return None
        found_host, path = parts.hostname, parts.path.strip("/").removesuffix(".git")
    if not host or (found_host or "").lower() != host.lower() or not re.fullmatch(r"[\w.-]+/[\w.-]+", path):
        return None
    return None if any(part in (".", "..") for part in path.split("/")) else path


def _project(root: Path) -> str | None:
    """The GitHub repository of the project at root, from its answers — or, in a repository nstack init did
    not make, from its origin (#736): None outside a project, "" for a project with no GitHub repository,
    or answers that cannot be read."""
    answers_file = root / ".copier-answers.yml"
    if not answers_file.is_file():
        try:
            done = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
            top = Path(done.stdout.strip()) if done.returncode == 0 and done.stdout.strip() else None
        except OSError:
            top = None
        if top and top.resolve() != root.resolve() and (top / ".copier-answers.yml").is_file():
            return _project(top)  # a project's subfolder: its answers still win over origin
        return _github_repository(_origin(root))
    try:
        answers = yaml.safe_load(answers_file.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        return ""
    return str(answers["github_repo"]) if isinstance(answers, dict) and answers.get("github_repo") else ""


def status(name: str | None, root: Path | None = None, everywhere: bool = False) -> int:
    """`nstack agent status`: who the agent is, for the agent itself; for a person, this project's
    agents — every project's only with --all, since one workstation may serve several clients (D213)."""
    session = os.environ.get("NSTACK_AGENT")
    name = name or session
    if not name:
        agents = sorted(path.parent.name for path in home().glob("*/app.json")) if home().is_dir() else []
        repo = None if everywhere else _project(root or Path.cwd())
        shown = [one for one in agents if everywhere or (repo and (_load(one) or {}).get("repo") == repo)]
        print(f"A person's view — this session: {_who_commits(agents)}.")
        if not everywhere and not repo:
            print(("This folder is not in a project" if repo is None else
                   "This project has no GitHub repository in its answers") + ": no agent shown.\n"
                  "      Action: run it in a project on GitHub, or nstack agent status --all for this workstation's.")
            return 0
        print("Agents on this workstation, every project:" if everywhere else f"Agents on {repo}:")
        if not shown:
            print("  none.\n      Action: at the project's root, nstack agent add <name>")
        for one in shown:
            app = _load(one) or {}
            print(f"  {one}: {app.get('slug')}[bot] on {app.get('repo')}, clone {app.get('clone') or 'not made'}")
        if shown:
            print("Start one with: nstack agent run <name> -- <your agent's command>")
        if not everywhere:
            print("Other projects' agents are not shown: nstack agent status --all.")
        return 0
    app = _load(name)
    if app is None:
        _say(f"FAIL [agent] no agent named {name} on this workstation.\n"
             f"      Action: a person runs nstack agent add {name} at the project's root.")
        return 1
    if not app.get("clone"):
        _say(f"FAIL [agent] agent {name}'s App {app.get('slug')} exists, its clone is not made: nstack agent add stopped before.\n"
             f"      Action: a person runs nstack agent add {name} again at the project's root: the App is kept.")
        return 1
    clone = Path(app["clone"])
    own = app["repo"].split("/", 1)[1].lower()
    scope = _narrowed()
    narrowed = None if scope is None else [one for one in scope if one.lower() != own]
    hook = clone / ".git" / "hooks" / "pre-commit"
    hooked = hook.is_file() and "generated by pre-commit" in hook.read_text(errors="replace")
    shim = home() / name / "bin" / ("gh.cmd" if os.name == "nt" else "gh")
    first = shutil.which("gh")
    this = "the agent's" if session == name else f"not the agent's: start it with nstack agent run {name} -- <command>"
    print(f"You are agent {name}: {app['slug']}[bot], on {app['repo']}, in {clone}.\n"
          f"  - this session: {this}.\n"
          "  - git: commits as the App and pushes with its token, minted per call — no login to make, none to keep.\n"
          + ((f"  - tokens: {', '.join([app['repo'], *_owned(app, narrowed)])} alone (--repo).\n" if narrowed is not None else
              "  - tokens: every repository the App is installed on (its installation settings on the forge); "
              f"a person narrows a run with nstack agent run {name} --repo <name>.\n")
             if session == name else "")
          + (f"  - gh: as the App ({shim}); gh auth is refused; pr merge and pr review say the forge records "
             "the agent — a command your person types through your tool runs here too.\n"
             if first and Path(first) == shim else
             "  - gh: " + ("the App's shim is not first on PATH: gh here is not the agent." if shim.exists() else
                           "not installed for the agent: a person runs nstack agent add " + name + " again once gh is installed.") + "\n")
          + ("  - hooks: the project's, run on every commit.\n" if hooked else
             "  - hooks: none — the project has no .pre-commit-config.yaml, or they were removed: nstack agent add " + name + " puts them back.\n")
          + ("  - identity: its own git configuration declares it; a commit with none is refused.\n" if _declared(name) else
             f"  - identity: missing from its own git configuration — any repository but its clone would commit under one "
             f"git makes up from this machine: nstack agent run {name} writes it.\n")
          + "  - a pull request you open is yours to deliver; another agent's or a person's approval merges it, as the project says.")
    for python, users in _gone_engines(name, clone).items():
        print(f"  - engine gone: {', '.join(users)} call {python}, which no longer exists or cannot run.\n"
              f"      Action: a person runs {REPAIR.format(name=name)}: the App is kept, those files are rewritten.")
    return 0


def _gone_engines(name: str, clone: Path) -> dict[str, list[str]]:
    """The interpreters the agent's files call that no longer exist (#739), each with who calls it."""
    called: dict[str, list[str]] = {}
    shim = home() / name / "bin" / ("gh.cmd" if os.name == "nt" else "gh")
    sources = [("the gh shim", shim.read_text(errors="replace") if shim.is_file() else ""),
               ("the git credential helper",
                "\n".join(_git("config", "--local", "--get-all", "credential.helper", cwd=clone).stdout.splitlines())
                if clone.is_dir() else "")]
    for which in ("pre-commit", "pre-push"):
        hook = clone / ".git" / "hooks" / which
        text = hook.read_text(errors="replace") if hook.is_file() else ""
        sources.append(("the hooks", "".join(f'"{found.strip().strip(chr(39) + chr(34))}" -m napkinstack'
                                             for found in re.findall(r"(?m)^INSTALL_PYTHON=(.+)$", text))))
    for who, text in sources:
        for python in re.findall(r'"([^"]+)" -m napkinstack', text):
            if not _runs(python) and who not in called.setdefault(python, []):
                called[python].append(who)
    return {python: users for python, users in called.items() if users}


def _repos_first(command: list[str]) -> tuple[list[str], list[str]]:
    """The `--repo` options written before `--`, which argparse's remainder takes as the command."""
    repos: list[str] = []
    while command:
        if command[0] == "--repo":  # with no value, or `--` as one: refused by run, never a command
            repos, command = [*repos, command[1] if len(command) > 1 else ""], command[2:]
        elif command[0].startswith("--repo="):
            repos, command = [*repos, command[0].split("=", 1)[1]], command[1:]
        else:
            break
    return repos, command


def run(name: str, command: list[str], repos: list[str] | None = None) -> int:
    """Starts the agent's command in its clone, with the agent's environment: its tokens reach the
    repositories the App is installed on, or, with `repos`, the agent's and those alone."""
    app = _load(name)
    if app is None or not app.get("clone"):
        _say(f"FAIL [agent] no agent named {name} on this workstation.\n"
             f"      Action: a person runs nstack agent add {name} at the project's root.")
        return 1
    if said := _netrc():
        _say(said)
        return 1
    more, command = _repos_first(command)
    named = [*(repos or []), *more]
    owner = app["repo"].split("/", 1)[0]
    narrowed: list[str] | None = None
    if named:
        narrowed = []
        for one in named:
            parts = one.strip().split("/")
            if not all(re.fullmatch(r"[A-Za-z0-9_.][A-Za-z0-9_.-]*", part) for part in parts):
                _say(f"FAIL [agent] --repo needs a name: {one!r} names no repository.\n"
                     f"      Action: nstack agent run {name} --repo <name> -- <command>")
                return 1
            if len(parts) > 2 or (len(parts) == 2 and parts[0].lower() != owner.lower()):
                _say(f"FAIL [agent] --repo {one}: a repository of {owner}, by its name or as {owner}/<name>.\n"
                     f"      A repository of another owner is another installation: its agent is made there, "
                     f"with nstack agent add.\n      Action: nstack agent run {name} --repo <name> -- <command>")
                return 1
            if parts[-1].lower() not in (seen.lower() for seen in narrowed):
                narrowed.append(parts[-1])
    command = command[1:] if command[:1] == ["--"] else command
    if not command:
        _say(f"FAIL [agent] no command to start.\n      Action: nstack agent run {name} -- claude")
        return 1
    # Checked once before the agent starts, for its own repository and those named: an App no longer
    # installed there, a renamed repository (#559) or a name the installation does not hold is said
    # here, not mid-task. Every later mint of an unnarrowed run asks for the whole installation.
    before = os.environ.get(REPOS)
    os.environ[REPOS] = ",".join(narrowed or [])
    try:
        if mint(name, preflight=True) is None:
            return 1
    finally:
        if before is None:
            del os.environ[REPOS]
        else:
            os.environ[REPOS] = before
    app = _load(name) or app  # a followed rename is stored
    # An agent made before #456 has an empty configuration of its own: its clone's identity is
    # written there, so any other repository it works in commits as the App too.
    if not _declared(name):
        local = {key: _git("config", "--local", key, cwd=app["clone"]).stdout.strip() for key in ("user.name", "user.email")}
        if not all(local.values()) or (said := _identity(name, local["user.name"], local["user.email"])):
            _say(f"FAIL [agent] agent {name} has no identity to commit under"
                 + (f": {said}" if all(local.values()) else f" — its clone {app['clone']} declares none")
                 + f".\n      Action: a person runs nstack agent add {name} again: the App is kept.")
            return 1
        _say(f"Agent {name}: its identity written into its own git configuration (#456).", sys.stderr)
    # A sandbox write-protects .git/config: a tracking branch or `push -u` fails there (D212).
    # Written only when it differs, so a run started inside one still starts once it is set.
    for key, value in (("branch.autoSetupMerge", "false"), ("push.default", "current")):
        if _git("config", "--local", "--get", key, cwd=app["clone"]).stdout.strip() == value:
            continue
        if _git("config", "--local", key, value, cwd=app["clone"]).returncode:
            _say(f"FAIL [agent] git could not set {key} in {app['clone']}.\n"
                 f"      Action: check that folder is agent {name}'s clone, or run nstack agent add {name} again.")
            return 1
    _say(f"Agent {name}: {app['slug']}[bot] on {app['repo']}, in {app['clone']}.\n"
         "  - removed: your tokens, SSH agent and git configuration; git and gh act as the App.\n"
         + (f"  - tokens: {', '.join([app['repo'], *_owned(app, _others(app, narrowed))])} "
            "alone (--repo).\n" if narrowed is not None else
            "  - tokens: every repository the App is installed on — its installation settings on the forge say "
            f"which; narrow a run with nstack agent run {name} --repo <name> -- <command>.\n")
         +
         "  - kept: your agent tool's own configuration (its sandbox, hooks and permissions), and your files: "
         "this is not a sandbox.\n"
         "  - git: git switch -c <branch> origin/main tracks nothing, a plain git push names the branch: "
         "no write to .git/config.\n"
         "  - the agent checks who it is with: nstack agent status", sys.stderr)
    if Path(command[0]).name.lower() in ("claude", "claude.exe", "claude.cmd"):
        beside, said = _skills_beside(name, Path(app["clone"]))
        command = [command[0], *beside, *command[1:]]
        if said:
            _say(said, sys.stderr)
        if any(arg == "--settings" or arg.startswith("--settings=") for arg in command[1:]):
            _say(f"  - claude: your --settings is kept; if your sandbox is on, its sandbox.network.allowedDomains "
                 f"needs {', '.join(_hosts())}. nstack adds none of its own: the other agents' keys and gh folders stay "
                 "readable, unless yours deny them.", sys.stderr)
        else:
            sockets = _sockets(Path(app["clone"]))
            command = [command[0], "--settings", str(_claude_settings(name, sockets)), *command[1:]]
            _say(f"  - claude: --settings {home() / name / 'claude-settings.json'}, added to yours: your sandbox, "
                 "if on, lets it reach the forge and write its gh folder and its cache "
                 f"({home() / name / 'cache'}), and denies reading the other agents' keys and gh folders, nothing "
                 "more. Laid again at each run: sandbox.network, sandbox.filesystem.allowWrite, the Read denials "
                 "under the agents' folder and its env keys; your other keys there (model, effortLevel...) "
                 "are kept.", sys.stderr)
            if sockets:
                _say("  - Unix sockets: open (agent_sockets), for audio, display and bus tests: a socket such as "
                     "docker.sock grants the agent the host.", sys.stderr)
    try:
        return subprocess.run(command, cwd=app["clone"], env=_environment(name, narrowed)).returncode
    except FileNotFoundError:
        _say(f"FAIL [agent] {command[0]} not found.\n      Action: install it, or name it by its path.")
        return 1
