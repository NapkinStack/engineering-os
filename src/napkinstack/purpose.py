"""What each command is for, when to use it, and an example (#674, D371).

The parser's own text: `cli.build_parser` lays each entry on its command as the `description` and
the `epilog` of `nstack <command> --help`. `.nstack/handbook/commands.md` is generated from that
help — `uv run python -m napkinstack.purpose > skeleton/.nstack/handbook/commands.md` — for an
agent that reads the repository without running nstack; a test fails when it is stale.

Shape: what it does, then "Use it when …"; "Not for … (use nstack X)" only where a neighbour is
easily taken for it. Examples are command lines a test parses, each under a comment.
"""

from __future__ import annotations

import argparse
import textwrap

# key: the command's path ("" for nstack itself); value: (description, ((comment, command line), ...))
PURPOSE: dict[str, tuple[str, tuple[tuple[str, str], ...]]] = {
    "": ("The NapkinStack engine: it creates or adopts a project, judges it against the framework's rules, "
         "and carries its plan, its holds and its agents — for a team or a person alone, on a forge or none. "
         "Use nstack <command> --help to learn what a "
         "command is for and when; a rule's code is explained in .nstack/handbook/RULES.md.",
         (("what needs a person, and where the project stands", "nstack plan"),
          ("is this workstation ready", "nstack doctor"))),
    "manifests": ("Checks every module's manifest: lifecycle, deprecations, what a release assembles, "
                  "evidence, its quarantines and who approves. Use it when you changed a MANIFEST.yaml; "
                  "nstack fitness runs it with the others.",
                  (("after editing modules/web/MANIFEST.yaml", "nstack manifests"),)),
    "boundaries": ("Checks the dependencies the code really has against those the manifests declare, "
                   "release artefacts included. Use it when a module starts to import or "
                   "assemble another; nstack fitness runs it with the others.",
                   (("after adding an import across modules", "nstack boundaries"),)),
    "plan": ("Says first what needs a person, then the discovery, the charter and the cycles, the "
             "decisions due at a closure, the project across its cycles, who holds what and in which lot. "
             "Use it at the start of a session and before choosing work; a hold names its agent (a "
             "GitHub App), --json gives it all as data for a script. Not for the forge's view "
             "(use nstack board).",
             (("what to do next, and who holds what", "nstack plan"),
              ("the same, as data a team's status page or script reads", "nstack plan --json"),
              ("remove the empty start branches plan names", "nstack plan --prune"))),
    "skills": ("Generates the agents' skills from the playbooks, for the agent tools the project "
               "declares, or checks they are current. Use it after changing a playbook or the declared "
               "agent tools — nstack update regenerates them itself; --check in CI.",
               (("regenerate after an update", "nstack skills"),
                ("fail when a skill is stale, writing nothing", "nstack skills --check"))),
    "hygiene": ("Checks that no tracked file holds a path from one person's machine. Use it "
                "before committing generated files; nstack fitness runs it with the others.",
                (("before a commit", "nstack hygiene"),)),
    "fitness": ("Runs manifests, boundaries, skills --check, plan and hygiene: the framework's rules "
                "on the whole project, no module's own tests. Use it before a pull request. Not for "
                "a module's lint or tests (use nstack check, nstack test).",
                (("the framework's rules, all at once", "nstack fitness"),)),
    "doctor": ("Diagnoses the workstation and, on GitHub, the repository's settings, read-only; off "
               "GitHub it says what it cannot verify, and it names a newer published version. "
               "Use it when setting up, or when a command fails for a reason outside the code. Not for "
               "changing settings (use nstack settings).",
               (("is this machine and this repository ready", "nstack doctor"),)),
    "settings": ("Prints the calls that would bring the GitHub settings to the checklist; with --apply, "
                 "makes them under the person's own credential, once they confirm. Use it when nstack "
                 "doctor reports a setting gap. A person's command: refused in CI, in an agent's session "
                 "and under an App's token.",
                 (("see what would change", "nstack settings"),
                  ("a person applies them, at the keyboard", "nstack settings --apply"))),
    "new-module": ("Creates a module folder, its manifest and its guardrails, with no imposed stack. Use "
                   "it when the decider has settled a new module and its criticality. Not for bringing in "
                   "an existing project's code (use nstack adopt import).",
                   (("a standard module a user sees", "nstack new-module web @acme/web standard --user-facing"),)),
    "bootstrap": ("Runs the commands.bootstrap a module's manifest declares, for one module or all. Use it "
                  "after a fresh clone or a change of dependencies.",
                  (("prepare every module", "nstack bootstrap"), ("prepare one", "nstack bootstrap web"))),
    "format": ("Runs the commands.format a module's manifest declares, to say whether its files are "
               "formatted; writes nothing. Use it before committing. Not for lint and types (use nstack "
               "check).",
               (("are web's files formatted", "nstack format web"),)),
    "check": ("Runs the commands.check a module's manifest declares — lint, types, and format where "
              "commands.format is not declared — for one module or all. Use it after changing a module's "
              "code. Not for the framework's rules (use nstack fitness) nor the tests (use nstack test).",
              (("lint and types of the module you changed", "nstack check web"),)),
    "test": ("Runs the commands.test a module's manifest declares, for one module or all. Use it after "
             "changing a module's code. Not for end-to-end scenarios (use nstack e2e).",
             (("the module you changed", "nstack test web"), ("every module", "nstack test"))),
    "e2e": ("Runs the end-to-end scenarios a module declares (commands.e2e), one run at a time on a "
            "machine unless the module declares them sealed; it names the tests the runner passed only on their "
            "retry ($NSTACK_EVIDENCE/flaky.txt) and fails a critical module on one. Use it before a pull "
            "request on a module a user sees.",
            (("web's scenarios", "nstack e2e web"),)),
    "clean": ("Runs the commands.clean a module's manifest declares, removing what its commands left in "
              "its folder, for one module or all. Use it when a stale build output misleads a check.",
              (("clean one module", "nstack clean web"),)),
    "compat": ("Refuses a change to a frozen contract version — consumed, stable or deprecated — unless the project's "
               "comparator proves it compatible. Use it when a change touches a contract.",
               (("against main", "nstack compat contracts --base origin/main"),)),
    "release": ("Builds one module's artefacts, or every module's, each into dist/<module> emptied first, "
                "each after what it assembles; what follows a named module goes to its command. Use it "
                "to produce what is shipped.",
                (("every module", "nstack release"), ("one module, with its own arguments", "nstack release web --minify"))),
    "run": ("Starts a module locally with the commands.run its manifest declares; what follows the module "
            "goes to its command. Use it to try a change by hand. Not for scenarios (use nstack e2e).",
            (("start web on a port", "nstack run web --port 3000"),)),
    "modules": ("Lists the project's modules, or only those with a file changed since a base, optionally "
                "with both sides of a contract the change touches. Use it to choose which modules to "
                "check; --json is for CI.",
                (("what this branch changed", "nstack modules --changed-since origin/main"),
                 ("as CI reads it", "nstack modules --changed-since origin/main --with-contract-sides --json"))),
    "pr-scope": ("Checks that a change stays within one module and the review budget. Use it "
                 "before opening a pull request. Not for the description's sheet and approvals (use "
                 "nstack pr-check).",
                 (("this branch against main", "nstack pr-scope --base origin/main"),)),
    "new-contract": ("Creates a contract between modules and, the first time, the module that holds them "
                     "all. Use it when two modules start to exchange data through a versioned interface.",
                     (("a new contract", "nstack new-contract orders"),)),
    "pr-check": ("Checks a pull request as CI does: the test sheet, the cycle it belongs to or accepts, the attested "
                 "checks, the approvals and the title. Use it on a description "
                 "before pushing it. Not for running the checks (use nstack attest), nor the "
                 "scope (use nstack pr-scope). Exit 3: only the verifier's signature on a sheet not yet run "
                 "is short — waiting. A dependency bot's update owes no deliverable, nor a sheet below critical.",
                 (("a description written in a file", "nstack pr-check --base origin/main --body-file pr.md --title 'D12 — web: login'"),)),
    "landed": ("Records what reached this branch outside a pull request; it never refuses. CI "
               "runs it after a push to the default branch. Use it by hand to read a span.",
               (("the last commit", "nstack landed"), ("a span", "nstack landed --span abc123..HEAD"))),
    "attest": ("Runs the CI's checks here, on a clean head, and records the run on the commit in git, where "
               "the project's checks are attested; checks a run passed are kept while what they "
               "read is unchanged, and a test flaky on two commits in a month is said due for quarantine. Use it before pushing a pull request's head. Not for one module's tests "
               "(use nstack test). Exit 3: only the sheet waits, for its verifier's signature.",
               (("the head of this branch", "nstack attest --base origin/main --body-file pr.md"),
                ("something outside the tree changed: run everything", "nstack attest --base origin/main --body-file pr.md --again"),
                ("a record known unsound", "nstack attest --void abc123 --reason 'ran on a dirty tree'"))),
    "claim": ("Takes a ready deliverable of the accepted cycle — or an issue no cycle plans — for your "
              "session, on a branch of its own the shared remote refuses to a second taker, and says the lot it goes in. Use it before "
              "your first change to it. Held by someone else: stop and say who.",
              (("take D12 for this session", "nstack claim D12 --session s-42 --person @alice"),
               ("an issue no cycle plans", "nstack claim '#87' --session s-42 --person @alice"))),
    "unclaim": ("Gives a held deliverable or issue back: by its holder, the decider, or anyone once the hold is "
                "stale; a closed cycle's hold has already ended. Use it when you stop working on a deliverable without "
                "delivering it, and once an issue's work is merged: an issue's empty start branch goes with it.",
                (("give D12 back", "nstack unclaim D12 --session s-42"),
                 ("issue 14's work is merged", "nstack unclaim '#14' --session s-42"))),
    "deliver": ("Records that a merged deliverable is delivered, criterion by criterion, with no pull "
                "request of its own, and removes its empty start branch; refused with no merge of it. "
                "Use it once the pull requests holding its criteria are merged; --write-states at a "
                "closure. Not for taking work (use nstack claim).",
                (("every criterion held by #12", "nstack deliver D12 --held '#12' --session s-42"),
                 ("criterion 1 held by #12, criterion 2 by #14", "nstack deliver D12 --held '1=#12' --held '2=#14'"),
                 ("a lot: D12 and D13 merged by #20; D13 recorded, as D12 is", "nstack deliver D13 --held '#20' --session s-42"))),
    "board": ("Shows the cycles and their deliverables on GitHub, one way, as milestones and issues; "
              "it closes the issues a deliverable takes up as duplicates, and reopens them when the deliverable is cut. CI runs it, a run by hand goes through the "
              "workflow. Use it with --dry-run to see what would change, or what accepting a proposed cycle "
              "would create or close. Not for what to do next (use nstack plan).",
              (("preview, changing nothing", "nstack board --dry-run"),)),
    "dashboard": ("Writes one HTML page that says where the project stands — what waits for a person, the lots, "
                  "the past cycles, who did what, the decisions, the nstack used — and opens it; it changes nothing in the project. Use it "
                  "when the person who decides wants to see the project without asking an agent. Not for "
                  "choosing the next work (use nstack plan). The page holds people's names, and the tokens "
                  "used when Claude Code's files are on this machine.",
                  (("write the page and open it", "nstack dashboard"),
                   ("write it to a folder, for a script or an agent", "nstack dashboard --out ../dashboard --no-open"),
                   ("keep it open and up to date while agents work, until Ctrl-C", "nstack dashboard --live"))),
    "discover": ("Starts a discovery from an idea file: the idea kept, its document created for the team's "
                 "agent to lead. Use it when a person brings a new idea to frame.",
                 (("an idea written in a file", "nstack discover idea.md"),)),
    "feedback": ("Reports a friction with the framework itself — not with your project — to its maintainers: an agent "
                 "or a person drafts it; it goes at once where the project says auto, else a person sends it. Use it "
                 "when nstack's method, "
                 "commands or texts block or mislead you; not for your project's own bugs.",
                 (("the drafts waiting", "nstack feedback list"),)),
    "feedback draft": ("Builds an upstream report from your sections with the versions and doctor's findings, lists "
                       "issues that may already say it, and refuses addresses, home paths, secrets and this "
                       "project's names. Use it on a friction with the framework itself; when an open issue says it, "
                       "--on <issue> drafts a comment there. Sent at once where upstream_feedback is auto, "
                       "refused where it is off, else kept for a person.",
                       (("a report written in a file", 'nstack feedback draft --title "agent run cannot reach a '
                         'sibling repository" --body-file report.md'),
                        ("a comment on an open issue", "nstack feedback draft --on 627 --body-file measures.md"))),
    "feedback drop": ("Withdraws a draft: set aside in a dropped folder, never sent. Use it when a draft repeats an "
                      "open upstream issue — comment there with nstack feedback draft --on — or is no longer worth "
                      "sending.",
                      (("a duplicate", "nstack feedback drop ~/.config/nstack/feedback/drafts/<draft>.md"),)),
    "feedback check": ("Checks a draft again for addresses, home paths, secrets and this project's names. Use it "
                       "after editing a draft that nstack feedback draft refused.",
                       (("after an edit", "nstack feedback check ~/.config/nstack/feedback/drafts/<draft>.md"),)),
    "feedback list": ("Lists the drafts waiting to be sent: this project's, or with --all every project's on this "
                      "workstation. Use it to see what an agent drafted before you send it.",
                      (("this project's drafts", "nstack feedback list"),)),
    "feedback send": ("Sends this project's drafts to nstack's maintainers — with the GitHub CLI of whoever runs it, "
                      "else the upstream form pre-filled — each checked again first. Use it in your own terminal "
                      "when your agent or nstack doctor says a report waits: it shows each and asks first. "
                      "Where upstream_feedback is ask, it is refused in an agent's session or with "
                      "no terminal; where it is auto, an agent uses it to retry what waits.",
                      (("every draft of this project", "nstack feedback send"),)),
    "agent": ("An agent's identity: its own GitHub App and a clone that commits as it and runs the "
              "project's hooks, with none of a person's credentials. Use it to give an agent its own "
              "forge identity: a person adds it once, then it runs through nstack agent run.",
              (("who am I, as an agent", "nstack agent status"),)),
    "agent add": ("Creates the agent's GitHub App (one click), has the person install it (one click), and "
                  "clones the project for the agent to work as it. Use it once per agent; a person's command, "
                  "never an agent's, from an installed engine: uvx or pipx run is refused, its files would call "
                  "an interpreter removed later.",
                  (("an agent named scout", "nstack agent add scout"),
                   ("a second agent with its own clone", "nstack agent add challenger --clone ../project-challenger"))),
    "agent run": ("Starts a command as the agent, always in the agent's clone whatever the current folder, "
                  "with none of the person's credentials. Its tokens reach every repository the App is "
                  "installed on — the project's alone, as nstack agent add installs it; --repo narrows a run "
                  "to the agent's repository and those named. Use it to launch an agent's session.",
                  (("start Claude Code as scout", "nstack agent run scout -- claude"),
                   ("a run whose tokens name the project and acme/site alone", "nstack agent run scout --repo site -- claude"))),
    "agent token": ("Prints a token of the agent's App for the repositories it is installed on (in a run "
                    "narrowed by --repo, the agent's and those alone), valid one hour. Use it when a "
                    "tool outside git and gh needs the agent's forge access.",
                    (("a token for scout", "nstack agent token scout"),)),
    "agent status": ("Says who this agent is — its App, repository, clone, gh and hooks, and an engine its files "
                     "call that is gone — or, for a person, this project's agents. Use it at the start of an agent's session, or to see which agents "
                     "exist.",
                     (("this session's agent", "nstack agent status"), ("every project's agents here", "nstack agent status --all"))),
    "agent credential": ("Git's credential helper, set in the agent's clone. Never use it by hand: git calls it, "
                         "not a person or an agent.",
                         (("as git calls it", "nstack agent credential scout get"),)),
    "init": ("Creates a new project from the skeleton: files, git repository, initial commit, and the next "
             "steps for its forge; each answer given as an option or asked. Use it to start from nothing, "
             "as a team or a person alone, on a forge or none. Not for a project that already exists (use nstack adopt start).",
             (("a GitHub project", "nstack init shop --project-name Shop --github-repo acme/shop --owner-team acme/core"),
              ("a person alone, no forge", "nstack init shop --project-name Shop --forge none --owner-team alice"))),
    "adopt": ("Takes over an existing project, read and never written: start creates the project, import "
              "brings each module of the decided cut unchanged with its history, check proves them equal. "
              "Use it to bring a project that exists under the framework, following .nstack/playbooks/adoption.md. "
              "Not for a project whose root its users consume: adopted in place, on a branch of its "
              "own repository, with no verb (the playbook's route).",
              (("compare every imported module with its lock", "nstack adopt check"),)),
    "adopt start": ("Creates the project as nstack init does, and records the source and the commit it is "
                    "read at. Use it once, at the start of an adoption.",
                    (("adopt a local folder", "nstack adopt start ../legacy shop --github-repo acme/shop"),)),
    "adopt import": ("Imports one module of the decided cut into modules/<name>, unchanged with its "
                     "history, before main's first push, and locks its files and its build's output. Use it "
                     "once per module, in the order the cut says.",
                     (("the api folder as a module", "nstack adopt import api --from services/api --owner @acme/api --criticality standard"),)),
    "adopt check": ("Compares each imported module with its lock, its build's output included. Use it "
                    "after an import, and before the adoption's pull request.",
                    (("every lock", "nstack adopt check"), ("one module", "nstack adopt check api"))),
    "config": ("Lists the project's settings with their values and whether each is the default, reads "
               "one, or lays a new value on a branch for a pull request a person approves. Use it to read "
               "or propose a project setting.",
               (("every setting", "nstack config"), ("propose a value", "nstack config hold_days 5 --session s-42"))),
    "update": ("Lays a NapkinStack version on a branch to review, or with --forge moves the project to "
               "another forge at its own version; says what the versions crossed change in the project, and what is "
               "left to do before the push and once it is merged. Use it when a newer version is published or the forge changes.",
               (("the engine's version", "nstack update --session s-42"),
                ("a given version", "nstack update --ref v0.41.0 --session s-42"))),
}


