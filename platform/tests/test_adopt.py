"""PDR-0027, ADR-0012: an existing project adopted from a read-only source — `nstack adopt start`,
`import`, `check`. The source is never written; the import is unchanged, keeps its history, and is
proven equal against a committed lock, its build's output included."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from napkinstack import adopt, cli

ROOT = Path(__file__).resolve().parents[2]
IDENTITY = {"GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}
BUILD = 'mkdir -p "$NSTACK_OUTPUT/site" && cp index.html "$NSTACK_OUTPUT/site/" && date +%Y > /dev/null'


@pytest.fixture(autouse=True)
def _identity(monkeypatch):
    for name, value in IDENTITY.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("NSTACK_AGENT", raising=False)


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture(scope="module")
def template(tmp_path_factory):
    """The working tree, committed: the skeleton a project is made from."""
    os.environ.update(IDENTITY)
    source = tmp_path_factory.mktemp("template") / "napkinstack"
    subprocess.run(["git", "clone", "-q", str(ROOT), str(source)], check=True)
    listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT, check=True,
                            capture_output=True, text=True).stdout.split("\0")
    for name in filter(None, listed):
        if (ROOT / name).is_file():
            (source / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, source / name)
        elif (source / name).is_file():
            (source / name).unlink()
    subprocess.run(["git", "add", "-A"], cwd=source, check=True)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "the working tree"], cwd=source, check=True)
    return source


def _site(folder: Path) -> Path:
    """A small site with no history: a module folder, a generated output beside it, a README."""
    (folder / "modules" / "page").mkdir(parents=True)
    (folder / "modules" / "page" / "index.html").write_text("<h1>hello</h1>\n", encoding="utf-8")
    (folder / "modules" / "page" / "README.md").write_text("The site's own README.\n", encoding="utf-8")
    (folder / "modules" / "page" / "a name with spaces.txt").write_text("kept\n", encoding="utf-8")
    (folder / "dist").mkdir()
    (folder / "dist" / "index.html").write_text("<h1>hello</h1>\n", encoding="utf-8")
    (folder / "README.md").write_text("# Site\n", encoding="utf-8")
    return folder


def _start(tmp_path: Path, template: Path, source: str, decide: bool = True) -> Path:
    root = tmp_path / "project"
    answers = {"project_name": "Demo", "owner_team": "acme/platform", "forge": "github", "github_repo": "acme/demo"}
    assert adopt.start(source, root, answers, str(template), "HEAD", None) == 0
    if decide:
        _decide(root)
    return root


def _decide(root: Path, decision: str = "go", decider: str = "@alice") -> None:
    """Stage 3: the decider's go recorded in the adoption's front matter, and committed."""
    form = root / "docs/project/adoption.md"
    text = form.read_text(encoding="utf-8")
    for key, value in (("decision", decision), ("decider", decider), ("decided_on", "2026-12-05")):
        text = adopt._set(text, key, value)
    form.write_text(text, encoding="utf-8")
    _git(root, "commit", "-qam", "the decider's go")


def _shell_hash(folder: Path) -> str:
    line = "find . -type f -not -path './.git/*' -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum"
    return subprocess.run(["bash", "-c", line], cwd=folder, capture_output=True, text=True,
                          check=True).stdout.split()[0]


def test_the_tree_hash_is_the_playbook_s_shell_line_a_name_with_a_space_included(tmp_path):
    folder = _site(tmp_path / "site")
    assert adopt.tree_hash(folder) == _shell_hash(folder)


def test_a_source_is_recorded_relative_to_the_project_never_through_the_root():
    assert adopt.where(Path("/work/a/site"), Path("/work/b/project")) == "../../a/site"
    assert adopt.where(Path("/srv/site"), Path("/tmp/project")) == "site"  # no climb to a home (H1)


def test_a_folder_with_no_history_is_adopted_unchanged_and_proven_equal(tmp_path, template, capsys):
    """PDR-0027's first criterion: the code unchanged, the source untouched, the oracle green."""
    source = _site(tmp_path / "site")
    before = adopt.tree_hash(source)
    root = _start(tmp_path, template, str(source))
    front = adopt._front(root)
    assert front["source"] == "../site", front  # relative: never one person's home (H1)
    assert front["read_at"].endswith(f"sha256:{before}"), front
    assert adopt.import_module(root, "page", "modules/page", "acme/platform", "standard", True, BUILD, None, None) == 0
    out = capsys.readouterr().out
    assert "Kept: modules/page/README.md is the imported code's" in out, out
    assert (root / "modules/page/README.md").read_text(encoding="utf-8") == "The site's own README.\n"
    assert (root / "modules/page/MANIFEST.yaml").is_file() and (root / "modules/page/AGENTS.md").is_file()
    assert not (root / "modules/page/dist").exists() and not (root / "dist").exists()
    assert adopt.tree_hash(source) == before  # nothing written to the source
    lock = yaml.safe_load((root / "docs/project/adoption/page.yaml").read_text(encoding="utf-8"))
    assert set(lock["files"]) == {"index.html", "README.md", "a name with spaces.txt"}, lock
    assert set(lock["output"]) == {"site/index.html"}, lock
    assert _git(root, "log", "--format=%s", "-1", "HEAD~1").startswith("Import modules/page from ../site, read ")
    assert _git(root, "status", "--porcelain") == ""
    assert cli.main(["adopt", "check", "--root", str(root)]) == 0
    assert "modules/page: equal to its source, output included." in capsys.readouterr().out


