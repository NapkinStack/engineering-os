"""The page script: how it is written into the page, and what it may do."""

import base64
import hashlib

import page_builders as build
import pytest
from page_html import read

from napkinstack.status_page.assets import LIVE_SCRIPT_FILE, MOTION_SCRIPT_FILE, SCRIPT_FILE
from napkinstack.status_page.render import render

SCRIPT = SCRIPT_FILE.read_text(encoding="utf-8")
LIVE = (MOTION_SCRIPT_FILE, LIVE_SCRIPT_FILE, SCRIPT_FILE)


@pytest.mark.parametrize(("live", "files"), [(False, (SCRIPT_FILE,)), (True, LIVE)], ids=["a file", "live"])
def test_each_page_ends_with_its_scripts_each_allowed_by_its_digest_alone(live, files):
    markup = render(build.page(), live=live)
    written = [file.read_text("utf-8") for file in files]
    assert markup.endswith("".join(f"<script>{one}</script>\n" for one in written) + "</body>\n</html>\n")
    assert markup.count("<script>") == len(files)
    policy = read(markup.split("<style>")[0]).find("meta")[2].attrs["content"].split("; ")
    digests = [base64.b64encode(hashlib.sha256(one.encode()).digest()).decode() for one in written]
    assert f"script-src {' '.join(f'{chr(39)}sha256-{one}{chr(39)}' for one in digests)}" in policy
    assert ("connect-src 'self'" in policy) is live
    assert "unsafe" not in "".join(policy)
    if not live:
        assert "connect-src" not in "".join(policy) and "fetch(" not in markup and "Pause updates" not in markup


@pytest.mark.parametrize("file", LIVE, ids=[one.name for one in LIVE])
def test_no_script_can_close_its_element_or_writes_markup(file):
    text = file.read_text("utf-8")
    assert "</script" not in text.lower()
    for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
        assert banned not in text, banned


@pytest.mark.parametrize(
    "banned",
    [".style", "fetch(", "XMLHttpRequest", "import("]
    + ["setInterval", "setTimeout", "requestAnimationFrame"],
)
def test_the_script_of_a_file_asks_nothing_and_runs_no_timer(banned):
    # One value only the browser knows: the width of its scrollbar, handed to the sheet. And one
    # wait, after a press: the button that copied is ready again.
    allowed = ('root.style.setProperty("--gutter", ', "setTimeout(() => ready(button), 2200)")
    script = SCRIPT
    for one in allowed:
        assert SCRIPT.count(one) == 1
        script = script.replace(one, "")
    assert banned not in script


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
    assert len(targets) == 7 and named == targets
