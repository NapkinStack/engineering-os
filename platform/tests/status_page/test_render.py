"""What `status_page.render.render` writes: the page, without its styling."""

import base64
import hashlib
import time
from datetime import date, datetime

import page_builders as build
import pytest
from page_html import plain, read, unlined

from napkinstack.status_page.lots_map import icon
from napkinstack.status_page.marks import marks
from napkinstack.status_page.model import Need, State, Unread
from napkinstack.status_page.render import render as _render

FORGE = "https://forge.example/acme"
HOSTILE = '<Acme> & "co"'
ESCAPED = "&lt;Acme&gt; &amp; &quot;co&quot;"


def page(*states, read_on=datetime(2026, 12, 24, 19, 2), name="Acme", url=None, commit=None, **fields):
    """A page whose deliverables are in these states."""
    items = tuple(build.deliverable(f"D{no}", state) for no, state in enumerate(states, 1))
    project = build.project(name, url, commit, read_at=read_on)
    return build.page(items, project=project, **fields)


def render(*states, **fields):
    return unlined(plain(_render(page(*states, **fields))))


def section(markup, ident):
    return markup.split(f'<section id="{ident}"')[1].split("</section>")[0]


def texts(markup, tag="", cls=""):
    return [one.text for one in read(markup).find(tag, cls)]


def test_the_shell_of_the_document():
    root = read(render())
    (html,), (skip,) = root.find("html"), root.find("a", "skip")
    assert html.attrs["lang"] == "en"
    assert {"name": "viewport", "content": "width=device-width, initial-scale=1"} in [
        one.attrs for one in root.find("meta")
    ]
    assert (skip.attrs["href"], skip.text) == ("#content", "Skip to content")
    assert root.find("main")[0].attrs["id"] == "content"
    tags = [one.tag for one in root.all()]
    assert tags.index("header") < tags.index("main") < tags.index("footer")


def test_the_header_names_the_project_and_links_the_sections_and_nstack():
    (header,) = read(render()).find("header")
    assert [one.text for one in header.find("h1")] == ["Acme"]
    assert header.find("nav")[0].attrs["aria-label"] == "Sections"
    assert [(one.attrs["href"], one.text) for one in header.find("a")] == [
        ("#versions", "Powered by nstack"),
        ("#overview", "Overview"),
        ("#plan", "Plan"),
        ("#who", "Who did what"),
        ("#history", "History"),
        ("#decisions", "Decisions"),
        ("#versions", "Versions"),
        ("#guide", "Guide"),
    ]


@pytest.mark.parametrize(
    ("moment", "label"),
    [
        (datetime(2026, 12, 24, 19, 2), "24 Dec 2026, 19:02"),
        (datetime(2026, 3, 5, 8, 7), "5 Mar 2026, 08:07"),
    ],
)
def test_when_it_was_read_stands_in_the_header_and_first_in_the_content(moment, label):
    """The sheet shows one of the two, by the width of the screen."""
    root = read(render(read_on=moment))
    lines = [root.find("header")[0].find(cls="read-line")[0], root.find("main")[0].children[0]]
    for line in lines:
        (when,) = line.find("time")
        assert (line.text, when.attrs["datetime"]) == (f"Read {label}", moment.isoformat())


def test_the_seven_sections_in_order_each_named_by_its_heading_and_asking_its_question():
    sections = [one for one in read(render()).find("main")[0].children if one.tag == "section"]
    assert [(one.attrs["id"], one.find(cls="question")[0].text) for one in sections] == [
        ("overview", "What needs you? Where is the cycle? What is moving?"),
        ("plan", "Which lots, in which order, what is each deliverable waiting for?"),
        ("who", "Who works on what, and what was delivered?"),
        ("history", "How did the past cycles go?"),
        ("decisions", "What was decided, and does it still hold?"),
        ("versions", "Which nstack is used here, and what did it change?"),
        ("guide", "How does a team work with nstack, and what does this page say?"),
    ]
    for one in sections:
        assert one.attrs["aria-labelledby"] == one.find("h2")[0].attrs["id"]


def test_the_guide_lists_what_was_not_read_in_order_escaped():
    unread = (Unread("plan", "the file is missing"), Unread('<cycle> & "x"', "cannot read <a> & 'b'"))
    markup = render(unread=unread)
    (guide,) = [one for one in read(markup).find("section") if one.attrs["id"] == "guide"]
    assert [one.text for one in guide.find("li", "unread")] == [
        "plan: the file is missing",
        "<cycle> & \"x\": cannot read <a> & 'b'",
    ]
    assert "<cycle>" not in markup and "<a>" not in markup
    assert "Every source was read." not in markup


