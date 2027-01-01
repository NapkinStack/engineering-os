# Contributing to NapkinStack

This repository develops the framework; it is also its first user. Read
[`PRODUCT.md`](PRODUCT.md) first, §5 in particular.

## You come from a project

Your project runs on NapkinStack and met a defect of the framework: that is the best
contribution there is. Work with the two side by side.

```mermaid
flowchart LR
    D["The defect,<br/>in your project"]:::pr --> T["Here: the test that fails,<br/>then the fix"]:::fw
    T --> J["Your project, judged<br/>by this checkout"]:::pr
    J --> P["A pull request,<br/>from a branch or a fork"]:::fw
    P --> A["A maintainer<br/>approves"]:::human

    classDef pr fill:#065f46,color:#fff
    classDef fw fill:#1e3a8a,color:#fff
    classDef human fill:#374151,color:#fff
```

**Legend** — green: in your project · blue: in this repository · grey: a maintainer.

```bash
uv sync && uv run pre-commit install          # once, in this checkout
uv run bash platform/tests/run.sh             # the oracle, on a committed tree
uv run --project . nstack fitness --root <your-project>   # your project, judged by your fix
```

The oracle skips the status page's browser tests. After a change to the page, run them too:

```bash
uv run --group browser playwright install --only-shell chromium   # once
FONTCONFIG_FILE="$PWD/platform/tests/status_page/one_font.conf" PAGE_BROWSER=chromium \
  uv run --group browser pytest platform/tests/status_page -k browser
```

Some lengths follow the font: `FONTCONFIG_FILE` gives the tests the one CI uses, Liberation Sans, on Linux.

- **One defect, one pull request**, from a fork if you cannot push here. Its description
  follows the template; the output obtained on your project is its best evidence.
- **No link into your assistant's session**, in a file, a commit message or a description: it names
  your account on a public page. The hook refuses it, and CI reads the messages again.
- **A private project stays private.** This repository is public: a pull request, a commit
  and the register describe the defect and never name the project — no name, no domain, no
  content. *"A project with two modules and no contract"* is enough.
- **Nothing of your project enters the framework**: no stack, no business rule, no vocabulary.
- You never approve nor merge here; a maintainer does.

The sections below are the detail.

## A workstream's journey

```mermaid
flowchart LR
    C["Workstream<br/>workstreams.d/D&lt;n&gt;.md"]:::tracking --> P["A plan, when the work<br/>needs one — deleted at the merge"]:::tracking
    P --> T["A failing test<br/>platform/tests/run.sh"]:::code
    T --> I["Implementation<br/>test green"]:::code
    I --> V["Verifications<br/>hooks · fitness · fresh clone"]:::code
    V --> R["Pull request<br/>summary in 5 blocks"]:::review
    R --> CI["CI and a maintainer's<br/>approval"]:::review
    CI --> M["Merge<br/>squash"]:::done

    classDef tracking fill:#374151,color:#fff
    classDef code fill:#1f2937,color:#fff
    classDef review fill:#1e3a8a,color:#fff
    classDef done fill:#065f46,color:#fff
```

**Legend** — light grey: tracking (`docs/governance/`) · dark grey: work on the branch ·
blue: review · green: merged into `main`.

## Trying a change on a real project (PDR-0005)

A defect of the framework is best fixed where it was found. From a checkout of this
repository, judge the project that exposed it — nothing installed, nothing published:

```bash
uv run --project <checkout> nstack fitness --root <project>
uv run --project <checkout> nstack pr-check --root <project> --base origin/main --body-file <description.md>
uv run --project <checkout> nstack init <new-project> --source <checkout> --ref HEAD
```

`--root` and `--source` are how `platform/tests/run.sh` itself judges and creates its
throwaway projects. Every run that judges says, on its first line, that an unpublished
NapkinStack judged it. Attach that output, against the real project, to the pull request
proposing the fix.

While the fix is reviewed, the project may run on it: `nstack update --ref <commit>`
records the commit, CI installs the framework from this repository at that commit —
never a published version in its place — and every run says so; `nstack doctor` never
calls such a project compliant (L1). The squash gives `main` another commit and leaves the
reviewed one on no branch, which `doctor` names: once merged, pin the commit `main` received,
or the first release carrying the fix — `nstack update --ref vX.Y.Z`.

## The rules of the batch

