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
CODE = re.compile(r"\b(?:[A-Z]\d+|[A-Z]\d+-[A-Z]?\d+)\b|commands\.[a-z]")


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
    assert re.search(r"\b[Uu]se (it|nstack|--)", description), path
    assert examples, path


def test_a_command_line_in_the_list_is_short_and_free_of_codes():
    for path, line in _command_helps().items():
        assert line and len(line) <= 90, (path, len(line), line)
        assert not CODE.search(line), (path, line)


def test_every_argument_says_what_it_is():
    for path, parser in _parsers().items():
        for action in parser._actions:
            if not isinstance(action, (argparse._HelpAction, argparse._SubParsersAction)):
                assert action.help, (path, action.dest)


@pytest.mark.parametrize("path", sorted(purpose.PURPOSE))
def test_every_example_parses_as_that_command(path):
    parser = cli.build_parser()
    for line in purpose.examples(path):
        words = shlex.split(line)
        assert words[0] == "nstack" and words[1:1 + len(path.split())] == path.split(), (path, line)
        parser.parse_args(words[1:])  # an example the parser refuses exits here


def test_the_reference_is_the_parser_s_own_text():
    assert REFERENCE.read_text(encoding="utf-8") == purpose.reference(), (
        "regenerate: uv run python -m napkinstack.purpose > skeleton/.nstack/handbook/commands.md")


def _mentions():
    """`nstack <command> …` in backticks, across the files delivered to a project."""
    for file in sorted(SKELETON.rglob("*")):
        if file.is_file() and file.suffix in {".md", ".jinja", ".yml", ".yaml", ".sh"} and file != REFERENCE:
            for span in re.findall(r"`(nstack [^`\n]+)`", file.read_text(encoding="utf-8")):
                yield file.relative_to(ROOT), span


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


def test_the_readme_lists_every_command():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    table = readme.split("## The commands", 1)[1].split("\n## ", 1)[0]
    for command in purpose.children(cli.build_parser()):
        assert re.search(rf"`(?:nstack )?{re.escape(command)}\b", table), command