@pytest.mark.parametrize(
    ("url", "commit", "shown", "href"),
    [
        (FORGE, "0123456789abcdef", "01234567", f"{FORGE}/commit/0123456789abcdef"),
        (FORGE, "a" * 7, "aaaaaaa", f"{FORGE}/commit/{'a' * 7}"),
        (FORGE, "a" * 64, "aaaaaaaa", f"{FORGE}/commit/{'a' * 64}"),
        (FORGE, "a" * 6, None, None),
        (FORGE, "a" * 65, None, None),
        (FORGE, "not-a-commit", None, None),
        (FORGE, None, None, None),
        (None, "abcdef0", "abcdef0", None),
        ("http://forge.example/acme", "abcdef0", "abcdef0", "http://forge.example/acme/commit/abcdef0"),
        ("javascript:alert(1)//", "abcdef0", "abcdef0", None),
        (
            'https://forge.example/x" onload="y',
            "abcdef0",
            "abcdef0",
            'https://forge.example/x" onload="y/commit/abcdef0',
        ),
    ],
    ids=["long", "seven", "sixty-four", "six", "sixty-five", "no hex", "none", "no url", "http"]
    + ["a script", "hostile"],
)
def test_the_footer_shows_the_commit_and_links_it_only_when_safe(url, commit, shown, href):
    (footer,) = read(render(url=url, commit=commit)).find("footer")
    said = [one.text for one in footer.children]
    assert said == ["NapkinStack", *([shown] if shown else []), "This page does not update itself."]
    links = [one.attrs for one in footer.find("a")]
    assert links == [{"href": "https://github.com/NapkinStack"}, *([{"href": href}] if href else [])]


def test_the_policy_comes_before_the_style_and_allows_it_by_its_digest_alone():
    markup = render()
    meta = markup.index('http-equiv="Content-Security-Policy"')
    assert meta < markup.index("<style>")
    policy = read(markup).find("meta")[2].attrs["content"]
    css = markup.split("<style>", 1)[1].split("</style>", 1)[0]
    digest = base64.b64encode(hashlib.sha256(css.encode()).digest()).decode()
    for rule in ("default-src 'none'", "base-uri 'none'", "form-action 'none'", f"'sha256-{digest}'"):
        assert rule in policy
    assert "unsafe-inline" not in policy and "connect-src" not in policy


@pytest.mark.parametrize(
    ("cycle", "title"),
    [(None, ESCAPED), (build.cycle(name='<A> & "b"'), f"{ESCAPED}, cycle 3")],
    ids=["no cycle", "a cycle"],
)
def test_the_names_of_the_project_and_of_the_cycle_are_escaped(cycle, title):
    markup = render(name=HOSTILE, cycle=cycle)
    assert f"<title>{title}</title>" in markup and f"<h1>{ESCAPED}</h1>" in markup
    assert "<Acme>" not in markup and "<A>" not in markup
    if cycle:
        assert texts(markup, cls="cycle-name") == ['Cycle 3, <A> & "b"']


UNREAD_HEADLINE = "What waits on you could not be read"
NO_CHARTER = "This project has no charter yet"
NEEDS_UNREAD = (Unread("needs", "nstack gave no reason"),)


@pytest.mark.parametrize(
    ("needs", "stage", "unread", "headline"),
    [
        (0, None, (), "Nothing waits on you"),
        (1, "framed", (), "One thing waits on you"),
        (1, "unreadable", (), "One thing waits on you"),
        (3, None, (), "3 things wait on you"),
        (None, None, (), UNREAD_HEADLINE),
        (None, "framed", NEEDS_UNREAD, UNREAD_HEADLINE),
        (0, "unframed", (), NO_CHARTER),
        (None, "unframed", (), NO_CHARTER),
        (3, "unframed", (), "3 things wait on you"),
        (None, "unframed", NEEDS_UNREAD, UNREAD_HEADLINE),
    ],
)
def test_the_headline_counts_the_needs_and_never_guesses_them(needs, stage, unread, headline):
    given = None if needs is None else tuple(Need(f"n{no}") for no in range(needs))
    markup = render(needs=given, stage=stage, unread=unread)
    assert texts(markup, cls="headline") == [headline]
    assert ("Every source was read." in markup) is not unread
    if unread:
        assert unread[0].reason in markup
    assert bool(read(markup).find("ul", "needs")) is bool(needs)


