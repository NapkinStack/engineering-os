"""One cycle, one last day: every part of the page that dates it says the same."""

import re

import page_showcase as show
from page_html import read

from napkinstack.status_page.render import render


def test_history_dates_the_open_cycle_once():
    (history,) = [one for one in read(render(show.full())).find("section") if one.attrs.get("id") == "history"]
    ends = re.findall(r"15 Dec to (\d+ Dec)", history.text)
    assert len(ends) > 1 and set(ends) == {"28 Dec"}
