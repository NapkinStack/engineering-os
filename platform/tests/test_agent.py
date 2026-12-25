"""D196, PDR-0022 §8, ADR-0004: `nstack agent add` gives an agent its identity in one command and
the forge's two clicks — the App created from a manifest, then installed. Its key stays in a folder
of the agent's own; git and gh in its clone get the App's tokens, minted per call, and nothing of
the person's. Against a forge of this test's own; the test plays the person's browser.
"""

from __future__ import annotations

import html
import http.server
import json
import os
import re
import socket
import shutil
import subprocess
import sys
import threading
import urllib.parse
import urllib.request
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from napkinstack import agent

REMOTE = agent.remote  # the real one: the fixture puts a bare repository in its place
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PEM = KEY.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                        serialization.NoEncryption()).decode()
PUBLIC = KEY.public_key()


class Forge(http.server.BaseHTTPRequestHandler):
    installed = True
    owner_type = "Organization"
    calls: list = []
    token_bodies: list = []
    reachable = {"demo"}  # the repositories the App's installation holds
    git_auth: list = []

    def log_message(self, *args):
        pass

    def _send(self, status: int, body) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _app_jwt(self) -> bool:
        auth = self.headers.get("Authorization", "")
        try:
            claims = jwt.decode(auth.removeprefix("Bearer "), PUBLIC, algorithms=["RS256"])
        except jwt.PyJWTError:
            return False
        return claims.get("iss") == "4242" and claims["exp"] - claims["iat"] <= 600  # the forge's limit

    def do_GET(self):
        Forge.calls.append(("GET", self.path))
        if self.path.startswith("/acme/demo.git/"):  # git over HTTP: every credential it is handed, refused
            Forge.git_auth.append(self.headers.get("Authorization"))
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="GitHub"')
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        if self.path == "/users/acme":
            return self._send(200, {"login": "acme", "type": self.owner_type})
        if self.path == "/users/demo-scout%5Bbot%5D":
            return self._send(200, {"login": "demo-scout[bot]", "id": 9001})
        if self.path in ("/repos/acme/formerly", "/repos/acme/given"):  # renamed, or transferred: redirected (#559)
            self.send_response(301)
            self.send_header("Location", "/repos/acme/demo" if self.path.endswith("formerly") else "/repos/other/demo")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        if self.path == "/repos/acme/demo":
            if self.headers.get("Authorization") != "Bearer ghs_installation-token":
                return self._send(401, {"message": "Bad credentials"})
            return self._send(200, {"full_name": "acme/demo", "id": 5})
        if self.path == "/repos/other/demo":
            return self._send(200, {"full_name": "other/demo", "id": 6})
        if self.path == "/repos/acme/demo/installation":
            if not self._app_jwt():
                return self._send(401, {"message": "Bad credentials"})
            return self._send(200, {"id": 77}) if self.installed else self._send(404, {"message": "Not Found"})
        self._send(404, {"message": "Not Found"})

    def do_DELETE(self):
        Forge.calls.append(("DELETE", self.path))
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        Forge.calls.append(("POST", self.path))
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/app-manifests/the-code/conversions":
            return self._send(201, {"id": 4242, "slug": "demo-scout", "pem": PEM, "owner": {"login": "acme"},
                                    "client_secret": "x", "webhook_secret": None})
        if self.path == "/app/installations/77/access_tokens":
            if not self._app_jwt():
                return self._send(401, {"message": "Bad credentials"})
            Forge.token_bodies.append(body)
            if not Forge.installed:  # the App uninstalled: its installation is gone
                return self._send(404, {"message": "Not Found"})
            if not set(body.get("repositories") or ()) <= Forge.reachable:  # a name the installation does not hold
                return self._send(422, {"message": "There is at least one repository that does not exist"})
            return self._send(201, {"token": "ghs_installation-token", "expires_at": "2099-01-01T00:00:00Z"})
        self._send(404, {"message": "Not Found"})


@pytest.fixture
def forge(monkeypatch, tmp_path):
    Forge.installed, Forge.owner_type, Forge.calls, Forge.token_bodies, Forge.git_auth = True, "Organization", [], [], []
    Forge.reachable = {"demo"}
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Forge)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}"
    monkeypatch.setenv("GITHUB_API_URL", url)
    monkeypatch.setenv("GITHUB_SERVER_URL", url)
    monkeypatch.setenv("NSTACK_AGENTS_HOME", str(tmp_path / "agents"))
    monkeypatch.delenv("NSTACK_AGENT", raising=False)
    monkeypatch.setattr(agent, "POLL", 0.05)
    yield url
    server.shutdown()


def _git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A project whose remote is a bare repository standing in for the forge's."""
    bare = tmp_path / "remote.git"
    _git("init", "-q", "--bare", "-b", "main", str(bare))
    root = tmp_path / "demo"
    _git("init", "-q", "-b", "main", str(root))
    (root / ".copier-answers.yml").write_text("forge: github\ngithub_repo: acme/demo\n", encoding="utf-8")
    _git("-c", "user.name=P", "-c", "user.email=p@example.com", "add", ".", cwd=root)
    _git("-c", "user.name=P", "-c", "user.email=p@example.com", "commit", "-qm", "start", cwd=root)
    _git("push", "-q", str(bare), "main", cwd=root)
    monkeypatch.setattr(agent, "remote", lambda repo: str(bare))
    return root


class Browser:
    """The person's browser: opens the local page, submits its form to the forge as the person's click
    would, and the forge sends it back with a code. Then it is sent to the installation page."""

    def __init__(self, state: str | None = None, code: str = "the-code"):
        self.opened: list[str] = []
        self.forms: list[tuple[str, dict]] = []
        self.state, self.code = state, code

    def __call__(self, url: str) -> bool:
        self.opened.append(url)
        if urllib.parse.urlsplit(url).path == "/":
            threading.Thread(target=self._click, args=(url,), daemon=True).start()
        return True

    def _click(self, url: str) -> None:
        page = urllib.request.urlopen(url, timeout=5).read().decode()
        action = html.unescape(re.search(r'action="([^"]+)"', page)[1])
        manifest = json.loads(html.unescape(re.search(r'name="manifest" value="([^"]+)"', page)[1]))
        self.forms.append((action, manifest))
        state = self.state or urllib.parse.parse_qs(urllib.parse.urlsplit(action).query)["state"][0]
        redirect = manifest["redirect_url"]

        class Stay(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):
                return None

        try:
            urllib.request.build_opener(Stay).open(f"{redirect}?code={self.code}&state={state}", timeout=5)
        except urllib.error.HTTPError:
            pass


def test_one_command_makes_the_app_installs_it_and_configures_an_isolated_clone(forge, project, capsys):
    browser = Browser()
    code = agent.add(project, "scout", browser=browser)
    out = capsys.readouterr().out
    assert code == 0, out
    action, manifest = browser.forms[0]
    assert action.startswith(f"{forge}/organizations/acme/settings/apps/new?state=")
    assert manifest["public"] is False
    assert manifest["default_permissions"] == {"contents": "write", "pull_requests": "write", "issues": "write",
                                               "actions": "read", "checks": "read", "metadata": "read",
                                               "statuses": "write"}  # the record's status (D221)
    assert "administration" not in manifest["default_permissions"]
    assert manifest["hook_attributes"]["active"] is False
    assert browser.opened[-1] == f"{forge}/apps/demo-scout/installations/new"
    home = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout"
    assert (home / "key.pem").read_text() == PEM
    if os.name == "posix":
        assert (home / "key.pem").stat().st_mode & 0o777 == 0o600
    assert json.loads((home / "app.json").read_text())["repo"] == "acme/demo"
    clone = project.parent / "demo-scout"
    assert _git("config", "--local", "user.name", cwd=clone) == "demo-scout[bot]"
    assert _git("config", "--local", "user.email", cwd=clone) == "9001+demo-scout[bot]@users.noreply.github.com"
    helpers = subprocess.run(["git", "config", "--local", "--get-all", "credential.helper"], cwd=clone,
                             capture_output=True, text=True, check=True).stdout.splitlines()
    assert helpers[0] == "" and "agent credential scout" in helpers[1]
    assert "nstack agent run scout --" in out
    assert "PEM" not in out and "ghs_" not in out
    # D215 (#388): said before the agent meets a 403, not after
    assert "the person's: dispatching a workflow run, and a change under .github/workflows/" in out


def test_the_minted_token_reaches_the_installation_and_serves_git(forge, project, tmp_path):
    """#726: unnarrowed, the token asks for the installation's repositories — the project's alone, as
    add installs it; the person widens it on the forge."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    assert agent.mint("scout") == "ghs_installation-token"
    assert Forge.token_bodies[-1] == {}
    host = urllib.parse.urlsplit(forge).netloc
    answer = subprocess.run([sys.executable, "-m", "napkinstack", "agent", "credential", "scout", "get"],
                            input=f"protocol=https\nhost={host}\n\n", capture_output=True, text=True,
                            env={**os.environ}, check=True).stdout
    assert answer == "username=x-access-token\npassword=ghs_installation-token\n"
    other = subprocess.run([sys.executable, "-m", "napkinstack", "agent", "credential", "scout", "get"],
                           input="protocol=https\nhost=elsewhere.example\n\n", capture_output=True, text=True,
                           env={**os.environ}, check=True).stdout
    assert other == ""


def test_an_owner_who_is_a_person_gets_the_personal_page(forge, project):
    Forge.owner_type = "User"
    browser = Browser()
    assert agent.add(project, "scout", browser=browser) == 0
    assert browser.forms[0][0].startswith(f"{forge}/settings/apps/new?state=")


def test_mine_makes_a_public_app_on_the_person_s_account(forge, project):
    browser = Browser()
    assert agent.add(project, "scout", mine=True, browser=browser) == 0
    action, manifest = browser.forms[0]
    assert action.startswith(f"{forge}/settings/apps/new?state=") and manifest["public"] is True


def test_workflows_write_is_asked_for_only_when_named(forge, project):
    browser = Browser()
    assert agent.add(project, "scout", workflows=True, browser=browser) == 0
    assert browser.forms[0][1]["default_permissions"]["workflows"] == "write"


def test_a_wrong_state_is_refused_and_nothing_is_kept(forge, project, capsys):
    code = agent.add(project, "scout", browser=Browser(state="forged"), wait=1)
    assert code == 1
    assert "FAIL [agent]" in capsys.readouterr().out
    assert not (Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout" / "key.pem").exists()
    assert ("POST", "/app-manifests/the-code/conversions") not in Forge.calls


def test_not_installed_in_time_is_said_and_a_second_run_resumes_without_a_new_app(forge, project, capsys):
    Forge.installed = False
    assert agent.add(project, "scout", browser=Browser(), wait=0.3) == 1
    out = capsys.readouterr().out
    assert "not installed" in out and "nstack agent add scout" in out
    Forge.installed = True
    browser = Browser()
    assert agent.add(project, "scout", browser=browser) == 0
    assert not browser.forms, "the App made before is reused"
    assert sum(1 for call in Forge.calls if call[1].startswith("/app-manifests/")) == 1


HOOKS = """\
default_install_hook_types: [pre-commit, commit-msg, pre-push]
repos:
  - repo: local
    hooks:
      - id: no-secret
        name: no secret
        language: fail
        entry: a secret is committed
        files: ^secret$
