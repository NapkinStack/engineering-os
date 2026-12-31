"""The hand-drawn line of the reference design: one drawing for every place."""


def underline() -> str:
    """Decorative, stretched to the width of what it underlines."""
    return (
        '<svg class="pen" viewBox="0 0 200 14" preserveAspectRatio="none" aria-hidden="true">'
        '<path d="M3 9C40 3 92 2 197 6 130 6 70 8 34 12"/></svg>'
    )