- **One workstream = one pull request**, never two together. In the issue and pull
  request templates, "the module" reads "the workstream".
- **Current before the pull request**: merge `main` into the branch as the last thing before
  opening it, and take the workstream's number then, after the highest of the register and of
  its fragments waiting in `docs/governance/workstreams.d/` — two branches that each took the
  next number on the same morning conflict on that file (D98, D403). A conflict that
  appears while the pull request waits is its author's to settle.
- **Gone once merged**: the branch is deleted at the merge — the forge does it here (G16) —
  and so are the local branch and its worktree (D100).
- **The test first**: every check has a test that proves it fails (P5), seen red before
  the implementation; every failure names the rule, the place and the action (P6).
- **Review budget**: 400 lines and 15 files; beyond that, the `over-budget` label,
  justified in the pull request (mechanical migration, detailed plan, generation).
- **Pull request summary**: `DONE / VERIFIED / ASSUMED / NOT VERIFIED / RISKS`.
- **Merging**: every pull request needs a maintainer's approval (ruleset `main`, ADR-0004).
  Agents work under the `napkinstack-agent` App, never with a maintainer's credentials;
  they merge once the approval and the checks are there.
- **Documentation in the same batch**: a change of command, of status or of decision
  updates every page concerned, diagrams and their legends included.
- **Definition of Done**: [the pull request template](.github/pull_request_template.md).

## Changing what guides an agent

The kernel, a playbook, the handbook, the README's text to paste, a command's output: a sentence
there is worth what it makes an agent do, and its author is the worst judge of that. This is for a
change meant to alter what an agent **does**. An error of fact is corrected where it stands, and
text that describes a behaviour goes with its code (`PRODUCT.md` §5), with none of this.

```mermaid
flowchart LR
    N["1 · The failure seen,<br/>with its trace"]:::think --> F["2 · What exists, what others<br/>measured, one page of decisions"]:::think
    F --> C["3 · Challenged by someone<br/>who did not write it"]:::other
    C --> Q{"Text every session loads,<br/>or an effect claimed?"}:::think
    Q -- no --> W["The change, saying<br/>that no run measured it"]:::done
    Q -- yes --> R["4 · Rules fixed, baseline,<br/>then the same runs after"]:::run
    R --> K["5 · Kept or set aside,<br/>figures recorded"]:::done

    classDef think fill:#374151,color:#fff
    classDef other fill:#1e3a8a,color:#fff
    classDef run fill:#1f2937,color:#fff
    classDef done fill:#065f46,color:#fff
```

**Legend** — light grey: the author's reasoning · blue: another person or agent · dark grey:
runs of an agent, which cost money · green: the outcome.

1. **The failure.** What an agent did, on which task, with the trace that shows it. A gap
   found by reading has no trace: the pull request says so, and claims no effect.
2. **The frame**, one page, a plan like any other (`docs/governance/plans/`, deleted at the merge):
   - who already says it, and why it was written: the register's row, `git log -S '<the sentence>'`;
     nothing is removed before its reason is understood;
   - what was measured elsewhere, each source opened, the evidence against included;
   - each decision, its reason, and what would change it; the questions that are a maintainer's.
3. **The challenge.** Someone else forms their own view of the failure before reading the frame,
   then reads it.
4. **The runs**, when the change adds, rewords or removes text every session loads, or when the
   pull request claims an effect. Written down before the first run: what is measured, on the final
   state of the project; how many runs with and without the change; when to stop, what is kept,
   what is dropped; the cost cap, a maintainer's to accept. The situations that decide are written
   by someone else and never read by the author. The version without the change runs first: when it
   already succeeds, the change is not needed.
5. **The record.** The register's row gives the figures, the model, the cost, and what the runs do
   not show. What was set aside has no pull request: the row of what was kept from the same runs
   names it or, when nothing was kept, the issue does. Without runs, it says so: *no run has
   measured what this changes*.

What the first use taught (D450 to D452, D458 to D460, about two dollars of runs):

- Three runs of a situation can reveal a harm; they prove neither a gain nor its absence. Ten
  against ten show only a large effect; a smaller one is *not shown*, which is not *no effect*.
- *The agent opened the page* is not a success: measure what it left behind. In 28 runs, eleven of
  the thirteen playbooks were never opened, and some of their gestures were made all the same.
- One change per measured version. The version measured held three, of which one was kept: its
  own share is likely, not proven.
