"""An address between angle brackets, as nstack's texts write it."""

from html import escape

from napkinstack.status_page.marks import marks


def test_an_address_loses_its_brackets_and_nothing_else_does() -> None:
    assert marks(escape("enrol (<https://example.org/a?b=1&c=2>): *now*")) == (
        "enrol (https://example.org/a?b=1&amp;c=2): <em>now</em>"
    )
    assert marks(escape("`<https://example.org>` and <script> stay")) == (
        "<code>&lt;https://example.org&gt;</code> and &lt;script&gt; stay"
    )
