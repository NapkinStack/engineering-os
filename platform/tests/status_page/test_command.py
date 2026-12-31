"""`nstack status-page`: the folder it writes to, what it refuses, and the browser."""

import re
import sys
import webbrowser
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from napkinstack import cli
from napkinstack.status_page import command

NO_MODES = pytest.mark.skipif(sys.platform == "win32", reason="file modes are not enforced on Windows")


@pytest.fixture(autouse=True)
def opened(monkeypatch):
    """No test opens a real browser: what would have been opened is listed."""
    urls = []
    monkeypatch.setattr(webbrowser, "open", lambda url: urls.append(url) or True)
    return urls


@pytest.fixture
def root(tmp_path):
    """A folder with no git, no plan and no cycle."""
    folder = tmp_path / "acme"
    folder.mkdir()
    return folder


def page(root, *args):
    return cli.main(["status-page", "--root", str(root), *map(str, args)])


def refused(capsys, named):
    out, err = capsys.readouterr()
    assert out == "" and err.count("\n") == 2, err
    assert f"FAIL [status-page] {named}" in err and "\n      Action: " in err and "Traceback" not in err


def test_a_bare_folder_gives_a_page_that_names_it_and_nothing_is_written_in_it(tmp_path, root, opened):
    out = tmp_path / "deep" / "er"
    assert page(root, "--out", out, "--no-open") == 0
    assert "<title>acme</title>" in (out / "index.html").read_text(encoding="utf-8")
    assert list(root.iterdir()) == [] and opened == []


def test_an_existing_page_is_replaced_and_carries_the_time_it_was_read(tmp_path, root):
    (tmp_path / "index.html").write_text("OLD", encoding="utf-8")
    before = datetime.now().astimezone() - timedelta(seconds=1)
    assert page(root, "--out", tmp_path) == 0
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    read_at = datetime.fromisoformat(re.search(r'<time datetime="([^"]+)"', html)[1])
    assert "OLD" not in html and before <= read_at <= datetime.now().astimezone()


def test_with_no_folder_named_each_page_goes_to_a_new_one_outside_the_project(root, capsys, opened, monkeypatch):
    monkeypatch.chdir(root)
    pages = []
    for _ in range(2):
        assert page(root) == 0
        pages.append(Path(capsys.readouterr().out.splitlines()[-1]))
    assert pages[0].parent != pages[1].parent
    for one in pages:
        assert one.is_file() and root not in one.parents
        assert sys.platform == "win32" or one.parent.stat().st_mode & 0o077 == 0  # it holds people's names
    assert opened == [one.as_uri() for one in pages]


def test_a_relative_folder_is_printed_and_opened_whole(tmp_path, root, capsys, opened, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert page(root, "--out", "here") == 0
    written = tmp_path / "here" / "index.html"
    assert capsys.readouterr().out.splitlines()[-1] == str(written)
    assert opened == [written.as_uri()]


def failing(url):
    raise webbrowser.Error("no browser here")


@pytest.mark.parametrize("browser", [lambda url: False, failing])
def test_a_browser_that_does_not_open_is_said_and_the_page_is_kept(tmp_path, root, capsys, monkeypatch, browser):
    monkeypatch.setattr(webbrowser, "open", browser)
    assert page(root, "--out", tmp_path / "out") == 0
    assert "Action: open the file above by hand" in capsys.readouterr().err
    assert (tmp_path / "out" / "index.html").is_file()


@pytest.mark.parametrize("kind", ["under a file", "index.html is a folder", "a broken link",
                                  pytest.param("closed by its mode", marks=NO_MODES)])
def test_a_folder_that_cannot_take_the_page_is_refused(tmp_path, root, capsys, opened, kind):
    out = tmp_path / "out"
    if kind == "under a file":
        (tmp_path / "file").write_text("x", encoding="utf-8")
        out = tmp_path / "file" / "out"
    elif kind == "index.html is a folder":
        (out / "index.html").mkdir(parents=True)
    elif kind == "a broken link":
        out.symlink_to(tmp_path / "nowhere")
    else:
        out.mkdir(mode=0o500)
    try:
        assert page(root, "--out", out) == 1
        refused(capsys, out)
        assert opened == []
    finally:
        if out.is_dir():
            out.chmod(0o700)


@NO_MODES
@pytest.mark.parametrize("mode", [0o000, 0o400, 0o100], ids=["closed", "listed but not entered", "entered but not listed"])
def test_a_project_that_cannot_be_read_whole_is_refused_and_nothing_is_written(tmp_path, root, capsys, mode):
    root.chmod(mode)
    try:
        assert command.run(root, tmp_path / "out", False) == 1
        refused(capsys, root)
        assert not (tmp_path / "out").exists()
    finally:
        root.chmod(0o700)


def test_a_path_the_terminal_cannot_carry_is_escaped(tmp_path, root, capsys, monkeypatch):
    monkeypatch.setattr(sys, "stdout", type("Ascii", (), {"encoding": "ascii"})())
    assert command._printable(Path("/é€")) == "/\\xe9\\u20ac"


def test_a_link_to_the_project_is_named_by_the_folder_it_leads_to(tmp_path, root):
    (tmp_path / "link").symlink_to(root, target_is_directory=True)
    assert command.run(tmp_path / "link", tmp_path / "out", False) == 0
    assert "<title>acme</title>" in (tmp_path / "out" / "index.html").read_text(encoding="utf-8")