@pytest.mark.parametrize(
    ("stage", "unread", "said"),
    [
        (None, (), "No cycle is open."),
        ("framed", (), "No cycle is open."),
        ("unframed", (), "No cycle is open."),
        (None, ("forge",), "No cycle is open."),
        (None, ("plan",), "The cycle could not be read."),
        (None, ("cycle",), "The cycle could not be read."),
        ("unreadable", (), "The cycle could not be read."),
    ],
)
def test_no_cycle_is_said_only_when_the_cycle_was_read(stage, unread, said):
    overview = section(render(stage=stage, unread=tuple(Unread(what, "x") for what in unread)), "overview")
    other = {"No cycle is open.", "The cycle could not be read."} - {said}
    assert said in texts(f"<div{overview}</div>", "p") and not any(one in overview for one in other)


@pytest.mark.parametrize("count", [1, 3, 4, 11])
def test_the_needs_past_the_third_wait_behind_a_count_in_nstack_order(count):
    needs = tuple(Need(f"need {no}") for no in range(count))
    (card,) = read(render(needs=needs)).find("div", "needs-card")
    lists = [[one.text for one in ul.find("li")] for ul in card.find("ul", "needs")]
    expected = [need.text for need in needs]
    assert lists == [expected[:3], *([expected[3:]] if count > 3 else [])]
    folded = card.find("details", "more-needs")
    assert [(one.parent, one.find("summary")[0].text) for one in folded] == (
        [(card, f"{count - 3} more")] if count > 3 else []
    )


@pytest.mark.parametrize(
    ("needs", "folded"),
    [(["x" * 200], 0), (["y" * 201], 1), (["a", "b", "c", "w" * 201], 1), (['<b>"a"</b> ' + "z" * 201], 1)],
    ids=["at the limit", "over it", "over it among the hidden", "marks and quotes whole"],
)
def test_a_long_need_is_folded_with_its_whole_text_written_once(needs, folded):
    markup = render(needs=tuple(Need(one) for one in needs))
    found = read(markup).find("details", "need")
    assert [one.find("summary")[0].text for one in found] == ([needs[-1]] if folded else [])
    assert [one.text for one in read(markup).find("li")].count(needs[-1]) == 1
    assert markup.count("z" * 201) <= 1 and "<b>" not in markup


@pytest.mark.parametrize(
    ("written", "read_as"),
    [
        (
            "See `docs/` and *Business*",
            "See <code>docs/</code> and <em>Business</em>",
        ),
        ("`a*b` and *c*", "<code>a*b</code> and <em>c</em>"),
        ("run `*x*` or `**x**` now", "run <code>*x*</code> or <code>**x**</code> now"),
        ("a **b** c", "a <strong>b</strong> c"),
        ("*b* and a*b*c", "<em>b</em> and a<em>b</em>c"),
        ("the *Paid Apps* one", "the <em>Paid Apps</em> one"),
        ("2 * 3 * 4", "2 * 3 * 4"),
        ("* a* and *b *", "* a* and *b *"),
        ("** a** and **b **", "** a** and **b **"),
        ("**b* and ***b*", "**b* and ***b*"),
        ("*a**b*", "*a**b*"),
        ("A lone `b` stays `", "A lone <code>b</code> stays `"),
    ],
)
def test_the_marks_of_a_text(written, read_as):
    assert marks(written) == read_as


@pytest.mark.parametrize(
    ("need", "item"),
    [("`<b>`", "<code>&lt;b&gt;</code>"), ("**<script>**", "<strong>&lt;script&gt;</strong>")],
)
def test_a_need_is_escaped_before_its_marks_are_read(need, item):
    assert f"<li>{item}</li>" in render(needs=(Need(need),))


@pytest.mark.parametrize("star", ["*", "**"])
def test_marks_stay_linear_on_a_run_of_spaces(star):
    """A pattern that reads a space twice goes exponential: about ten seconds of this
    process at 28 spaces, microseconds otherwise. Processor time: a loaded machine
    that makes the test wait does not count."""
    text = f"{star}a{' ' * 28}b"
    started = time.process_time()
    assert marks(text) == text
    assert time.process_time() - started < 1.0


