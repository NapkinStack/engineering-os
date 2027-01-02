# Product Decision Records

An important **product** decision: a user goal, an expected behaviour, a trade-off, a
structuring business rule, a UX or business decision.

The PDR describes **what the product must do and why**, never its implementation.

- Form: [the one every project receives](../../skeleton/.nstack/forms/pdr.md)
- Naming: `NNNN-user-oriented-title.md`

## Mandatory sections

| Section | Why |
|---|---|
| **Prior art** — ≥ 2 references | On an interface, a convention's value comes from the user already knowing it |
| **Dated success criterion** | Makes the decision falsifiable, and therefore useful |
| **Removal condition** | Without it, a feature is permanent by default, even unused |

> The **FDR** format does not exist in this OS. For genuinely complex features, the
> *Detailed functional design* section of the PDR is enough
> (`skeleton/.nstack/handbook/06-decisions.md` §4).

## Index

| No. | Title | Status | Criterion to check on |
|---|---|---|---|
| [0001](./0001-create-a-project-and-receive-updates.md) | Create a project and receive NapkinStack's updates | Accepted, clarified (private repositories) | 2026-12-31 |
| [0002](./0002-frame-and-bound-a-project.md) | Frame and bound a project | Accepted, clarified (delivery work; the criterion is effective work; what a session reads of the cycle; no wait for approval before writing, by PDR-0022), extended (discovery) | 2026-12-31, in the pilot project |
| [0003](./0003-approve-a-change-on-evidence-of-its-behaviour.md) | Approve a change on evidence of its behaviour | Accepted, clarified (what changes a module; escaped defects replace the measurement); measured on the pilot 2026-09-24 | 2026-12-31, in the pilot project |
| [0004](./0004-ask-the-right-question-to-the-right-person.md) | Ask the right question, to the right person, at the right moment | Accepted (2026-09-18), direction only; its criterion met on M9's log; built in part by M11c, its stage axis by M11j | 2026-10-31, on M9's log |
| [0005](./0005-work-on-the-framework-while-using-it.md) | Work on the framework while using it, and never be judged in silence | Accepted (2026-09-18), implemented in v0.4.0, clarified (a pin taken during review) | 2027-03-31 |
| [0006](./0006-work-where-the-forge-cannot-guard.md) | Work on a repository the forge cannot guard | Accepted (2026-09-20), implemented in v0.5.0, clarified (a record with no gap) | 2027-03-31, on a probe repository and the pilot |
| [0007](./0007-frame-a-project-when-framing-buys-something.md) | Frame a project when framing buys something | **Accepted (2026-09-22)**, clarified 2026-09-24 (a bound on the work, and criticality); built in v0.7.0 | 2027-03-31, on a probe repository and the pilot |
| [0008](./0008-configure-the-repository-in-one-gesture.md) | Configure the repository in one gesture, without handing over the keys | **Accepted (2026-09-22)**; clarified 2026-11-19 (D244): the person's `gh` login, the plan confirmed at the keyboard; the print mode in v0.7.0; clarified 2026-10-24 (D150): the forge allows no credential that administers and cannot commit — the apply mode built run by the person, never delegated (D151) | 2027-03-31, on two repositories and the forge's audit log |
| [0009](./0009-say-why-a-change-may-merge.md) | Say why a change may merge, and what that does not prove | Proposed (2026-09-20), planned for M13 | 2027-06-30, on twenty of the pilot's pull requests |
| [0010](./0010-the-framework-imposes-the-form.md) | The framework imposes the form, the project writes the content | **Accepted (2026-09-22)**, from the pilot's findings; built in v0.7.0; a fifth rule of the standard (2026-10-15) | 2027-03-31, on the pilot and one other project |
| [0011](./0011-ceremony-follows-consequence.md) | Ceremony follows consequence | **Accepted (2026-09-24)**; five of its six acceptance criteria built in v0.7.0, the sixth with M13 | 2027-03-31, on the pilot |
| [0012](./0012-a-project-s-tree-is-the-project-s.md) | A project's tree is the project's | **Accepted (2026-10-12)**, the handbook kept in the project. Built in v0.7.0: one folder for the framework's files, the contracts module created by the first contract; clarified (one register of decisions) | 2027-03-31, on a project created after it |
| [0013](./0013-checks-run-where-the-team-works.md) | Checks run where the team works; the forge is an operator | **Accepted (2026-10-20)**, from #189; the how in ADR-0006 | 2027-03-31, on the third project and one project with no forge CI |
| [0014](./0014-a-human-finds-what-the-words-mean-where-they-read-them.md) | A human finds what the words mean, where they read them | **Accepted (2026-10-20)**, from #191; built in D131 | 2027-03-31, two people new to nstack on a downstream project |
| [0015](./0015-a-contributor-sees-who-holds-a-deliverable.md) | A contributor sees who holds a deliverable | **Accepted (2026-10-21)**, from #212; the how in ADR-0007 | 2027-03-31, the third project with a second contributor, and one project off GitHub |
| [0016](./0016-a-cycle-s-progress-is-shown-where-the-decider-looks.md) | A cycle's progress is shown where the decider looks, and kept nowhere else | **Accepted (2026-10-21)**, from #220; the how in ADR-0008 | 2027-03-31, the decider follows two cycles of the third project from the forge alone |
| [0017](./0017-a-change-s-runs-show-what-their-logs-said.md) | A change's runs show what their logs said | **Accepted (2026-10-21)**, from #224; the how in ADR-0009; clarified 2026-10-24 (#245, #246) | 2027-03-31, the third project's end-to-end runs |
| [0018](./0018-git-is-required-the-forge-is-the-project-s-choice.md) | Git is required; the forge is the project's choice | **Accepted (2026-10-21)**, from #223; the how in ADR-0010 | 2027-06-30, a first project off GitHub |
| [0019](./0019-the-project-s-success-is-recorded-where-a-cycle-closes.md) | The project's success is recorded where a cycle closes | **Accepted (2026-10-25)**, the second step of D155's view of the project; built as D159 | 2027-03-31, two closures of the third project |
| [0020](./0020-a-closure-reads-the-decisions-whose-criterion-is-due.md) | A closure reads the decisions whose criterion is due | **Accepted (2026-10-26)**, from #279; built as D168; §1 and §6 amended by PDR-0023 (a due date is written in bold) | 2027-03-31, two closures of the third project |
| [0021](./0021-an-agent-may-approve-another-s-change.md) | An agent may approve another's change, where the project says so | **Accepted (2026-10-28)**, as proposed; built as D175; clarified 2026-10-29 (D181): the identity's independence, not the person's | 2027-04-30, 40 pull requests of the third project approved by another contributor's agent |
| [0022](./0022-agents-deliver-alone-a-person-is-asked-only-where-it-matters.md) | Agents deliver alone; a person is asked only where it matters | **Accepted (2026-11-01)**; built as D193, D194 and D196 | 2027-03-31, the third project and one new project |
| [0023](./0023-a-criterion-s-due-date-is-the-one-written-in-bold.md) | A criterion's due date is the one written in bold | **Accepted (2026-11-13)**, option B chosen by the decider; amends PDR-0020 §1 and §6; built as D211 | 2027-03-31, the project that met it and one other |
| [0024](./0024-a-task-runs-on-the-model-its-kind-needs.md) | A task runs on the model its kind needs | **Rejected (2027-01-02)**, D479: no measurement on record by its date, nothing built | None: reopened by a project that brings a measured reading cost |
| [0025](./0025-a-project-says-who-contributes.md) | A project says who contributes: its members, or anyone through a fork | **Proposed (2026-11-25)**, D292; measured on a test project with an outside AI contributor (#542, #543) | 2026-12-31, the same rehearsal, run again |
| [0026](./0026-the-verifier-signs-the-sheet-in-a-record-of-their-own.md) | The verifier signs the sheet in a record of their own | **Accepted (2026-11-28)**, on the decider's word, from #562; built as D305 | 2027-01-31, the project that met it |
| [0027](./0027-an-existing-project-is-adopted-not-rebuilt.md) | An existing project is adopted, not rebuilt | **Accepted (2026-12-05)**, on the decider's word, from #601 | 2027-02-28, two adopted projects |
| [0028](./0028-a-project-s-agents-read-its-instructions-from-one-file.md) | A project's agents read its instructions from one file, whichever tool they run in | **Accepted (2026-12-07)**, on the decider's word, from #655 | 2027-01-31, a rehearsal project with three tools |
| [0029](./0029-many-pull-requests-on-one-slow-module-land-in-order.md) | Many pull requests on one slow module: verify once at the merge head, in order, in batches when it pays | **Accepted (2026-12-08)**, on the decider's word, D348, from #627; a past-due quarantine blocks the cycle's closure (amended); stages 4 to 7 not built (amended 2026-12-25, D426) | 2027-03-31, the project that measured it |
| [0030](./0030-the-forge-gates-only-on-what-a-listed-party-reports.md) | The forge gates only on what a party the project lists reports; a record is evidence, never authentication | **Accepted (2026-12-08)**, on the decider's word, D349; stage 0 measures first | 2027-03-31, a project where two identities attest |
| [0031](./0031-a-project-s-tools-are-reviewed-against-its-needs.md) | A project's tools are reviewed against its needs: the product's at discovery, the agents' against a measured cost | **Accepted (2026-12-08)**, on the decider's word, D350, from #675 | 2027-03-31, the next two projects through discovery or adoption |
| [0032](./0032-a-project-reports-a-friction-with-nstack-sent-at-once-or-by-its-person.md) | A project reports a friction with nstack, sent at once or by its person | Accepted (2026-12-11), from #723, D379 | 2027-01-31, two real projects, private, file through it |
| [0033](./0033-a-lot-delivers-several-deliverables-of-one-module-in-one-review.md) | A lot delivers several deliverables of one module in one review | Accepted (2026-12-12), D390, from #755; option A as a trial after an audit, B dropped; Decision 2 amended D393 (on record warned; no module alone); amended D429: the trial ended by the decider, lots kept; amended D437: the lots planned in the cycle, C13 | 2027-01-24, defects at 30 days |
| [0034](./0034-the-decider-reads-a-project-s-progress-on-one-local-page.md) | The decider reads a project's progress on one local page, written by a command of nstack | Accepted (2026-12-31), D442; comes back on D397 and D412 | 2027-02-28, one day on one real project |