"""


def _with_hooks(project: Path, config: str = HOOKS) -> None:
    """The project's hooks, committed and pushed to the bare repository standing for the forge."""
    (project / ".pre-commit-config.yaml").write_text(config, encoding="utf-8")
    _git("-c", "user.name=P", "-c", "user.email=p@example.com", "add", ".", cwd=project)
    _git("-c", "user.name=P", "-c", "user.email=p@example.com", "commit", "-qm", "hooks", cwd=project)
    _git("push", "-q", str(project.parent / "remote.git"), "main", cwd=project)


def _commit_as_the_agent(clone: Path, name: str) -> subprocess.CompletedProcess:
    (clone / name).write_text("x\n")
    env = agent._environment("scout")
    subprocess.run(["git", "add", name], cwd=clone, env=env, check=True)
    return subprocess.run(["git", "commit", "-qm", f"add {name}"], cwd=clone, env=env, capture_output=True, text=True)


def test_the_agent_s_commits_pass_the_project_s_hooks(forge, project, tmp_path, monkeypatch, capsys):
    """D198: the clone gets the project's hooks — gitleaks among them in a project nstack made —
    installed by the engine's own pre-commit, whatever the person's git configuration says."""
    _with_hooks(project)
    person = tmp_path / "person.gitconfig"
    person.write_text(f"[core]\n\thooksPath = {tmp_path / 'person-hooks'}\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(person))  # pre-commit refuses to install under it
    monkeypatch.setenv("PRE_COMMIT_HOME", str(tmp_path / "pre-commit-cache"))
    assert agent.add(project, "scout", browser=Browser()) == 0, capsys.readouterr().out
    assert "hooks: the project's, run on every commit" in capsys.readouterr().out
    clone = project.parent / "demo-scout"
    for hook in ("pre-commit", "commit-msg", "pre-push"):
        assert "generated by pre-commit" in (clone / ".git" / "hooks" / hook).read_text()
    refused = _commit_as_the_agent(clone, "secret")
    assert refused.returncode != 0 and "a secret is committed" in refused.stdout + refused.stderr
    _git("rm", "-q", "--cached", "secret", cwd=clone)
    assert _commit_as_the_agent(clone, "notes").returncode == 0


def test_a_second_run_puts_back_the_hooks_of_a_clone_made_before(forge, project, capsys):
    _with_hooks(project)
    assert agent.add(project, "scout", browser=Browser()) == 0
    hook = project.parent / "demo-scout" / ".git" / "hooks" / "pre-commit"
    hook.unlink()
    assert agent.add(project, "scout", browser=Browser()) == 0
    assert "generated by pre-commit" in hook.read_text()


def test_a_second_run_proves_the_identity_without_judging_the_agent_s_work(forge, project, capsys):
    """The dry-run push proves who pushes, not what: a pre-push hook refusing the agent's unpushed
    work must not turn into "the clone cannot push as the App"."""
    _with_hooks(project, "default_install_hook_types: [pre-commit, pre-push]\nrepos:\n  - repo: local\n"
                "    hooks:\n      - id: refuse-push\n        name: refuse push\n        language: fail\n"
                "        entry: not yet\n        stages: [pre-push]\n")
    assert agent.add(project, "scout", browser=Browser()) == 0
    assert _commit_as_the_agent(project.parent / "demo-scout", "notes").returncode == 0
    capsys.readouterr()
    assert agent.add(project, "scout", browser=Browser()) == 0, capsys.readouterr().out


def test_a_project_without_hooks_is_said_and_its_agent_still_commits(forge, project, capsys):
    """pre-commit installed without a configuration refuses every commit: nothing is installed,
    and the summary says the project has no hooks."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    assert "hooks: none, the project has no .pre-commit-config.yaml" in capsys.readouterr().out
    clone = project.parent / "demo-scout"
    assert not (clone / ".git" / "hooks" / "pre-commit").exists()
    assert _commit_as_the_agent(clone, "notes").returncode == 0


def test_hooks_that_cannot_be_installed_stop_it(forge, project, capsys):
    _with_hooks(project)
    assert agent.add(project, "scout", browser=Browser()) == 0
    clone = project.parent / "demo-scout"
    _git("config", "--local", "core.hooksPath", "elsewhere", cwd=clone)
    capsys.readouterr()
    assert agent.add(project, "scout", browser=Browser()) == 1
    out = capsys.readouterr().out
    assert "FAIL [agent] the project's hooks could not be installed" in out and "core.hooksPath" in out


def test_an_agent_session_cannot_run_it(forge, project, monkeypatch, capsys):
    monkeypatch.setenv("NSTACK_AGENT", "scout")
    assert agent.add(project, "other", browser=Browser()) == 1
    assert "a person runs it" in capsys.readouterr().out


def test_run_hands_the_agent_none_of_the_person_s_credentials(forge, project, monkeypatch):
    assert agent.add(project, "scout", browser=Browser()) == 0
    for name in ("GH_TOKEN", "GITHUB_TOKEN", "SSH_AUTH_SOCK", "GH_ENTERPRISE_TOKEN"):
        monkeypatch.setenv(name, "the-person-s")
    for name in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL", "EMAIL"):
        monkeypatch.setenv(name, "the-person-s")
    probe = ("import json, os; print(json.dumps({k: os.environ.get(k) for k in "
             "['GH_TOKEN', 'GITHUB_TOKEN', 'SSH_AUTH_SOCK', 'GH_ENTERPRISE_TOKEN', 'GIT_CONFIG_GLOBAL', "
             "'GIT_AUTHOR_NAME', 'GIT_AUTHOR_EMAIL', 'GIT_COMMITTER_EMAIL', 'EMAIL', "
             "'GIT_CONFIG_NOSYSTEM', 'GH_CONFIG_DIR', 'NSTACK_AGENT']}), os.getcwd())")
    out = subprocess.run([sys.executable, "-m", "napkinstack", "agent", "run", "scout", "--",
                          sys.executable, "-c", probe], capture_output=True, text=True, check=True).stdout
    seen, cwd = out.rsplit("}", 1)
    seen = json.loads(seen + "}")
    home = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout"
    assert seen == {"GH_TOKEN": None, "GITHUB_TOKEN": None, "SSH_AUTH_SOCK": None, "GH_ENTERPRISE_TOKEN": None,
                    "GIT_AUTHOR_NAME": None, "GIT_AUTHOR_EMAIL": None, "GIT_COMMITTER_EMAIL": None, "EMAIL": None,
                    "GIT_CONFIG_GLOBAL": str(home / "gitconfig"), "GIT_CONFIG_NOSYSTEM": "1",
                    "GH_CONFIG_DIR": str(home / "gh"), "NSTACK_AGENT": "scout"}
    assert Path(cwd.strip()).resolve() == (project.parent / "demo-scout").resolve()


def test_an_unknown_agent_is_named(forge, capsys):
    assert agent.mint("nobody") is None
    assert "nstack agent add nobody" in capsys.readouterr().out


@pytest.mark.skipif(os.name != "posix", reason="the POSIX shim; Windows gets gh.cmd")
def test_gh_in_the_agent_s_environment_is_the_app_and_refuses_a_login(forge, project, tmp_path, monkeypatch):
    tools = tmp_path / "tools"
    tools.mkdir()
    fake = tools / "gh"
    fake.write_text('#!/bin/sh\necho "token=$GH_TOKEN config=$GH_CONFIG_DIR github=${GITHUB_TOKEN:-none} args=$*"\n')
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("GITHUB_TOKEN", "the-person-s")
    assert agent.add(project, "scout", browser=Browser()) == 0
    home = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout"
    said = subprocess.run([sys.executable, "-m", "napkinstack", "agent", "run", "scout", "--", "gh", "pr", "list"],
                          capture_output=True, text=True, check=True).stdout.strip()
    assert said == f"token=ghs_installation-token config={home / 'gh'} github=none args=pr list"
    login = subprocess.run([sys.executable, "-m", "napkinstack", "agent", "run", "scout", "--", "gh", "auth", "login"],
                           capture_output=True, text=True)
    assert login.returncode == 2 and "auth login refused" in login.stderr
    status = subprocess.run([sys.executable, "-m", "napkinstack", "agent", "run", "scout", "--", "gh", "auth", "status"],
                            capture_output=True, text=True, check=True).stdout
    assert "args=auth status" in status, "reading the login is not keeping one"


def test_a_merge_or_a_review_through_the_agent_s_gh_names_the_app_it_is_recorded_as(
        forge, project, tmp_path, monkeypatch):
    """#724: a person's `!` in the agent's session runs as the agent — the gesture says so, never refused."""
    tools = tmp_path / "tools"
    tools.mkdir()
    fake = tools / "gh"
    fake.write_text('#!/bin/sh\necho "args=$*"\n')
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}{os.pathsep}{os.environ['PATH']}")
    assert agent.add(project, "scout", browser=Browser()) == 0

    def gh(*args):
        return subprocess.run([sys.executable, "-m", "napkinstack", "agent", "run", "scout", "--", "gh", *args],
                              capture_output=True, text=True, check=True)

    for gesture in (["pr", "merge", "5", "--squash"], ["pr", "review", "5", "--approve"]):
        done = gh(*gesture)
        assert done.stdout.strip() == f"args={' '.join(gesture)}", "said, never refused"
        assert "as agent scout's App" in done.stderr and "their own terminal" in done.stderr, done.stderr
    quiet = gh("pr", "list")
    assert quiet.stdout.strip() == "args=pr list" and "recorded at the forge" not in quiet.stderr


def _person(tmp_path, monkeypatch, netrc: str) -> None:
    person = tmp_path / "person"
    person.mkdir()
    (person / ".netrc").write_text(netrc)
    (person / ".netrc").chmod(0o600)
    monkeypatch.setenv("HOME", str(person))


def _ls_remote() -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "napkinstack", "agent", "run", "scout", "--", "git", "ls-remote",
                           "origin"], capture_output=True, text=True, timeout=60)


def test_git_over_https_hands_the_app_s_token_never_the_config_the_person_s_shell_injects(
        forge, project, tmp_path, monkeypatch):
    import base64

    assert agent.add(project, "scout", browser=Browser()) == 0
    _git("remote", "set-url", "origin", REMOTE("acme/demo"), cwd=project.parent / "demo-scout")
    _person(tmp_path, monkeypatch, "machine elsewhere.example login person password PERSONSECRET\n")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "http.extraHeader")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "Authorization: Basic cGVyc29uOklOSkVDVEVE")
    _ls_remote()
    handed = [base64.b64decode(auth.split()[1]).decode() for auth in Forge.git_auth if auth]
    assert "x-access-token:ghs_installation-token" in handed, handed
    assert all(one.startswith("x-access-token:") and "PERSONSECRET" not in one for one in handed), handed
    assert not any("cGVyc29uOklOSkVDVEVE" in (auth or "") for auth in Forge.git_auth), "the injected header went out"


@pytest.mark.parametrize("entry", ["machine 127.0.0.1 login person password PERSONSECRET\n",
                                   "default login person password PERSONSECRET\n"])