def test_a_changed_file_or_a_changed_output_fails_the_check_and_is_named(tmp_path, template, capsys):
    """PDR-0027's fourth criterion: an import whose output differs fails, naming the difference."""
    root = _start(tmp_path, template, str(_site(tmp_path / "site")))
    assert adopt.import_module(root, "page", "modules/page", "acme/platform", "standard", False, BUILD, None, None) == 0
    capsys.readouterr()
    (root / "modules/page/index.html").write_text("<h1>changed</h1>\n", encoding="utf-8")
    assert adopt.check(root, "page") == 1
    assert "changed: modules/page/index.html" in capsys.readouterr().out
    _git(root, "checkout", "--", "modules/page/index.html")
    lock = root / "docs/project/adoption/page.yaml"
    lock.write_text(lock.read_text(encoding="utf-8").replace(
        "cp index.html", "cp index.html README.md"), encoding="utf-8")
    assert adopt.check(root, "page") == 1
    assert "output added: site/README.md" in capsys.readouterr().out


def test_a_repository_s_module_keeps_its_history_and_only_its_folder(tmp_path, template):
    """PDR-0027's second criterion: every imported file keeps its log (`git log --follow`)."""
    source = tmp_path / "repo"
    (source / "app").mkdir(parents=True)
    _git(tmp_path, "init", "-q", str(source))
    (source / "app" / "a.txt").write_text("1\n", encoding="utf-8")
    (source / "other.txt").write_text("o\n", encoding="utf-8")
    _git(source, "add", "-A")
    _git(source, "commit", "-qm", "first")
    _git(source, "mv", "app/a.txt", "app/b.txt")
    _git(source, "commit", "-qm", "renamed")
    head = _git(source, "rev-parse", "HEAD")
    root = _start(tmp_path, template, str(source))
    assert adopt._front(root)["read_at"] == head
    moved = tmp_path / "elsewhere"
    source.rename(moved)  # where it lies here, given at import: never written in what is published (H1)
    assert adopt.import_module(root, "app", "app", "acme/platform", "standard", False, None, str(moved), None) == 0
    source = moved
    assert str(moved) not in _git(root, "log", "--format=%B") + (root / "docs/project/adoption/app.yaml").read_text()
    assert _git(root, "log", "--follow", "--format=%s", "--", "modules/app/b.txt").splitlines()[-2:] == \
        ["renamed", "first"]
    assert not (root / "modules/app/other.txt").exists() and not (root / "other.txt").exists()
    assert _git(source, "rev-parse", "HEAD") == head and _git(source, "status", "--porcelain") == ""
    assert adopt.check(root) == 0


def test_the_source_is_refused_where_it_cannot_be_read_unchanged(tmp_path, template, capsys):
    source = tmp_path / "repo"
    source.mkdir()
    _git(tmp_path, "init", "-q", str(source))
    (source / "a.txt").write_text("1\n", encoding="utf-8")
    _git(source, "add", "-A")
    _git(source, "commit", "-qm", "first")
    (source / "a.txt").write_text("2\n", encoding="utf-8")
    answers = {"project_name": "Demo", "owner_team": "acme/platform", "forge": "github", "github_repo": "acme/demo"}
    assert adopt.start(str(source), tmp_path / "p", answers, str(template), "HEAD", None) == 1
    assert "uncommitted changes" in capsys.readouterr().out and not (tmp_path / "p").exists()
    folder = _site(tmp_path / "site")
    assert adopt.start(str(folder), folder / "inside", answers, str(template), "HEAD", None) == 1
    assert "inside the source" in capsys.readouterr().out and not (folder / "inside").exists()


