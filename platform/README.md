# platform

The project's internal platform. It exists to **reduce cognitive load**, not to control:
every time a team has to rebuild a mechanism already built elsewhere, that is a platform
failure.

## Contents

The engine's code lives in `src/napkinstack/` and runs through the `nstack` command
(`uv run nstack --help`). This folder holds the module's envelope: manifest, instructions,
runbook, tests and configuration.

| Path | Role |
|---|---|
| `src/napkinstack/cli.py` | The single entry point `nstack`: every command and its help |
| `src/napkinstack/fitness/` | The architecture checks, not bypassable |
| `src/napkinstack/modules.py` | Module and contract creation, and the standard verbs read from a MANIFEST |
| `src/napkinstack/templates/` | A module's template, with no imposed stack, and the contracts module's |
| `src/napkinstack/skills.py` | Generates the agents' skills from the playbooks: `.claude/skills/` and `.agents/skills/` |
| `src/napkinstack/project.py` | Project creation and update, through Copier |
| `src/napkinstack/doctor.py` | Read-only diagnosis of the workstation and the GitHub settings |
| `src/napkinstack/settings.py` | `nstack settings`: the calls that would close each gap, printed; `--apply` makes them, under a person's credential |
| `src/napkinstack/assurance.py` | What each criticality requires: the matrix, as data |
| `src/napkinstack/landed.py` | `nstack landed`: what reached a branch outside a pull request |
| `src/napkinstack/provenance.py` | Which framework judges: published, or not — said on every judging run (PDR-0005) |
| `src/napkinstack/pull_request.py` | The rules read from the pull request description: test sheet, cycle |
| `src/napkinstack/fitness/plan.py` | The discovery, the charter and the cycles |
| `src/napkinstack/fitness/hygiene.py` | What a shared repository must not carry |
| `src/napkinstack/fitness/pr_scope.py` | One pull request, one module; the review budget |
| `src/napkinstack/compat.py` | `nstack compat`: a contract version someone relies on changes only with a proof |
| `src/napkinstack/discovery.py` | `nstack discover`: a discovery started from an idea file, no model called |
| `src/napkinstack/attest.py` | `nstack attest`: the CI's checks run on a workstation, recorded on the commit in git notes; kept, voided, and a failure's output kept |
| `src/napkinstack/hold.py` | `nstack claim`, `unclaim`, `deliver`: who holds a deliverable, on a branch the remote refuses to a second taker |
| `src/napkinstack/agent.py` | `nstack agent`: an agent's own GitHub App, clone and token, none of the person's credentials (PDR-0022) |
| `src/napkinstack/adopt.py` | `nstack adopt`: an existing project adopted, its source read and never written (PDR-0027) |
| `src/napkinstack/config.py` | `nstack config`: the project's settings after `init`, each an answer changed on a branch |
| `src/napkinstack/feedback.py` | `nstack feedback`: a friction with nstack, drafted, checked and sent upstream (PDR-0032) |
| `src/napkinstack/agents.py` | The agent tools a project declares, and the adapter each needs (PDR-0028) |
| `src/napkinstack/purpose.py` | What each command is for: its `--help`, and the handbook's `commands.md` generated from it |
| `src/napkinstack/base_ref.py` | The base a change is measured against |
| `src/napkinstack/owners.py` | Who must approve a change, read from the code owners file as the forge reads it (PDR-0021) |
| `src/napkinstack/evidence.py` | What a module's end-to-end run said: its folder, its output, its level (PDR-0017) |
| `src/napkinstack/board.py` | `nstack board`: the cycles shown as milestones and issues; a dry run previews a proposed cycle |
| `src/napkinstack/status_page/` | `nstack dashboard`: a project's progress on one read-only page (PDR-0034, whose clarification *the rules a change to the page answers to* gives them) |
| `register.py` | `fold`: the register's fragments (`docs/governance/workstreams.d/D<n>.md`) into `workstreams.md`, in the version pull request (D403) |
| `audit_lock.py` | The verdict on `pip-audit`'s report of this repository's lock, in CI |
| `tests/run.sh` | The oracle: every guardrail proves it can fail |
| `tests/test_guardrails.py` | Rules M, B, S, P, H: one failing case per rule (pytest, run by `run.sh`) |
| `tests/test_pull_request.py` | Rules T and K: one failing case per rule |
| `tests/test_compat.py` | Rule V1: one failing case per way to break it |
| `tests/test_provenance.py` | The line naming the framework; `doctor` L1 and L7 on an unpublished one |
| `tests/test_plan.py`, `tests/test_discovery.py` | Rules C: one failing case per rule; `nstack discover` |
| `tests/test_seats.py`, `test_levels.py`, `test_playbooks.py`, `test_identifiers.py` | What the skeleton promises a project: its seats, its levels of rules, its playbooks, no identifier of this repository |
| `tests/test_contracts.py`, `test_modules.py`, `test_project.py`, `test_landed.py`, `test_assurance_contract.py` | One file per command of the same name; the last binds the matrix's three descriptions |