def test_a_netrc_login_for_the_forge_stops_the_agent_before_git_can_hand_it_over(
        forge, project, tmp_path, monkeypatch, entry, capsys):
    """libcurl reads ~/.netrc whatever git's configuration; some versions send its password under the
    address's own user (seen on CI). Nothing in the clone can stop it: the agent does not start."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    _git("remote", "set-url", "origin", REMOTE("acme/demo"), cwd=project.parent / "demo-scout")
    _person(tmp_path, monkeypatch, entry)
    refused = _ls_remote()
    assert refused.returncode == 1 and ".netrc holds a login for 127.0.0.1" in refused.stdout, refused.stdout
    assert not Forge.git_auth, "git never ran"
    assert agent.add(project, "scout", browser=Browser()) == 1
    assert ".netrc holds a login" in capsys.readouterr().out


def test_the_helper_calls_the_engine_that_made_it_not_another_on_the_path(forge, project):
    assert agent.add(project, "scout", browser=Browser()) == 0
    helper = _git("config", "--local", "--get-all", "credential.helper", cwd=project.parent / "demo-scout")
    assert Path(sys.executable).as_posix() in helper and "-m napkinstack agent credential scout" in helper


def test_a_folder_that_is_not_this_agent_s_clone_is_refused(forge, project, capsys):
    (project.parent / "demo-scout").mkdir()
    assert agent.add(project, "scout", browser=Browser()) == 1
    assert "is not this agent's clone" in capsys.readouterr().out


def test_an_agent_already_on_another_repository_is_refused(forge, project, capsys):
    assert agent.add(project, "scout", browser=Browser()) == 0
    (project / ".copier-answers.yml").write_text("forge: github\ngithub_repo: acme/other\n", encoding="utf-8")
    assert agent.add(project, "scout", browser=Browser()) == 1
    assert "already works on acme/demo" in capsys.readouterr().out


def test_a_push_the_forge_would_refuse_fails_the_command(forge, project, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(agent, "remote", lambda repo: str(tmp_path / "no-such-remote.git"))
    clone = project.parent / "demo-scout"
    _git("clone", "-q", str(tmp_path / "remote.git"), str(clone))
    _git("config", "nstack.agent", "scout", cwd=clone)
    _git("remote", "set-url", "origin", str(tmp_path / "no-such-remote.git"), cwd=clone)
    assert agent.add(project, "scout", browser=Browser()) == 1
    assert "cannot push as the App" in capsys.readouterr().out


@pytest.mark.skipif(os.name != "posix", reason="POSIX modes")
def test_the_agent_s_folder_is_the_person_s_alone(forge, project):
    assert agent.add(project, "scout", browser=Browser()) == 0
    assert (Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout").stat().st_mode & 0o777 == 0o700


# D199: an agent knows what it is, and its tool works from the first run.

def _run(*args: str, env: dict | None = None, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "napkinstack", "agent", *args], capture_output=True, text=True,
                          env=env, cwd=cwd)


def _checkout(tmp_path, name: str, email: str) -> Path:
    """A checkout whose own git configuration names who commits there."""
    root = tmp_path / "checkout"
    root.mkdir()
    _git("init", "-q", cwd=root)
    _git("config", "--local", "user.name", name, cwd=root)
    _git("config", "--local", "user.email", email, cwd=root)
    return root


def _claude_stand_in(tmp_path, monkeypatch) -> None:
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "claude").write_text('#!/bin/sh\nfor a in "$@"; do echo "arg=$a"; done\n')
    (tools / "claude").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}{os.pathsep}{os.environ['PATH']}")


def test_run_says_what_the_agent_gets_and_what_it_keeps_of_the_person(forge, project):
    assert agent.add(project, "scout", browser=Browser()) == 0
    done = _run("run", "scout", "--", sys.executable, "-c", "print('the agent speaks')")
    assert done.returncode == 0 and done.stdout == "the agent speaks\n", "the agent's own output is untouched"
    said = done.stderr
    assert "Agent scout: demo-scout[bot] on acme/demo" in said
    assert "removed: your tokens, SSH agent and git configuration" in said
    assert "kept: your agent tool's own configuration" in said and "nstack agent status" in said


_SCOPE = "import os; print(os.environ.get('NSTACK_AGENT_REPOS'))"


def test_a_run_reaches_the_installation_and_checks_its_own_repository_first(forge, project, monkeypatch):
    """#726: unnarrowed, the run checks its own repository once, then every mint asks for the whole
    installation; a scope left in the person's shell does not narrow it."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    monkeypatch.setenv("NSTACK_AGENT_REPOS", "left-over")
    Forge.token_bodies.clear()
    done = _run("run", "scout", "--", sys.executable, "-c", _SCOPE)
    assert done.returncode == 0 and done.stdout == "None\n", done.stderr
    assert Forge.token_bodies == [{"repositories": ["demo"]}], "one check of its own repository, before it starts"
    assert "tokens: every repository the App is installed on" in done.stderr
    assert "--repo <name>" in done.stderr


def test_repo_narrows_the_run_to_its_own_repository_and_those_named(forge, project):
    """#726: --repo, before or after the name, by name or owner/name, repeated, kept in the run's
    environment for git's helper and the gh shim; the agent's own repository is always kept."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    Forge.reachable = {"demo", "site", "docs"}
    Forge.token_bodies.clear()
    done = _run("run", "--repo", "acme/site", "scout", "--repo", "docs", "--repo=Site", "--", sys.executable, "-c", _SCOPE)
    assert done.returncode == 0 and done.stdout == "site,docs\n", done.stderr
    assert Forge.token_bodies == [{"repositories": ["demo", "site", "docs"]}]
    assert "tokens: acme/demo, acme/site, acme/docs alone (--repo)" in done.stderr
    done = _run("status", env={**agent._environment("scout", ["site"])})
    assert "tokens: acme/demo, acme/site alone (--repo)" in done.stdout, done.stdout


def test_repo_refuses_another_owner_and_a_repository_the_app_is_not_installed_on(forge, project):
    """#726: another owner is another installation; a name the installation does not hold fails
    before the agent starts, with the gesture that installs the App there."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    started = "print('started')"
    done = _run("run", "scout", "--repo", "other/site", "--", sys.executable, "-c", started)
    assert done.returncode == 1 and "started" not in done.stdout
    assert "--repo other/site: a repository of acme" in done.stdout and "nstack agent add" in done.stdout
    done = _run("run", "scout", "--repo", "site", "--", sys.executable, "-c", started)
    assert done.returncode == 1 and "started" not in done.stdout
    assert "narrows its tokens to acme/site beside acme/demo" in done.stdout
    assert "/apps/demo-scout/installations/new" in done.stdout, done.stdout


@pytest.mark.parametrize("args", [["--repo"], ["--repo", "acme/"], ["--repo", "/"], ["--repo=", "--"],
                                  ["--repo", "--", "--", "x"]])
def test_repo_with_no_name_is_refused_never_started_as_a_command(forge, project, args):
    """A trailing --repo, an empty one, `--` given as one, or an owner with no name: refused, before
    anything starts — never a run narrowed to its own repository by accident, never `--repo` run."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    done = _run("run", "scout", *args, sys.executable, "-c", "print('started')")
    assert done.returncode != 0 and "started" not in done.stdout, (args, done.stdout, done.stderr)
    said = done.stdout + done.stderr
    assert "--repo needs a name" in said or "expected one argument" in said, (args, said)


def test_repo_naming_its_own_repository_narrows_to_it_alone(forge, project):
    assert agent.add(project, "scout", browser=Browser()) == 0
    Forge.token_bodies.clear()
    done = _run("run", "scout", "--repo", "demo", "--", sys.executable, "-c", _SCOPE)
    assert done.returncode == 0 and done.stdout == "demo\n", done.stderr
    assert Forge.token_bodies == [{"repositories": ["demo"]}]
    assert "tokens: acme/demo alone (--repo)" in done.stderr, done.stderr


def test_a_run_against_an_unreachable_forge_starts_and_says_it_checked_nothing(forge, project, monkeypatch):
    """Offline, the check before a run cannot be made: the run starts, as it did before the check."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    with socket.socket() as closed:
        closed.bind(("127.0.0.1", 0))
        port = closed.getsockname()[1]
    monkeypatch.setenv("GITHUB_API_URL", f"http://127.0.0.1:{port}")
    done = _run("run", "scout", "--", sys.executable, "-c", "print('started')")
    assert done.returncode == 0 and done.stdout == "started\n", done.stdout + done.stderr
    assert "not checked: the forge is unreachable" in done.stdout + done.stderr


def _silent(monkeypatch) -> None:
    with socket.socket() as closed:
        closed.bind(("127.0.0.1", 0))
        port = closed.getsockname()[1]
    monkeypatch.setenv("GITHUB_API_URL", f"http://127.0.0.1:{port}")


