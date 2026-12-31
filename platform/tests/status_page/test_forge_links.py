"""The links to the forge: only to a web address, and to the file the cycle names."""

import time

import page_builders as build
import pytest

from napkinstack.status_page.history_tab import history_tab
from napkinstack.status_page.marks import marks
from napkinstack.status_page.plan_tab import forge_link


@pytest.mark.parametrize("url", [None, "javascript:alert(1)//", "file:///etc", "ssh://host.example/a"])
def test_an_address_that_is_not_of_the_web_is_no_link(url):
    assert forge_link(build.project(url=url), "pull/4", "#4") == "#4"


@pytest.mark.parametrize("url", ["https://host.example/a/b", "http://host.example/a/b"])
def test_a_web_address_is_a_link(url):
    assert forge_link(build.project(url=url), "pull/4", "#4") == f'<a href="{url}/pull/4">#4</a>'


def test_the_path_of_a_cycle_file_is_quoted():
    project = build.project(url="https://host.example/a/b", commit="abcdef0")
    markup = history_tab(build.page(project=project, past=(build.past_cycle(file="docs/a b#c?.md"),)))
    assert 'href="https://host.example/a/b/blob/abcdef0/docs/a%20b%23c%3F.md"' in markup


def test_many_addresses_never_closed_cost_no_time():
    before = time.perf_counter()
    marks("&lt;https://" * 8000)
    assert time.perf_counter() - before < 1
    assert marks("&lt;https://a.example/?b&amp;c&gt;") == "https://a.example/?b&amp;c"
