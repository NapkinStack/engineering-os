"""The Versions tab as it is written: what the two versions say together, and what each one changed."""

import page_builders as build
import pytest
from page_html import Element, read

from napkinstack.status_page.model import Release, Unread, Versions
from napkinstack.status_page.render import render
from napkinstack.status_page.versions_tab import SHOWN, versions_tab

RELEASES = tuple(build.release(no) for no in range(3, -1, -1))  # v1.3.0 to v1.0.0


def _tab(versions: Versions | None) -> Element:
    return read(versions_tab(build.page(versions=versions)))


def _here(project: str | None, engine: str, **fields) -> Element:
    return _tab(build.versions(project, engine, **{"releases": RELEASES, **fields}))


def _words(element: Element) -> str:
    return " ".join(element.text.split())


@pytest.mark.parametrize(("project", "engine", "drawn", "said", "then"), [
    ("v1.3.0", "v1.3.0", "same", "Project and machine agree", "Nothing to do."),
    ("v1.0.0", "v1.3.0", "apart", "3 versions to take", "nstack update"),
    ("v1.2.0", "v1.3.0", "apart", "1 version to take", "nstack update"),
    ("v1.9.0", "v1.10.0", "apart", "The project is behind this machine", "nstack update"),  # neither is in the file
    ("v1.10.0", "v1.9.0", "apart", "This machine is behind the project", 'uv tool install "napkinstack==1.10.0"'),
    ("v1.2.0-3-gabcdef1", "v1.3.0", "apart", "Not compared", "not a published version"),
    (None, "v1.3.0", "apart", "The project's version is not read", ".copier-answers.yml"),
])
def test_the_two_versions_say_what_to_do(project, engine, drawn, said, then) -> None:
    (pair,) = _here(project, engine).find(cls="pair")
    assert drawn in pair.classes
    shown = [one.text for one in pair.find("strong")]
    assert shown[:2] == [project or "not read", engine] and shown[2].startswith(said)
    assert then in _words(pair.find(cls="verdict")[0])


def test_an_engine_from_sources_says_so() -> None:
    assert "from its sources" in _here("v1.3.0", "v1.3.0", published=False).text
    assert "from its sources" not in _here("v1.3.0", "v1.3.0").text


def test_each_version_says_whether_the_project_has_it() -> None:
    rows = _here("v1.1.0", "v1.3.0").find("ol", "versions")[0].find("li")
    assert [(one.find(cls="no")[0].text, one.classes[0], _words(one.find(cls="where")[0])) for one in rows] == [
        ("v1.3.0", "new", "This machine not taken by this project yet"),
        ("v1.2.0", "new", "not taken by this project yet"),
        ("v1.1.0", "taken", "This project"),
        ("v1.0.0", "taken", ""),
    ]
    assert ["open" in one.find("details")[0].attrs for one in rows] == [True, False, False, False]


@pytest.mark.parametrize("project", [None, "v1.1.0-3-gabcdef1"])
def test_no_version_is_drawn_as_taken_when_nothing_compares(project) -> None:
    rows = _here(project, "v1.3.0").find("ol", "versions")[0].find("li")
    assert {one.classes for one in rows} == {("unsaid",)}
    assert all("not compared with this project" in one.find(cls="where")[0].text for one in rows)


def test_the_newest_are_written_and_the_rest_is_one_link_away() -> None:
    tab = _here("v1.9.0", "v1.9.0", releases=tuple(build.release(no) for no in range(9, -1, -1)))
    assert [one.text for one in tab.find(cls="no")] == [f"v1.{no}.0" for no in range(9, 9 - SHOWN, -1)]
    assert tab.find("a")[-1].attrs["href"].endswith("/CHANGELOG.md")


def test_the_text_keeps_its_paragraphs_lists_and_commands_and_is_escaped() -> None:
    one = Release("v1.0.0", None, "<b> *now*", engine="First.\n\n- **One `a`**,\n  on two lines\n- [Two](x.md)\n\nLast.",
                  migration="Run:\n\n```bash\na <b>\n  *c*\n```")
    tab = _here("v1.0.0", "v1.0.0", releases=(one,))
    (notes,) = tab.find(cls="changed")
    assert [one.text for one in notes.find("h4")] == ["What nstack does now", "What you have to do"]
    assert [_words(one) for one in notes.find("li")] == ["One a, on two lines", "Two"]
    assert [_words(one) for one in notes.find("p")] == ["First.", "Last.", "Run:"]
    assert "<pre><code>a &lt;b&gt;\n  *c*</code></pre>" in versions_tab(build.page(versions=build.versions(releases=(one,))))
    assert notes.find("a") == [] and tab.find(cls="lead")[0].text == "<b> now" and tab.find(cls="on") == []


def test_what_was_not_read_is_said() -> None:
    assert "could not be read" in _tab(None).text
    tab = _here("v1.0.0", "v1.3.0", releases=())
    assert "could not be read" in tab.find("p", "unread")[0].text and len(tab.find("a")) == 1
    assert "The project is behind this machine" in tab.text
    html = render(build.page(versions=build.versions(releases=()), versions_unread=(Unread("nstack's CHANGELOG", "gone"),)))
    assert "nstack's CHANGELOG: gone" in read(html).text


@pytest.mark.parametrize(("project", "said"), [
    ("v1.2.0", "Powered by nstack 1.2.0"), ("v1.2.0-3-gabcdef1", "Powered by nstack"), (None, "Powered by nstack"),
])
def test_the_header_names_the_project_s_version_when_it_is_a_published_one(project, said) -> None:
    (header,) = read(render(build.page(versions=build.versions(project)))).find("header")
    assert header.find("a")[0].text == said