@pytest.mark.parametrize("installed", [True, False], ids=["its token", "its installation"])
def test_a_forge_that_gives_no_answer_is_never_a_moved_repository_nor_a_removed_app(
        forge, project, monkeypatch, capsys, installed):
    """D416, #800: git's helper named the installation when the network was down for a few seconds."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    if not installed:
        app = agent._load("scout")
        del app["installation"]
        agent._save(app)
    _silent(monkeypatch)
    capsys.readouterr()
    assert agent.mint("scout", out=sys.stderr) is None
    printed, said = capsys.readouterr()
    assert printed == "", "git's helper and the gh shim read a token there"
    assert "FAIL [agent] the forge gave no answer" in said and "try again" in said, said
    assert "still installed" not in said and "another owner" not in said and "not installed" not in said, said


@pytest.mark.parametrize("status", [429, 500, 503])
def test_a_forge_in_failure_is_said_with_its_status_and_a_refusal_keeps_its_advice(
        forge, project, monkeypatch, capsys, status):
    assert agent.add(project, "scout", browser=Browser()) == 0
    monkeypatch.setattr(agent, "_scoped", lambda app, narrowed=None: (status, None))
    capsys.readouterr()
    assert agent.mint("scout") is None
    said = capsys.readouterr().out
    assert f"HTTP {status}" in said and "try again" in said and "still installed" not in said, said
    for refused in (403, 404):
        monkeypatch.setattr(agent, "_scoped", lambda app, narrowed=None, refused=refused: (refused, None))
        assert agent.mint("scout") is None
        said = capsys.readouterr().out
        assert f"(HTTP {refused})" in said and "still installed on acme/demo" in said, said


def test_adding_an_agent_again_while_the_forge_is_silent_opens_no_installation_page(forge, project, monkeypatch, capsys):
    assert agent.add(project, "scout", browser=Browser()) == 0
    _silent(monkeypatch)
    capsys.readouterr()
    opened = []
    assert agent.add(project, "scout", browser=opened.append) == 1
    said = capsys.readouterr().out
    assert "the forge gave no answer" in said and "not installed" not in said and opened == [], (said, opened)


def test_a_forge_that_drops_while_a_new_agent_waits_says_the_app_is_kept(forge, project, monkeypatch, capsys):
    monkeypatch.setattr(agent, "_installation", lambda app: (0, None))
    assert agent.add(project, "scout", browser=Browser()) == 1
    said = capsys.readouterr().out
    assert "the forge gave no answer" in said and "the App is kept" in said, said
    assert "run nstack agent add scout again" in said and "not installed on" not in said, said


def test_an_unnarrowed_run_whose_app_was_uninstalled_fails_before_it_starts(forge, project):
    assert agent.add(project, "scout", browser=Browser()) == 0
    Forge.installed = False
    done = _run("run", "scout", "--", sys.executable, "-c", "print('started')")
    assert done.returncode == 1 and "started" not in done.stdout
    assert "minted no token for demo-scout on acme/demo (HTTP 404)" in done.stdout, done.stdout
    assert "--repo" not in done.stdout.split("Action:")[0], "an unnarrowed run names no --repo"


def test_the_credential_helper_in_a_narrowed_run_asks_for_the_narrowed_repositories(forge, project):
    assert agent.add(project, "scout", browser=Browser()) == 0
    Forge.reachable = {"demo", "site"}
    Forge.token_bodies.clear()
    host = urllib.parse.urlsplit(forge).netloc
    helper = (f"import subprocess, sys; print(subprocess.run([sys.executable, '-m', 'napkinstack', 'agent', "
              f"'credential', 'scout', 'get'], input='protocol=https\\nhost={host}\\n\\n', capture_output=True, "
              f"text=True).stdout, end='')")
    done = _run("run", "scout", "--repo", "site", "--", sys.executable, "-c", helper)
    assert done.returncode == 0 and "password=ghs_installation-token" in done.stdout, done.stdout + done.stderr
    assert Forge.token_bodies == [{"repositories": ["demo", "site"]}] * 2, "the check, then the helper: narrowed"


def test_a_run_follows_a_rename_and_starts_on_the_new_name(forge, project):
    """#559 through a run: the check before it starts follows the rename; the start line names the new one."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    path = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout" / "app.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), "repo": "acme/formerly"}))
    done = _run("run", "scout", "--", sys.executable, "-c", "print('started')")
    assert done.returncode == 0 and done.stdout.endswith("started\n"), done.stdout + done.stderr
    assert "acme/formerly is now acme/demo" in done.stdout + done.stderr
    assert "demo-scout[bot] on acme/demo" in done.stderr, done.stderr
    assert json.loads(path.read_text())["repo"] == "acme/demo"


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for claude")
def test_claude_gets_settings_of_the_agent_s_own_that_keep_the_sandbox(forge, project, tmp_path, monkeypatch):
    _claude_stand_in(tmp_path, monkeypatch)
    for name in ("UV_CACHE_DIR", "PRE_COMMIT_HOME", "XDG_CACHE_HOME"):
        monkeypatch.delenv(name, raising=False)
    assert agent.add(project, "scout", browser=Browser()) == 0
    done = _run("run", "scout", "--", "claude", "-p", "review #1")
    assert done.returncode == 0, done.stderr
    args = [line[4:] for line in done.stdout.splitlines()]
    home = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout"
    assert args == ["--settings", str(home / "claude-settings.json"), "-p", "review #1"]
    settings = json.loads((home / "claude-settings.json").read_text())
    host = urllib.parse.urlsplit(forge).hostname  # the test's forge serves web and API on one host
    person = Path.home() / ".cache"
    assert settings == {"sandbox": {"network": {"allowedDomains": [host]},
                                    "filesystem": {"allowWrite": [str(home / "gh"), str(home / "cache")]}},
                        "env": {"GIT_HTTP_PROXY_AUTHMETHOD": "basic", "XDG_CACHE_HOME": str(home / "cache"),
                                "UV_CACHE_DIR": str(person / "uv"), "PRE_COMMIT_HOME": str(person / "pre-commit")}}, \
        "the forge's hosts, the agent's gh folder and its own cache, nothing more; no Unix socket; the sandbox never switched"
    assert (home / "cache").is_dir(), "builds and tests write their caches there (D212)"
    assert "--settings" in done.stderr and "sandbox" in done.stderr
    assert "Unix sockets" not in done.stderr


def _skills_on_main(project: Path, text: str) -> None:
    """A Claude Code skill committed on the remote's main, as `nstack update` commits them (ADR-0011)."""
    folder = project / ".claude" / "skills" / "kept"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "SKILL.md").write_text(text, encoding="utf-8")
    _git("-c", "user.name=P", "-c", "user.email=p@example.com", "add", "-A", cwd=project)
    _git("-c", "user.name=P", "-c", "user.email=p@example.com", "commit", "-qm", "skills", cwd=project)
    _git("push", "-q", str(project.parent / "remote.git"), "main", cwd=project)


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for claude and the sandbox's placeholder")
def test_the_committed_skills_never_stop_a_merge_in_the_agent_s_sandbox(forge, project, tmp_path, monkeypatch):
    """D261 (#477): Claude Code's sandbox write-protects .claude/skills/, so git could not write the
    committed skills there: a merge of main bringing new ones stopped. Run leaves that folder out of the
    clone's working tree, and hands Claude Code the default branch's skills from a folder of its own."""
    _claude_stand_in(tmp_path, monkeypatch)
    _skills_on_main(project, "v1\n")
    assert agent.add(project, "scout", browser=Browser()) == 0
    clone = project.parent / "demo-scout"
    done = _run("run", "scout", "--", "claude")
    assert done.returncode == 0, done.stderr
    beside = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout" / "skills"
    # D310 (#578): --add-dir asks Claude Code's trust question at every start; a plugin of the session does not.
    assert ["--plugin-dir", str(beside)] == [line[4:] for line in done.stdout.splitlines()][2:4]
    assert "--add-dir" not in done.stdout
    assert json.loads((beside / ".claude-plugin/plugin.json").read_text()) == {"name": "project"}
    assert (beside / "skills/kept/SKILL.md").read_text() == "v1\n"
    assert not (beside / ".claude").exists(), "only the plugin's layout: no second copy Claude Code would not read"
    assert "project:<skill>" in done.stderr
    assert "left out of the clone's working tree" in done.stderr
    # In the session: the sandbox lays a placeholder there; main brings new skills.
    (clone / ".claude").mkdir(exist_ok=True)
    os.mkfifo(clone / ".claude" / "skills")
    _git("switch", "-q", "-c", "d1-work", cwd=clone)
    _skills_on_main(project, "v2\n")
    _git("fetch", "-q", cwd=clone)
    merged = subprocess.run(["git", "merge", "-q", "--no-edit", "origin/main"], cwd=clone, capture_output=True, text=True,
                            env={**os.environ, "GIT_AUTHOR_NAME": "A", "GIT_AUTHOR_EMAIL": "a@example.com",
                                 "GIT_COMMITTER_NAME": "A", "GIT_COMMITTER_EMAIL": "a@example.com"})
    assert merged.returncode == 0, merged.stderr
    assert _git("show", "HEAD:.claude/skills/kept/SKILL.md", cwd=clone) == "v2", "in the commits, never dropped"
    assert _git("status", "--porcelain", cwd=clone) == "", "the placeholder is no change of the agent's"
    done = _run("run", "scout", "--", "claude")
    assert (beside / "skills/kept/SKILL.md").read_text() == "v2\n", "the new skills at its next run"


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for claude and the sandbox's placeholder")
def test_skills_that_lost_their_skip_worktree_bit_are_left_out_again_at_each_run(forge, project, tmp_path, monkeypatch):
    """D311 (#584): the consumer project's five agents' clones still had the sparse patterns, but their
    skills had lost the skip-worktree bit: git showed them deleted, and pre-commit's stash, writing
    them back into the sandbox's mask, stopped the commit. Each run sets the bit again, also while
    the sandbox's placeholder stands, where git's reapply leaves them."""
    _claude_stand_in(tmp_path, monkeypatch)
    _skills_on_main(project, "v1\n")
    assert agent.add(project, "scout", browser=Browser()) == 0
    clone = project.parent / "demo-scout"
    skill = ".claude/skills/kept/SKILL.md"
    assert _run("run", "scout", "--", "claude").returncode == 0
    for placeholder in (False, True):
        if placeholder:
            (clone / ".claude").mkdir(exist_ok=True)
            os.mkfifo(clone / ".claude" / "skills")
        _git("update-index", "--no-skip-worktree", skill, cwd=clone)
        assert _git("status", "--porcelain", cwd=clone) == f"D {skill}", "the bit lost: git sees them deleted"
        done = _run("run", "scout", "--", "claude")
        assert done.returncode == 0, done.stderr
        assert _git("ls-files", "-v", "--", skill, cwd=clone) == f"S {skill}", placeholder
        assert _git("status", "--porcelain", cwd=clone) == "", placeholder
        assert "left out of the clone's working tree" in done.stderr and "NOT left out" not in done.stderr
    (clone / ".claude" / "skills").unlink()
    _git("config", "sparse.expectFilesOutsideOfPatterns", "true", cwd=clone)  # git then keeps a present file's bit
    _git("update-index", "--no-skip-worktree", skill, cwd=clone)
    (clone / skill).parent.mkdir(parents=True)
    (clone / skill).write_text("mine\n", encoding="utf-8")
    done = _run("run", "scout", "--", "claude")
    assert _git("status", "--porcelain", cwd=clone) == f"M {skill}", "a skill the clone changed is never hidden"
    assert "NOT left out of the clone" in done.stderr and skill in done.stderr


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for claude")
def test_skills_that_cannot_be_laid_never_stop_the_agent_from_starting(forge, project, tmp_path, monkeypatch):
    """D261: an archive git leaves empty (export-ignore) or a link out of the folder is said, the agent
    started without them; a skill the clone changed is said kept, never "left out"."""
    _claude_stand_in(tmp_path, monkeypatch)
    (project / ".gitattributes").write_text(".claude export-ignore\n", encoding="utf-8")
    _skills_on_main(project, "v1\n")
    assert agent.add(project, "scout", browser=Browser()) == 0
    done = _run("run", "scout", "--", "claude")
    assert done.returncode == 0, done.stderr
    assert "--plugin-dir" not in done.stdout and "could not be laid for the agent" in done.stderr
    assert "the archive holds no skill" in done.stderr

    clone = project.parent / "demo-scout"
    _git("sparse-checkout", "disable", cwd=clone)
    (clone / ".claude/skills/kept/SKILL.md").write_text("mine\n", encoding="utf-8")
    _git("config", "--worktree", "--unset", "core.sparseCheckout", cwd=clone)
    done = _run("run", "scout", "--", "claude")
    assert "NOT left out of the clone" in done.stderr and ".claude/skills/kept/SKILL.md" in done.stderr


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for claude and a symbolic link")
def test_a_committed_link_never_reaches_out_of_the_agent_s_skills(forge, project, tmp_path, monkeypatch):
    """D310: laid as a plugin, the skills sit one level below the agent's folder, which holds its key:
    a committed link climbing out of the skills is refused, and the agent starts without them."""
    _claude_stand_in(tmp_path, monkeypatch)
    folder = project / ".claude" / "skills" / "kept"
    folder.mkdir(parents=True)
    (folder / "SKILL.md").symlink_to("../../../key.pem")
    _git("-c", "user.name=P", "-c", "user.email=p@example.com", "add", "-A", cwd=project)
    _git("-c", "user.name=P", "-c", "user.email=p@example.com", "commit", "-qm", "link", cwd=project)
    _git("push", "-q", str(project.parent / "remote.git"), "main", cwd=project)
    assert agent.add(project, "scout", browser=Browser()) == 0
    done = _run("run", "scout", "--", "claude")
    assert done.returncode == 0, done.stderr
    assert "--plugin-dir" not in done.stdout and "could not be laid for the agent" in done.stderr
    beside = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout" / "skills"
    assert not (beside / "skills" / "kept" / "SKILL.md").is_symlink()