# the usual next command, where one follows
NEXT: dict[str, str] = {
    "feedback draft": "nstack feedback send",
    "feedback list": "nstack feedback send",
    "init": "nstack doctor, then nstack discover for an idea not framed yet",
    "doctor": "nstack settings",
    "new-module": "nstack bootstrap <module>",
    "new-contract": "nstack compat",
    "claim": "nstack check <module>, nstack test <module>",
    "check": "nstack test <module>",
    "test": "nstack fitness",
    "fitness": "nstack pr-scope",
    "pr-scope": "a pull request — nstack attest first where the project's checks are attested",
    "attest": "git push: the forge's run reads the record",
    "deliver": "nstack plan",
    "discover": "nstack plan",
    "adopt start": "nstack adopt import",
    "adopt import": "nstack adopt check",
    "agent add": "nstack agent run <name> -- <command>",
    "update": "nstack skills --check, then a pull request",
}


def examples(path: str) -> list[str]:
    """The command lines of a command's examples."""
    return [line for _, line in PURPOSE[path][1]]


def describe(parser: argparse.ArgumentParser, path: str = "") -> None:
    """Lays each command's purpose on its parser, sub-commands included."""
    description, shown = PURPOSE[path]
    parser.description = textwrap.fill(description, 79)
    parser.epilog = "Examples:\n" + "\n".join(f"  # {comment}\n  {line}" for comment, line in shown) + (
        f"\n\nThen, usually: {NEXT[path]}" if path in NEXT else "")
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    for name, child in children(parser).items():
        describe(child, f"{path} {name}".strip())


