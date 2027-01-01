"""Single entry point `nstack` (workstream C1, PDR-0001)."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from napkinstack import adopt, agent, assurance, attest, board, hold, purpose
from napkinstack import (compat, discovery, doctor, landed, modules, provenance, settings,
                         pull_request, skills)
from napkinstack.fitness import boundaries, hygiene, manifests, plan, pr_scope
from napkinstack.project import ANSWERS


def _here() -> Path:
    """The project the current folder belongs to: the nearest folder, this one or above, holding
    the project's answers — as git and cargo find their root (D130). Outside any project, the
    current folder, as before."""
    here = Path.cwd()
    return next((folder for folder in (here, *here.parents) if (folder / ANSWERS).is_file()), here)


def _root(value: str) -> Path:
    root = Path(value).resolve()
    if not root.is_dir():
        raise argparse.ArgumentTypeError(f"root not found: {value}")
    return root


def _modules(args: argparse.Namespace) -> int:
    found = modules.listing(args.root, args.changed_since, args.with_contract_sides)
    if found is None:
        print(f"FAIL [modules] base '{args.changed_since}' not found in {args.root}.\n"
              "      Action: fetch the history (fetch-depth: 0), or pass an existing commit.")
        return 1
    print(json.dumps(found) if args.json else "\n".join(f"{m['name']}\t{m['folder']}" for m in found))
    return 0


def _plan_json(root: Path) -> int:
    """`nstack plan --json`: what `nstack plan` says, as data (#767) — the exit is the plan's checks', the
    text of each finding is in `checks.said`. Schema 1; a field is added, never renamed or removed."""
    import contextlib
    import io

    just_read: object
    # Everything read on the way — a fetch's lines included — is said on stderr: stdout is the JSON alone.
    with contextlib.redirect_stdout(sys.stderr):
        try:
            just_read = hold.fetch(root)
        except hold.Unreachable as error:
            just_read = error
        needs = plan.needs_you(root, whole=True)
        with contextlib.redirect_stdout(io.StringIO()) as said:
            code = plan.run(root)
        cycle = plan.accepted_cycle(root)
        holds = hold.holds(root, just_read)
        data = {
            "schema": 1,
            "stage": plan.stage(root),
            "needs_you": needs if isinstance(needs, list) else None,
            "needs_you_unknown": needs if isinstance(needs, str) else None,
            "checks": {"passed": code == 0, "said": said.getvalue().strip()},
            "cycle": {"name": cycle[0].stem, "progress": plan.progress(root)} if cycle else None,
            "cycles": plan.cycles(root),
            "project": plan.project(root),
            "holds": holds,
            "issues": hold.issues(root, just_read),
            **hold.left(root, just_read, holds),
        }
    print(json.dumps(data, indent=2, ensure_ascii=False))
    return code


def _fitness(root: Path) -> int:
    results = [manifests.run(root), boundaries.run(root), skills.run(root, check_only=True),
               plan.run(root), hygiene.run(root)]
    return 1 if any(results) else 0


def _add(sub, name: str, help_: str, func) -> argparse.ArgumentParser:
    parser = sub.add_parser(name, help=help_)
    parser.add_argument("--root", type=_root, default=_here(),
                        help="project root (default: the nearest folder holding .copier-answers.yml, "
                             "this one or above; else the current folder)")
    parser.set_defaults(func=func)
    return parser


def _feedback():
    from napkinstack import feedback  # reads the project's answers: loaded only for its own commands

    return feedback


def _init(args: argparse.Namespace) -> int:
    from napkinstack import project  # Copier is only loaded for init and update

    answers = {"project_name": args.project_name, "forge": args.forge, "github_repo": args.github_repo,
               "repository": args.repository,
               "owner_team": args.owner_team, "agents": args.agents}
    code = project.init(args.destination, answers, args.source or project.SOURCE,
                        args.ref or project.default_ref())
    if code == 0:  # here, not in project.init: nstack adopt start calls it too, and says its own next step
        print(f"\nThen, before any code — agent, if your session was opened outside {args.destination}: read "
              f"{args.destination / 'AGENTS.md'} now, and work from that folder. An idea not framed yet: write it in "
              "idea.md there, run nstack discover idea.md there, then lead the discovery with your person.")
    return code


def _accepted(values: list[str]) -> dict[str, str]:
    """`--accept PATH=WHY`: a path of the output, and the decider's reason, never empty."""
    pairs = {}
    for value in values:
        path, _, why = value.partition("=")
        if not path.strip() or not why.strip():
            raise SystemExit(f"FAIL [adopt import] --accept {value!r}: PATH=WHY expected, for example "
                             "AGENTS.md='the project's instructions, which nstack requires'.")
        pairs[path.strip()] = why.strip()
    return pairs


def _adopt_start(args: argparse.Namespace) -> int:
    from napkinstack import project  # Copier is only loaded for init, update and adopt start

    answers = {"project_name": args.project_name, "forge": args.forge, "github_repo": args.github_repo,
               "repository": args.repository, "owner_team": args.owner_team, "agents": args.agents}
    return adopt.start(args.source, args.destination, answers, args.source_template or project.SOURCE,
                       args.ref or project.default_ref(), args.session)


def _config(args: argparse.Namespace) -> int:
    from napkinstack import config

    return config.run(args.root, args.setting, args.value, args.session)


def _update(args: argparse.Namespace) -> int:
    from napkinstack import project

    if args.forge and args.ref:
        print("FAIL [update] --forge changes the forge at the project's own version; --ref changes the version.\n"
              "      Action: one at a time — nstack update --ref first, merged, then nstack update --forge.")
        return 1
    if os.environ.get("NSTACK_AGENT") and not args.session:  # #533: as nstack config refuses it
        print(f"FAIL [update] an agent's run (NSTACK_AGENT={os.environ['NSTACK_AGENT']}) commits the update: "
              "its commit must name the session, or pr-check's T2 refuses it.\n      Action: run it again "
              "with --session <this session>.")
        return 1
    if args.forge:
        return project.change_forge(args.root, args.forge, github_repo=args.github_repo,
                                    repository=args.repository, session=args.session)
    if args.github_repo or args.repository:
        print("FAIL [update] --github-repo and --repository name the repository of a forge change.\n"
              "      Action: give --forge with them.")
        return 1
    return project.update(args.root, args.ref or project.default_ref(), args.session)


class _Version(argparse.Action):
    """The version, as the first line of a judging run says it: a version installed from
    anywhere but the registry is no published version (PDR-0005)."""

    def __call__(self, parser, namespace, values, option_string=None):
        version, origin = provenance.engine()
        print(f"nstack {version}" + (f" — UNPUBLISHED: {origin}" if origin else ""))
        parser.exit()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nstack", description="NapkinStack engine.")
    parser.add_argument("--version", action=_Version, nargs=0, help="the engine's version, and where it came from")
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")
    _add(sub, "manifests", "checks each module's manifest: lifecycle, deprecations, assembly, evidence, approvers",
         lambda a: manifests.run(a.root))
    _add(sub, "boundaries", "checks the modules' real dependencies against the declared ones, artefacts included",
         lambda a: boundaries.run(a.root))
    pn = _add(sub, "plan", "says what needs a person, then the discovery, charter, cycles and who holds what",
              lambda a: hold.prune_starts(a.root) if a.prune else _plan_json(a.root) if a.json else
              hold.refresh(a.root) | plan.needs(a.root) | hold.resume_note(a.root) | plan.run(a.root) | plan.show(a.root) | hold.show(a.root))
    pn.add_argument("--json", action="store_true",
                    help="the same reading as one JSON object (schema 1, .nstack/handbook/project.md, *Who holds a deliverable*), for a team's "
                         "own status page or script — so that nothing parses the text, which may change; never with --prune")
    pn.add_argument("--prune", action="store_true",
                    help="remove the empty start branches it names — one empty commit each — here and on the remote")
    sk = _add(sub, "skills", "generates the agents' skills from the playbooks, or checks they are current",
              lambda a: skills.run(a.root, check_only=a.check))
    sk.add_argument("--check", action="store_true", help="check without writing")
    _add(sub, "hygiene", "checks no tracked file holds a path from one person's machine",
         lambda a: hygiene.run(a.root))
    _add(sub, "fitness", "runs manifests, boundaries, skills, plan and hygiene: the framework's rules",
         lambda a: _fitness(a.root))
    _add(sub, "doctor", "diagnoses the workstation and the forge's settings, read-only",
         lambda a: doctor.run(a.root))
    st = _add(sub, "settings", "prints the calls bringing GitHub's settings to the checklist; --apply makes them",
              lambda a: settings.run(a.root, a.apply))
    st.add_argument("--apply", action="store_true",
                    help="make the calls under your own credential — GH_TOKEN when set, else your gh login — "
                         "once you confirm the plan at the keyboard, then read the result back with nstack "
                         "doctor; refused in CI, in an agent's session and under an App's token")
    nm = _add(sub, "new-module", "creates a module and its guardrails, with no imposed stack",
              lambda a: modules.create(a.root, a.name, a.owner, a.criticality, a.user_facing))
    nm.add_argument("name", help="module name, kebab-case")
    nm.add_argument("owner", help="GitHub team, organisation/team, or a user when the project has "
                                  "no organisation — on GitHub, never an organisation's name alone")
    nm.add_argument("criticality", choices=list(assurance.CRITICALITIES),
                    help="what a failure of this module costs — prototype: nothing, it is "
                         "thrown away and nothing depends on it · standard: real code, no "
                         "money and no personal data · high: a day of work · critical: a "
                         "key, an order, money, or someone's personal data. The decider "
                         "settles it (.nstack/handbook/05-workflow.md §7)")
    nm.add_argument("--user-facing", action="store_true",
                    help="a user sees this module: from standard up, its pull requests carry a "
                         "test sheet (.nstack/handbook/05-workflow.md §7), and its next steps name "
                         ".nstack/playbooks/ux.md")
    for verb, help_text in (("bootstrap", "prepares one module, or all, with its declared bootstrap command"),
                            ("format", "says whether one module's files, or all, are formatted; writes nothing"),
                            ("check", "lints and type-checks one module, or all, with its declared check command"),
                            ("test", "runs one module's tests, or all, with its declared test command"),
                            ("e2e", "runs one module's end-to-end scenarios, or all, one run at a time per machine"),
                            ("clean", "removes what one module's commands left in its folder, or all modules'")):
        vb = _add(sub, verb, help_text, lambda a, v=verb: modules.run_verb(a.root, v, a.module))
        vb.add_argument("module", nargs="?", help="module name (default: all)")
    cp = _add(sub, "compat", "refuses a change to a frozen contract version without its comparator's proof",
              lambda a: compat.run(a.root, a.module, a.base))
    cp.add_argument("module", nargs="?", help="module holding the contracts (default: all)")
    cp.add_argument("--base", help="the branch the change is measured against (default: origin/main; in a repository with no remote, its own main)")
    rl = _add(sub, "release", "builds one module's artefacts, or all, into dist/<module>",
              lambda a: _release(a))
    rl.add_argument("module", nargs="?", help="module name (default: all, each after what it assembles)")
    rl.add_argument("arguments", nargs=argparse.REMAINDER, help="passed to the named module's command")
    rn = _add(sub, "run", "starts a module locally with its declared run command",
              lambda a: _run(a))
    rn.add_argument("module", help="the module to start")
    rn.add_argument("arguments", nargs=argparse.REMAINDER, help="passed to the module's command")
    md = _add(sub, "modules", "lists the project's modules, or those changed since a base", _modules)
    md.add_argument("--changed-since", metavar="BASE", help="only the modules with a file changed since BASE")
    md.add_argument("--with-contract-sides", action="store_true",
                    help="also the producer and the declared consumers of a contract version "
                         "this change touches (with --changed-since)")
    md.add_argument("--json", action="store_true", help="a JSON list, for CI")
    ps = _add(sub, "pr-scope", "checks a change stays within one module and the review budget",
              lambda a: pr_scope.run(a.root, a.base))
    ps.add_argument("--base", help="the branch the change is measured against (default: origin/main; in a repository with no remote, its own main)")
    nc = _add(sub, "new-contract", "creates a contract, and the first time the module that holds them",
              lambda a: modules.create_contract(a.root, a.name, a.owner))
    nc.add_argument("name", help="the contract's name, kebab-case")
    nc.add_argument("--owner", help="owner of the contracts module (default: the foundation's owner)")
    pc = _add(sub, "pr-check", "checks a pull request: test sheet, cycle, attested checks, approvals, title",
              lambda a: pull_request.run(a.root, a.base, a.body_file, a.labels, a.title))
    pc.add_argument("--base", help="the branch the change is measured against (default: origin/main; in a repository with no remote, its own main)")
    pc.add_argument("--body-file", type=Path, help="the description, when PR_BODY is not set")
    pc.add_argument("--title", help="the pull request's title, when PR_TITLE is not set: it must name the deliverable "
                                    "as the squash leaves it")
    pc.add_argument("--labels", help="the pull request's labels, comma-separated (default: PR_LABELS); with a "
                                         "token and one open pull request at the head, its own are read")
    ld = _add(sub, "landed", "records what reached this branch outside a pull request",
              lambda a: landed.run(a.root, a.span, landed.from_environment(a.root)))
    ld.add_argument("--span", default="HEAD~1..HEAD",
                    help="the commits to read, BEFORE..AFTER (default: the last commit)")
    at = _add(sub, "attest", "runs the CI's checks here and records the run on the commit, in git",
              lambda a: attest.void(a.root, a.void, a.reason or "", a.base, a.accept_identity) if a.void
              else attest.run(a.root, a.base, a.body_file, a.labels, a.accept_identity, a.again))
    at.add_argument("--base", help="the branch the change is measured against (default: origin/main; in a repository with no remote, its own main)")
    at.add_argument("--body-file", type=Path, help="the pull request's description, for its checks")
    at.add_argument("--labels", help="the pull request's labels, comma-separated (default: PR_LABELS); with a "
                                         "token and one open pull request at the head, its own are read")
    at.add_argument("--accept-identity", action="store_true",
                    help="record under an identity the project's history does not show yet — a first record of yours")
    at.add_argument("--again", action="store_true",
                    help="runs every check and step, even those this commit's record passed with the same base, engine and person "
                         "— a re-read keeps them: use it when something outside the tree they read changed")
    at.add_argument("--void", metavar="COMMIT",
                    help="marks COMMIT's record as known unsound, with --reason: no check is kept from it any more, "
                         "and pr-check reads it unattested until attested again; nothing runs")
    at.add_argument("--reason", help="why the record is unsound, with --void")
    cl = _add(sub, "claim", "takes a ready deliverable for your session, before its first change",
              lambda a: hold.claim(a.root, a.deliverable, a.session, a.person, a.take_over))
    cl.add_argument("deliverable", help="the deliverable's identifier, D<n>, in the accepted cycle — "
                                        "or an issue no cycle plans: '#<n>' quoted (# starts a shell comment), or <n>")
    cl.add_argument("--session", help="the agent's session, written on the hold")
    cl.add_argument("--person", help="the person you work for, by their forge handle such as @alice — an agent asks it "
                                    "once and never takes git's user (default: git's user, a person claiming for themself)")
    cl.add_argument("--take-over", action="store_true",
                    help="take a hold nobody has worked on for hold_days, or your own person's from another agent's session or any session outside nstack agent run — recorded, with its previous holder; your own agent restarted needs none: it renews")
    rs = _add(sub, "unclaim", "gives a held deliverable back: its holder, the decider, or anyone once stale",
              lambda a: hold.release(a.root, a.deliverable, a.session, a.person))
    rs.add_argument("deliverable", help="the deliverable's identifier, D<n>, or '#<n>', an issue")
    rs.add_argument("--session", help="the agent's session, written on the release")
    rs.add_argument("--person", help="who releases it, such as @alice (default: the hold's person when --session is one of its sessions, else git's user)")
    dl = _add(sub, "deliver", "records a merged deliverable as delivered, criterion by criterion",
              lambda a: hold.deliver_command(a.root, a.deliverable, a.held or [], a.session, a.person, a.write_states,
                                             a.merged or []))
    dl.add_argument("deliverable", nargs="?", help="the deliverable's identifier, D<n>")
    dl.add_argument("--held", action="append", metavar="[N=]#PR", help="what holds a criterion: '#12' for every one, '2=#12' for the second; repeatable, a criterion given again keeps each")
    dl.add_argument("--merged", action="append", metavar="COMMIT",
                    help="a merge on the default branch that delivered it, when its message names it in no way deliver "
                         "reads; repeatable, kept on the record")
    dl.add_argument("--session", help="the agent's session, written on the record")
    dl.add_argument("--person", help="who records it, such as @alice (default: git's user)")
    dl.add_argument("--write-states", action="store_true", help="at a closure: writes the records' states in the cycle file, for its one pull request")
    bd = _add(sub, "board", "shows the cycles and deliverables on GitHub as milestones and issues",
              lambda a: board.run(a.root, a.dry_run))
    bd.add_argument("--dry-run", action="store_true", help="say what would change, change nothing — and preview what a proposed cycle's acceptance would create")
    sp = _add(sub, "dashboard", "writes one page a person reads: where the project stands, lots, past cycles, who did what",
              lambda a: _status_page(a))
    sp.add_argument("--out", type=Path, metavar="DIR",
                    help="the folder index.html is written to, replacing one there (default: a new folder outside the "
                         "project, since the page holds people's names)")
    sp.add_argument("--no-open", action="store_true", help="print where the page is, without opening a browser")
    sp.add_argument("--live", action="store_true",
                    help="write no file: serve the page to this machine, kept up to date while it is looked at, until Ctrl-C")
    sp.add_argument("--host", metavar="ADDRESS",
                    help="with --live, the IPv4 address of this machine to serve at, to read the page from another device; 0.0.0.0 "
                         "for every one (default: 127.0.0.1, this machine alone). It travels unencrypted, and whoever has the "
                         "printed address reads it")
    ds = _add(sub, "discover", "starts a discovery from an idea file, for the team's agent",
              lambda a: discovery.run(a.root, a.idea))
    ds.add_argument("idea", type=Path, help="the idea, a .md or .txt file")
    fb = sub.add_parser("feedback", help="reports a friction with nstack itself upstream: a draft, sent at once or by a person")
    fbs = fb.add_subparsers(dest="action", required=True)
    fd = _add(fbs, "draft", "builds a report from your sections: versions, doctor, related issues, leak check",
              lambda a: _feedback().draft(a.root, a.title or "", a.body_file, on=a.on))
    fd.add_argument("--title", help="what is wrong or missing with nstack, in one line (a comment's is optional)")
    fd.add_argument("--on", type=int, metavar="ISSUE",
                    help="an open upstream issue to comment on instead of opening one — the body's sections are "
                         "then '## What is new' and '## Evidence'")
    fd.add_argument("--body-file", required=True, metavar="FILE",
                    help="the sections, '## Who asks, and what they cannot do today', '## Evidence', "
                         "'## What happens if nothing is done', optionally '## Proposal'; - for standard input")
    fc = _add(fbs, "check", "checks a draft again for what must not leave the workstation, after an edit",
              lambda a: _feedback().check(a.root, a.path))
    fc.add_argument("path", type=Path, help="the draft, as nstack feedback draft or list named it")
    fl = _add(fbs, "list", "lists the drafts waiting to be sent: this project's, or every project's",
              lambda a: _feedback().listing(a.root, a.everywhere))
    fl.add_argument("--all", dest="everywhere", action="store_true", help="every project's drafts on this workstation")
    fs = _add(fbs, "send", "sends this project's drafts upstream, each checked again: asked at a terminal, or alone",
              lambda a: _feedback().send(a.root, a.path))
    fs.add_argument("path", type=Path, nargs="?", help="one draft (default: every draft of this project)")
    fx = _add(fbs, "drop", "withdraws a draft, kept aside and never sent: one that repeats an open issue",
              lambda a: _feedback().drop(a.root, a.path))
    fx.add_argument("path", type=Path, help="the draft, as nstack feedback draft or list named it")
    ag = sub.add_parser("agent", help="an agent's own identity: its GitHub App and clone, none of your credentials")
    ags = ag.add_subparsers(dest="action", required=True)
    aa = ags.add_parser("add", help="creates the agent's App and its clone — a person's command, two clicks")
    aa.add_argument("name", help="the agent's name on this workstation, such as scout")
    aa.add_argument("--root", type=_root, default=_here(), help="project root (default: found from here)")
    aa.add_argument("--mine", action="store_true",
                    help="the App on your own account, public, its installation requested from the "
                         "repository's owner: when you cannot create an App for that owner")
    aa.add_argument("--workflows", action="store_true", help="Workflows: write, where agents maintain CI")
    aa.add_argument("--clone", type=Path, help="the agent's clone (default: beside the project, <project>-<name>)")
    aa.set_defaults(func=lambda a: agent.add(a.root, a.name, a.mine, a.workflows, a.clone))
    ar = ags.add_parser("run", help="starts a command as the agent, in its clone, with none of your credentials")
    ar.add_argument("name", help="the agent's name, as nstack agent add gave it")
    ar.add_argument("--repo", action="append", metavar="NAME",
                    help="narrows the run's tokens to the agent's repository and this one, same owner; repeat it "
                         "for several (default: every repository the App is installed on)")
    ar.add_argument("argv", metavar="command", nargs=argparse.REMAINDER, help="-- then the agent's command")
    ar.set_defaults(func=lambda a: agent.run(a.name, a.argv, a.repo))
    tk = ags.add_parser("token", help="prints a token of the agent's App, for the repositories it is installed on, valid one hour")
    tk.add_argument("name", help="the agent's name")
    tk.set_defaults(func=lambda a: agent.token(a.name))
    st = ags.add_parser("status", help="who this agent is — App, repository, clone, gh, hooks — or this project's agents")
    st.add_argument("name", nargs="?", help="an agent's name (default: this session's agent, NSTACK_AGENT)")
    st.add_argument("--root", type=_root, default=_here(), help="project root (default: found from here)")
    st.add_argument("--all", dest="everywhere", action="store_true",
                    help="every project's agents on this workstation, not only this project's")
    st.set_defaults(func=lambda a: agent.status(a.name, a.root, a.everywhere))
    ac = ags.add_parser("credential", help="git's credential helper, set in the agent's clone")
    ac.add_argument("name", help="the agent's name")
    ac.add_argument("operation", help="git's operation: get, store or erase")
    ac.set_defaults(func=lambda a: agent.credential(a.name, a.operation))
    ini = sub.add_parser("init", help="creates a new project from the skeleton")
    ini.add_argument("destination", type=Path, help="project folder, missing or empty")
    ini.add_argument("--project-name", help="project name (asked when absent)")
    ini.add_argument("--forge", choices=["github", "gitlab", "forgejo", "gitea", "other", "none"],
                     help="where the project's changes merge (asked when absent; github by default)")
    ini.add_argument("--github-repo", help="GitHub repository, organisation/name — on GitHub (asked when absent)")
    ini.add_argument("--repository", help="the repository's path at another forge, group/name or "
                                          "group/subgroup/name (asked when absent)")
    ini.add_argument("--owner-team", help="owner of the foundation: organisation/team, or a user "
                                          "when the project has no organisation — on GitHub, never an "
                                          "organisation's name alone; with no forge, a name for the "
                                          "person, in letters, digits and hyphens (asked when absent)")
    ini.add_argument("--agents", help="the agent tools the team uses, comma-separated — claude-code, codex, "
                                      "gemini-cli, aider… (asked when absent; empty if not decided yet)")
    ini.add_argument("--source", help="template: URL or path (default: the NapkinStack repository)")
    ini.add_argument("--ref", help="skeleton version: a tag vX.Y.Z, or a commit (default: the one of nstack)")
    ini.set_defaults(func=_init)
    ad = sub.add_parser("adopt", help="takes over an existing project: modules imported unchanged, proven equal")
    ads = ad.add_subparsers(dest="action", required=True)
    st = ads.add_parser("start", help="creates the project as init does, and records the source and its commit")
    st.add_argument("source", help="the existing project: a folder, or a repository's address read anonymously")
    st.add_argument("destination", type=Path, help="project folder, missing or empty, outside the source")
    for flag in ("--project-name", "--github-repo", "--repository", "--owner-team", "--agents", "--source-template",
                 "--ref"):
        st.add_argument(flag, help="as nstack init's" + (" --source" if flag == "--source-template" else ""))
    st.add_argument("--forge", choices=["github", "gitlab", "forgejo", "gitea", "other", "none"], help="as nstack init's")
    st.add_argument("--session", help="the agent's session, written as the commit's Agent-Session trailer")
    st.set_defaults(func=_adopt_start)
    im = ads.add_parser("import", help="imports one module of the cut unchanged, with its history, and locks it")
    im.add_argument("name", help="module name, kebab-case")
    im.add_argument("--from", dest="from_", required=True, metavar="FOLDER",
                    help="the module's folder in the source, relative to its root; . for all of it")
    im.add_argument("--owner", required=True, help="as nstack new-module's owner")
    im.add_argument("--criticality", required=True, choices=list(assurance.CRITICALITIES), help="as nstack new-module's")
    im.add_argument("--user-facing", action="store_true", help="as nstack new-module's")
    im.add_argument("--output", metavar="COMMAND",
                    help="a build writing into $NSTACK_OUTPUT, run on scratch copies: its output is locked too")
    im.add_argument("--accept", action="append", default=[], metavar="PATH=WHY",
                    help="a file of the output allowed to differ, on the decider's word: the project around the "
                         "module causes it (a file the build reads outside its folder); repeatable")
    im.add_argument("--source", help="where the source lies on this workstation, when not where adoption.md says")
    im.add_argument("--session", help="the agent's session, written as the commits' Agent-Session trailer")
    im.add_argument("--root", type=_root, default=_here(), help="project root (default: found from here)")
    im.set_defaults(func=lambda a: adopt.import_module(a.root, a.name, a.from_, a.owner, a.criticality, a.user_facing,
                                                       a.output, a.source, a.session, _accepted(a.accept)))
    ac = ads.add_parser("check", help="compares imported modules with their locks, output included")
    ac.add_argument("module", nargs="?", help="module name (default: every lock)")
    ac.add_argument("--root", type=_root, default=_here(), help="project root (default: found from here)")
    ac.set_defaults(func=lambda a: adopt.check(a.root, a.module))
    cf = _add(sub, "config", "lists the project's settings, reads one, or changes one on a branch to review",
              lambda a: _config(a))
    cf.add_argument("setting", nargs="?", help="a setting's name: nstack config lists them")
    cf.add_argument("value", nargs="?", help="its new value: laid on a branch, for a pull request a human approves")
    cf.add_argument("--session", help="the agent's session, written as the commit's Agent-Session trailer")
    up = _add(sub, "update", "lays a NapkinStack version, or another forge, on a branch to review",
              _update)
    up.add_argument("--ref", help="target version: a tag vX.Y.Z, or a commit (default: the one of nstack)")
    up.add_argument("--session", help="the agent's session, written as the commit's Agent-Session trailer")
    up.add_argument("--forge", choices=["github", "gitlab", "forgejo", "gitea", "other", "none"],
                    help="moves the project to this forge, at its own version: its files, and the project's lines in them")
    up.add_argument("--github-repo", help="with --forge github: the repository, organisation/name")
    up.add_argument("--repository", help="with --forge at another forge: the repository's path, group/name")
    purpose.describe(parser)
    return parser


JUDGES = {"manifests", "boundaries", "plan", "skills", "hygiene", "fitness", "doctor", "settings", "pr-scope",
          "pr-check", "compat", "landed"}  # the commands whose verdict depends on the framework's rules


def _named_root(argv: list[str]) -> Path:
    """The root a command line names, read before the line is parsed: a command this engine
    does not know is refused by the parser, and the reason may be the engine's age (D90)."""
    for index, word in enumerate(argv):
        if word == "--root" and index + 1 < len(argv):
            return Path(argv[index + 1])
        if word.startswith("--root="):
            return Path(word.removeprefix("--root="))
    return _here()


def _release(a) -> int:
    """`release` passes what follows a named module to its command, as `run` does."""
    root, arguments = a.root, list(a.arguments)
    if "--root" in arguments[:-1]:
        at = arguments.index("--root")
        root, arguments = _root(arguments[at + 1]), arguments[:at] + arguments[at + 2:]
    return modules.run_verb(root, "release", a.module, arguments)


def _status_page(a) -> int:
    from napkinstack.status_page import command  # the page's modules, for the one command that draws it

    return command.run(a.root, a.out, not a.no_open, a.live, a.host)


def _run(a) -> int:
    """`run` passes what follows the module to its command; `--root`, written there as the
    other verbs take it, is still the root."""
    root, arguments = a.root, list(a.arguments)
    if "--root" in arguments[:-1]:
        at = arguments.index("--root")
        root, arguments = _root(arguments[at + 1]), arguments[:at] + arguments[at + 2:]
    return modules.run_verb(root, "run", a.module, arguments)


# What git hands a hook to name its repository (D126): a hook of a linked worktree gets GIT_DIR,
# and every git the engine runs, in a module or a checkout of its own, would read that one.
# The engine names its project with --root; git finds the rest from where it runs.
GIT_LOCATION = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    for name in GIT_LOCATION:
        os.environ.pop(name, None)
    if late := provenance.behind(_named_root(argv)):
        print(late, file=sys.stderr, flush=True)
    parser = build_parser()
    args = parser.parse_args(argv)
    if getattr(args, "base", "") is None:  # D358 (#696): a repository with no remote measures against its own main
        from napkinstack import base_ref

        args.base = base_ref.default(args.root)
    if args.command == "attest" and (bool(args.void) != bool(args.reason) or (args.void and (args.again or args.body_file
                                                                                            or args.labels))):
        parser.error("attest: --void and --reason go together, and with no run: never with --again, "
                     "--body-file or --labels")
    if args.command == "plan" and args.prune and args.json:
        parser.error("plan: --prune removes branches, --json reads: one or the other")
    # A machine form (`plan --json`) keeps stdout for its data alone: what is said to a person goes to stderr.
    said_to = sys.stderr if getattr(args, "json", False) else sys.stdout
    if args.command in JUDGES:
        print(provenance.judged_by(args.root), file=said_to, flush=True)
        if said := plan.stage_line(args.root):
            print(said, file=said_to, flush=True)
    code = args.func(args)
    if code and args.command in JUDGES | {"attest"}:
        # Where a person reads what the codes and words above mean (D131).
        print("A rule's code is explained in .nstack/handbook/RULES.md; a word of the framework in "
              ".nstack/handbook/glossary.md.", file=said_to, flush=True)
    return code
