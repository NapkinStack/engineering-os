"""The Guide's first parts: how a team works with nstack, who does what, its commands and its words.

Pure. The page reads whole without the script, which makes the road walkable and gives the search.
What a command is for comes from `purpose.py`, a word's meaning from `hints.py`.
"""

from __future__ import annotations

import re
from html import escape
from typing import NamedTuple

from napkinstack.purpose import PURPOSE

from .hints import GUIDE_WORDS, term
from .lots_map import WORDS, icon
from .model import State


class Step(NamedTuple):
    name: str
    who: str
    what: str
    you: str
    command: str | None = None
    tab: tuple[str, str] | None = None  # where the page shows it
    state: State | None = None  # the example's


ROAD = (
    Step("Idea", "You and an agent",
         "You bring an idea. The agent asks one question at a time, then another one challenges it.",
         "Say go, or stop here.", "discover"),
    Step("Frame", "You decide",
         "The agent proposes a charter: who it is for, which problem, what success looks like.",
         "Correct it, then accept it."),
    Step("Plan", "You decide",
         "A cycle takes one goal, a short list of results and an end date, which is a limit.",
         "Accept the cycle.", "plan", ("plan", "Plan"), State.FREE),
    Step("Take", "An agent or a person",
         "Someone takes a deliverable that is ready. The others see it, and nobody does it twice.",
         "Nothing.", "claim", ("who", "Who did what"), State.PROGRESS),
    Step("Build", "Its holder",
         "The proof comes first, and is seen failing. Then the smallest change that makes it pass.",
         "Nothing.", "test", ("plan", "Plan"), State.PROGRESS),
    Step("Check", "Someone else",
         "Every check runs and is recorded, by your CI or by the command below. "
         "When a test sheet is asked for, someone who did not write the change runs it.",
         "Approve the change, when it waits for you.", "attest", ("overview", "Overview"), State.REVIEW),
    Step("Deliver", "Its holder",
         "The change is merged. What proves each criterion is recorded with it.",
         "Accept it, or say what is missing.", "deliver", ("overview", "Overview"), State.DONE),
    Step("Close", "You decide",
         "The cycle ends. What was learned is written, and the decisions that are due are read again.",
         "Choose what comes next.", "plan", ("history", "History"), State.ACCEPTED),
)

ROLES = (
    ("You, the decider", "The person who owns the project.",
     ("Accept the charter and each cycle", "Accept a change of scope",
      "Choose to ship, reframe or stop when a cycle reaches its end date")),
    ("The agents", "They propose, build and record.",
     ("Ask instead of guessing", "Take one piece of work at a time", "Leave a proof of what they did")),
    ("The verifier", "Never the one who wrote the change.",
     ("Runs the test sheet", "Looks for what the change made false", "Says what was not checked")),
)

# The commands a team meets, by what one wants to do; `nstack --help` has them all.
COMMANDS = (
    ("Know where we are", ("plan", "dashboard", "doctor")),
    ("Start something", ("init", "adopt", "discover", "new-module")),
    ("Do the work", ("claim", "check", "test", "attest", "deliver")),
    ("Keep nstack healthy", ("fitness", "update", "feedback")),
)


def road() -> str:
    """One piece of work, D7, from the idea to the end of its cycle."""
    steps = "\n".join(_step(no, step) for no, step in enumerate(ROAD, 1))
    return (
        '<section id="the-road" aria-labelledby="the-road-title">\n'
        '  <h3 id="the-road-title">From an idea to a delivery</h3>\n'
        "  <p>Follow one piece of work, D7, through the eight steps.</p>\n"
        f'  <div class="road"><ol class="steps" aria-live="polite">\n{steps}\n</ol></div>\n'
        "</section>"
    )


def _step(no: int, step: Step) -> str:
    what = escape(step.what)
    if step.name == "Plan":
        what = what.replace("cycle", term("cycle", "cycle"), 1)
    if step.state:
        drawn = f'<dd class="example {step.state.value}">{icon(step.state)}{WORDS[step.state]}</dd>'
    elif no == 1:  # the tab's first "deliverable"
        drawn = f"<dd>Not a {term('deliverable', 'deliverable')} yet</dd>"
    else:
        drawn = "<dd>Not a deliverable yet</dd>"
    command = f"<div><dt>Command</dt><dd><code>nstack {step.command}</code></dd></div>" if step.command else ""
    see = f'<p><a href="#{step.tab[0]}">See it in {step.tab[1]}</a></p>' if step.tab else ""
    return (
        f'<li class="step"><h4><span class="num">{no}</span> <span class="step-name">{step.name}</span></h4>'
        f'<p class="by">{step.who}</p><p class="what">{what}</p>'
        f"<dl><div><dt>You</dt><dd>{step.you}</dd></div><div><dt>The example, D7</dt>{drawn}</div>{command}</dl>{see}</li>"
    )


def roles() -> str:
    cards = "\n".join(
        f"<article><h4>{name}</h4><p>{who}</p><ul>{''.join(f'<li>{one}</li>' for one in does)}</ul></article>"
        for name, who, does in ROLES
    )
    return (
        '<section id="who-decides" aria-labelledby="who-decides-title">\n'
        f'  <h3 id="who-decides-title">Who does what</h3>\n  <div class="roles">\n{cards}\n</div>\n'
        "</section>"
    )


def commands_and_words() -> str:
    """One search over both; every entry is in the page."""
    groups = "\n".join(
        f'<div class="group"><h4>{title}</h4><ul>{"".join(map(_command, names))}</ul></div>'
        for title, names in COMMANDS
    )
    words = "\n".join(
        f'<div class="entry"><dt>{word[:1].upper()}{word[1:]}</dt><dd>{escape(meaning)}</dd></div>'
        for word, meaning in GUIDE_WORDS.items()
    )
    return (
        '<section id="commands-and-words" aria-labelledby="commands-and-words-title">\n'
        '  <h3 id="commands-and-words-title">Find a command or a word</h3>\n'
        "  <p>Your agents run most of these commands. You can too. Choose one to read when to use it.</p>\n"
        '  <div class="guide-search" hidden><div class="find"><label for="guide-search">Search</label>'
        '<input id="guide-search" type="search" autocomplete="off"></div><span role="status"></span></div>\n'
        f'  <div class="commands">\n{groups}\n</div>\n'
        f'  <div id="words-used-here" class="group"><h4>Words used here</h4>\n  <dl>\n{words}\n  </dl></div>\n'
        "</section>"
    )


def _command(name: str) -> str:
    """What it does, then the rest of its purpose and an example once it is opened."""
    purpose, examples = PURPOSE[name]
    first, rest = re.split(r"[.;] ", purpose, maxsplit=1)
    return (
        f'<li class="entry"><details><summary><code>nstack {name}</code><span>{escape(first)}.</span></summary>'
        f'<p>{escape(rest[:1].upper() + rest[1:])}</p><p class="try"><code>{escape(examples[0][1])}</code></p></details></li>'
    )
