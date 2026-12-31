"""Every command says what it is for, when to use it, and an example, and every text an agent reads
about the commands agrees with the parser (#674, D371)."""

from __future__ import annotations

import argparse
import re
import shlex
from pathlib import Path

import pytest

from napkinstack import cli, purpose

ROOT = Path(__file__).resolve().parents[2]
SKELETON = ROOT / "skeleton"
REFERENCE = SKELETON / ".nstack/handbook/commands.md"
RULE = re.compile(r"\b(?:[A-Z]\d+|[A-Z]\d+-[A-Z]?\d+)\b")  # a rule's code, M1 or T1-T5
CODE = re.compile(RULE.pattern + r"|commands\.[a-z]")  # and, on a command's line, a manifest key


def _parsers() -> dict[str, argparse.ArgumentParser]:
    found: dict[str, argparse.ArgumentParser] = {}

    def walk(parser, path):
        found[path] = parser
        for name, child in purpose.children(parser).items():
            walk(child, f"{path} {name}".strip())

    walk(cli.build_parser(), "")
    return found


def _command_helps() -> dict[str, str]:
    helps = {}
    for path, parser in _parsers().items():
        for action in parser._actions:
            if isinstance(action, argparse._SubParsersAction):
                for choice in action._choices_actions:
                    helps[f"{path} {choice.dest}".strip()] = choice.help or ""
    return helps


def test_every_command_has_a_purpose_and_nothing_else_does():
    assert set(purpose.PURPOSE) == set(_parsers())


@pytest.mark.parametrize("path", sorted(purpose.PURPOSE))
def test_a_purpose_says_when_within_bounds(path):
    description, examples = purpose.PURPOSE[path]
    assert len(description) <= 420, (path, len(description))
    said = r"nstack <command> --help" if not path else r"\b(Use it|Never use it)\b"
    assert re.search(said, description), path
    assert not RULE.search(description), (path, "a rule's code belongs to RULES.md and FAIL messages")
    assert examples, path


def test_a_command_line_in_the_list_is_short_and_free_of_codes():
    for path, line in _command_helps().items():
        assert line and len(line) <= 90, (path, len(line), line)
        assert not CODE.search(line), (path, line)


def test_every_argument_says_what_it_is_free_of_codes():
    for path, parser in _parsers().items():
        for action in parser._actions:
            if not isinstance(action, (argparse._HelpAction, argparse._SubParsersAction)):
                assert action.help, (path, action.dest)
                assert not RULE.search(action.help), (path, action.dest, action.help)


@pytest.mark.parametrize("path", sorted(purpose.PURPOSE))
def test_every_example_parses_as_that_command(path):
    parser = cli.build_parser()
    for line in purpose.examples(path):
        words = shlex.split(line)
        assert words[0] == "nstack" and words[1:1 + len(path.split())] == path.split(), (path, line)
        parser.parse_args(words[1:])  # an example the parser refuses exits here


def test_the_reference_is_the_parser_s_own_text():
    """Fresh, on the Python it was generated with: argparse lays usage lines differently across
    versions, so another interpreter would read a stale file where there is none."""
    import sys

    written = REFERENCE.read_text(encoding="utf-8")
    made_on = re.search(r"on Python (\d+\.\d+)", written)
    assert made_on, "the reference says the Python it was generated with"
    if made_on.group(1) != f"{sys.version_info[0]}.{sys.version_info[1]}":
        pytest.skip(f"commands.md was generated on Python {made_on.group(1)}: checked there, as CI does")
    assert written == purpose.reference(), (
        "regenerate: uv run python -m napkinstack.purpose > skeleton/.nstack/handbook/commands.md")


def test_the_reference_holds_no_colour_and_no_local_path(monkeypatch):
    monkeypatch.setenv("FORCE_COLOR", "1")
    text = purpose.reference()
    assert "\x1b[" not in text and str(Path.home()) not in text and str(ROOT) not in text


def _mentions():
    """`nstack <command> …` across the files delivered to a project — in backticks, and on the
    lines of code blocks and scripts — and in the engine's own purposes and next steps."""
    for file in sorted(SKELETON.rglob("*")):
        if file.is_file() and file.suffix in {".md", ".jinja", ".yml", ".yaml", ".sh"} and file != REFERENCE:
            text = file.read_text(encoding="utf-8")
            for span in re.findall(r"`(nstack [^`\n]+)`", text):
                yield file.relative_to(ROOT), span
            fenced = re.findall(r"^```[a-z]*\n(.*?)^```", text, re.M | re.S) if file.suffix != ".sh" else [text]
            for block in fenced:
                for line in block.splitlines():
                    line = re.sub(r"\{%.*?%\}", "", line.split(" #", 1)[0])
                    for part in re.split(r" · |; |&&|\|\|", line):
                        if (part := part.strip().lstrip("$ ")).startswith("nstack "):
                            yield file.relative_to(ROOT), part
    for path, (description, _) in purpose.PURPOSE.items():
        for named in re.findall(r"\bnstack ([a-z][a-z0-9-]*(?: [a-z][a-z0-9-]*)?(?: --[a-z-]+)?)", description):
            yield f"purpose: {path or 'nstack'}", "nstack " + named
    for path, step in purpose.NEXT.items():
        for named in re.findall(r"\bnstack [^,]+", step):
            yield f"next: {path}", named.strip()


def _resolve(words: list[str]) -> tuple[argparse.ArgumentParser | None, list[str]]:
    parser, rest = cli.build_parser(), words
    while rest and (children := purpose.children(parser)) and rest[0] in children:
        parser, rest = children[rest[0]], rest[1:]
    return parser, rest


def test_every_command_the_delivered_files_name_exists_with_its_options():
    commands = set(purpose.children(cli.build_parser()))
    for file, span in _mentions():
        for alternative in span.split("|") if re.fullmatch(r"nstack [a-z-]+( [a-z]+(\|[a-z]+)+)", span) else [span]:
            words = alternative.replace("…", " ").split()
            if words[0] != "nstack":
                words = span.split()[:2] + words
            head = words[1]
            if head.startswith("-") or not re.fullmatch(r"[a-z][a-z0-9-]*", head):
                continue
            assert head in commands, (str(file), span)
            parser, rest = _resolve(words[1:])
            if purpose.children(parser) and rest and re.fullmatch(r"[a-z][a-z-]*", rest[0]):
                raise AssertionError((str(file), span, f"no sub-command {rest[0]}"))
            flags = {flag for action in parser._actions for flag in action.option_strings}
            for word in rest[:rest.index("--")] if "--" in rest else rest:  # after --: the agent's own command
                flag = word.split("=", 1)[0].rstrip(",;:.)")
                if flag.startswith("--") and re.fullmatch(r"--[a-z][a-z-]*", flag):
                    assert flag in flags, (str(file), span, flag)


def test_the_readme_lists_exactly_the_commands():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    table = readme.split("## The commands", 1)[1].split("\n## ", 1)[0]
    commands = set(purpose.children(cli.build_parser()))
    for command in commands:
        assert re.search(rf"`(?:nstack )?{re.escape(command)}\b", table), command
    named = set(re.findall(r"`nstack ([a-z][a-z0-9-]*)", table))
    assert named <= commands, sorted(named - commands)


def test_the_help_says_a_person_alone_with_no_forge_is_served():
    """Read first by an agent deciding whether nstack fits its person (#834)."""
    parsers = _parsers()
    assert "a person alone" in " ".join(parsers[""].format_help().split())
    init = " ".join(parsers["init"].format_help().split())
    assert "a person alone" in init and "--forge none --owner-team alice" in init
