# The rules a check names

Every refusal starts with a code between brackets — `FAIL [K1]`. This page says what each code
refuses and where its reason is written. It defines nothing: the reasons are in the pages it
points at, and the checks are the engine's. A command's own name between brackets —
`FAIL [deliver]`, `FAIL [agent]` — is that command refusing what it was asked: its message says
why, and the action. `[hold]` is `nstack claim`, `nstack unclaim` and `nstack plan --prune` (`project.md`, *Who holds a
deliverable*); `[nstack]` the engine's install and the pre-push hook (`INSTALL.md`; an agent's
identity: *The agent commits as the App*); `[labels]` the labels the pull request check reads.

```mermaid
flowchart LR
    W["Workstation<br/>and forge settings"]:::place --> L["L · G"]:::rule
    C["Every commit<br/>and every CI run"]:::place --> F["M · B · S · C · H"]:::rule
    P["A pull request"]:::place --> R["P · T · K · V · A · R · C1 · C9 · C11 · C13"]:::rule
    D["The default branch"]:::place --> X["W"]:::rule

    classDef place fill:#374151,color:#fff
    classDef rule fill:#1e3a8a,color:#fff
```

**Legend** — grey: where a check runs · blue: the families of rules judged there. A letter is
a family, a number a rule; a retired rule's number is never reused.

## M — a module's manifest

Run by `nstack manifests`, and `nstack fitness` with the others.

