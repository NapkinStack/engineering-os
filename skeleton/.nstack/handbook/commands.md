# The commands

<!-- Generated from the engine's parser by `python -m napkinstack.purpose`, on Python 3.14 (argparse lays usage lines differently across versions); never edit it here. -->

What each `nstack` command is for, when to use it, and an example: the text of
`nstack <command> --help`, for an agent that reads the project without running nstack. Where
nstack runs, `--help` says the same for the version this project pins.

| Command | For |
|---|---|
| [`nstack manifests`](#nstack-manifests) | checks each module's manifest: lifecycle, deprecations, assembly, evidence, approvers |
| [`nstack boundaries`](#nstack-boundaries) | checks the modules' real dependencies against the declared ones, artefacts included |
| [`nstack plan`](#nstack-plan) | says what needs a person, then the discovery, charter, cycles and who holds what |
| [`nstack skills`](#nstack-skills) | generates the agents' skills from the playbooks, or checks they are current |
| [`nstack hygiene`](#nstack-hygiene) | checks no tracked file holds a path from one person's machine |
| [`nstack fitness`](#nstack-fitness) | runs manifests, boundaries, skills, plan and hygiene: the framework's rules |
| [`nstack doctor`](#nstack-doctor) | diagnoses the workstation and the forge's settings, read-only |
| [`nstack settings`](#nstack-settings) | prints the calls bringing GitHub's settings to the checklist; --apply makes them |
| [`nstack new-module`](#nstack-new-module) | creates a module and its guardrails, with no imposed stack |
| [`nstack bootstrap`](#nstack-bootstrap) | prepares one module, or all, with its declared bootstrap command |
| [`nstack format`](#nstack-format) | says whether one module's files, or all, are formatted; writes nothing |
| [`nstack check`](#nstack-check) | lints and type-checks one module, or all, with its declared check command |
| [`nstack test`](#nstack-test) | runs one module's tests, or all, with its declared test command |
| [`nstack e2e`](#nstack-e2e) | runs one module's end-to-end scenarios, or all, one run at a time per machine |
| [`nstack clean`](#nstack-clean) | removes what one module's commands left in its folder, or all modules' |
| [`nstack compat`](#nstack-compat) | refuses a change to a frozen contract version without its comparator's proof |
| [`nstack release`](#nstack-release) | builds one module's artefacts, or all, into dist/<module> |
| [`nstack run`](#nstack-run) | starts a module locally with its declared run command |
| [`nstack modules`](#nstack-modules) | lists the project's modules, or those changed since a base |
| [`nstack pr-scope`](#nstack-pr-scope) | checks a change stays within one module and the review budget |
| [`nstack new-contract`](#nstack-new-contract) | creates a contract, and the first time the module that holds them |
| [`nstack pr-check`](#nstack-pr-check) | checks a pull request: test sheet, cycle, attested checks, approvals, title |
| [`nstack landed`](#nstack-landed) | records what reached this branch outside a pull request |
| [`nstack attest`](#nstack-attest) | runs the CI's checks here and records the run on the commit, in git |
| [`nstack claim`](#nstack-claim) | takes a ready deliverable for your session, before its first change |
| [`nstack unclaim`](#nstack-unclaim) | gives a held deliverable back: its holder, the decider, or anyone once stale |
| [`nstack deliver`](#nstack-deliver) | records a merged deliverable as delivered, criterion by criterion |
| [`nstack board`](#nstack-board) | shows the cycles and deliverables on GitHub as milestones and issues |
| [`nstack dashboard`](#nstack-dashboard) | writes one page a person reads: where the project stands, what was done and decided |
| [`nstack discover`](#nstack-discover) | starts a discovery from an idea file, for the team's agent |
| [`nstack feedback`](#nstack-feedback) | reports a friction with nstack itself upstream: a draft, sent at once or by a person |
| [`nstack feedback draft`](#nstack-feedback-draft) | builds a report from your sections: versions, doctor, related issues, leak check |
| [`nstack feedback check`](#nstack-feedback-check) | checks a draft again for what must not leave the workstation, after an edit |
| [`nstack feedback list`](#nstack-feedback-list) | lists the drafts waiting to be sent: this project's, or every project's |
| [`nstack feedback send`](#nstack-feedback-send) | sends this project's drafts upstream, each checked again: asked at a terminal, or alone |
| [`nstack feedback drop`](#nstack-feedback-drop) | withdraws a draft, kept aside and never sent: one that repeats an open issue |
| [`nstack agent`](#nstack-agent) | an agent's own identity: its GitHub App and clone, none of your credentials |
| [`nstack agent add`](#nstack-agent-add) | creates the agent's App and its clone — a person's command, two clicks |
| [`nstack agent run`](#nstack-agent-run) | starts a command as the agent, in its clone, with none of your credentials |
| [`nstack agent token`](#nstack-agent-token) | prints a token of the agent's App, for the repositories it is installed on, valid one hour |
| [`nstack agent status`](#nstack-agent-status) | who this agent is — App, repository, clone, gh, hooks — or this project's agents |
| [`nstack agent credential`](#nstack-agent-credential) | git's credential helper, set in the agent's clone |
| [`nstack init`](#nstack-init) | creates a new project from the skeleton |
| [`nstack adopt`](#nstack-adopt) | takes over an existing project: modules imported unchanged, proven equal |
| [`nstack adopt start`](#nstack-adopt-start) | creates the project as init does, and records the source and its commit |
| [`nstack adopt import`](#nstack-adopt-import) | imports one module of the cut unchanged, with its history, and locks it |
| [`nstack adopt check`](#nstack-adopt-check) | compares imported modules with their locks, output included |
| [`nstack config`](#nstack-config) | lists the project's settings, reads one, or changes one on a branch to review |
| [`nstack update`](#nstack-update) | lays a NapkinStack version, or another forge, on a branch to review |

## `nstack`

```text
usage: nstack [-h] [--version] command ...

The NapkinStack engine: it creates or adopts a project, judges it against the
framework's rules, and carries its plan, its holds and its agents — for a team
or a person alone, on a forge or none. Use nstack <command> --help to learn
what a command is for and when; a rule's code is explained in
.nstack/handbook/RULES.md.

positional arguments:
  command
    manifests     checks each module's manifest: lifecycle, deprecations, assembly, evidence,
                  approvers
    boundaries    checks the modules' real dependencies against the declared ones, artefacts
                  included
    plan          says what needs a person, then the discovery, charter, cycles and who holds what
    skills        generates the agents' skills from the playbooks, or checks they are current
    hygiene       checks no tracked file holds a path from one person's machine
    fitness       runs manifests, boundaries, skills, plan and hygiene: the framework's rules
    doctor        diagnoses the workstation and the forge's settings, read-only
    settings      prints the calls bringing GitHub's settings to the checklist; --apply makes them
    new-module    creates a module and its guardrails, with no imposed stack
    bootstrap     prepares one module, or all, with its declared bootstrap command
    format        says whether one module's files, or all, are formatted; writes nothing
    check         lints and type-checks one module, or all, with its declared check command
    test          runs one module's tests, or all, with its declared test command
    e2e           runs one module's end-to-end scenarios, or all, one run at a time per machine
    clean         removes what one module's commands left in its folder, or all modules'
    compat        refuses a change to a frozen contract version without its comparator's proof
    release       builds one module's artefacts, or all, into dist/<module>
    run           starts a module locally with its declared run command
    modules       lists the project's modules, or those changed since a base
    pr-scope      checks a change stays within one module and the review budget
    new-contract  creates a contract, and the first time the module that holds them
    pr-check      checks a pull request: test sheet, cycle, attested checks, approvals, title
    landed        records what reached this branch outside a pull request
    attest        runs the CI's checks here and records the run on the commit, in git
    claim         takes a ready deliverable for your session, before its first change
    unclaim       gives a held deliverable back: its holder, the decider, or anyone once stale
    deliver       records a merged deliverable as delivered, criterion by criterion
    board         shows the cycles and deliverables on GitHub as milestones and issues
    dashboard     writes one page a person reads: where the project stands, what was done and
                  decided
    discover      starts a discovery from an idea file, for the team's agent
    feedback      reports a friction with nstack itself upstream: a draft, sent at once or by a
                  person
    agent         an agent's own identity: its GitHub App and clone, none of your credentials
    init          creates a new project from the skeleton
    adopt         takes over an existing project: modules imported unchanged, proven equal
    config        lists the project's settings, reads one, or changes one on a branch to review
    update        lays a NapkinStack version, or another forge, on a branch to review

options:
  -h, --help      show this help message and exit
  --version       the engine's version, and where it came from

Examples:
  # what needs a person, and where the project stands
  nstack plan
  # is this workstation ready
  nstack doctor
```

## `nstack manifests`

```text
usage: nstack manifests [-h] [--root ROOT]

Checks every module's manifest: lifecycle, deprecations, what a release
assembles, evidence, its quarantines and who approves. Use it when you changed
a MANIFEST.yaml; nstack fitness runs it with the others.

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # after editing modules/web/MANIFEST.yaml
  nstack manifests
```

## `nstack boundaries`

```text
usage: nstack boundaries [-h] [--root ROOT]

Checks the dependencies the code really has against those the manifests
declare, release artefacts included. Use it when a module starts to import or
assemble another; nstack fitness runs it with the others.

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # after adding an import across modules
  nstack boundaries
```

## `nstack plan`

```text
usage: nstack plan [-h] [--root ROOT] [--json] [--prune]

Says first what needs a person, then the discovery, the charter and the cycles,
the decisions due at a closure, the project across its cycles, who holds what
and in which lot. Use it at the start of a session and before choosing work; a
hold names its agent (a GitHub App), --json gives it all as data for a script.
Not for the forge's view (use nstack board).

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)
  --json       the same reading as one JSON object (schema 1, .nstack/handbook/project.md, *Who
               holds a deliverable*), for a team's own status page or script — so that nothing
               parses the text, which may change; never with --prune
  --prune      remove the empty start branches it names — one empty commit each — here and on the
               remote

Examples:
  # what to do next, and who holds what
  nstack plan
  # the same, as data a team's status page or script reads
  nstack plan --json
  # remove the empty start branches plan names
  nstack plan --prune
```

## `nstack skills`

```text
usage: nstack skills [-h] [--root ROOT] [--check]

Generates the agents' skills from the playbooks, for the agent tools the
project declares, or checks they are current. Use it after changing a playbook
or the declared agent tools — nstack update regenerates them itself; --check in
CI.

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)
  --check      check without writing

Examples:
  # regenerate after an update
  nstack skills
  # fail when a skill is stale, writing nothing
  nstack skills --check
```

## `nstack hygiene`

```text
usage: nstack hygiene [-h] [--root ROOT]

Checks that no tracked file holds a path from one person's machine. Use it
before committing generated files; nstack fitness runs it with the others.

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # before a commit
  nstack hygiene
```

## `nstack fitness`

```text
usage: nstack fitness [-h] [--root ROOT]

Runs manifests, boundaries, skills --check, plan and hygiene: the framework's
rules on the whole project, no module's own tests. Use it before a pull
request. Not for a module's lint or tests (use nstack check, nstack test).

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # the framework's rules, all at once
  nstack fitness

Then, usually: nstack pr-scope
```

## `nstack doctor`

```text
usage: nstack doctor [-h] [--root ROOT]

Diagnoses the workstation and, on GitHub, the repository's settings, read-only;
off GitHub it says what it cannot verify, and it names a newer published
version. Use it when setting up, or when a command fails for a reason outside
the code. Not for changing settings (use nstack settings).

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # is this machine and this repository ready
  nstack doctor

Then, usually: nstack settings
```

## `nstack settings`

```text
usage: nstack settings [-h] [--root ROOT] [--apply]

Prints the calls that would bring the GitHub settings to the checklist; with
--apply, makes them under the person's own credential, once they confirm. Use
it when nstack doctor reports a setting gap. A person's command: refused in CI,
in an agent's session and under an App's token.

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)
  --apply      make the calls under your own credential — GH_TOKEN when set, else your gh login —
               once you confirm the plan at the keyboard, then read the result back with nstack
               doctor; refused in CI, in an agent's session and under an App's token

Examples:
  # see what would change
  nstack settings
  # a person applies them, at the keyboard
  nstack settings --apply
```

## `nstack new-module`

```text
usage: nstack new-module [-h] [--root ROOT] [--user-facing]
                         name owner {prototype,standard,high,critical}

Creates a module folder, its manifest and its guardrails, with no imposed
stack. Use it when the decider has settled a new module and its criticality.
Not for bringing in an existing project's code (use nstack adopt import).

positional arguments:
  name                  module name, kebab-case
  owner                 GitHub team, organisation/team, or a user when the project has no
                        organisation — on GitHub, never an organisation's name alone
  {prototype,standard,high,critical}
                        what a failure of this module costs — prototype: nothing, it is thrown
                        away and nothing depends on it · standard: real code, no money and no
                        personal data · high: a day of work · critical: a key, an order, money, or
                        someone's personal data. The decider settles it
                        (.nstack/handbook/05-workflow.md §7)

options:
  -h, --help            show this help message and exit
  --root ROOT           project root (default: the nearest folder holding .copier-answers.yml,
                        this one or above; else the current folder)
  --user-facing         a user sees this module: from standard up, its pull requests carry a test
                        sheet (.nstack/handbook/05-workflow.md §7), and its next steps name
                        .nstack/playbooks/ux.md

Examples:
  # a standard module a user sees
  nstack new-module web @acme/web standard --user-facing

Then, usually: nstack bootstrap <module>
```

## `nstack bootstrap`

```text
usage: nstack bootstrap [-h] [--root ROOT] [module]

Runs the commands.bootstrap a module's manifest declares, for one module or
all. Use it after a fresh clone or a change of dependencies.

positional arguments:
  module       module name (default: all)

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # prepare every module
  nstack bootstrap
  # prepare one
  nstack bootstrap web
```

## `nstack format`

```text
usage: nstack format [-h] [--root ROOT] [module]

Runs the commands.format a module's manifest declares, to say whether its files
are formatted; writes nothing. Use it before committing. Not for lint and types
(use nstack check).

positional arguments:
  module       module name (default: all)

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # are web's files formatted
  nstack format web
```

## `nstack check`

```text
usage: nstack check [-h] [--root ROOT] [module]

Runs the commands.check a module's manifest declares — lint, types, and format
where commands.format is not declared — for one module or all. Use it after
changing a module's code. Not for the framework's rules (use nstack fitness)
nor the tests (use nstack test).

positional arguments:
  module       module name (default: all)

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # lint and types of the module you changed
  nstack check web

Then, usually: nstack test <module>
```

## `nstack test`

```text
usage: nstack test [-h] [--root ROOT] [module]

Runs the commands.test a module's manifest declares, for one module or all. Use
it after changing a module's code. Not for end-to-end scenarios (use nstack
e2e).

positional arguments:
  module       module name (default: all)

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # the module you changed
  nstack test web
  # every module
  nstack test

Then, usually: nstack fitness
```

## `nstack e2e`

```text
usage: nstack e2e [-h] [--root ROOT] [module]

Runs the end-to-end scenarios a module declares (commands.e2e), one run at a
time on a machine unless the module declares them sealed; it names the tests
the runner passed only on their retry ($NSTACK_EVIDENCE/flaky.txt) and fails a
critical module on one. Use it before a pull request on a module a user sees.

positional arguments:
  module       module name (default: all)

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # web's scenarios
  nstack e2e web
```

## `nstack clean`

```text
usage: nstack clean [-h] [--root ROOT] [module]

Runs the commands.clean a module's manifest declares, removing what its
commands left in its folder, for one module or all. Use it when a stale build
output misleads a check.

positional arguments:
  module       module name (default: all)

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # clean one module
  nstack clean web
```

## `nstack compat`

```text
usage: nstack compat [-h] [--root ROOT] [--base BASE] [module]

Refuses a change to a frozen contract version — consumed, stable or deprecated
— unless the project's comparator proves it compatible. Use it when a change
touches a contract.

positional arguments:
  module       module holding the contracts (default: all)

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)
  --base BASE  the branch the change is measured against (default: origin/main; in a repository
               with no remote, its own main)

Examples:
  # against main
  nstack compat contracts --base origin/main
```

## `nstack release`

```text
usage: nstack release [-h] [--root ROOT] [module] ...

Builds one module's artefacts, or every module's, each into dist/<module>
emptied first, each after what it assembles; what follows a named module goes
to its command. Use it to produce what is shipped.

positional arguments:
  module       module name (default: all, each after what it assembles)
  arguments    passed to the named module's command

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # every module
  nstack release
  # one module, with its own arguments
  nstack release web --minify
```

## `nstack run`

```text
usage: nstack run [-h] [--root ROOT] module ...

Starts a module locally with the commands.run its manifest declares; what
follows the module goes to its command. Use it to try a change by hand. Not for
scenarios (use nstack e2e).

positional arguments:
  module       the module to start
  arguments    passed to the module's command

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # start web on a port
  nstack run web --port 3000
```

## `nstack modules`

```text
usage: nstack modules [-h] [--root ROOT] [--changed-since BASE] [--with-contract-sides] [--json]

Lists the project's modules, or only those with a file changed since a base,
optionally with both sides of a contract the change touches. Use it to choose
which modules to check; --json is for CI.

options:
  -h, --help            show this help message and exit
  --root ROOT           project root (default: the nearest folder holding .copier-answers.yml,
                        this one or above; else the current folder)
  --changed-since BASE  only the modules with a file changed since BASE
  --with-contract-sides
                        also the producer and the declared consumers of a contract version this
                        change touches (with --changed-since)
  --json                a JSON list, for CI

Examples:
  # what this branch changed
  nstack modules --changed-since origin/main
  # as CI reads it
  nstack modules --changed-since origin/main --with-contract-sides --json
```

## `nstack pr-scope`

```text
usage: nstack pr-scope [-h] [--root ROOT] [--base BASE]

Checks that a change stays within one module and the review budget. Use it
before opening a pull request. Not for the description's sheet and approvals
(use nstack pr-check).

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)
  --base BASE  the branch the change is measured against (default: origin/main; in a repository
               with no remote, its own main)

Examples:
  # this branch against main
  nstack pr-scope --base origin/main

Then, usually: a pull request — nstack attest first where the project's checks are attested
```

## `nstack new-contract`

```text
usage: nstack new-contract [-h] [--root ROOT] [--owner OWNER] name

Creates a contract between modules and, the first time, the module that holds
them all. Use it when two modules start to exchange data through a versioned
interface.

positional arguments:
  name           the contract's name, kebab-case

options:
  -h, --help     show this help message and exit
  --root ROOT    project root (default: the nearest folder holding .copier-answers.yml, this one
                 or above; else the current folder)
  --owner OWNER  owner of the contracts module (default: the foundation's owner)

Examples:
  # a new contract
  nstack new-contract orders

Then, usually: nstack compat
```

## `nstack pr-check`

```text
usage: nstack pr-check [-h] [--root ROOT] [--base BASE] [--body-file BODY_FILE] [--title TITLE]
                       [--labels LABELS]

Checks a pull request as CI does: the test sheet, the cycle it belongs to or
accepts, the attested checks, the approvals and the title. Use it on a
description before pushing it. Not for running the checks (use nstack attest),
nor the scope (use nstack pr-scope). Exit 3: only the verifier's signature on a
sheet not yet run is short — waiting. A dependency bot's update owes no
deliverable, nor a sheet below critical.

options:
  -h, --help            show this help message and exit
  --root ROOT           project root (default: the nearest folder holding .copier-answers.yml,
                        this one or above; else the current folder)
  --base BASE           the branch the change is measured against (default: origin/main; in a
                        repository with no remote, its own main)
  --body-file BODY_FILE
                        the description, when PR_BODY is not set
  --title TITLE         the pull request's title, when PR_TITLE is not set: it must name the
                        deliverable as the squash leaves it
  --labels LABELS       the pull request's labels, comma-separated (default: PR_LABELS); with a
                        token and one open pull request at the head, its own are read

Examples:
  # a description written in a file
  nstack pr-check --base origin/main --body-file pr.md --title 'D12 — web: login'
```

## `nstack landed`

```text
usage: nstack landed [-h] [--root ROOT] [--span SPAN]

Records what reached this branch outside a pull request; it never refuses. CI
runs it after a push to the default branch. Use it by hand to read a span.

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)
  --span SPAN  the commits to read, BEFORE..AFTER (default: the last commit)

Examples:
  # the last commit
  nstack landed
  # a span
  nstack landed --span abc123..HEAD
```

## `nstack attest`

```text
usage: nstack attest [-h] [--root ROOT] [--base BASE] [--body-file BODY_FILE] [--labels LABELS]
                     [--accept-identity] [--again] [--void COMMIT] [--reason REASON]

Runs the CI's checks here, on a clean head, and records the run on the commit
in git, where the project's checks are attested; checks a run passed are kept
while what they read is unchanged, and a test flaky on two commits in a month
is said due for quarantine. Use it before pushing a pull request's head. Not
for one module's tests (use nstack test). Exit 3: only the sheet waits, for its
verifier's signature.

options:
  -h, --help            show this help message and exit
  --root ROOT           project root (default: the nearest folder holding .copier-answers.yml,
                        this one or above; else the current folder)
  --base BASE           the branch the change is measured against (default: origin/main; in a
                        repository with no remote, its own main)
  --body-file BODY_FILE
                        the pull request's description, for its checks
  --labels LABELS       the pull request's labels, comma-separated (default: PR_LABELS); with a
                        token and one open pull request at the head, its own are read
  --accept-identity     record under an identity the project's history does not show yet — a first
                        record of yours
  --again               runs every check and step, even those this commit's record passed with the
                        same base, engine and person — a re-read keeps them: use it when something
                        outside the tree they read changed
  --void COMMIT         marks COMMIT's record as known unsound, with --reason: no check is kept
                        from it any more, and pr-check reads it unattested until attested again;
                        nothing runs
  --reason REASON       why the record is unsound, with --void

Examples:
  # the head of this branch
  nstack attest --base origin/main --body-file pr.md
  # something outside the tree changed: run everything
  nstack attest --base origin/main --body-file pr.md --again
  # a record known unsound
  nstack attest --void abc123 --reason 'ran on a dirty tree'

Then, usually: git push: the forge's run reads the record
```

## `nstack claim`

```text
usage: nstack claim [-h] [--root ROOT] [--session SESSION] [--person PERSON] [--take-over]
                    deliverable

Takes a ready deliverable of the accepted cycle — or an issue no cycle plans —
for your session, on a branch of its own the shared remote refuses to a second
taker, and says the lot it goes in. Use it before your first change to it. Held
by someone else: stop and say who.

positional arguments:
  deliverable        the deliverable's identifier, D<n>, in the accepted cycle — or an issue no
                     cycle plans: '#<n>' quoted (# starts a shell comment), or <n>

options:
  -h, --help         show this help message and exit
  --root ROOT        project root (default: the nearest folder holding .copier-answers.yml, this
                     one or above; else the current folder)
  --session SESSION  the agent's session, written on the hold
  --person PERSON    the person you work for, by their forge handle such as @alice — an agent asks
                     it once and never takes git's user (default: git's user, a person claiming
                     for themself)
  --take-over        take a hold nobody has worked on for hold_days, or your own person's from
                     another agent's session or any session outside nstack agent run — recorded,
                     with its previous holder; your own agent restarted needs none: it renews

Examples:
  # take D12 for this session
  nstack claim D12 --session s-42 --person @alice
  # an issue no cycle plans
  nstack claim '#87' --session s-42 --person @alice

Then, usually: nstack check <module>, nstack test <module>
```

## `nstack unclaim`

```text
usage: nstack unclaim [-h] [--root ROOT] [--session SESSION] [--person PERSON] deliverable

Gives a held deliverable or issue back: by its holder, the decider, or anyone
once the hold is stale; a closed cycle's hold has already ended. Use it when
you stop working on a deliverable without delivering it, and once an issue's
work is merged: an issue's empty start branch goes with it.

positional arguments:
  deliverable        the deliverable's identifier, D<n>, or '#<n>', an issue

options:
  -h, --help         show this help message and exit
  --root ROOT        project root (default: the nearest folder holding .copier-answers.yml, this
                     one or above; else the current folder)
  --session SESSION  the agent's session, written on the release
  --person PERSON    who releases it, such as @alice (default: the hold's person when --session is
                     one of its sessions, else git's user)

Examples:
  # give D12 back
  nstack unclaim D12 --session s-42
  # issue 14's work is merged
  nstack unclaim '#14' --session s-42
```

## `nstack deliver`

```text
usage: nstack deliver [-h] [--root ROOT] [--held [N=]#PR] [--merged COMMIT] [--session SESSION]
                      [--person PERSON] [--write-states]
                      [deliverable]

Records that a merged deliverable is delivered, criterion by criterion, with no
pull request of its own, and removes its empty start branch; refused with no
merge of it. Use it once the pull requests holding its criteria are merged;
--write-states at a closure. Not for taking work (use nstack claim).

positional arguments:
  deliverable        the deliverable's identifier, D<n>

options:
  -h, --help         show this help message and exit
  --root ROOT        project root (default: the nearest folder holding .copier-answers.yml, this
                     one or above; else the current folder)
  --held [N=]#PR     what holds a criterion: '#12' for every one, '2=#12' for the second;
                     repeatable, a criterion given again keeps each
  --merged COMMIT    a merge on the default branch that delivered it, when its message names it in
                     no way deliver reads; repeatable, kept on the record
  --session SESSION  the agent's session, written on the record
  --person PERSON    who records it, such as @alice (default: git's user)
  --write-states     at a closure: writes the records' states in the cycle file, for its one pull
                     request

Examples:
  # every criterion held by #12
  nstack deliver D12 --held '#12' --session s-42
  # criterion 1 held by #12, criterion 2 by #14
  nstack deliver D12 --held '1=#12' --held '2=#14'
  # a lot: D12 and D13 merged by #20; D13 recorded, as D12 is
  nstack deliver D13 --held '#20' --session s-42

Then, usually: nstack plan
```

## `nstack board`

```text
usage: nstack board [-h] [--root ROOT] [--dry-run]

Shows the cycles and their deliverables on GitHub, one way, as milestones and
issues; it closes the issues a deliverable takes up as duplicates, and reopens
them when the deliverable is cut. CI runs it, a run by hand goes through the
workflow. Use it with --dry-run to see what would change, or what accepting a
proposed cycle would create or close. Not for what to do next (use nstack
plan).

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)
  --dry-run    say what would change, change nothing — and preview what a proposed cycle's
               acceptance would create

Examples:
  # preview, changing nothing
  nstack board --dry-run
```

## `nstack dashboard`

```text
usage: nstack dashboard [-h] [--root ROOT] [--out DIR] [--no-open] [--live] [--host ADDRESS]

Writes one HTML page that says where the project stands — what waits for a
person, the lots, the past cycles, who did what, the decisions, the nstack used
— and opens it; it changes nothing in the project. Use it when the person who
decides wants to see the project without asking an agent. Not for choosing the
next work (use nstack plan). The page holds people's names, and the tokens used
when Claude Code's files are on this machine.

options:
  -h, --help      show this help message and exit
  --root ROOT     project root (default: the nearest folder holding .copier-answers.yml, this one
                  or above; else the current folder)
  --out DIR       the folder index.html is written to, replacing one there (default: a new folder
                  outside the project, since the page holds people's names)
  --no-open       print where the page is, without opening a browser
  --live          write no file: serve the page to this machine, kept up to date while it is
                  looked at, until Ctrl-C
  --host ADDRESS  with --live, the IPv4 address of this machine to serve at, to read the page from
                  another device; 0.0.0.0 for every one (default: 127.0.0.1, this machine alone).
                  It travels unencrypted, and whoever has the printed address reads it

Examples:
  # write the page and open it
  nstack dashboard
  # write it to a folder, for a script or an agent
  nstack dashboard --out ../dashboard --no-open
  # keep it open and up to date while agents work, until Ctrl-C
  nstack dashboard --live
```

## `nstack discover`

```text
usage: nstack discover [-h] [--root ROOT] idea

Starts a discovery from an idea file: the idea kept, its document created for
the team's agent to lead. Use it when a person brings a new idea to frame.

positional arguments:
  idea         the idea, a .md or .txt file

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # an idea written in a file
  nstack discover idea.md

Then, usually: nstack plan
```

## `nstack feedback`

```text
usage: nstack feedback [-h] {draft,check,list,send,drop} ...

Reports a friction with the framework itself — not with your project — to its
maintainers: an agent or a person drafts it; it goes at once where the project
says auto, else a person sends it. Use it when nstack's method, commands or
texts block or mislead you; not for your project's own bugs.

positional arguments:
  {draft,check,list,send,drop}
    draft               builds a report from your sections: versions, doctor, related issues, leak
                        check
    check               checks a draft again for what must not leave the workstation, after an
                        edit
    list                lists the drafts waiting to be sent: this project's, or every project's
    send                sends this project's drafts upstream, each checked again: asked at a
                        terminal, or alone
    drop                withdraws a draft, kept aside and never sent: one that repeats an open
                        issue

options:
  -h, --help            show this help message and exit

Examples:
  # the drafts waiting
  nstack feedback list
```

## `nstack feedback draft`

```text
usage: nstack feedback draft [-h] [--root ROOT] [--title TITLE] [--on ISSUE] --body-file FILE

Builds an upstream report from your sections with the versions and doctor's
findings, lists issues that may already say it, and refuses addresses, home
paths, secrets and this project's names. Use it on a friction with the
framework itself; when an open issue says it, --on <issue> drafts a comment
there. Sent at once where upstream_feedback is auto, refused where it is off,
else kept for a person.

options:
  -h, --help        show this help message and exit
  --root ROOT       project root (default: the nearest folder holding .copier-answers.yml, this
                    one or above; else the current folder)
  --title TITLE     what is wrong or missing with nstack, in one line (a comment's is optional)
  --on ISSUE        an open upstream issue to comment on instead of opening one — the body's
                    sections are then '## What is new' and '## Evidence'
  --body-file FILE  the sections, '## Who asks, and what they cannot do today', '## Evidence', '##
                    What happens if nothing is done', optionally '## Proposal'; - for standard
                    input

Examples:
  # a report written in a file
  nstack feedback draft --title "agent run cannot reach a sibling repository" --body-file report.md
  # a comment on an open issue
  nstack feedback draft --on 627 --body-file measures.md

Then, usually: nstack feedback send
```

## `nstack feedback check`

```text
usage: nstack feedback check [-h] [--root ROOT] path

Checks a draft again for addresses, home paths, secrets and this project's
names. Use it after editing a draft that nstack feedback draft refused.

positional arguments:
  path         the draft, as nstack feedback draft or list named it

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # after an edit
  nstack feedback check ~/.config/nstack/feedback/drafts/<draft>.md
```

## `nstack feedback list`

```text
usage: nstack feedback list [-h] [--root ROOT] [--all]

Lists the drafts waiting to be sent: this project's, or with --all every
project's on this workstation. Use it to see what an agent drafted before you
send it.

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)
  --all        every project's drafts on this workstation

Examples:
  # this project's drafts
  nstack feedback list

Then, usually: nstack feedback send
```

## `nstack feedback send`

```text
usage: nstack feedback send [-h] [--root ROOT] [path]

Sends this project's drafts to nstack's maintainers — with the GitHub CLI of
whoever runs it, else the upstream form pre-filled — each checked again first.
Use it in your own terminal when your agent or nstack doctor says a report
waits: it shows each and asks first. Where upstream_feedback is ask, it is
refused in an agent's session or with no terminal; where it is auto, an agent
uses it to retry what waits.

positional arguments:
  path         one draft (default: every draft of this project)

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # every draft of this project
  nstack feedback send
```

## `nstack feedback drop`

```text
usage: nstack feedback drop [-h] [--root ROOT] path

Withdraws a draft: set aside in a dropped folder, never sent. Use it when a
draft repeats an open upstream issue — comment there with nstack feedback draft
--on — or is no longer worth sending.

positional arguments:
  path         the draft, as nstack feedback draft or list named it

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: the nearest folder holding .copier-answers.yml, this one or
               above; else the current folder)

Examples:
  # a duplicate
  nstack feedback drop ~/.config/nstack/feedback/drafts/<draft>.md
```

## `nstack agent`

```text
usage: nstack agent [-h] {add,run,token,status,credential} ...

An agent's identity: its own GitHub App and a clone that commits as it and runs
the project's hooks, with none of a person's credentials. Use it to give an
agent its own forge identity: a person adds it once, then it runs through
nstack agent run.

positional arguments:
  {add,run,token,status,credential}
    add                 creates the agent's App and its clone — a person's command, two clicks
    run                 starts a command as the agent, in its clone, with none of your credentials
    token               prints a token of the agent's App, for the repositories it is installed
                        on, valid one hour
    status              who this agent is — App, repository, clone, gh, hooks — or this project's
                        agents
    credential          git's credential helper, set in the agent's clone

options:
  -h, --help            show this help message and exit

Examples:
  # who am I, as an agent
  nstack agent status
```

## `nstack agent add`

```text
usage: nstack agent add [-h] [--root ROOT] [--mine] [--workflows] [--clone CLONE] name

Creates the agent's GitHub App (one click), has the person install it (one
click), and clones the project for the agent to work as it. Use it once per
agent; a person's command, never an agent's, from an installed engine: uvx or
pipx run is refused, its files would call an interpreter removed later.

positional arguments:
  name           the agent's name on this workstation, such as scout

options:
  -h, --help     show this help message and exit
  --root ROOT    project root (default: found from here)
  --mine         the App on your own account, public, its installation requested from the
                 repository's owner: when you cannot create an App for that owner
  --workflows    Workflows: write, where agents maintain CI
  --clone CLONE  the agent's clone (default: beside the project, <project>-<name>)

Examples:
  # an agent named scout
  nstack agent add scout
  # a second agent with its own clone
  nstack agent add challenger --clone ../project-challenger

Then, usually: nstack agent run <name> -- <command>
```

## `nstack agent run`

```text
usage: nstack agent run [-h] [--repo NAME] name ...

Starts a command as the agent, always in the agent's clone whatever the current
folder, with none of the person's credentials. Its tokens reach every
repository the App is installed on — the project's alone, as nstack agent add
installs it; --repo narrows a run to the agent's repository and those named.
Use it to launch an agent's session.

positional arguments:
  name         the agent's name, as nstack agent add gave it
  command      -- then the agent's command

options:
  -h, --help   show this help message and exit
  --repo NAME  narrows the run's tokens to the agent's repository and this one, same owner; repeat
               it for several (default: every repository the App is installed on)

Examples:
  # start Claude Code as scout
  nstack agent run scout -- claude
  # a run whose tokens name the project and acme/site alone
  nstack agent run scout --repo site -- claude
```

## `nstack agent token`

```text
usage: nstack agent token [-h] name

Prints a token of the agent's App for the repositories it is installed on (in a
run narrowed by --repo, the agent's and those alone), valid one hour. Use it
when a tool outside git and gh needs the agent's forge access.

positional arguments:
  name        the agent's name

options:
  -h, --help  show this help message and exit

Examples:
  # a token for scout
  nstack agent token scout
```

## `nstack agent status`

```text
usage: nstack agent status [-h] [--root ROOT] [--all] [name]

Says who this agent is — its App, repository, clone, gh and hooks, and an
engine its files call that is gone — or, for a person, this project's agents.
Use it at the start of an agent's session, or to see which agents exist.

positional arguments:
  name         an agent's name (default: this session's agent, NSTACK_AGENT)

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: found from here)
  --all        every project's agents on this workstation, not only this project's

Examples:
  # this session's agent
  nstack agent status
  # every project's agents here
  nstack agent status --all
```

## `nstack agent credential`

```text
usage: nstack agent credential [-h] name operation

Git's credential helper, set in the agent's clone. Never use it by hand: git
calls it, not a person or an agent.

positional arguments:
  name        the agent's name
  operation   git's operation: get, store or erase

options:
  -h, --help  show this help message and exit

Examples:
  # as git calls it
  nstack agent credential scout get
```

## `nstack init`

```text
usage: nstack init [-h] [--project-name PROJECT_NAME]
                   [--forge {github,gitlab,forgejo,gitea,other,none}] [--github-repo GITHUB_REPO]
                   [--repository REPOSITORY] [--owner-team OWNER_TEAM] [--agents AGENTS]
                   [--source SOURCE] [--ref REF]
                   destination

Creates a new project from the skeleton: files, git repository, initial commit,
and the next steps for its forge; each answer given as an option or asked. Use
it to start from nothing, as a team or a person alone, on a forge or none. Not
for a project that already exists (use nstack adopt start).

positional arguments:
  destination           project folder, missing or empty

options:
  -h, --help            show this help message and exit
  --project-name PROJECT_NAME
                        project name (asked when absent)
  --forge {github,gitlab,forgejo,gitea,other,none}
                        where the project's changes merge (asked when absent; github by default)
  --github-repo GITHUB_REPO
                        GitHub repository, organisation/name — on GitHub (asked when absent)
  --repository REPOSITORY
                        the repository's path at another forge, group/name or group/subgroup/name
                        (asked when absent)
  --owner-team OWNER_TEAM
                        owner of the foundation: organisation/team, or a user when the project has
                        no organisation — on GitHub, never an organisation's name alone; with no
                        forge, a name for the person, in letters, digits and hyphens (asked when
                        absent)
  --agents AGENTS       the agent tools the team uses, comma-separated — claude-code, codex,
                        gemini-cli, aider… (asked when absent; empty if not decided yet)
  --source SOURCE       template: URL or path (default: the NapkinStack repository)
  --ref REF             skeleton version: a tag vX.Y.Z, or a commit (default: the one of nstack)

Examples:
  # a GitHub project
  nstack init shop --project-name Shop --github-repo acme/shop --owner-team acme/core
  # a person alone, no forge
  nstack init shop --project-name Shop --forge none --owner-team alice

Then, usually: nstack doctor, then nstack discover for an idea not framed yet
```

## `nstack adopt`

```text
usage: nstack adopt [-h] {start,import,check} ...

Takes over an existing project, read and never written: start creates the
project, import brings each module of the decided cut unchanged with its
history, check proves them equal. Use it to bring a project that exists under
the framework, following .nstack/playbooks/adoption.md. Not for a project whose
root its users consume: adopted in place, on a branch of its own repository,
with no verb (the playbook's route).

positional arguments:
  {start,import,check}
    start               creates the project as init does, and records the source and its commit
    import              imports one module of the cut unchanged, with its history, and locks it
    check               compares imported modules with their locks, output included

options:
  -h, --help            show this help message and exit

Examples:
  # compare every imported module with its lock
  nstack adopt check
```

## `nstack adopt start`

```text
usage: nstack adopt start [-h] [--project-name PROJECT_NAME] [--github-repo GITHUB_REPO]
                          [--repository REPOSITORY] [--owner-team OWNER_TEAM] [--agents AGENTS]
                          [--source-template SOURCE_TEMPLATE] [--ref REF]
                          [--forge {github,gitlab,forgejo,gitea,other,none}] [--session SESSION]
                          source destination

Creates the project as nstack init does, and records the source and the commit
it is read at. Use it once, at the start of an adoption.

positional arguments:
  source                the existing project: a folder, or a repository's address read anonymously
  destination           project folder, missing or empty, outside the source

options:
  -h, --help            show this help message and exit
  --project-name PROJECT_NAME
                        as nstack init's
  --github-repo GITHUB_REPO
                        as nstack init's
  --repository REPOSITORY
                        as nstack init's
  --owner-team OWNER_TEAM
                        as nstack init's
  --agents AGENTS       as nstack init's
  --source-template SOURCE_TEMPLATE
                        as nstack init's --source
  --ref REF             as nstack init's
  --forge {github,gitlab,forgejo,gitea,other,none}
                        as nstack init's
  --session SESSION     the agent's session, written as the commit's Agent-Session trailer

Examples:
  # adopt a local folder
  nstack adopt start ../legacy shop --github-repo acme/shop

Then, usually: nstack adopt import
```

## `nstack adopt import`

```text
usage: nstack adopt import [-h] --from FOLDER --owner OWNER
                           --criticality {prototype,standard,high,critical} [--user-facing]
                           [--output COMMAND] [--accept PATH=WHY] [--source SOURCE]
                           [--session SESSION] [--root ROOT]
                           name

Imports one module of the decided cut into modules/<name>, unchanged with its
history, before main's first push, and locks its files and its build's output.
Use it once per module, in the order the cut says.

positional arguments:
  name                  module name, kebab-case

options:
  -h, --help            show this help message and exit
  --from FOLDER         the module's folder in the source, relative to its root; . for all of it
  --owner OWNER         as nstack new-module's owner
  --criticality {prototype,standard,high,critical}
                        as nstack new-module's
  --user-facing         as nstack new-module's
  --output COMMAND      a build writing into $NSTACK_OUTPUT, run on scratch copies: its output is
                        locked too
  --accept PATH=WHY     a file of the output allowed to differ, on the decider's word: the project
                        around the module causes it (a file the build reads outside its folder);
                        repeatable
  --source SOURCE       where the source lies on this workstation, when not where adoption.md says
  --session SESSION     the agent's session, written as the commits' Agent-Session trailer
  --root ROOT           project root (default: found from here)

Examples:
  # the api folder as a module
  nstack adopt import api --from services/api --owner @acme/api --criticality standard

Then, usually: nstack adopt check
```

## `nstack adopt check`

```text
usage: nstack adopt check [-h] [--root ROOT] [module]

Compares each imported module with its lock, its build's output included. Use
it after an import, and before the adoption's pull request.

positional arguments:
  module       module name (default: every lock)

options:
  -h, --help   show this help message and exit
  --root ROOT  project root (default: found from here)

Examples:
  # every lock
  nstack adopt check
  # one module
  nstack adopt check api
```

## `nstack config`

```text
usage: nstack config [-h] [--root ROOT] [--session SESSION] [setting] [value]

Lists the project's settings with their values and whether each is the default,
reads one, or lays a new value on a branch for a pull request a person
approves. Use it to read or propose a project setting.

positional arguments:
  setting            a setting's name: nstack config lists them
  value              its new value: laid on a branch, for a pull request a human approves

options:
  -h, --help         show this help message and exit
  --root ROOT        project root (default: the nearest folder holding .copier-answers.yml, this
                     one or above; else the current folder)
  --session SESSION  the agent's session, written as the commit's Agent-Session trailer

Examples:
  # every setting
  nstack config
  # propose a value
  nstack config hold_days 5 --session s-42
```

## `nstack update`

```text
usage: nstack update [-h] [--root ROOT] [--ref REF] [--session SESSION]
                     [--forge {github,gitlab,forgejo,gitea,other,none}]
                     [--github-repo GITHUB_REPO] [--repository REPOSITORY]

Lays a NapkinStack version on a branch to review, or with --forge moves the
project to another forge at its own version; says what the versions crossed
change in the project, and what is left to do before the push and once it is
merged. Use it when a newer version is published or the forge changes.

options:
  -h, --help            show this help message and exit
  --root ROOT           project root (default: the nearest folder holding .copier-answers.yml,
                        this one or above; else the current folder)
  --ref REF             target version: a tag vX.Y.Z, or a commit (default: the one of nstack)
  --session SESSION     the agent's session, written as the commit's Agent-Session trailer
  --forge {github,gitlab,forgejo,gitea,other,none}
                        moves the project to this forge, at its own version: its files, and the
                        project's lines in them
  --github-repo GITHUB_REPO
                        with --forge github: the repository, organisation/name
  --repository REPOSITORY
                        with --forge at another forge: the repository's path, group/name

Examples:
  # the engine's version
  nstack update --session s-42
  # a given version
  nstack update --ref v0.41.0 --session s-42

Then, usually: nstack skills --check, then a pull request
```