- A result holds for the model that ran: look for a harm on a larger one too.

## Adding a forge

The method works off GitHub. The hold, the attested record, the plan and the fitness functions
live in git, and the method's files are written where each forge reads them (ADR-0010). Only the
items below need GitHub. A forge gets its adapter when a project names that forge, one workstream
per adapter, tested on the forge's real instance (PDR-0018 §5). The forge's name is already an
answer, read by `project.forge`, so an adapter needs no new question. Where to show something is
decided by `hold._forge`, which the hold, the attested record and the plan all call.

| What | On GitHub today | Off GitHub today |
|---|---|---|
| A hold shown where people look | `hold._show`: a draft pull request, or a comment on the open pull requests | `hold.unshown` says it is not shown; `nstack plan` shows the hold |
| An attested record's status | `attest._show` | Said *not shown* |
| The pull requests and issues on the status page | `status_page/sources/forge.py` | Said *not read* |
| The plan as milestones and issues | `board.desired` computes what to show, without the forge; `board._apply` makes it | `board.run` says *not shown* |
| The checks the forge's CI runs | The workflows in `skeleton/.github/`, made of the jobs in `attest.CHECKS` | `checks: attested`: the record is the only judge |
| The protections, read and applied | `doctor.run` (the G lines), `settings.plan` then `settings._apply` | Said *not read*, and the project *unguarded* |
| Commits that reached the default branch outside a pull request | `landed.run`, which gets its forge from `landed.from_environment` | Said not to run |
| The verifier compared with the change's authors as people | `pull_request.traces` | Compared with agent sessions only, and said |
| An agent's own identity | `agent.add`: a GitHub App | `nstack agent add` refuses |

Each adapter keeps two halves apart, as `board` does. What to show is computed once, without the
forge, and only the calls belong to the forge. Write no common forge class until a second forge
has its adapter: that second adapter shows what the two have in common.

## Publishing a version

```mermaid
flowchart LR
    V["Version PR<br/>uv version --bump"]:::human --> T["Tag vX.Y.Z on main<br/>a maintainer's consent"]:::human
    T --> C["Build<br/>tag = version, otherwise stop"]:::ci
    C --> A{"Approval<br/>pypi environment"}:::human
    A --> P["PyPI<br/>Trusted Publishing, attestation"]:::pypi

    classDef human fill:#065f46,color:#fff
    classDef ci fill:#1f2937,color:#fff
    classDef pypi fill:#1e3a8a,color:#fff
```

**Legend** — green: a maintainer's action · grey: `.github/workflows/release.yml` ·
blue: PyPI. Decision: [ADR-0002](docs/adr/0002-distribute-napkinstack-on-pypi.md).

1. Bump the version in a pull request: `uv version --bump patch` (or `minor`), and write its
   `## vX.Y.Z` section in `CHANGELOG.md` — engine and project apart, with a **Migration**
   paragraph when taking it costs more than reading it; `release.yml` refuses to publish a
   version whose section is missing. `nstack update` prints *In your project* and *Migration* in
   every project that crosses the version, and commits them there: about a hundred words, each line
   something the project sees or does. In the same pull request, the front page's status line
   and its two install lines name the new version: `README.md` is the registry's page, frozen
   at the tag, and the oracle refuses another version there. The register's fragments are
   folded in the same pull request: `uv run python platform/register.py fold` moves each
   `docs/governance/workstreams.d/D<n>.md` into `docs/governance/workstreams.md` (D403). A
   maintainer approves it, then it merges.
2. With a maintainer's explicit consent, the agent tags the merged commit —
   `git tag -a vX.Y.Z -m "NapkinStack vX.Y.Z" <commit>` — and pushes it under its App.
3. Approve the deployment in GitHub Actions ("Review deployments").

No secret is stored: GitHub proves its identity to PyPI at every publication. A published
version is never replaced; a mistake is fixed by the next version, and a faulty version is
yanked on PyPI.

A skeleton file renamed between two versions comes back, under its new name, in every
project that had deleted it: `nstack update` sees a new file. Rename only when the gain is
worth that cost, and say so in the version pull request.

Leak barriers and exceptions (`cross-module`, `over-budget`): the same as in the projects,
described in [`skeleton/CONTRIBUTING.md.jinja`](skeleton/CONTRIBUTING.md.jinja).