def test_a_clone_that_does_not_know_its_default_branch_is_told_how(forge, project):
    assert agent.add(project, "scout", browser=Browser()) == 0
    clone = project.parent / "demo-scout"
    _git("remote", "set-head", "origin", "-d", cwd=clone)
    args, said = agent._skills_beside("scout", clone)
    assert args == [] and "git remote set-head origin --auto" in said


def test_uv_and_pre_commit_keep_the_person_s_warm_caches(forge, project, monkeypatch, tmp_path):
    """D212: the sandbox opens no package index; an empty cache would send uv and pre-commit there.
    They keep the person's own: the value they set, else the one their XDG_CACHE_HOME gives."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    monkeypatch.setenv("UV_CACHE_DIR", str(tmp_path / "uv-of-the-person"))
    monkeypatch.delenv("PRE_COMMIT_HOME", raising=False)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg"))
    env = json.loads(agent._claude_settings("scout").read_text())["env"]
    assert env["UV_CACHE_DIR"] == str(tmp_path / "uv-of-the-person")
    assert env["PRE_COMMIT_HOME"] == str(tmp_path / "xdg" / "pre-commit")
    assert env["XDG_CACHE_HOME"] == str(Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout" / "cache")


def test_an_agent_s_sandbox_denies_reading_its_siblings_keys_never_their_notes(forge, project):
    """D406, #780: on one OS user every agent's session could open every sibling's key.pem and mint
    its tokens. The settings run lays deny reading each sibling's key and gh folder, as Read rules: the
    tool applies those to its own file tools and adds them to its sandbox, while sandbox.filesystem.denyRead
    binds sandboxed commands alone, and its Read tool still opened the key. The agent's own
    key stays readable (its shim and credential helper mint from it), and a sibling's cache — where a
    coordinator reads its resume note — stays readable. The person's own entries are kept."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    agents = Path(os.environ["NSTACK_AGENTS_HOME"])
    for sibling in ("checker", "lander"):
        (agents / sibling / "gh").mkdir(parents=True)
        (agents / sibling / "cache").mkdir()
        (agents / sibling / "key.pem").write_text("k", encoding="utf-8")
        (agents / sibling / "cache" / f"handoff-{sibling}.md").write_text("note", encoding="utf-8")
    path = agent._claude_settings("scout")
    settings = json.loads(path.read_text())
    denied = settings["permissions"]["deny"]
    # `//` anchors a rule at the root of the filesystem; a single slash would be the settings' folder
    assert sorted(denied) == sorted(f"Read(/{agents / s / f})" for s in ("checker", "lander") for f in ("key.pem", "gh/**")), denied
    assert denied[0].startswith("Read(//") and "denyRead" not in settings["sandbox"]["filesystem"], settings
    assert not any(str(agents / "scout") in entry for entry in denied), "its own key must stay readable"
    assert not any("cache" in entry for entry in denied), "a peer's resume note must stay readable"
    settings["permissions"]["deny"].append("Read(secrets/**)")  # the person's: kept
    settings["permissions"]["allow"] = ["Bash(ls)"]
    settings["sandbox"]["filesystem"]["denyRead"] = ["~/.pgpass"]
    path.write_text(json.dumps(settings))
    (agents / "lander" / "key.pem").unlink()  # an agent removed: no longer denied
    again = json.loads(agent._claude_settings("scout").read_text())
    assert again["permissions"]["deny"] == ["Read(secrets/**)", f"Read(/{agents / 'checker' / 'key.pem'})",
                                            f"Read(/{agents / 'checker' / 'gh'}/**)"], again
    assert again["permissions"]["allow"] == ["Bash(ls)"] and again["sandbox"]["filesystem"]["denyRead"] == ["~/.pgpass"], again


def _sibling(agents: Path, name: str) -> Path:
    (agents / name).mkdir(parents=True)
    (agents / name / "key.pem").write_text("k", encoding="utf-8")
    return agents / name / "key.pem"


def test_a_sibling_whose_name_resembles_the_agent_s_is_denied_too(forge, project):
    assert agent.add(project, "scout", browser=Browser()) == 0
    agents = Path(os.environ["NSTACK_AGENTS_HOME"])
    for name in ("sco", "scout-2"):
        _sibling(agents, name)
    denied = json.loads(agent._claude_settings("scout").read_text())["permissions"]["deny"]
    assert {f"Read(/{agents / name / 'key.pem'})" for name in ("sco", "scout-2")} <= set(denied), denied


def test_the_last_sibling_removed_leaves_no_denial_and_the_person_s_rules_stay(forge, project):
    assert agent.add(project, "scout", browser=Browser()) == 0
    agents = Path(os.environ["NSTACK_AGENTS_HOME"])
    path = agent._claude_settings("scout")
    assert "permissions" not in json.loads(path.read_text()), "no sibling, nothing to deny"
    key = _sibling(agents, "checker")
    assert json.loads(agent._claude_settings("scout").read_text())["permissions"]["deny"]
    key.unlink()
    assert json.loads(agent._claude_settings("scout").read_text())["permissions"]["deny"] == []
    theirs = ["Read(//etc/x)", f"Read(/{agents}-old/**)", {"odd": 1}]
    path.write_text(json.dumps({"permissions": {"deny": theirs}}))
    assert json.loads(agent._claude_settings("scout").read_text())["permissions"]["deny"] == theirs


@pytest.mark.parametrize("given", [{"permissions": "x"}, {"permissions": {"deny": "x"}}])
def test_malformed_permissions_never_cost_the_denial(forge, project, capsys, given):
    assert agent.add(project, "scout", browser=Browser()) == 0
    _sibling(Path(os.environ["NSTACK_AGENTS_HOME"]), "checker")
    path = agent._claude_settings("scout")
    path.write_text(json.dumps(given))
    capsys.readouterr()
    assert len(json.loads(agent._claude_settings("scout").read_text())["permissions"]["deny"]) == 2
    assert json.loads(path.with_name("claude-settings.json.bak").read_text()) == given, "kept beside, not lost"
    assert "claude-settings.json.bak" in capsys.readouterr().err
    path.with_name("claude-settings.json.bak").unlink()
    agent._claude_settings("scout")
    assert not path.with_name("claude-settings.json.bak").exists() and not capsys.readouterr().err, "said once"


@pytest.mark.parametrize("given", ["x", ["Read(a)"], None, []])
def test_malformed_permissions_are_said_once_with_no_other_agent_too(forge, project, capsys, given):
    assert agent.add(project, "scout", browser=Browser()) == 0
    path = agent._claude_settings("scout")
    path.write_text(json.dumps({"permissions": given, "model": "m"}))
    capsys.readouterr()
    written = json.loads(agent._claude_settings("scout").read_text())
    assert "permissions" not in written and written["model"] == "m", written
    assert "claude-settings.json.bak" in capsys.readouterr().err
    kept = path.with_name("claude-settings.json.bak").read_text()
    assert json.loads(kept)["permissions"] == given
    agent._claude_settings("scout")
    assert not capsys.readouterr().err and path.with_name("claude-settings.json.bak").read_text() == kept, "said once"


def test_a_relative_agents_folder_is_denied_by_its_full_path(tmp_path, monkeypatch):
    """`Read(/agents/…)`, one slash, is read from the settings file's folder: it would deny nothing."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("NSTACK_AGENTS_HOME", "agents")
    _sibling(tmp_path / "agents", "checker")
    denied = json.loads(agent._claude_settings("scout").read_text())["permissions"]["deny"]
    assert denied[0] == f"Read(/{Path.cwd() / 'agents/checker/key.pem'})", denied


def _not_a_plain_private_key(pem: bytes) -> dict[str, bytes]:
    from cryptography.hazmat.primitives import serialization as form

    key = form.load_pem_private_key(pem, None)
    return {"with a passphrase": key.private_bytes(form.Encoding.PEM, form.PrivateFormat.PKCS8,
                                                   form.BestAvailableEncryption(b"secret")),
            "public": key.public_key().public_bytes(form.Encoding.PEM, form.PublicFormat.SubjectPublicKeyInfo)}


@pytest.mark.parametrize("held", ["absent", "empty", "blank", "not utf-8", "no key", "refused",
                                  "with a passphrase", "public"])
def test_a_key_this_session_cannot_read_is_said_never_a_traceback(forge, project, capsys, held):
    """D406: from an agent's session, a peer's key is denied, and its sandbox shows it missing, empty or refused.
    `add` says it too: it makes no key again for an App that exists, so the message never sends there."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    key = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout/key.pem"
    whole = key.read_bytes()
    key.unlink()
    if held == "refused":
        key.mkdir()  # an OSError other than absence, for any user, root included
    elif held != "absent":
        key.write_bytes({"empty": b"", "blank": b"\n", "not utf-8": b"\xff", "no key": b"k",
                         **_not_a_plain_private_key(whole)}[held])
    capsys.readouterr()
    assert agent.mint("scout", out=sys.stderr) is None
    done = capsys.readouterr()
    assert f"FAIL [agent] the key of scout cannot be used here: {key}" in done.err and not done.out, done
    slug = json.loads((key.parent / "app.json").read_text(encoding="utf-8"))["slug"]
    assert f"/apps/{slug}, App settings" in done.err, done.err
    assert "Action:" in done.err and "Generate a private key" in done.err and "nstack agent add" not in done.err, done.err
    assert agent.add(project, "scout", browser=Browser()) == 1
    assert "the key of scout cannot be used here" in capsys.readouterr().out
    if held == "refused":
        key.rmdir()
    key.write_bytes(whole)  # what the message says to do
    assert agent.mint("scout")