## Fitness functions

| Command | Rules |
|---|---|
| `nstack manifests` | M1-M14: fields, lifecycles, deprecation dates, runbook, envelope, user-facing, what a release assembles, the e2e evidence declared, its quarantined tests |
| `nstack boundaries` | B1-B9: the contracts each module reads against those it declares, references to another module's code, cycles, data access, contracts provided and consumed, another module's release artefacts read without assembling it |
| `nstack pr-scope` | P1-P2: one PR = one module — changed beyond its description, `contracts/` included — review budget |
| `nstack plan` | C1-C8: charter, cycles, deliverables, closures, discovery, and each document due at its moment; C10, a warning: the decisions due at a closure and not yet read; C12: no closure past a quarantine's date; C13, a warning here: a proposed cycle's lots; then the project across its cycles, and who holds each deliverable, said and never failed |
| `nstack pr-check` | T1-T5, K1-K5, A1-A2, C13, and C9, C11, R1-R2, warnings — an approval given before commits other than the base branch's, an approval by Copilot's code review alone: the test sheet, the cycle, who holds the deliverable and the attested checks, read from the pull request description; an accepted charter changed with no decision record, a cycle left `proposed`, warned |
| `nstack compat` | V1: a version consumed, stable or deprecated changes only with the merged `commands.compat`'s proof |
| `nstack hygiene` | H1: no path rooted in one person's home directory, in any tracked file |
| `nstack doctor` | L1-L3, L6-L12 and G1-G22: the workstation — an unpublished framework is a gap, never compliance — and the GitHub settings, read-only |

```bash
uv run nstack fitness                      # manifests + boundaries + skills + plan + hygiene
uv run nstack pr-scope --base origin/main
uv run nstack modules --changed-since origin/main   # the modules with a file changed, as CI lists them
uv run nstack init <folder>                # creates a project (PDR-0001)
uv run nstack update                       # updates a project, on a branch to review
uv run nstack doctor --root <project>      # workstation and GitHub settings, read-only
uv run nstack new-module <name> <owner> <criticality> --root <project>
uv run nstack new-contract <name> --root <project>
uv run nstack settings --root <project>     # the calls that would close the gaps, printed
uv run nstack check [module] --root <project>   # also format, test, bootstrap, e2e, clean, release; run <module>
```

## Skills

```bash
uv run nstack skills           # generates .claude/skills/ and .agents/skills/
uv run nstack skills --check   # S1, S2, S4 blocking in CI; S3 too, on the skills a project commits (D252)
```

| Check | Verifies |
|---|---|
| S1 | Every playbook has an entry in `.nstack/skills.yaml` |
| S2 | Every entry points at an existing playbook, with a non-empty description |
| S3 | The generated skills match the current playbooks. Read in each of `.claude/skills/` and `.agents/skills/` that holds a skill `nstack skills` generates — named after a playbook, or with its banner (D248); committed in a project (D252), so CI reads them. Not applicable where none was generated |
| S4 | Name and description follow the [Agent Skills specification](https://agentskills.io/specification): a name of 1 to 64 characters `a-z0-9` and single hyphens, a description of at most 1024 characters. Also blocks generation |

The `description` is what triggers the skill: it says **what** and **when**, in the third
person, with no behavioural instruction — those live in the body of the playbook. A vague
description produces a skill that never triggers, or one that triggers all the time.

## Calibration

`boundaries.py` detects dependencies **textually**, which is deliberately simple and
therefore imperfect. Two settings at the top of the file:

- `SOURCE_SUFFIXES` — the extensions whose import lines are read; contracts and paths into
  another module are read in every file a module holds
- `IMPORT_HINTS` — what looks like an import line in your language

A relative path is read from the file's folder and from the module's, where the verbs run;
one naming something of the module's own, or a contract a module provides, is no reference to
another module. A false positive is fixed by rewording the line, or by the module's
`code_name` when its code names it otherwise; declaring a contract never licenses another
module's code. A false
negative is fixed by enriching the patterns — and deserves an issue, because it is a
violation that was getting through.

## Adding a fitness function

In order of return, the next ones to write are listed in
`skeleton/.nstack/handbook/07-governance.md` §3. A good fitness function is fast, deterministic,
and **explanatory when it fails**: one that only says "architecture violation" will be
worked around.