def test_an_import_is_refused_once_the_project_was_pushed_or_its_source_changed(tmp_path, template, capsys):
    """A pull request's squash (G15) would flatten the history: the import lands before main's first push."""
    source = _site(tmp_path / "site")
    root = _start(tmp_path, template, str(source))
    (source / "modules/page/index.html").write_text("<h1>later</h1>\n", encoding="utf-8")
    assert adopt.import_module(root, "page", "modules/page", "acme/platform", "standard", False, None, None, None) == 1
    assert "the source's tree changed since the study read it" in capsys.readouterr().out
    _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    assert adopt.import_module(root, "page", "modules/page", "acme/platform", "standard", False, None, None, None) == 1
    assert "squash (G15)" in capsys.readouterr().out and not (root / "modules/page").exists()


def test_without_a_lock_the_check_has_nothing_to_compare(tmp_path, capsys):
    assert adopt.check(tmp_path) == 0 and "nothing to compare" in capsys.readouterr().out
    assert adopt.check(tmp_path, "page") == 0 and capsys.readouterr().out == ""


def test_the_import_is_bytes_a_fresh_clone_included_and_a_build_globbing_its_folder_is_equal(tmp_path, template):
    """Verifier's findings: text=auto would normalise a CRLF file in the commit, and a build copying
    its whole folder would see the module's description beside the imported code."""
    source = _site(tmp_path / "site")
    (source / "modules/page/.gitattributes").write_bytes(b"* text=auto\n")
    (source / "modules/page/windows.txt").write_bytes(b"one\r\ntwo\r\n")
    root = _start(tmp_path, template, str(source))
    assert adopt.import_module(root, "page", "modules/page", "acme/platform", "standard", False,
                               'cp -r . "$NSTACK_OUTPUT"', None, None) == 0
    clone = tmp_path / "clone"
    _git(tmp_path, "clone", "-q", str(root), str(clone))
    assert (clone / "modules/page/windows.txt").read_bytes() == b"one\r\ntwo\r\n"
    assert adopt.check(clone, "page") == 0


def test_a_refused_import_leaves_the_project_as_it_was(tmp_path, template, capsys):
    source = _site(tmp_path / "site")
    (source / "modules/page/MANIFEST.yaml").write_text("module: {}\n", encoding="utf-8")
    root = _start(tmp_path, template, str(source))
    head = _git(root, "rev-parse", "HEAD")
    assert adopt.import_module(root, "page", "modules/page", "acme/platform", "standard", False, None, None, None) == 1
    assert "is a module already" in capsys.readouterr().out
    assert _git(root, "rev-parse", "HEAD") == head and not (root / "modules/page").exists()
    (source / "modules/page/MANIFEST.yaml").unlink()
    root2 = _start(tmp_path / "two", template, str(source))
    head = _git(root2, "rev-parse", "HEAD")
    assert adopt.import_module(root2, "page", "modules/page", "acme/platform", "standard", False,
                               'exit 3', None, None) == 1
    assert _git(root2, "rev-parse", "HEAD") == head and _git(root2, "status", "--porcelain") == ""


def test_reading_a_repository_never_writes_its_index(tmp_path, template):
    source = tmp_path / "repo"
    source.mkdir()
    _git(tmp_path, "init", "-q", str(source))
    (source / "a.txt").write_text("1\n", encoding="utf-8")
    _git(source, "add", "-A")
    _git(source, "commit", "-qm", "first")
    os.utime(source / "a.txt", (1, 1))  # a stale stat: a refreshing status would rewrite the index
    index = (source / ".git/index").stat().st_mtime_ns
    _start(tmp_path, template, str(source))
    assert (source / ".git/index").stat().st_mtime_ns == index


def test_a_lock_is_checked_by_the_module_it_names_and_a_url_with_a_credential_is_refused(tmp_path, template, capsys):
    root = _start(tmp_path, template, str(_site(tmp_path / "site")))
    assert adopt.import_module(root, "page", "modules/page", "acme/platform", "standard", False, None, None, None) == 0
    (root / "docs/project/adoption/page.yaml").rename(root / "docs/project/adoption/other.yaml")
    (root / "modules/page/index.html").write_text("x\n", encoding="utf-8")
    assert adopt.check(root, "page") == 1
    capsys.readouterr()
    answers = {"project_name": "Demo", "owner_team": "acme/platform", "forge": "github", "github_repo": "acme/demo"}
    assert adopt.start("https://user:secret@example.invalid/r.git", tmp_path / "u", answers, str(template),
                       "HEAD", None) == 1
    out = capsys.readouterr().out
    assert "carries a credential" in out and "secret" not in out