def test_the_person_s_keys_in_the_agent_s_settings_survive_a_run(forge, project, capsys):
    """D299, #561: run lays its own keys again and keeps the person's — model and effort set in the
    agent's file were lost at each start, and the agents ran on the person's own for a night."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    path = agent._claude_settings("scout")
    settings = json.loads(path.read_text())
    settings.update(model="sonnet", effortLevel="medium")
    settings["env"]["MINE"] = "1"
    settings["env"]["XDG_CACHE_HOME"] = "/elsewhere"  # its own: laid again
    settings["sandbox"]["enabled"] = True
    settings["sandbox"]["filesystem"]["denyRead"] = ["secrets/"]
    settings["sandbox"]["filesystem"]["allowWrite"] = ["/anywhere"]  # its own: laid again
    settings["sandbox"]["network"]["allowAllUnixSockets"] = True  # its own, whole: dropped
    path.write_text(json.dumps(settings))
    again = json.loads(agent._claude_settings("scout").read_text())
    assert (again["model"], again["effortLevel"], again["env"]["MINE"]) == ("sonnet", "medium", "1")
    assert again["sandbox"]["enabled"] is True and again["sandbox"]["filesystem"]["denyRead"] == ["secrets/"]
    assert again["env"]["XDG_CACHE_HOME"] == str(Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout" / "cache")
    assert "/anywhere" not in again["sandbox"]["filesystem"]["allowWrite"]
    assert "allowAllUnixSockets" not in again["sandbox"]["network"]
    for broken in ("{not json", "[1, 2]", '{"sandbox": [], "env": "x"}'):
        path.write_text(broken)
        assert json.loads(agent._claude_settings("scout").read_text())["env"]["GIT_HTTP_PROXY_AUTHMETHOD"] == "basic"
        if not broken.startswith('{"'):
            assert path.with_name("claude-settings.json.bak").read_text() == broken, "kept beside, not lost"
            assert "claude-settings.json.bak" in capsys.readouterr().err


def test_an_agent_made_before_a_rename_follows_it(forge, project, capsys, monkeypatch):
    """#559: the stored name is refused once the repository is renamed; the forge redirects it, so
    the agent follows, says so, stores the new name, and its token is still for that repository alone."""
    monkeypatch.setenv(agent.REPOS, "")  # as a run checks its own repository before it starts (#726)
    assert agent.add(project, "scout", browser=Browser()) == 0
    path = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout" / "app.json"
    app = json.loads(path.read_text())
    path.write_text(json.dumps({**app, "repo": "acme/formerly"}))
    Forge.token_bodies.clear()
    capsys.readouterr()
    assert agent.mint("scout") == "ghs_installation-token"
    assert "acme/formerly is now acme/demo" in capsys.readouterr().out  # the answers name acme/demo: nothing stale
    assert json.loads(path.read_text())["repo"] == "acme/demo"
    assert Forge.token_bodies == [{"repositories": ["formerly"]}, {"permissions": {"metadata": "read"}},
                                  {"repositories": ["demo"]}], "the read's token reads metadata alone"
    assert ("DELETE", "/installation/token") in Forge.calls, "and is revoked"
    Forge.token_bodies.clear()
    assert agent.mint("scout") == "ghs_installation-token" and Forge.token_bodies == [{"repositories": ["demo"]}]


def test_a_followed_rename_says_the_project_s_answers_still_name_the_old_one(forge, project, capsys, monkeypatch):
    """#559: status lists the agents of the answers' repository: until they are renamed, this one is not."""
    monkeypatch.setenv(agent.REPOS, "")  # as a run checks its own repository before it starts (#726)
    assert agent.add(project, "scout", browser=Browser()) == 0
    path = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout" / "app.json"
    app = json.loads(path.read_text())
    path.write_text(json.dumps({**app, "repo": "acme/formerly"}))
    (Path(app["clone"]) / ".copier-answers.yml").write_text("forge: github\ngithub_repo: acme/formerly\n")
    capsys.readouterr()
    assert agent.mint("scout") == "ghs_installation-token"
    assert "The project's answers still name acme/formerly" in capsys.readouterr().out


def test_a_name_the_forge_does_not_know_names_the_clone_s_origin(forge, project, capsys, monkeypatch):
    """#559: nothing redirects: the message says the stored name and the clone's origin, not only the App."""
    monkeypatch.setenv(agent.REPOS, "")  # as a run checks its own repository before it starts (#726)
    assert agent.add(project, "scout", browser=Browser()) == 0
    path = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout" / "app.json"
    app = json.loads(path.read_text())
    path.write_text(json.dumps({**app, "repo": "acme/gone"}))
    capsys.readouterr()
    assert agent.mint("scout") is None
    said = capsys.readouterr().out
    assert "on acme/gone (HTTP 422)" in said and "This clone's origin is" in said, said
    assert "nstack agent add scout-<repository>" in said, "the action add accepts, not one it refuses"
    assert json.loads(path.read_text())["repo"] == "acme/gone"


def test_a_repository_given_to_another_owner_is_not_followed(forge, project, capsys, monkeypatch):
    """#559: another owner is another installation: nothing stored, the person remakes the agent."""
    monkeypatch.setenv(agent.REPOS, "")  # as a run checks its own repository before it starts (#726)
    assert agent.add(project, "scout", browser=Browser()) == 0
    path = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout" / "app.json"
    app = json.loads(path.read_text())
    path.write_text(json.dumps({**app, "repo": "acme/given"}))
    capsys.readouterr()
    assert agent.mint("scout") is None
    assert "is now" not in capsys.readouterr().out
    assert json.loads(path.read_text())["repo"] == "acme/given"


def _answer_on_main(project: Path, text: str) -> None:
    """The project's answers file changed on the remote's main, as a merged pull request would."""
    (project / ".copier-answers.yml").write_text(text, encoding="utf-8")
    _git("-c", "user.name=P", "-c", "user.email=p@example.com", "commit", "-qam", "answer", cwd=project)
    _git("push", "-q", str(project.parent / "remote.git"), "main", cwd=project)


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for claude")
def test_unix_sockets_open_on_the_project_s_merged_answer_alone(forge, project, tmp_path, monkeypatch):
    """D212: every AF_UNIX socket is refused in the sandbox — no audio, no display, no bus for an
    end-to-end test. A project opens them by its answer, merged: the agent's own copy of the
    answers file opens nothing. Their risk, a socket such as docker.sock, is said."""
    _claude_stand_in(tmp_path, monkeypatch)
    assert agent.add(project, "scout", browser=Browser()) == 0
    home = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout"
    clone = project.parent / "demo-scout"
    answers = "forge: github\ngithub_repo: acme/demo\nagent_sockets: true\n"
    (clone / ".copier-answers.yml").write_text(answers, encoding="utf-8")  # the agent's word, not the project's
    done = _run("run", "scout", "--", "claude")
    assert done.returncode == 0, done.stderr
    assert "allowAllUnixSockets" not in json.loads((home / "claude-settings.json").read_text())["sandbox"]["network"]
    _git("checkout", "-q", "--", ".copier-answers.yml", cwd=clone)
    _answer_on_main(project, answers)
    _git("pull", "-q", cwd=clone)
    done = _run("run", "scout", "--", "claude")
    assert done.returncode == 0, done.stderr
    assert json.loads((home / "claude-settings.json").read_text())["sandbox"]["network"]["allowAllUnixSockets"] is True
    assert "Unix sockets: open (agent_sockets)" in done.stderr and "docker.sock" in done.stderr, \
        "the person is told what the answer opens"


def test_run_lets_the_agent_branch_and_push_without_writing_its_git_config(forge, project):
    """D212: the sandbox write-protects .git/config, so a tracking branch or `push -u` fails there.
    Set once by run, outside it: a branch made off origin/main tracks nothing, a plain push names it."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    clone = project.parent / "demo-scout"
    for _ in range(2):  # idempotent
        done = _run("run", "scout", "--", sys.executable, "-c", "")
        assert done.returncode == 0, done.stderr
    assert _git("config", "--local", "--get-all", "branch.autoSetupMerge", cwd=clone) == "false"
    assert _git("config", "--local", "--get-all", "push.default", cwd=clone) == "current"
    assert "git switch -c <branch> origin/main" in done.stderr and "git push" in done.stderr
    before = (clone / ".git" / "config").read_text()
    _git("switch", "-q", "-c", "d1-work", "origin/main", cwd=clone)
    assert (clone / ".git" / "config").read_text() == before, "no branch section written"


@pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="POSIX permissions, not root")
def test_run_from_inside_a_sandbox_does_not_rewrite_a_config_already_set(forge, project):
    """D212: a run started where .git/config cannot be written — a sandbox — still starts, once set."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    dot_git = project.parent / "demo-scout" / ".git"
    assert _run("run", "scout", "--", sys.executable, "-c", "").returncode == 0
    dot_git.chmod(0o555)  # git writes a config through a lock file beside it
    try:
        done = _run("run", "scout", "--", sys.executable, "-c", "print('started')")
    finally:
        dot_git.chmod(0o755)
    assert done.returncode == 0 and done.stdout == "started\n", done.stderr


def test_on_github_com_the_agent_s_settings_also_open_the_ci_logs_host(forge, project, monkeypatch):
    assert agent.add(project, "scout", browser=Browser()) == 0
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("GITHUB_API_URL", "https://api.github.com")
    settings = json.loads(agent._claude_settings("scout").read_text())
    # `gh run view --log` is redirected there by the API (seen 2026-11-03); a job's own log goes to
    # Azure blob storage, left closed: opening it would open every Azure account
    assert settings["sandbox"]["network"]["allowedDomains"] == [
        "api.github.com", "github.com", "results-receiver.actions.githubusercontent.com"]


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for claude")
def test_settings_the_person_gives_claude_are_kept_and_said(forge, project, tmp_path, monkeypatch):
    _claude_stand_in(tmp_path, monkeypatch)
    assert agent.add(project, "scout", browser=Browser()) == 0
    for given in (["--settings", "mine.json"], ["--settings=mine.json"]):
        done = _run("run", "scout", "--", "claude", *given)
        assert [line[4:] for line in done.stdout.splitlines()] == given
        assert "your --settings is kept" in done.stderr
        assert f"allowedDomains needs {urllib.parse.urlsplit(forge).hostname}." in done.stderr, \
            "the person is told the hosts their own settings must open"
        assert "other agents' keys and gh folders stay readable" in done.stderr, "and what their settings do not deny"


def test_the_agent_s_environment_names_its_gh_for_a_guard_hook(forge, project):
    """A person's hook against a bare gh lets the agent's through by this one comparison (07 §7):
    it holds wherever the agents' folder is — NSTACK_AGENTS_HOME, XDG_CONFIG_HOME or APPDATA."""
    assert agent.add(project, "scout", browser=Browser()) == 0
    env = agent._environment("scout")
    assert Path(env["GH_CONFIG_DIR"]).parent / "bin" / "gh" == Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout" / "bin" / "gh"


@pytest.mark.skipif(os.name != "posix", reason="a POSIX stand-in for gh")
def test_status_says_whether_gh_here_is_the_agent_s(forge, project, tmp_path, monkeypatch):
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "gh").write_text("#!/bin/sh\n")
    (tools / "gh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}{os.pathsep}{os.environ['PATH']}")
    assert agent.add(project, "scout", browser=Browser()) == 0
    shim = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout" / "bin" / "gh"
    assert f"gh: as the App ({shim})" in _run("status", env=dict(agent._environment("scout"))).stdout
    person = {k: v for k, v in os.environ.items() if k != "NSTACK_AGENT"}
    assert "gh here is not the agent" in _run("status", "scout", env=person).stdout


def test_status_tells_an_agent_who_it_is(forge, project):
    assert agent.add(project, "scout", browser=Browser()) == 0
    done = _run("status", env=dict(agent._environment("scout")))
    assert done.returncode == 0, done.stdout
    out = done.stdout
    assert "You are agent scout: demo-scout[bot], on acme/demo" in out
    assert str((project.parent / "demo-scout").resolve()) in out
    assert "hooks: none" in out  # the test project has no .pre-commit-config.yaml
    assert "this session: the agent's" in out


def test_status_lists_the_agents_for_a_person(forge, project, tmp_path):
    assert agent.add(project, "scout", browser=Browser()) == 0
    done = _run("status", "--all", env={k: v for k, v in os.environ.items() if k != "NSTACK_AGENT"},
                cwd=_checkout(tmp_path, "P", "p@example.com"))
    assert done.returncode == 0
    assert "scout" in done.stdout and "demo-scout[bot]" in done.stdout and "acme/demo" in done.stdout
    assert "this session: yours, not an agent's" in done.stdout