| Code | Refuses | Why |
|---|---|---|
| `M1` | A module without its manifest | `02-modules.md` §5 |
| `M2` | A required field missing, or the responsibility still holding its template's words (a `<placeholder>` outside code in backticks, an opening TODO) | `02-modules.md` §5 |
| `M3` | An unknown lifecycle or criticality value | `02-modules.md` §6 |
| `M4` | *(warning)* A responsibility that takes two sentences, or joins two capabilities | `02-modules.md` §3 |
| `M5` | A deprecated module with no removal date, or past it | `02-modules.md` §6 |
| `M6` | A deprecated contract with no removal date, or past it | `03-contracts.md` §4 |
| `M7` | A module holding code and declaring no `check` and `test` | `09-platform.md` §2 |
| `M8` | A module of criticality high or critical without a runbook | `05-workflow.md` §7 |
| `M9` | A module missing `AGENTS.md`, `README.md`, or `tests/` unless it is a prototype | `02-modules.md` §4 |
| `M10` | A module that does not say whether a user sees it | `05-workflow.md` §7 |
| `M11` | `assembles` naming no module of the project, the module itself, or releases that wait for each other | `09-platform.md` §2 |
| `M12` | An `evidence` declaration that checks nothing: an unknown key; a pattern that is not text, does not compile or matches an empty line; no level or no scenario; `levels` without a group named `level`; a `sealed` that is not true or false | `.nstack/playbooks/tests.md` §1 |
| `M13` | On `approval: agent`, a path a human must approve — a module neither `prototype` nor `standard`, the project's rules, its records, its answers — that the code owners file ends on no owner, or a default owner | `07-governance.md` §7 |
| `M14` | A quarantined test (`evidence.quarantined`) without its `test`, `issue`, `owner` or `until`, or with an `until` more than 30 days after the commit that sets it, or before it (when git knows that day: not in an archive or past a shallow clone's cut, where the month counts from today); *(warning)* an entry past its `until`, with its owner | `.nstack/playbooks/tests.md` §5 |

## B — the boundaries between modules

Run by `nstack boundaries`, and `nstack fitness` with the others.

| Code | Refuses | Why |
|---|---|---|
| `B1` | A contract read without being declared | `03-contracts.md` §1 |
| `B2` | A reference to another module's code | `02-modules.md` §8 |
| `B3` | A circular dependency between modules | `02-modules.md` §8 |
| `B4` | *(warning)* A contract declared consumed and never read | `02-modules.md` §5 |
| `B5` | Direct access to another module's data | `08-quality.md` §8 |
| `B6` | A consumed contract nobody provides in that version | `03-contracts.md` §4, §6 |
| `B7` | A provided contract whose document does not exist | `03-contracts.md` §2 |
| `B8` | *(warning)* A contract consumed from a deprecated module | `02-modules.md` §6 |
| `B9` | Another module's release artefacts read without assembling it | `09-platform.md` §2 |

## S — the playbooks and their skills

Run by `nstack skills --check`, and `nstack fitness` with the others.

| Code | Refuses | Why |
|---|---|---|
| `S1` | A playbook with no entry in the skills configuration | `INSTALL.md`, "Agent skills" |
| `S2` | An entry pointing at a playbook that does not exist, or with no description | `INSTALL.md`, "Agent skills" |
| `S3` | Generated skills that no longer match their playbooks | `INSTALL.md`, "Agent skills" |
| `S4` | A skill whose name or description breaks the skills specification | `INSTALL.md`, "Agent skills" |

## C — the discovery, the charter and the cycles

Run by `nstack plan` and `nstack fitness`; `C1`, `C9`, `C11` and `C13` on a pull request by `nstack pr-check`.

| Code | Refuses | Why |
|---|---|---|
| `C1` | A framing document whose front matter cannot be read | `.nstack/handbook/project.md` |
| `C2` | A charter with an unknown status, no single decider or no success criterion | `.nstack/handbook/project.md` |
| `C3` | A cycle with no goal, or one still holding the template's words, a status it does not know, no appetite or two, an end that is not its start plus its appetite, or an `accepted_on` that is not a date | `.nstack/handbook/project.md` |
| `C4` | A deliverable with no id, title or state — or ready, in progress or accepted without acceptance criteria; `issues` other than a list of references such as `"#40"`; `after` naming no deliverable of the cycle, or running in a loop | `05-workflow.md` §6; `.nstack/handbook/project.md`, *What CI checks* |
| `C5` | Two accepted cycles, or an accepted cycle under a charter that is not | `.nstack/handbook/project.md` |
| `C6` | A closed or stopped cycle with no outcome or no end date; a success criterion recorded outside a closure, twice in one, outside the charter's filled criteria, in an unknown state, or observed with no day | `.nstack/handbook/project.md` |
| `C7` | A discovery decided with no decider or date, or a go with no challenger, or one still holding the template's words — or a charter accepted over a discovery not decided go — or an adoption's go leaving an assumption unsettled | `.nstack/handbook/project.md`, `.nstack/playbooks/adoption.md` |
| `C8` | A document left as its form once its moment has come: the front page's sentence at a go, the whole front page at an accepted charter, the module map once a module holds code | `06-decisions.md` §10 |
| `C9` | *(warning)* An accepted charter changed by a pull request that carries no decision record | `06-decisions.md` §4 |
| `C10` | *(warning)* An accepted decision record due at a closure — its criterion names the cycle, or a date in bold, `**YYYY-MM-DD**`, its end reached — with no reading line; a criterion with neither, holding a plain date its end reached, is told to bold its due date; the paragraph saying what is done if it is not met is not read | `06-decisions.md` §5 |
| `C11` | *(warning)* In a framed project, a pull request that changes a cycle and leaves it `proposed` with no `accepted_on`: its approval does not accept it | `.nstack/playbooks/framing.md` §3 |
| `C12` | A cycle closed after the `until` of a quarantine still in a manifest: the closure waits until the entry is renewed or removed | `.nstack/playbooks/tests.md` §5 |
| `C13` | A pull request that gives a cycle the decider's word — `status: accepted`, or `accepted_on` — with `lots:` absent or not conformant: a deliverable with a module in no lot or in two, a lot across modules or over `lot_size` (read at the base), a lot of one with no `alone`, a loop across the lots' order and the deliverables'; then, a pull request that changes the cycle and breaks them. A cycle accepted before without them, or closed, is not judged; the `out-of-cycle` label does not lift it. *(warning)* `nstack plan`, on a proposed cycle | `.nstack/playbooks/framing.md` §2 |
| `C14` | *(warning)* A module holds code while the project has no discovery, no charter, no cycle and no adoption: nothing says who the code is for, nor what would show that it works. Unframed stays a stage: nothing is refused | `.nstack/playbooks/discovery.md`; `.nstack/handbook/project.md`, *Framed, or unframed* |

## H — hygiene

Run by `nstack hygiene`, and `nstack fitness` with the others.

| Code | Refuses | Why |
|---|---|---|
| `H1` | A path rooted in one person's home directory, in any tracked file but container and workflow files | `07-governance.md` §3 |
| `H2` | At a push in an agent's session, a commit of the agent's own the remote lacks that names no `Agent-Session`, a merge included | `07-governance.md` §3 |
| `H3` | *(warning)* At a push, a branch that records an older NapkinStack version than the remote's default branch | `07-governance.md` §3 |

## P — the scope of a pull request

Run by `nstack pr-scope`.

| Code | Refuses | Why |
|---|---|---|
| `P1` | A pull request that changes two modules | `02-modules.md` §7 |
| `P2` | *(warning)* A pull request beyond the review budget | `05-workflow.md` §4 |

## T — the test sheet

Run by `nstack pr-check`, which `nstack attest` runs too.

| Code | Refuses | Why |
|---|---|---|
| `T1` | A change that owes a test sheet and carries none — a dependency bot's update owes none below `critical` —, or whose description lists a scenario the verifier's signed sheet (a comment or a review of their own) does not hold in the same words | `05-workflow.md` §7, *The test sheet* |
| `T2` | A sheet with no verifier, a verifier who is an author, a person named verifier with no hand on the pull request — no signed sheet, no edit of its description, no review, no comment —, a row left empty, or a row with more cells than its header; in a lot, a row naming none of its deliverables (`D<n> — Given …` or a `Deliverable` column) or another, or a deliverable with no row. A sheet written and not yet run — every result empty, no signed sheet — is no fault: it waits (`WAITING [T2]`, exit 3, pending on GitHub), and an attested record whose sheet only waits is no A2 fault | `05-workflow.md` §7, *The test sheet* |
| `T3` | A scenario passed with no evidence, or no commit it was verified on | `05-workflow.md` §7, *The test sheet* |
| `T4` | Evidence older than the head commit | `05-workflow.md` §7, *The test sheet* |
| `T5` | A scenario failed, or left not verified with no `human only — <reason>` | `05-workflow.md` §7, *The test sheet* |

## A — checks attested on a workstation

Run by `nstack pr-check`, from the records `nstack attest` writes.

Where the project's answer `checks` is `attested` (`.copier-answers.yml`), the checks of a
pull request run on a workstation through `nstack attest`, which records the run on the commit
in git; elsewhere a record is shown, and the forge's CI judges.

| Code | Refuses | Why |
|---|---|---|
| `A1` | In a project whose checks are attested, a head commit with no record — read from the remote's notes, in CI too | `07-governance.md` §7 |
| `A2` | A record of the head that misses a check the CI runs, or holds a failed one — a sheet that only waits for its verifier is none | `07-governance.md` §7 |

## R — the approvals a pull request carries

Run by `nstack pr-check`.

On GitHub, read from the pull request by `nstack pr-check` on the forge's run. Where the forge
dismisses stale approvals on push, R1 never has one to say; R2 reads any repository.

| Code | Refuses | Why |
|---|---|---|
| `R1` | *(warning)* An approval given on an earlier commit than the head, when commits other than the base branch's followed it — a merge that carries content of its own included —: the approver has not read them. A review starts no run, so it is said, as an annotation on the check, never failed. Unread, it is said | `07-governance.md` §7 |
| `R2` | *(warning)* Every approval is Copilot's code review: GitHub counts it toward the required approvals where the repository allows it — a setting its API does not show —, yet it ran no test sheet and names no session. Said, never failed | `07-governance.md` §7 |

## K — the cycle a change belongs to

Run by `nstack pr-check`.

These rules bound work inside a cycle. A project with no accepted charter is **unframed**:
it has no cycle, K1 to K3 and K5 say nothing there, and every other rule applies.
A dependency bot's update (`05-workflow.md` §7) is no delivery work: K1 to K5 say nothing there.

| Code | Refuses | Why |
|---|---|---|
| `K1` | In a framed project, delivery work with no accepted cycle | `.nstack/handbook/project.md`, *What CI checks* |
| `K2` | Delivery work from the cycle's end date — its first day over: the circuit breaker | `.nstack/handbook/project.md`, *What CI checks* |
| `K3` | Delivery work that names no ready or in-progress deliverable — every `Deliverable:` line judged; a lot of more than `lot_size` deliverables (read at the base), or of more than one module —; or whose title — and, on GitHub, its one commit's subject when it has one — would not name each deliverable once squashed on the default branch: `D<n> — …` or `… (D<n>)`, a lot `… (D<n>, D<m>)`, and names none without its `Deliverable:` line (given as `PR_TITLE` or `--title`; with none, not checked); a deliverable of no module goes on its own; a deliverable already on record is warned of, never refused; an unreadable `lot_size` is said and read as the default; a `Deliverables: D1, D2` line is not read, and is named — in the failure when no `Deliverable:` line is, else as a warning | `.nstack/handbook/project.md`, *What CI checks* |
| `K4` | The out-of-cycle label with no justification | `.nstack/handbook/project.md`, *What CI checks* |
| `K5` | Delivery work for a deliverable — any of a lot's — someone else holds — from none of the hold's sessions (a merge counts), nor its person's account | `.nstack/handbook/project.md`, *Who holds a deliverable* |

## V — a contract version someone relies on

Run by `nstack compat`; `nstack manifests` warns of it early.

| Code | Refuses | Why |
|---|---|---|
| `V1` | A frozen contract version changed without the compatibility proof — and, as a *(warning)*, contracts consumed while the contracts module declares no comparator | `03-contracts.md` §4 |

## W — what reached the default branch

Run by `nstack landed`, after a push to the default branch.

| Code | Records, never refuses | Why |
|---|---|---|
| `W1` | A commit that arrived outside a pull request — read from the last commit the record recorded, so that a run that never started is caught up; a merge whose link to its pull request the forge lost is read from the pull request its subject names, when that one merged it | `07-governance.md` §7 |

## L — the workstation

Run by `nstack doctor`.

| Code | Reports as a gap | Why |
|---|---|---|
| `L1` | An engine that is not the project's version, or is not a published one — and a pinned commit the framework's default branch no longer holds | `INSTALL.md` |
| `L2` | git or the hook runner missing | `INSTALL.md` |
| `L3` | Hooks not installed in this clone | `INSTALL.md` |
| `L6` | Code owners that do not start with a default owner — on `approval: agent`, that name no human for the project's rules and each module neither `prototype` nor `standard` — and, where no forge reads the file, said | `07-governance.md` §7 |
| `L7` | A project created from a path on one machine | `INSTALL.md` |
| `L8` | Off GitHub, `checks: forge`: no CI is shipped there, so nothing would run the checks | `INSTALL.md` |
| `L9` | A `forge` answer the project's files were not written for — changed by hand; `nstack update --forge` changes it. A remote on another known forge is said, never a gap | `INSTALL.md` |
| `L10` | On GitHub, a line of the code owners file naming an owner GitHub does not know — an organisation by its bare name, a deleted user, a team without access — read from GitHub's own validation of the default branch's file. Unread, it is said, never counted | `07-governance.md` §7 |
| `L11` | An agent tool's way in that does not lead to `AGENTS.md`: the adapter of a declared tool that needs one — `.gemini/settings.json` for `gemini-cli`, `.aider.conf.yml` for `aider` — missing or not naming it; a `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` at the root or in a module without an `@AGENTS.md` line, whatever the `agents` answer. An `agents` answer written as no comma-separated list — `null`, a YAML list — is a gap, the engine reading it as no tool declared. An unknown tool, or an adapter left for a tool no longer declared, is said, never a gap | `04-ai-context.md` §3 |
| `L12` | Never a gap: a report to nstack's maintainers still waiting to be sent is said, with the command that sends it after the person reads and confirms it | `INSTALL.md` |

## G — the forge's settings

Run by `nstack doctor`, read-only; `nstack settings` prints the calls that close a gap; `nstack pr-check` warns of some.

The lines of GitHub's checklist (`INSTALL.md`, on GitHub). Read on
GitHub only: off it, `doctor` lists what the forge should refuse, reads none of it, and says the
repository *unguarded*; `W1` does not run.

| Code | Reports as a gap | Why |
|---|---|---|
| `G1` | A direct push to the default branch is possible | `07-governance.md` §7 |
| `G2` | No approving review is required | `07-governance.md` §7 |
| `G3` | No code owner review is required | `07-governance.md` §7 |
| `G4` | A check of the list is not required, or required from another source than GitHub Actions | `07-governance.md` §7 |
| `G5` | No secret scanning, or no push protection | `08-quality.md` §6 |
| `G6` | No private vulnerability reporting, on a public repository | `SECURITY.md` |
| `G7` | Actions allowed beyond the list | `07-governance.md` §7 |
| `G8` | Actions not pinned to a commit | `07-governance.md` §7 |
| `G9` | A workflow runs for an outside contributor without approval, on a public repository | `07-governance.md` §7 |
| `G10` | A workflow token that writes, or that approves pull requests | `07-governance.md` §7 |
| `G11` | A label missing: one of the three exceptions, `verified`, or one a shipped issue template puts on an issue | `10-measurement.md` §3 |
| `G12` | Somebody on the bypass list | `07-governance.md` §7 |
| `G13` | An approval that survives a new commit | `07-governance.md` §7 |
| `G14` | Auto-merge not available | `07-governance.md` §7 |
| `G15` | A merge method other than squash | `07-governance.md` §7 |
| `G16` | Merged branches kept | `07-governance.md` §7 |
| `G17` | The main branch can be deleted | `07-governance.md` §7 |
| `G18` | The main branch's history can be rewritten by a force push | `07-governance.md` §7 |
| `G19` | A default branch other than `main`, which no workflow watches | `07-governance.md` §7 |
| `G20` | A hold of a deliverable that can be force-pushed or deleted: the one way past its refusal | `project.md`, *Who holds a deliverable* |
| `G21` | Where another agent approves, the one who pushed last approving what they pushed | `07-governance.md` §7 |
| `G22` | A branch merged without being up to date with main: two changes green apart, red together — or a merge queue whose entries the required checks' workflows never run on, or that waits on `nstack / local checks`, which nothing posts on an entry | `07-governance.md` §7 |