OUTSIDE = 'cp index.html "$NSTACK_OUTPUT/" && if [ -f ../../AGENTS.md ]; then cp ../../AGENTS.md "$NSTACK_OUTPUT/"; fi'


def test_a_build_reading_outside_its_folder_is_caught_and_the_import_refused(tmp_path, template, capsys):
    """Rehearsal finding F1: the build copies the project root's AGENTS.md, which the source has not;
    built in its whole tree, each side reads its own, and the difference refuses the import."""
    source = _site(tmp_path / "site")
    root = _start(tmp_path, template, str(source))
    before = _git(root, "rev-parse", "HEAD")
    assert adopt.import_module(root, "page", "modules/page", "acme/platform", "standard", False, OUTSIDE,
                               None, None) == 1
    out = capsys.readouterr().out
    assert "output added: AGENTS.md" in out and "--accept" in out, out
    assert _git(root, "rev-parse", "HEAD") == before and not (root / "modules/page").exists()


def test_a_difference_the_decider_accepts_is_locked_named_and_nothing_else_passes(tmp_path, template, capsys):
    source = _site(tmp_path / "site")
    root = _start(tmp_path, template, str(source))
    why = "the project's instructions, which nstack requires"
    assert adopt.import_module(root, "page", "modules/page", "acme/platform", "standard", False, OUTSIDE,
                               None, None, {"AGENTS.md": why}) == 0
    lock = yaml.safe_load((root / "docs/project/adoption/page.yaml").read_text(encoding="utf-8"))
    assert lock["output_accepted"] == {"AGENTS.md": why} and "AGENTS.md" not in lock["output"], lock
    capsys.readouterr()
    assert cli.main(["adopt", "check", "--root", str(root)]) == 0
    assert f"output added: AGENTS.md — accepted: {why}" in capsys.readouterr().out
    (root / "modules/page/index.html").write_text("<h1>changed</h1>\n", encoding="utf-8")
    assert adopt.check(root, "page") == 1  # the accepted path excuses nothing else


def test_an_accepted_difference_needs_an_output_and_a_reason(tmp_path, template, capsys):
    root = _start(tmp_path, template, str(_site(tmp_path / "site")))
    assert adopt.import_module(root, "page", "modules/page", "acme/platform", "standard", False, None,
                               None, None, {"AGENTS.md": "why"}) == 1
    assert "needs --output" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="PATH=WHY expected"):
        cli.main(["adopt", "import", "page", "--from", "modules/page", "--owner", "acme/platform",
                  "--criticality", "standard", "--output", OUTSIDE, "--accept", "AGENTS.md", "--root", str(root)])


def test_an_accepted_path_must_name_a_real_difference(tmp_path, template, capsys):
    """Verifier finding: an accepted path that differs in nothing would excuse a later difference."""
    root = _start(tmp_path, template, str(_site(tmp_path / "site")))
    assert adopt.import_module(root, "page", "modules/page", "acme/platform", "standard", False, OUTSIDE,
                               None, None, {"AGENTS.md": "why", "./index.html": "never matches"}) == 1
    assert "accepted but not different: ./index.html" in capsys.readouterr().out


def test_a_build_failing_on_the_project_side_is_not_offered_an_acceptance(tmp_path, template, capsys):
    source = _site(tmp_path / "site")
    (source / "package.json").write_text("{}\n", encoding="utf-8")
    root = _start(tmp_path, template, str(source))
    assert adopt.import_module(root, "page", "modules/page", "acme/platform", "standard", False,
                               'cp index.html ../../package.json "$NSTACK_OUTPUT/"', None, None) == 1
    out = capsys.readouterr().out
    assert "exited 1 on the import" in out and "--accept" not in out and "adapt only the arguments" in out, out


def test_an_untracked_file_of_the_project_is_no_input_as_in_ci(tmp_path, template, capsys):
    root = _start(tmp_path, template, str(_site(tmp_path / "site")))
    build = 'cp index.html "$NSTACK_OUTPUT/"; if [ -f ../../NOTES.md ]; then cp ../../NOTES.md "$NSTACK_OUTPUT/"; fi'
    assert adopt.import_module(root, "page", "modules/page", "acme/platform", "standard", False, build, None, None) == 0
    (root / "NOTES.md").write_text("local\n", encoding="utf-8")
    assert adopt.check(root, "page") == 0


