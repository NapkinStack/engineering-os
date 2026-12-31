"""The page script: how it is written into the page, and what it may do."""

import base64
import hashlib

import page_builders as build
import pytest
from page_html import read

from napkinstack.status_page.assets import SCRIPT_FILE
from napkinstack.status_page.render import render

SCRIPT = SCRIPT_FILE.read_text(encoding="utf-8")


def test_the_page_ends_with_its_script_allowed_by_its_digest_alone():
    markup = render(build.page())
    assert markup.endswith(f"<script>{SCRIPT}</script>\n</body>\n</html>\n")
    assert markup.count("<script>") == 1
    policy = read(markup.split("<style>")[0]).find("meta")[2].attrs["content"].split("; ")
    digest = base64.b64encode(hashlib.sha256(SCRIPT.encode()).digest()).decode()
    assert f"script-src 'sha256-{digest}'" in policy
    assert "connect-src" not in "".join(policy) and "unsafe" not in "".join(policy)


def test_the_script_cannot_close_its_element_and_writes_no_markup():
    assert "</script" not in SCRIPT.lower()
    for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
        assert banned not in SCRIPT, banned


@pytest.mark.parametrize(
    "banned",
    [".style", "fetch(", "XMLHttpRequest", "import("]
    + ["setInterval", "setTimeout", "requestAnimationFrame"],
)
def test_the_script_of_a_file_asks_nothing_and_runs_no_timer(banned):
    # One value only the browser knows: the width of its scrollbar, handed to the sheet.
    assert banned not in SCRIPT.replace('root.style.setProperty("--gutter", ', "", 1)


def test_the_first_line_of_the_script_says_that_scripts_run():
    assert SCRIPT.splitlines()[0] == 'document.documentElement.classList.add("js");'


def test_the_theme_button_ends_the_header_and_waits_for_the_script():
    (header,) = read(render(build.page())).find("header")
    button = header.children[-1]
    assert (button.tag, button.classes) == ("button", ("theme",))
    assert button.attrs["type"] == "button" and "hidden" in button.attrs
    assert button.attrs["aria-label"] == "Use the dark theme"
    assert [one.attrs["aria-hidden"] for one in button.find("svg")] == ["true"]


def test_a_storage_that_throws_never_stops_the_script():
    lines = [line for line in SCRIPT.splitlines() if "localStorage" in line]
    assert lines and all("try {" in line for line in lines)


def test_a_panel_takes_the_focus_only_once_the_page_is_loaded():
    """Focusable earlier, the panel the address names is ringed as the page opens: no browser test sees it."""
    lines = [line.strip() for line in SCRIPT.splitlines()]
    assert [one for one in lines if "tabIndex = 0" in one] == ["if (loaded) panel.tabIndex = 0;"]
    assert [one for one in lines if "loaded = true" in one] == [
        'if (!loaded) addEventListener("load", () => { loaded = true; dress(); });'
    ]


def test_every_tab_link_leads_to_a_section_of_main():
    """The script builds each tab and its panel from this pair."""
    root = read(render(build.page()))
    targets = [one.attrs["href"] for one in root.find("nav")[0].find("a")]
    named = [
        f"#{one.attrs['id']}"
        for one in root.find("main")[0].children
        if one.tag == "section" and one.attrs["aria-labelledby"] == f"{one.attrs['id']}-title"
    ]
    assert len(targets) == 5 and named == targets
