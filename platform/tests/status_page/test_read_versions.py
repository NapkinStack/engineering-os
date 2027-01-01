"""The versions as the page reads them: the project's record, the engine's, and the CHANGELOG it ships with."""

import re
import subprocess
import zipfile
from datetime import date
from pathlib import Path

import page_builders as build
import pytest

from napkinstack import provenance
from napkinstack.status_page.model import Release
from napkinstack.status_page.sources import versions
from napkinstack.status_page.versions_tab import SHOWN, versions_tab

TEXT = """# Changelog

Kept by hand.

## v1.1.0 \u2014 2026-12-02

D431, D432 and D433: the board
moves. D440 to D441: it stops.

A minor.

**In the engine**

- **One** (D431 to D433, #12).

**Migration** \u2014 none.

---

## v1.0.0 \u2014 soon

First.
"""


@pytest.fixture
def changelog(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    file = tmp_path / "CHANGELOG.md"
    monkeypatch.setattr(versions, "CHANGELOG", file)
    return file


def test_each_version_gives_its_day_its_first_sentences_and_its_parts(changelog: Path) -> None:
    changelog.write_text(TEXT, encoding="utf-8")
    (changelog.parent / ".copier-answers.yml").write_text("_commit: v1.0.0\n", encoding="utf-8")
    found, unread = versions.read_versions(changelog.parent)
    assert unread == () and found.project == "v1.0.0" and found.engine == f"v{provenance.version()}"
    assert found.releases == (
        Release("v1.1.0", date(2026, 12, 2), "The board moves. It stops.", engine="- **One**.", migration="none."),
        Release("v1.0.0", None, "First."),
    )


@pytest.mark.parametrize("held", [None, b"\xff\xfe", b"# Changelog\n"])
def test_a_changelog_that_is_not_read_is_said(changelog: Path, held: bytes | None) -> None:
    if held is not None:
        changelog.write_bytes(held)
    found, (unread,) = versions.read_versions(changelog.parent)
    assert found.releases == () and found.project is None and "CHANGELOG" in unread.what


def test_the_engine_ships_its_changelog_and_the_newest_read_without_a_mark_left() -> None:
    """Written for the repository's readers, shown to a project's: no Markdown unread, no record of ours in brackets or at the head."""
    found, unread = versions.read_versions(Path(__file__).parent)
    assert unread == () and found.releases[0].name == found.engine and len(found.releases) > 100
    html = versions_tab(build.page(versions=found))
    assert html.count('class="no"') == SHOWN
    prose = re.sub(r"<(code|pre)>.*?</\1>|<[^>]*>", "", html, flags=re.S)
    left = re.findall(r".{0,40}(?:\*|`|\]\(|\(D\d|>D\d).{0,40}", prose)
    assert left == [], "the page shows these as they are: write the CHANGELOG without them"


def test_the_package_holds_the_changelog_itself_not_a_link(tmp_path: Path) -> None:
    root = Path(__file__).parents[3]
    subprocess.run(["uv", "build", "-q", "--wheel", "--out-dir", tmp_path], cwd=root, check=True)
    (wheel,) = tmp_path.glob("*.whl")
    with zipfile.ZipFile(wheel) as held:
        assert held.read("napkinstack/CHANGELOG.md") == (root / "CHANGELOG.md").read_bytes()
