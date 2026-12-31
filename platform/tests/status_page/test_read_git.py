import os
import subprocess

import pytest

from napkinstack import hold
from napkinstack.status_page.sources import git as git_module
from napkinstack.status_page.sources.git import read_git, web_url


def _git(root, *args, env=None, input_text=None):
    run_env = dict(os.environ)
    if env:
        run_env.update(env)
    result = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "-c",
            "user.name=Invented Tester",
            "-c",
            "user.email=invented@example.invalid",
            *args,
        ],
        capture_output=True,
        text=True,
        input=input_text,
        env=run_env,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def _commit(root, message, when="2024-02-01T12:00:00+00:00", name="file.txt"):
    (root / name).write_text(f"{name} {when} {message[:12]}\n")
    _git(root, "add", name)
    _git(
        root,
        "commit",
        "-q",
        "-F",
        "-",
        env={"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when},
        input_text=message,
    )


def _repo(tmp_path, name="repo"):
    root = tmp_path / name
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    return root


def test_not_a_repository(tmp_path):
    result = read_git(tmp_path)
    assert result.commit is None
    assert result.url is None
    assert len(result.unread) == 1
    assert result.unread[0].what == "git"


def test_empty_repository(tmp_path):
    root = _repo(tmp_path)
    result = read_git(root)
    assert result.commit is None
    assert result.url is None
    assert result.unread == ()


def test_commit_of_a_simple_repository(tmp_path):
    root = _repo(tmp_path)
    _commit(root, "Work (#1)\n\nDeliverable: D1\n")
    expected = _git(root, "rev-parse", "HEAD")
    result = read_git(root)
    assert result.commit == expected
    assert result.url is None
    assert result.unread == ()


def test_file_named_head_in_repository_does_not_matter(tmp_path):
    root = _repo(tmp_path)
    _commit(root, "Work (#1)\n\nDeliverable: D1\n")
    expected = _git(root, "rev-parse", "HEAD")
    (root / "HEAD").write_text("garbage\n")
    result = read_git(root)
    assert result.commit == expected
    assert result.unread == ()


@pytest.mark.parametrize(
    "remote,expected",
    [
        ("https://host.example/a/b.git", "https://host.example/a/b"),
        ("https://user:secret@host.example/a/b.git", "https://host.example/a/b"),
        ("https://bob:p@SECRET@host.example/a/b.git", "https://host.example/a/b"),
        ("https://host.example:8443/a/b.git", "https://host.example:8443/a/b"),
        ("http://host.example:8080/a/b", "http://host.example:8080/a/b"),
        ("http://host.example/a/b", "http://host.example/a/b"),
        ("https://host.example/a/b/", "https://host.example/a/b"),
        ("https://host.example/a/b.git/", "https://host.example/a/b"),
        ("https://host.example/a/b.git.git", "https://host.example/a/b.git"),
        ("https://host.example/a~b/c_d+e/f", "https://host.example/a~b/c_d+e/f"),
        ("https://user@host.example/a/b", "https://host.example/a/b"),
        ("ssh://git@host.example/a/b.git", "https://host.example/a/b"),
        ("ssh://user:secret@host.example:22/a/b.git", "https://host.example/a/b"),
        ("ssh://git@host.example:22/a/b", "https://host.example/a/b"),
        ("git@host.example:a/b.git", "https://host.example/a/b"),
        ("git@host.example:a/b", "https://host.example/a/b"),
        ("user@host.example:a/b.git", "https://host.example/a/b"),
        ("user@host.example:/a/b.git", "https://host.example/a/b"),
        ("https://user:SEC/RET@host.example/a/b.git", None),
        ("https://user:p%40ss@h.example/a/b.git", "https://h.example/a/b"),
        ("https://host.example/a/b.git\n", None),
        ("https://host.example/a/b.git\t", None),
        ("ssh://git@host.example:team/a/b.git", None),
        ("ssh://git@host.example:99999/a/b.git", None),
        ("ssh://git@host.example:22:33/a/b.git", None),
        ("https://host.example/./a/b", None),
        ("https://host.example/../a/b", None),
        ("https://host.example/a/./b", None),
        ("https://host.example/a/../b", None),
        ("https://host.example/a/b/.", None),
        ("https://host.example/a/b/..", None),
        ("git@host.example:./a/b", None),
        ("git@host.example:../a/b", None),
        ("git@host.example:a/./b", None),
        ("https://host.example/a/b.git?private_token=SECRET", None),
        ("https://host.example/a/b.git?x=1", None),
        ("https://host.example/a/b.git#frag", None),
        ("https://host.example/a%2Fb", None),
        ("https://host.example/a%20b", None),
        ("https://host.example/a:b", None),
        ("https://host.example/a@b", None),
        ("https://host.example/", None),
        ("https://host.example", None),
        ("https://host.example//a/b", None),
        ("https://host.example/a//b", None),
        ("https://ho_st.example/a/b", None),
        ("https://host.example:bad/a/b", None),
        ("https://host.example:99999/a/b", None),
        ("https://[::1]/a/b", None),
        ("https://::1/a/b", None),
        ("ftp://host.example/a/b", None),
        ("git://host.example/a/b", None),
        ("file:///srv/a/b", None),
        ("/srv/team@site:old/b.git", None),
        ("/some/local/path.git", None),
        ("./repo.git", None),
        ("host.example:a/b", None),
        ("git@host.example:", None),
        ("git@host.example:a:b", None),
        ("git@host.example:a@b", None),
        ("git@host.example:a/b%20", None),
        ("git@host.example:a/b?x=1", None),
        ("", None),
    ],
)
def test_web_url(remote, expected):
    assert web_url(remote) == expected


def test_remote_url_normalized(tmp_path):
    root = _repo(tmp_path)
    _commit(root, "Work (#1)\n\nDeliverable: D1\n")
    _git(root, "remote", "add", "origin", "https://user:secret@host.example/a/b.git")
    result = read_git(root)
    assert result.url == "https://host.example/a/b"
    assert "secret" not in (result.url or "")
    assert "user" not in (result.url or "")
    assert result.unread == ()


def test_local_remote_url_is_none(tmp_path):
    root = _repo(tmp_path)
    _commit(root, "Work (#1)\n\nDeliverable: D1\n")
    _git(root, "remote", "add", "origin", "/some/local/path.git")
    result = read_git(root)
    assert result.url is None
    assert result.unread == ()


def test_origin_head_preferred_over_head(tmp_path):
    root = _repo(tmp_path)
    _commit(root, "First (#1)\n\nDeliverable: D1\n", name="a.txt")
    first = _git(root, "rev-parse", "HEAD")
    _commit(root, "Second (#2)\n\nDeliverable: D2\n", name="b.txt")
    _git(root, "remote", "add", "origin", "https://host.example/a/b.git")
    _git(root, "update-ref", "refs/remotes/origin/HEAD", first)
    result = read_git(root)
    assert result.commit == first
    assert result.unread == ()


def test_git_unavailable_gives_unread(monkeypatch, tmp_path):
    def boom(*args, **kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", boom)
    result = read_git(tmp_path)
    assert result.commit is None
    assert result.url is None
    assert len(result.unread) == 1
    assert result.unread[0].what == "git"


def test_timeout_gives_unread(monkeypatch, tmp_path):
    def boom(*args, **kwargs):
        raise subprocess.TimeoutExpired("git", 30, output="SECRET")

    monkeypatch.setattr(git_module, "_run", boom)
    result = read_git(tmp_path)
    assert result.commit is None
    assert result.url is None
    assert len(result.unread) == 1
    assert result.unread[0].what == "git"
    assert "SECRET" not in result.unread[0].reason


def test_value_error_from_git_is_unread_without_detail(monkeypatch, tmp_path):
    def boom(*args, **kwargs):
        raise ValueError("SECRET https://user:secret@host.example/a/b")

    monkeypatch.setattr(git_module, "_run", boom)
    result = read_git(tmp_path)
    assert len(result.unread) == 1
    assert result.unread[0].what == "git"
    assert "SECRET" not in result.unread[0].reason
    assert "secret" not in result.unread[0].reason


def test_detached_head_on_absent_commit_is_unread(tmp_path):
    root = _repo(tmp_path)
    (root / ".git" / "HEAD").write_text("1" * 40 + "\n")
    result = read_git(root)
    assert result.commit is None
    assert len(result.unread) == 1
    assert result.unread[0].what == "git"


def test_branch_ref_file_with_garbage_is_unread(tmp_path):
    root = _repo(tmp_path)
    _commit(root, "Work (#1)\n\nDeliverable: D1\n")
    (root / ".git" / "refs" / "heads" / "main").write_text("garbage\n")
    result = read_git(root)
    assert len(result.unread) == 1
    assert result.unread[0].what == "git"


def test_with_no_remote_the_commit_is_main_s_as_the_engine_reads_it(tmp_path):
    root = _repo(tmp_path)
    _commit(root, "Work (#1)\n\nDeliverable: D1\n")
    main = _git(root, "rev-parse", "HEAD")
    _git(root, "checkout", "-q", "-b", "d2-work")
    _commit(root, "Not merged\n", name="b.txt")
    assert read_git(root).commit == main
    _git(root, "checkout", "-q", "--orphan", "orphan")
    assert read_git(root).commit == main


def test_orphan_branch_with_no_main_is_unread(tmp_path):
    root = _repo(tmp_path)
    _commit(root, "Work (#1)\n\nDeliverable: D1\n")
    _git(root, "branch", "-m", "trunk")
    _git(root, "checkout", "-q", "--orphan", "orphan")
    result = read_git(root)
    assert result.commit is None
    assert len(result.unread) == 1
    assert result.unread[0].what == "git"


def test_the_commit_is_the_one_the_engine_fetched(tmp_path):
    """`nstack plan` fetches the default branch; `origin/HEAD` is as old as the clone."""
    source = _repo(tmp_path, "source")
    _commit(source, "First\n")
    subprocess.run(["git", "clone", "-q", str(source), str(tmp_path / "clone")], check=True)
    root = tmp_path / "clone"
    _commit(source, "Second\n", name="b.txt")
    subprocess.run(["git", "clone", "-q", "--bare", str(source), str(tmp_path / "hub.git")], check=True)
    _git(root, "remote", "set-url", "origin", str(tmp_path / "hub.git"))
    before = _git(root, "rev-parse", "refs/remotes/origin/HEAD")
    assert read_git(root).commit == before
    assert hold.fetch(root) == "origin"
    assert read_git(root).commit == _git(source, "rev-parse", "HEAD") != before


def test_the_address_is_the_remote_s_the_engine_reads(tmp_path):
    """On a branch that follows the shared repository, `origin` may be a person's fork."""
    root = _repo(tmp_path)
    _commit(root, "First\n")
    first = _git(root, "rev-parse", "HEAD")
    _git(root, "remote", "add", "origin", "https://host.example/ada/shop.git")
    _git(root, "remote", "add", "upstream", "https://host.example/acme/shop.git")
    _commit(root, "Second\n", name="b.txt")
    _git(root, "update-ref", "refs/remotes/upstream/HEAD", first)
    _git(root, "config", "branch.main.remote", "upstream")
    result = read_git(root)
    assert (result.url, result.commit) == ("https://host.example/acme/shop", first)