# D213: a session at one project's root was shown every project's agents — their names,
# repositories and folders — a leak between clients sharing a workstation. Scoped as
# kubectl scopes to a namespace, with --all for the workstation, as kubectl -A.
def test_status_shows_only_this_project_s_agents_unless_all(forge, project, tmp_path):
    assert agent.add(project, "scout", browser=Browser()) == 0
    other = agent._load("scout") | {"slug": "other-scout", "repo": "client/secret", "clone": str(tmp_path / "secret")}
    (Path(os.environ["NSTACK_AGENTS_HOME"]) / "spy").mkdir()
    (Path(os.environ["NSTACK_AGENTS_HOME"]) / "spy" / "app.json").write_text(json.dumps(other))
    person = {k: v for k, v in os.environ.items() if k != "NSTACK_AGENT"}
    here = _run("status", env=person, cwd=project).stdout
    assert "demo-scout[bot]" in here and "acme/demo" in here
    assert "client/secret" not in here and "spy" not in here and "secret" not in here, here
    assert "Agents on acme/demo" in here and "--all" in here
    everywhere = _run("status", "--all", env=person, cwd=project).stdout
    assert "client/secret" in everywhere and "acme/demo" in everywhere
    outside = _run("status", env=person, cwd=_checkout(tmp_path, "P", "p@example.com")).stdout
    assert "client/secret" not in outside and "acme/demo" not in outside, outside
    assert "not in a project" in outside and "--all" in outside
    (project / ".copier-answers.yml").write_text("forge: gitlab\n", encoding="utf-8")
    assert "no GitHub repository" in _run("status", env=person, cwd=project).stdout
    (project / ".copier-answers.yml").write_text("forge: [", encoding="utf-8")
    assert _run("status", env=person, cwd=project).returncode == 0


# D202 (#352): a session under an App made by hand commits as a bot, NSTACK_AGENT unset; it was
# told "yours, not an agent's", and an agent that believes it acts for the person may approve.
@pytest.mark.parametrize("name, email, said", [
    ("napkinstack-agent[bot]", "1+napkinstack-agent[bot]@users.noreply.github.com",
     "this session: commits as napkinstack-agent[bot], an App not made by nstack agent add"),
    ("Someone", "2+other[bot]@users.noreply.github.com",
     "this session: commits as 2+other[bot]@users.noreply.github.com, an App not made by nstack agent add"),
    ("demo-scout[bot]", "3+demo-scout[bot]@users.noreply.github.com",
     "this session: commits as demo-scout[bot], agent scout's App, without nstack agent run"),
], ids=["a hand-made App", "named by its email", "an agent's clone, not started as it"])
def test_a_session_that_commits_as_an_app_is_never_called_the_person_s(forge, project, tmp_path, name, email, said):
    assert agent.add(project, "scout", browser=Browser()) == 0
    done = _run("status", env={k: v for k, v in os.environ.items() if k != "NSTACK_AGENT"},
                cwd=_checkout(tmp_path, name, email))
    assert done.returncode == 0, done.stdout
    assert said in done.stdout and "yours, not an agent's" not in done.stdout, done.stdout


def test_status_of_an_agent_read_from_a_person_s_session_says_so(forge, project):
    assert agent.add(project, "scout", browser=Browser()) == 0
    done = _run("status", "scout", env={k: v for k, v in os.environ.items() if k != "NSTACK_AGENT"})
    assert done.returncode == 0
    assert "this session: not the agent's: start it with nstack agent run scout" in done.stdout


def test_status_of_an_unknown_agent_says_how_to_make_it(forge):
    done = _run("status", "nobody")
    assert done.returncode == 1 and "nstack agent add nobody" in done.stdout



# --- #456: an agent never commits under an identity git made up ---------------------------------

def _global(name: str, key: str) -> str:
    home = Path(os.environ["NSTACK_AGENTS_HOME"]) / name
    return subprocess.run(["git", "config", "--file", str(home / "gitconfig"), key],
                          capture_output=True, text=True).stdout.strip()


def test_the_agent_s_own_configuration_carries_its_identity_and_refuses_a_made_up_one(forge, project, tmp_path):
    assert agent.add(project, "scout", browser=Browser()) == 0
    assert _global("scout", "user.name") == "demo-scout[bot]"
    assert _global("scout", "user.email") == "9001+demo-scout[bot]@users.noreply.github.com"
    assert _global("scout", "user.useConfigOnly") == "true"
    # Another repository the agent makes: a --shared clone of its clone commits as the App.
    other = tmp_path / "shared"
    env = agent._environment("scout")
    subprocess.run(["git", "clone", "-q", "--shared", str(project.parent / "demo-scout"), str(other)],
                   env=env, check=True)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "--no-verify", "-m", "t"], cwd=other, env=env, check=True)
    who = subprocess.run(["git", "log", "-1", "--format=%an <%ae>|%cn <%ce>"], cwd=other, env=env,
                         capture_output=True, text=True, check=True).stdout.strip()
    assert who == "demo-scout[bot] <9001+demo-scout[bot]@users.noreply.github.com>|" \
                  "demo-scout[bot] <9001+demo-scout[bot]@users.noreply.github.com>", who


def test_run_writes_the_identity_of_an_agent_made_before_into_its_configuration(forge, project):
    assert agent.add(project, "scout", browser=Browser()) == 0
    home = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout"
    (home / "gitconfig").write_text("", encoding="utf-8")  # as nstack agent add left it before #456
    subprocess.run([sys.executable, "-m", "napkinstack", "agent", "run", "scout", "--", sys.executable, "-c", "pass"],
                   capture_output=True, text=True, check=True)
    assert _global("scout", "user.email") == "9001+demo-scout[bot]@users.noreply.github.com"
    assert _global("scout", "user.useConfigOnly") == "true"


def test_status_says_an_agent_whose_configuration_lacks_its_identity(forge, project, monkeypatch, capsys):
    assert agent.add(project, "scout", browser=Browser()) == 0
    home = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout"
    (home / "gitconfig").write_text("", encoding="utf-8")
    capsys.readouterr()
    agent.status("scout")
    out = capsys.readouterr().out
    assert "identity: missing from its own git configuration" in out and "nstack agent run scout" in out, out



def test_an_identity_missing_its_name_or_its_refusal_is_repaired(forge, project):
    assert agent.add(project, "scout", browser=Browser()) == 0
    home = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout"
    subprocess.run(["git", "config", "--file", str(home / "gitconfig"), "--unset", "user.useConfigOnly"], check=True)
    assert agent._declared("scout") == ""
    subprocess.run([sys.executable, "-m", "napkinstack", "agent", "run", "scout", "--", sys.executable, "-c", "pass"],
                   capture_output=True, text=True, check=True)
    assert _global("scout", "user.useConfigOnly") == "true"


# D382 (#736): a repository nstack init did not make — the framework's own — has no answers; its
# GitHub repository is read from origin, as the GitHub CLI does.
def test_without_answers_the_repository_is_read_from_origin(forge, project, capsys):
    (project / ".copier-answers.yml").unlink()
    _git("remote", "add", "origin", f"{forge}/acme/demo.git", cwd=project)
    code = agent.add(project, "scout", browser=Browser())
    out = capsys.readouterr().out
    assert code == 0, out
    assert "on acme/demo" in out


@pytest.mark.parametrize("url, repo", [
    ("https://github.com/acme/demo.git", "acme/demo"),
    ("https://github.com/acme/demo", "acme/demo"),
    ("https://x-access-token:abc@github.com/acme/demo.git", "acme/demo"),
    ("git@github.com:acme/demo.git", "acme/demo"),
    ("ssh://git@github.com/acme/demo.git", "acme/demo"),
    ("https://gitlab.com/acme/demo.git", None),
    ("https://github.com/acme/demo/extra", None),
    ("../demo.git", None),
    ("", None),
    ("https://GitHub.com:443/acme/demo.git/", "acme/demo"),
    ("ssh://git@github.com:22/acme/demo.git", "acme/demo"),
    ("C:/x/y", None),
    ("file:///srv/acme/demo.git", None),
    ("https://github.com/acme/.", None),
    ("https://github.com/../demo", None),
    ("git@github-work:acme/demo.git", None),  # an SSH host alias is not resolved: said in INSTALL
])
def test_origin_names_a_repository_only_on_the_forge(monkeypatch, url, repo):
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    assert agent._github_repository(url) == repo


def test_without_answers_or_an_origin_on_the_forge_add_says_both(forge, project, capsys):
    (project / ".copier-answers.yml").unlink()
    _git("remote", "add", "origin", "https://gitlab.example/acme/demo.git", cwd=project)
    assert agent.add(project, "scout", browser=Browser()) == 1
    out = capsys.readouterr().out
    assert "no .copier-answers.yml" in out and "origin" in out and "Action:" in out


def test_answers_still_win_over_origin(forge, project, capsys):
    (project / ".copier-answers.yml").write_text("forge: gitlab\n", encoding="utf-8")
    _git("remote", "add", "origin", f"{forge}/acme/demo.git", cwd=project)
    assert agent.add(project, "scout", browser=Browser()) == 1
    assert "not a project on GitHub" in capsys.readouterr().out


def test_origin_names_a_repository_on_an_enterprise_host(monkeypatch):
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://git.example.com")
    assert agent._github_repository("git@git.example.com:acme/demo.git") == "acme/demo"
    assert agent._github_repository("https://github.com/acme/demo.git") is None


def test_status_without_answers_lists_the_agents_of_origin_s_repository(forge, project, tmp_path):
    assert agent.add(project, "scout", browser=Browser()) == 0
    checkout = tmp_path / "plain"
    _git("init", "-q", str(checkout))
    _git("remote", "add", "origin", f"{forge}/acme/demo.git", cwd=checkout)
    person = {k: v for k, v in os.environ.items() if k != "NSTACK_AGENT"}
    here = _run("status", env=person, cwd=checkout).stdout
    assert "Agents on acme/demo" in here and "demo-scout[bot]" in here, here


def test_in_a_project_s_subfolder_its_answers_still_win_over_origin(forge, project):
    (project / ".copier-answers.yml").write_text("forge: gitlab\n", encoding="utf-8")
    _git("remote", "add", "origin", f"{forge}/acme/demo.git", cwd=project)
    (project / "src").mkdir()
    assert agent._project(project / "src") == ""


def test_a_followed_rename_says_the_clone_s_origin_where_there_are_no_answers(forge, project, capsys, monkeypatch):
    monkeypatch.setenv(agent.REPOS, "")
    assert agent.add(project, "scout", browser=Browser()) == 0
    path = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout" / "app.json"
    app = json.loads(path.read_text())
    path.write_text(json.dumps({**app, "repo": "acme/formerly"}))
    (Path(app["clone"]) / ".copier-answers.yml").unlink()
    _git("remote", "set-url", "origin", f"{forge}/acme/formerly.git", cwd=app["clone"])
    capsys.readouterr()
    assert agent.mint("scout") == "ghs_installation-token"
    said = capsys.readouterr().out
    assert "The clone's origin still names acme/formerly" in said and ".copier-answers.yml" not in said, said