def test_nothing_is_imported_before_the_decider_s_dated_go(tmp_path, template, capsys):
    """Rehearsal finding F3: start leaves the form's placeholder decider; an import then went ahead."""
    root = _start(tmp_path, template, str(_site(tmp_path / "site")), decide=False)
    args = (root, "page", "modules/page", "acme/platform", "standard", False, None, None, None)
    assert adopt.import_module(*args) == 1
    assert "not go" in capsys.readouterr().out
    _decide(root, decider="@<github-handle>")
    assert adopt.import_module(*args) == 1
    assert "expected one person's GitHub handle" in capsys.readouterr().out
    _decide(root)
    assert adopt.import_module(*args) == 0


@pytest.mark.parametrize("line, said", [("decider: @alice", "quote a value opening with @"),
                                        ("decided_on: 2026-02-30", "a date that does not exist"),
                                        ("decided_on: TBD", "the go is dated, YYYY-MM-DD")])
def test_a_front_matter_written_by_hand_is_read_or_refused_never_a_traceback(tmp_path, template, capsys, line, said):
    """Verifier findings: an unquoted @handle or a date no calendar holds; a decided_on that is no date."""
    root = _start(tmp_path, template, str(_site(tmp_path / "site")))
    form = root / "docs/project/adoption.md"
    key = line.split(":")[0]
    form.write_text(re.sub(rf"^{key}:.*$", line, form.read_text(encoding="utf-8"), count=1, flags=re.M),
                    encoding="utf-8")
    assert adopt.import_module(root, "page", "modules/page", "acme/platform", "standard", False, None, None, None) == 1
    assert said in capsys.readouterr().out


def test_an_agent_s_run_with_no_terminal_is_told_which_answers_to_give(tmp_path, template, capsys, monkeypatch):
    """No terminal, no question: Copier's own refusal names no flag (rehearsal 2026-12-06)."""
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    folder = _site(tmp_path / "site")
    assert adopt.start(str(folder), tmp_path / "p", {"project_name": "Demo"}, str(template), "HEAD", None) == 1
    out = capsys.readouterr().out
    assert "--owner-team" in out and "--github-repo" in out and "--project-name" not in out, out
    assert "Interactive session" not in out and not (tmp_path / "p").exists()
    assert "--forge none in place of --github-repo" in out, out  # a project may start with no repository online
    assert adopt.start(str(folder), tmp_path / "p", {"project_name": "Demo", "forge": "none"}, str(template), "HEAD", None) == 1
    out = capsys.readouterr().out
    assert "--owner-team" in out and "--forge none" not in out and "--github-repo" not in out, out


def test_a_commit_git_refuses_leaves_no_half_made_project_and_a_rerun_starts_it(tmp_path, template, capsys,
                                                                                monkeypatch):
    """With no identity, the project was generated and the adoption never recorded (rehearsal 2026-12-06)."""
    for name in IDENTITY:
        monkeypatch.delenv(name)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    for key, value in {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "user.useConfigOnly",
                       "GIT_CONFIG_VALUE_0": "true"}.items():
        monkeypatch.setenv(key, value)
    folder = _site(tmp_path / "site")
    root = tmp_path / "project"
    root.mkdir()
    answers = {"project_name": "Demo", "owner_team": "acme/platform", "forge": "github", "github_repo": "acme/demo"}
    assert adopt.start(str(folder), root, answers, str(template), "HEAD", None) == 1
    out = capsys.readouterr().out
    assert "identity" in out and "run again" in out and "git add --all" not in out, out
    assert root.is_dir() and not any(root.iterdir())
    for name, value in IDENTITY.items():
        monkeypatch.setenv(name, value)
    assert adopt.start(str(folder), root, answers, str(template), "HEAD", None) == 0
    assert (root / "docs" / "project" / "adoption.md").is_file()


def test_nothing_is_imported_while_the_go_leaves_an_assumption_open(tmp_path, template, capsys):
    """PDR-0027 acceptance criterion 3: a go holds no unconfirmed assumption."""
    root = _start(tmp_path, template, str(_site(tmp_path / "site")), decide=False)
    form = root / "docs/project/adoption.md"
    form.write_text(form.read_text(encoding="utf-8").replace("| A1 | | |", "| A1 | Is it still deployed? | |"),
                    encoding="utf-8")
    _decide(root)
    args = (root, "page", "modules/page", "acme/platform", "standard", False, None, None, None)
    assert adopt.import_module(*args) == 1
    assert "A1 unsettled" in capsys.readouterr().out
    form.write_text(form.read_text(encoding="utf-8").replace("deployed? | |", "deployed? | R1 |"), encoding="utf-8")
    _git(root, "commit", "-qam", "A1 settled by R1")
    assert adopt.import_module(*args) == 0