def children(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    """A parser's sub-commands, by name, aliases left out."""
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return dict(action.choices)
    return {}


def reference() -> str:
    """`.nstack/handbook/commands.md`: an index, then each command's --help, as the engine says it."""
    import os

    from napkinstack import cli

    saved = {name: os.environ.get(name) for name in ("COLUMNS", "NO_COLOR", "FORCE_COLOR", "PYTHON_COLORS")}
    os.environ.update(COLUMNS="100", NO_COLOR="1")  # one width, no colour: the same file everywhere
    for name in ("FORCE_COLOR", "PYTHON_COLORS"):
        os.environ.pop(name, None)
    try:
        return _reference(cli.build_parser())
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _reference(root: argparse.ArgumentParser) -> str:
    parsers: list[tuple[str, argparse.ArgumentParser]] = []

    def walk(parser: argparse.ArgumentParser, path: str) -> None:
        parsers.append((path, parser))
        for name, child in children(parser).items():
            walk(child, f"{path} {name}".strip())

    walk(root, "")
    import sys

    lines = ["# The commands",
             "",
             "<!-- Generated from the engine's parser by `python -m napkinstack.purpose`, on Python "
             f"{sys.version_info[0]}.{sys.version_info[1]} (argparse lays usage lines differently across "
             "versions); never edit it here. -->",
             "",
             "What each `nstack` command is for, when to use it, and an example: the text of",
             "`nstack <command> --help`, for an agent that reads the project without running nstack. Where",
             "nstack runs, `--help` says the same for the version this project pins.",
             "",
             "| Command | For |", "|---|---|"]
    lines += [f"| [`nstack {path}`](#{_anchor(path)}) | {_summary(root, path)} |" for path, _ in parsers if path]
    for path, parser in parsers:
        lines += ["", f"## `nstack{' ' + path if path else ''}`", "", "```text", parser.format_help().rstrip(), "```"]
    return "\n".join(lines) + "\n"


def _anchor(path: str) -> str:
    return "nstack-" + path.replace(" ", "-")


def _summary(root: argparse.ArgumentParser, path: str) -> str:
    parent = root
    *heads, name = path.split()
    for head in heads:
        parent = children(parent)[head]
    for action in parent._actions:
        if isinstance(action, argparse._SubParsersAction):
            for choice in action._choices_actions:
                if choice.dest == name:
                    return choice.help.replace("|", "\\|")
    return ""


if __name__ == "__main__":
    print(reference(), end="")