def test_outside_the_session_takes_back_what_the_session_set(tmp_path, monkeypatch):
    """#741: a suite run inside `nstack agent run` read the session's NSTACK_AGENT, gh folder and shim.
    outside_session() takes them back and its shim off PATH; git keeps the agent's configuration."""
    monkeypatch.setenv("NSTACK_AGENTS_HOME", str(tmp_path))
    for key in agent.SESSION + agent.GIT_KEPT:
        monkeypatch.delenv(key, raising=False)
    before = dict(os.environ)
    inside = agent._environment("scout", ["site"])
    added = set(inside) - set(before)
    assert added == set(agent.SESSION) | set(agent.GIT_KEPT), "SESSION and GIT_KEPT name every variable it adds"
    outside = agent.outside_session(inside)
    assert outside["GIT_CONFIG_GLOBAL"] == inside["GIT_CONFIG_GLOBAL"], "git keeps the agent's configuration"
    assert not set(agent.SESSION) & set(outside)
    assert str(tmp_path / "scout" / "bin") not in outside["PATH"].split(os.pathsep)
    assert outside["PATH"] == before["PATH"]
    assert agent.outside_session(before) == before, "outside any session, nothing changes"
    monkeypatch.setenv("NSTACK_AGENTS_HOME", str(tmp_path / "elsewhere"))  # the session's folders, not ours
    assert str(tmp_path / "scout" / "bin") not in agent.outside_session(inside)["PATH"].split(os.pathsep)


def test_the_oracle_leaves_the_session_before_its_first_check(tmp_path, monkeypatch):
    """#741: run.sh unsets what the session set and drops its shim, as the tests' conftest does."""
    monkeypatch.setenv("NSTACK_AGENTS_HOME", str(tmp_path))
    inside = agent._environment("scout")
    shell = agent.outside_session_shell(inside)
    done = subprocess.run(["bash", "-c", shell + '\nenv'], env=inside, capture_output=True, text=True, check=True)
    seen = dict(line.split("=", 1) for line in done.stdout.splitlines() if "=" in line)
    assert not set(agent.SESSION) & set(seen), done.stdout
    assert str(tmp_path / "scout" / "bin") not in seen["PATH"].split(os.pathsep)
    assert agent.outside_session_shell({"PATH": "/usr/bin"}) == ""
    run_sh = (Path(__file__).parent / "run.sh").read_text(encoding="utf-8")
    prologue = run_sh.split("pytest -q")[0]
    assert "outside_session_shell" in prologue, "run.sh leaves the session before any check"
    assert re.search(r"^leave=\$\(uv run python .*\n(?:#.*\n)*eval \"\$leave\"$", prologue, re.M), \
        "assigned before eval: a failure inside eval \"$(...)\" would not stop run.sh under set -e"


@pytest.fixture(scope="module")
def _seen_by_a_module_fixture():
    return {key: os.environ.get(key) for key in agent.SESSION}, os.environ.get("PATH", "")


def test_no_test_sees_the_agent_session_it_runs_in(_seen_by_a_module_fixture):
    """#741: the conftest leaves the session before any fixture, a module's included — this test runs
    as any other, and sees no session. Started under one by the next test."""
    seen, path = _seen_by_a_module_fixture
    assert not set(agent.SESSION) & set(os.environ)
    assert not any(seen.values()), seen
    assert not any(Path(entry).name == "bin" and Path(entry).parent.parent == agent.home()
                   for entry in path.split(os.pathsep) if entry), path


def test_the_suite_started_in_a_session_runs_outside_it(tmp_path):
    """#741: the previous test, run by pytest in a simulated agent session — red without the conftest."""
    env = {**os.environ, "NSTACK_AGENTS_HOME": str(tmp_path)}
    (tmp_path / "scout" / "bin").mkdir(parents=True)
    saved = dict(os.environ)
    try:
        os.environ.update(env)
        inside = agent._environment("scout")
    finally:
        os.environ.clear()
        os.environ.update(saved)
    assert inside["NSTACK_AGENT"] == "scout" and str(tmp_path / "scout" / "bin") in inside["PATH"]
    done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                           f"{__file__}::test_no_test_sees_the_agent_session_it_runs_in"],
                          env=inside, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize("executable, why", [
    ("/srv/u/.cache/uv/archive-v0/Ab12/bin/python", "uvx"),
    ("/tmp/.tmpAgVKkD/archive-v0/Ab12/bin/python", "uvx"),
    ("/srv/u/.cache/uv/builds-v0/.tmp1/bin/python", "uvx"),
    ("/srv/u/.local/share/pipx/.cache/0a1b/bin/python", "pipx run"),
    ("/srv/u/.cache/pipx/0a1b/bin/python", "pipx run"),
    ("/srv/u/Library/Caches/pipx/0a1b/bin/python", "pipx run"),  # macOS
    ("D:/srv/u/AppData/Local/pipx/pipx/Cache/0a1b/Scripts/python.exe", "pipx run"),  # Windows
    ("/var/cache/pipx/0a1b/bin/python", "pipx run"),  # XDG_CACHE_HOME elsewhere
    ("/srv/u/.local/share/uv/tools/napkinstack/bin/python", None),
    ("/srv/u/.local/share/pipx/venvs/napkinstack/bin/python", None),  # pipx install: kept
    ("/work/project/.venv/bin/python", None),
])
def test_an_engine_that_will_not_outlive_its_command_is_told(executable, why):
    """#739: uvx and pipx run keep their environment in a cache they may remove — `--no-cache` at exit."""
    said = agent._disposable(executable)
    assert (said is None) if why is None else (why in said), said


def test_a_pipx_run_environment_is_told_by_its_expiry_file_wherever_pipx_keeps_it(tmp_path):
    """#747's verifier: PIPX_HOME chosen by a person puts pipx run's cache anywhere; pipx writes
    `pipx_expiry` at the root of every environment it runs, never in one it installs."""
    python = tmp_path / "opt" / "tools" / ".cache" / "0a1b" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.touch()
    assert agent._disposable(str(python)) is None
    (python.parent.parent / "pipx_expiry").touch()
    assert "pipx run" in agent._disposable(str(python))


def test_the_repair_is_said_alike_everywhere_with_the_hooks_own_pre_commit():
    """#747's verifier: the shim, the helper and status named another install than add's FAIL; without
    pre-commit installed beside the engine, the hooks' fallback to the PATH finds none."""
    said = agent._gone("scout", "/x/bin/python")
    assert agent.REPAIR.format(name="scout") in said
    assert "--with-executables-from pre-commit" in agent.REPAIR and "napkinstack==" in agent.REPAIR
    assert "(" not in said and ")" not in said, "a Windows .cmd block would end at one"


def test_a_cmd_echo_keeps_a_path_with_parentheses_or_an_ampersand_inside_its_block():
    """#747's verifier: `C:\\Program Files (x86)\\…` ended the .cmd shim's block at its `)`."""
    escaped = agent._cmd_echo("C:/Program Files (x86)/a&b/python.exe | <x> ^ %PATH%")
    assert escaped == "C:/Program Files ^(x86^)/a^&b/python.exe ^| ^<x^> ^^ %%PATH%%", escaped


def test_add_refuses_to_write_a_disposable_engine_into_files_that_outlive_it(forge, project, monkeypatch, capsys):
    """#739: the shim, the credential helper and the hooks call the engine back by its interpreter."""
    monkeypatch.setattr(sys, "executable", "/tmp/.tmpAgVKkD/archive-v0/Ab12/bin/python")
    assert agent.add(project, "scout", browser=Browser()) == 1
    out = capsys.readouterr()
    said = out.out + out.err
    assert "FAIL [agent]" in said and "uvx" in said and "uv tool install" in said and "uv run nstack" in said, said
    assert not Forge.calls, "refused before the forge is asked"


def _dead(tmp_path) -> str:
    return str(tmp_path / "gone" / "bin" / "python")


def test_a_shim_and_a_helper_whose_engine_is_gone_say_the_repair(forge, project, tmp_path, monkeypatch):
    """#739: a shell error naming a temporary path was all the person saw."""
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "gh").write_text('#!/bin/sh\necho "args=$*"\n')
    (tools / "gh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}{os.pathsep}{os.environ['PATH']}")
    assert agent.add(project, "scout", browser=Browser()) == 0
    with monkeypatch.context() as gone:
        gone.setattr(sys, "executable", _dead(tmp_path))
        assert agent._shim("scout")
        helper = agent._helper("scout")
    shim = Path(os.environ["NSTACK_AGENTS_HOME"]) / "scout" / "bin" / "gh"
    for done in (subprocess.run([str(shim), "pr", "list"], capture_output=True, text=True),
                 subprocess.run(["sh", "-c", helper.removeprefix("!") + " get"], input="protocol=https\nhost=github.com\n\n",
                                capture_output=True, text=True)):
        assert done.returncode != 0 and "args=" not in done.stdout, done
        assert _dead(tmp_path) in done.stderr and "nstack agent add scout" in done.stderr, done.stderr
        assert "No such file" not in done.stderr, done.stderr


def test_status_warns_of_an_engine_gone_from_the_shim_the_helper_or_a_hook(forge, project, tmp_path, monkeypatch):
    """#739: an agent set up from uvx was silently unusable until its first gh call or push."""
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "gh").write_text('#!/bin/sh\necho "args=$*"\n')
    (tools / "gh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}{os.pathsep}{os.environ['PATH']}")
    assert agent.add(project, "scout", browser=Browser()) == 0
    healthy = _run("status", env=dict(agent._environment("scout")))
    assert "engine gone" not in healthy.stdout + healthy.stderr
    clone = Path(agent._load("scout")["clone"])
    with monkeypatch.context() as gone:
        gone.setattr(sys, "executable", _dead(tmp_path))
        agent._shim("scout")
        helper = agent._helper("scout")
    _git("config", "--local", "--unset-all", "credential.helper", cwd=clone)
    _git("config", "--local", "--add", "credential.helper", helper, cwd=clone)
    hook = clone / ".git" / "hooks" / "pre-push"  # as pre-commit writes it: its interpreter, a fallback
    hook.write_text(f"#!/usr/bin/env bash\n# File generated by pre-commit\nINSTALL_PYTHON='{tmp_path / 'hooks-gone'}'\n")
    done = _run("status", env=dict(agent._environment("scout")))
    said = done.stdout + done.stderr
    gone = [line for line in said.splitlines() if "engine gone" in line]
    assert len(gone) == 2 and "nstack agent add scout" in said, said
    assert _dead(tmp_path) in gone[0] and "the gh shim" in gone[0] and "the git credential helper" in gone[0], gone
    assert str(tmp_path / "hooks-gone") in gone[1] and "the hooks" in gone[1], gone


def test_status_of_an_agent_whose_clone_is_gone_says_so_and_does_not_crash(forge, project, tmp_path, monkeypatch):
    """#747's verifier: status read the clone's git configuration with no clone left — a traceback."""
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "gh").write_text('#!/bin/sh\necho "args=$*"\n')
    (tools / "gh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}{os.pathsep}{os.environ['PATH']}")
    assert agent.add(project, "scout", browser=Browser()) == 0
    shutil.rmtree(agent._load("scout")["clone"])
    done = _run("status", env=dict(agent._environment("scout")))
    assert "Traceback" not in done.stderr, done.stderr


def test_an_interpreter_that_exists_but_cannot_run_is_said_alike_by_the_shim_and_status(tmp_path):
    """#747's verifier: the shim tested -x, status tested existence; both now say gone or not runnable."""
    python = tmp_path / "python"
    python.write_text("")
    python.chmod(0o644)
    assert not agent._runs(str(python)) and not agent._runs(str(tmp_path / "none"))
    python.chmod(0o755)
    assert agent._runs(str(python))