DONE, FREE, UNKNOWN = State.DONE, State.FREE, State.UNKNOWN
THREE = (DONE, State.ACCEPTED, FREE)
APART = (State.DEFERRED, State.DROPPED)


@pytest.mark.parametrize(
    ("states", "day", "read_on", "figure"),
    [
        (THREE, 1, date(2026, 12, 1), "2 of 3 delivered, day 1 of 14"),
        ((*THREE, *APART), 6, date(2026, 12, 6), "2 of 3 delivered, day 6 of 14"),
        ((FREE, FREE), -3, date(2026, 11, 28), "0 of 2 delivered, starts 1 Dec 2026"),
        ((), 0, date(2026, 11, 30), "0 of 0 delivered, starts 1 Dec 2026"),
        ((), 13, date(2026, 12, 13), "0 of 0 delivered, day 13 of 14"),
        ((), 14, date(2026, 12, 14), "0 of 0 delivered, day 14 of 14"),
        # `end` is the first day the cycle is over, as nstack's own words count it.
        ((DONE,) * 3, 15, date(2026, 12, 15), "All 3 delivered, over since 15 Dec 2026"),
        ((), 47, date(2027, 1, 16), "0 of 0 delivered, over since 15 Dec 2026"),
        ((DONE, UNKNOWN), 6, date(2026, 12, 6), "1 of 2 delivered, 1 not read, day 6 of 14"),
        ((FREE, UNKNOWN), 6, date(2026, 12, 6), "0 of 2 delivered, 1 not read, day 6 of 14"),
        ((UNKNOWN, UNKNOWN), 6, date(2026, 12, 6), "Deliveries not read, day 6 of 14"),
    ],
)
def test_the_figure_of_the_cycle(states, day, read_on, figure):
    moment = datetime.combine(read_on, datetime.min.time())
    markup = render(*states, read_on=moment, cycle=build.cycle(day=day))
    assert texts(markup, cls="figure") == [figure]
    assert texts(markup, cls="cycle-name") == ["Cycle 3, Alpha"]
    assert texts(markup, cls="dates") == ["1 Dec 2026 to 14 Dec 2026"]


@pytest.mark.parametrize(
    ("day", "length", "past", "today", "upcoming"),
    [(1, 14, 0, 1, 13), (6, 14, 5, 1, 8), (20, 14, 14, 0, 0), (1, 60, 0, 1, 59), (1, 61, 0, 0, 0)],
)
def test_the_days_of_the_cycle_up_to_sixty(day, length, past, today, upcoming):
    strips = read(render(cycle=build.cycle(day=day, length=length))).find("ul", "days")
    assert len(strips) == (length <= 60)
    days = [one.classes[0] for strip in strips for one in strip.find("li")]
    assert days == ["past"] * past + ["today"] * today + ["next"] * upcoming
    assert all(strip.attrs["aria-hidden"] == "true" for strip in strips)


FOUR = [("free", "Free"), ("progress", "In progress"), ("review", "In review"), ("done", "Delivered")]


@pytest.mark.parametrize(
    ("states", "counts"),
    [
        ((FREE,), [1, 0, 0, 0]),
        ((FREE, DONE, State.ACCEPTED), [1, 0, 0, 2]),
        # Not all read: no zero is said, it would be a guess.
        ((UNKNOWN,), [None, None, None, None]),
        ((FREE, UNKNOWN), [1, None, None, None]),
    ],
)
def test_the_states_of_the_cycle_each_with_its_drawing_and_count(states, counts):
    markup = render(*states, cycle=build.cycle())
    rows = [(klass, word, no) for (klass, word), no in zip(FOUR, counts, strict=True) if no is not None]
    if UNKNOWN in states:
        rows.append(("unknown", "Not read", states.count(UNKNOWN)))
    (table,) = read(markup).find("dl", "states")
    assert [
        (row.classes[0], row.find("dt")[0].text, int(row.find("dd")[0].text)) for row in table.children
    ] == rows
    for klass, word, _ in rows:
        assert f'<div class="{klass}"><dt>{icon(State(klass))}{word}</dt>' in markup
    assert ("Not read" in section(markup, "overview")) is (UNKNOWN in states)


@pytest.mark.parametrize("lots", [(), (build.lot("B", ("D1",)),)], ids=["no lots", "lots"])
def test_the_overview_writes_one_map_and_no_empty_block(lots):
    markup = render(FREE, lots=lots)
    assert markup.count('<div class="map">') == 1
    assert "\n\n" not in section(markup, "overview")
