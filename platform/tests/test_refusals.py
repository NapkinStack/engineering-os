"""A refusal says what to do next (D451): the kernel tells an agent to apply its `Action:`.

Read from the source, so that a new refusal is seen without a case written for it: every `FAIL [`
given to `print` holds an `Action:`, or is named below with where its next step is. What a rule
gives to `fail()`, or a function returns as its reason, is not read here.
"""

from __future__ import annotations

import ast
import itertools
from pathlib import Path

import napkinstack

SOURCE = Path(napkinstack.__file__).parent

# The message itself names the value, the form or the command expected.
IN_ITS_WORDS = {
    ("adopt.py", "FAIL [adopt import] --accept names"),
    ("adopt.py", "FAIL [adopt import] invalid name"),
    ("adopt.py", "FAIL [adopt import] --from "),
    ("config.py", "FAIL [config]  is not a setting"),
    ("fitness/pr_scope.py", "\nFAIL [P1] This PR changes"),
    ("modules.py", "FAIL [new-module] invalid name"),
    ("modules.py", "FAIL [new-module] invalid owner"),
    ("modules.py", "FAIL [new-contract] invalid name"),
    ("modules.py", "FAIL [] module '' not found"),
    ("skills.py", "  FAIL [S1]  not found in "),
    ("skills.py", "  FAIL [S2] : expected a skills section"),
}
# Its text, or its next step, is written elsewhere: a reason passed in, or lines printed after it.
WRITTEN_ELSEWHERE = {
    ("adopt.py", "FAIL [adopt start] "),
    ("adopt.py", "FAIL [adopt import] "),
    ("adopt.py", "FAIL [adopt check] modules/"),
    ("attest.py", "FAIL [attest] "),
    ("hold.py", "FAIL [hold] "),
    ("hold.py", "FAIL [deliver] "),
    ("hold.py", "FAIL [deliver] : "),
    ("modules.py", "FAIL [e2e] module '': "),
    ("project.py", "FAIL [update]  is checked out"),
    ("project.py", "FAIL [update] NapkinStack "),
    ("project.py", "FAIL [update] forge "),
    ("project.py", "FAIL [config]  is checked out"),
    ("project.py", "FAIL [config]   -> "),
    ("settings.py", "FAIL [settings] "),
}
# A project's own command failed: its output, just above, says why.
RELAYED = {
    ("attest.py", "FAIL [attest] : "),
    ("modules.py", "FAIL [] module '': `` exited with "),
}


def _texts(node: ast.AST) -> list[str]:
    """The fixed words of a printed value, in order, once for each way its conditions can go; what
    a run fills in is left out."""
    if isinstance(node, ast.Constant):
        return [node.value if isinstance(node.value, str) else ""]
    if isinstance(node, ast.FormattedValue):
        return ["Action:" if "_then(" in ast.unparse(node) else ""]  # hold._then adds the line itself
    if isinstance(node, ast.IfExp):
        return _texts(node.body) + _texts(node.orelse)
    if isinstance(node, ast.JoinedStr):
        parts = node.values
    elif isinstance(node, ast.BinOp):
        parts = [node.left, node.right]
    else:
        return [""]  # a name, a call: filled in by the run
    return ["".join(way) for way in itertools.product(*map(_texts, parts))]


def _refusals(source: str) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "print" and node.args:
            found += [text for text in _texts(node.args[0]) if "FAIL [" in text]
    return found


def _silent(source: str) -> list[str]:
    return [text for text in _refusals(source) if "Action:" not in text]


def _named(name: str, text: str) -> list[tuple[str, str]]:
    """The entries that name this text: whole where the text is only its opening, else by its start."""
    return [entry for entry in IN_ITS_WORDS | WRITTEN_ELSEWHERE | RELAYED
            if entry[0] == name and (text == entry[1] or (entry[1].split("] ", 1)[1].strip(" :") and text.startswith(entry[1])))]


def test_every_printed_refusal_says_what_to_do_or_is_named_here():
    unnamed, used = [], set()
    for path in sorted(SOURCE.rglob("*.py")):
        name = path.relative_to(SOURCE).as_posix()
        for text in _silent(path.read_text(encoding="utf-8")):
            entries = _named(name, text)
            used.update(entries)
            if not entries:
                unnamed.append(f"{name}: {text!r}")
    assert not unnamed, "no Action: in\n" + "\n".join(unnamed)
    assert not (stale := (IN_ITS_WORDS | WRITTEN_ELSEWHERE | RELAYED) - used), f"named here, no longer printed so: {stale}"


def test_the_reading_sees_a_silent_refusal_on_either_side_of_a_condition():
    assert _silent('print(f"FAIL [x] {a} is held.")') == ["FAIL [x]  is held."]
    assert _silent('print(f"FAIL [x] {a}.\\n      Action: b" if c else "FAIL [x] d.")') == ["FAIL [x] d."]
    assert _silent('print("FAIL [x] d" + (f": {a}" if a else ".") + "\\n      Action: b")') == []
    assert _silent('print(f"FAIL [x] {a}{_then(a, \'b\')}")') == []
    assert _named("hold.py", "FAIL [hold] something new") == []
