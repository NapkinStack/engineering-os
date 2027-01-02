# NapkinStack

An engineering framework for anyone who has software built by AI coding agents and must
keep control without reading every line — one decider or several people, each with their
own agent, on a new or an existing project: modules, contracts, guardrails checked in CI or
locally. On the Django or Rails model, one command creates
the project, which then receives new versions on demand; no application stack is imposed.
Positioning and vocabulary: [`PRODUCT.md`](PRODUCT.md) §1.

> **Status: v0.58.0, published** on [PyPI](https://pypi.org/project/napkinstack/).
> What each version changes, engine and project apart: [`CHANGELOG.md`](CHANGELOG.md).
> What is open: [`docs/governance/workstreams.md`](docs/governance/workstreams.md).

## Start with your agent

You need [uv](https://docs.astral.sh/uv/) and git. Paste this to your coding agent, opened in an empty folder,
with your idea at the end:

```text
Build this with nstack (if the command is missing: uv tool install napkinstack --with-executables-from pre-commit).
Before any code, create the project with nstack init; nstack init --help says its options, and --forge none
suits a project with no repository online yet. Then read AGENTS.md in the project's folder and follow it.
Give me a first version I can try, in this session. My idea:
```

It makes this start likely, never certain: if your agent writes code before the project exists, stop it
and paste this again. The package is `napkinstack`; its command is `nstack`.

## A project's journey

```mermaid
flowchart LR
    I["Install<br/>uv tool install"]:::cmd --> N["nstack init"]:::cmd
    N --> G["Publish on its forge<br/>on GitHub: nstack settings --apply"]:::human
    G --> D["nstack doctor<br/>read-only"]:::cmd
    D --> M["nstack new-module"]:::cmd
    M --> W["Work in pull requests<br/>the team and its agent"]:::human
    W --> U["nstack update<br/>merged branch"]:::cmd
    U --> P["PR reviewed<br/>validated by CI"]:::human
    P -->|"next version"| U

    classDef cmd fill:#1f2937,color:#fff
    classDef human fill:#065f46,color:#fff
```

**Legend** — grey: a NapkinStack command · green: the team's action. Decision:
[PDR-0001](docs/pdr/0001-create-a-project-and-receive-updates.md).

The project owns its skeleton and adapts it freely. Every new version reaches it on
demand, merged with its adaptations; the conflicts are left to the team.

Five files are never merged again, because their content is the product's: the front page
`README.md`, the security policy, the module map and the two decision indexes. `nstack init`
writes them as a form — headings and the place of a diagram — and each is asked for when its
moment comes, never before: the sentence at the discovery's go, the page at the charter's
acceptance, the map at a module's first code. The foundation's manual sits one click away,
in `.nstack/handbook/INSTALL.md`
([PDR-0010](docs/pdr/0010-the-framework-imposes-the-form.md)).

```mermaid
flowchart LR
    V1["Skeleton v0.1<br/>common base"]:::ref --> F{"Three-way<br/>merge"}
    V2["Skeleton v0.2<br/>NapkinStack fixes"]:::ns --> F
    PR["Project<br/>the team's adaptations"]:::team --> F
    F -->|"different lines"| B["Update branch<br/>fixes + adaptations"]:::ok
    F -->|"same line changed"| X["Conflict marked<br/>commit refused"]:::ko

    classDef ref fill:#374151,color:#fff
    classDef ns fill:#1e3a8a,color:#fff
    classDef team fill:#065f46,color:#fff
    classDef ok fill:#065f46,color:#fff
    classDef ko fill:#7c2d12,color:#fff
```

**Legend** — grey: the version the project came from · blue: the new version · green: the
team's work and the accepted result · red: a conflict left to the team.

## Install

```bash
uv tool install napkinstack --with-executables-from pre-commit   # prerequisites: uv and git
nstack init my-project
```

**Supported systems: Linux and macOS.** Every pull request runs the suite on Linux; macOS runs
it on each change of the default branch, every night, and on the pull requests that touch the
shell scripts or the sandbox. On Windows, run nstack inside WSL: its scripts, and the
projects' own, assume bash, and the suite does not run on native Windows.

To try it without installing anything, or to install it from this repository instead of the
registry — always pinned to a release tag:

```bash
uvx --from "git+https://github.com/NapkinStack/napkinstack@v0.58.0" nstack init my-project
uv tool install "napkinstack @ git+https://github.com/NapkinStack/napkinstack@v0.58.0"
```

**Two channels, one published artefact.** The registry publishes: the PyPI artefact of a
`vX.Y.Z` tag carries a provenance attestation tying it to the workflow and the commit of this
repository. The forge distributes that same tag's source, which is a supported way in and
never a published one — a tag can be moved, and carries no attestation — so a run installed
that way says where its rules came from, on every line that judges
([ADR-0002](docs/adr/0002-distribute-napkinstack-on-pypi.md),
[PDR-0005](docs/pdr/0005-work-on-the-framework-while-using-it.md)). The project itself is
unaffected: created from either channel at the same tag, it records the same version and its
CI installs from the registry.

Each project then pins its version and changes it through `nstack update`.

## The commands

Each command says what it is for, when to use it, and an example: `nstack <command> --help`;
in a project, `.nstack/handbook/commands.md` holds the same text, generated from it, for an agent
that reads the repository without running nstack ([#674](https://github.com/NapkinStack/napkinstack/issues/674)).

| Command | Role |
|---|---|
| `nstack init <folder>` | Creates the project: skeleton, git repository, initial commit — said with the identity it is by, warned on GitHub when that address is not its private one —, the next steps for its forge (`--forge`, GitHub by default; `none` without one), then where the work starts: `AGENTS.md`, and `nstack discover` for an idea not framed yet; each answer given as an option or asked (`--project-name`, `--github-repo` or `--repository`, `--owner-team` — on GitHub, never an organisation's name alone; with no forge, a name for the person —, `--agents`, the agent tools the team uses) |
| `nstack adopt start\|import\|check` | Takes over an existing project from a source read, never written: `start` creates the project and records the source and what it is read at; `import` brings one module of the decided cut, unchanged with its history, before the first push, and locks its files and its build's output; `check` compares each with its lock, in `Module checks` (`.nstack/playbooks/adoption.md`). Not for a project whose root its users consume: it is adopted in place, with no verb |
| `nstack doctor` | Checks the workstation and, on GitHub, its settings, read-only; off GitHub says what it cannot verify; names a newer published version, and says when several agents work here with no start command named for a verifier's session |
| `nstack settings [--apply]` | Prints the calls that would bring the GitHub settings to the checklist; with `--apply`, makes them under the person's own credential — `GH_TOKEN`, or else their `gh` login — once they confirm the plan at the keyboard, then reads the result back — never an agent's, never in CI |
| `nstack new-module <name> <owner> <criticality> [--user-facing]` | Creates a module, with no imposed stack |
| `nstack new-contract <name> [--owner <owner>]` | Creates a contract and, the first time, the module that holds them all |
| `nstack check`, `format`, `test`, `bootstrap`, `clean` `[module]`; `nstack run <module>` | Run the commands declared in the module's manifest |
| `nstack discover <idea-file>` | Starts a discovery for your agent: the idea kept, its document created |
| `nstack plan` | Opens with what needs a person, or says nothing does; then the discovery, the charter and the cycles: formats, one cycle at a time, closures, and the decisions due at a closure; the project across its cycles, who holds what, and a deliverable that has grown too large; `--prune` removes the empty start branches it names |
| `nstack claim <deliverable or '#issue'> [--take-over]`; `nstack unclaim …` | Takes a ready deliverable — or an issue no cycle plans — for a session before its first change, on a branch of its own the shared remote refuses to a second taker; gives it back, an issue's empty start branch removed with it ([ADR-0007](docs/adr/0007-hold-a-deliverable-on-a-branch-of-its-own.md)) |
| `nstack deliver <deliverable> --held [N=]#PR` | Records that a merged deliverable is delivered, criterion by criterion, with no pull request, and removes its empty start branch; refused with no merge of it; `--merged <commit>` names a merge whose message names it in no way it reads; `--write-states` writes the states at a closure ([PDR-0022](docs/pdr/0022-agents-deliver-alone-a-person-is-asked-only-where-it-matters.md)) |
| `nstack agent add <name>`; `nstack agent run <name> -- <command>`; `nstack agent status` | Gives an agent its own GitHub App and a clone that commits as it and runs the project's hooks — `add` is a person's, two clicks at the forge; starts the agent there without the person's credentials, says what it keeps of them, gives Claude Code settings of its own and the project's skills as a plugin of the session; `status` tells an agent who it is, a person this project's agents (`--all`: every project's) ([ADR-0004](docs/adr/0004-give-agents-their-own-github-identity.md)) |
| `nstack board [--dry-run]` | Shows the cycles and their deliverables on GitHub, one way: milestones and issues ([ADR-0008](docs/adr/0008-show-the-plan-as-milestones-and-issues-applied-by-ci.md)); a dry run also previews what a proposed cycle's acceptance would create |
| `nstack dashboard [--out DIR] [--no-open] [--live] [--host ADDRESS]` | Writes one HTML page for the person who decides — what waits for them, the lots, the past cycles, who did what, the decisions and whether they still hold, the nstack version used and what each changed, and the tokens used when Claude Code's files are on this machine — and opens it; `--live` serves it instead, kept up to date until Ctrl-C, to this machine alone unless `--host` says more ([PDR-0034](docs/pdr/0034-the-decider-reads-a-project-s-progress-on-one-local-page.md)) |
| `nstack fitness` | Manifests, boundaries between modules, skills, plan, hygiene — each also runs alone: `manifests`, `boundaries`, `skills`, `plan`, `hygiene` |
| `nstack pr-scope` | One PR = one module, review budget |
| `nstack modules [--changed-since <base> [--with-contract-sides]]` | The project's modules, or those with a file changed since a base; with the second option, also every provider and the declared consumers of a contract version the change touches |
| `nstack compat [module] --base <base>` | A contract version consumed, stable or deprecated changes only with the project's merged comparator |
| `nstack e2e [module]` | Runs the module's end-to-end scenarios, when declared — one run at a time on a machine, unless the module declares it sealed |
| `nstack release [module] [args]` | Makes each module's artefacts into `dist/<module>/`, each after what it assembles; what follows a named module goes to its command |
| `nstack pr-check` | The test sheet, the cycle and the attested checks, read from the pull request description, or, on GitHub, from the verifier's signed comment or review — and the title (`PR_TITLE`, `--title`), which must name the deliverable as a squash leaves it (K3); an approval behind the head (R1) or by Copilot's code review alone (R2) is warned |
| `nstack landed --span <before>..<after>` | What reached this branch outside a pull request, recorded |
| `nstack attest --base <base> --body-file <description>` | The CI's checks run here, on a clean head — on GitHub, the verifier's signed sheet read as CI reads it; the run recorded on the commit, in git (`refs/notes/nstack/checks`), and shown on GitHub as `nstack / local checks`; the module checks a run passed are kept while what they read is unchanged (`--again` runs them); a failed check names its tool's last lines and keeps its whole output under `.git/nstack/attest/`; each step and each module is said as it starts, and a run stopped from outside says where it was and that it wrote no record; `--void <commit> --reason <why>` marks a record known unsound, never kept from again |
| `nstack skills` | Exposes the playbooks as skills for the agents: `.claude/skills/` for Claude Code, `.agents/skills/` for Codex and the open layout, only those the declared agent tools read; committed, so a fresh clone has them |
| `nstack feedback draft\|check\|list\|send\|drop` | Reports a friction with the framework itself upstream: an agent or a person drafts it — versions and doctor's findings added, related upstream issues listed, addresses, home paths, secrets and the project's names refused —, `upstream_feedback` says how it leaves: `auto`, at once, with the drafter's GitHub CLI — an agent's App, as a program sends its own diagnosis; without one, a person at their terminal gets the pre-filled form; what waits, `doctor` says and the person sends after reading it; `ask` (default), a person sends it from their terminal, asked before each, with their GitHub CLI or else the pre-filled form; `off`, nothing |
| `nstack config [<setting> [<value>]] [--session <id>]` | Lists the project's settings — `checks`, `approval`, `hold_days`, `agent_sockets`, the review budget, `lot_size`, `upstream_feedback`, `agents` — each with its value and whether it is the default; a new value is laid on a branch, the files written from it following, for a pull request a human approves |
| `nstack update [--session <id>] [--forge <name>]` | Lays the new version on a branch to review; an agent's session as the commit's `Agent-Session` trailer; `--forge` moves the project to another forge, its own lines kept; refuses before it writes where an agent's sandbox closes what it rewrites; says, in its output and its commit, what the versions crossed change in the project and leave it to do; ends with what this workstation installs before the push, and what the others, the forge and the open sessions do once it is merged |

**Prerequisites**: uv and git. The guardrails really block on a public GitHub repository,
or on a private one under the Team or Pro plan; on a private repository on the Free plan
CI informs without blocking, and `doctor` says the repository *unguarded*
([PDR-0006](docs/pdr/0006-work-where-the-forge-cannot-guard.md)).
Off GitHub (GitLab, Forgejo, Gitea, another forge or none), the checks are attested on the
workstation and every command says what it cannot verify ([PDR-0018](docs/pdr/0018-git-is-required-the-forge-is-the-project-s-choice.md)).

**AI**: NapkinStack embeds none. The team's agent (Claude Code, Codex, Copilot…) reads the
kernel and the playbooks, runs the commands, and CI accepts or refuses its proposals
exactly as it would any other contributor's.

## This repository

```mermaid
flowchart LR
    S["skeleton/<br/>the project skeleton"]:::shipped -->|"copier.yml"| P["A team's project"]:::project
    E["src/napkinstack/<br/>the nstack engine"]:::shipped -.->|"pinned version"| P
    A["PRODUCT.md · docs/governance/<br/>platform/ · this repository's CI"]:::internal

    classDef shipped fill:#1e3a8a,color:#fff
    classDef project fill:#065f46,color:#fff
    classDef internal fill:#374151,color:#fff
```

**Legend** — blue: shipped to projects · green: a generated project, which owns its
skeleton · grey: developing NapkinStack itself, never copied (PDR-0001 R6). Solid line:
generation; dotted: a versioned dependency.

| Path | Role |
|---|---|
| `skeleton/` | What every project receives: kernel, playbooks, handbook and its manual, CI, hooks — and five forms the project writes |
| `copier.yml` | The questions asked at creation, and the files no update touches again (a Copier template, ADR-0001) |
| `src/napkinstack/` | The engine, the `nstack` command |
| `platform/` | The engine module's envelope: manifest, runbook, tests |
| `PRODUCT.md`, `docs/governance/` | The working context for NapkinStack itself |
| `docs/adr/`, `docs/pdr/` | NapkinStack's decisions |

## Developing NapkinStack

```bash
uv sync                               # prerequisite: uv
uv run pre-commit install
uv run nstack fitness                 # this repository's guardrails
uv run bash platform/tests/run.sh     # the oracle: every guardrail proves it can fail
uv run nstack init /tmp/trial --source . --ref HEAD   # a trial project from the working tree
uv run nstack doctor --root /tmp/trial                # workstation and GitHub settings, read-only
```

Contributing: [`CONTRIBUTING.md`](CONTRIBUTING.md), after [`PRODUCT.md`](PRODUCT.md).

Licence: [MIT](LICENSE).
