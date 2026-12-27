# Architecture Decision Records

A structuring **technical or architectural** decision — costly to reverse, or one that
will constrain the decisions after it.

- Form: [the one every project receives](../../skeleton/.nstack/forms/adr.md)
- Naming: `NNNN-verb-phrase-title.md`, e.g. `0001-adopt-postgres.md`
- A replaced decision is **superseded**, never rewritten quietly.

## Mandatory sections

| Section | Check |
|---|---|
| **Prior art** — ≥ 2 named references + the convention identified | Review; to automate |
| **Deviation** — when departing from the convention | Review; to automate |
| **Dated success criterion** — when building something bespoke | Review; to automate |
| **Rule to automate** — which fitness function follows from it | Review |

See `skeleton/.nstack/handbook/06-decisions.md`.

## Index

| No. | Title | Status | Criterion to check on |
|---|---|---|---|
| [0001](./0001-adopt-copier-to-generate-and-update-projects.md) | Adopt Copier to generate and update projects | Accepted | Validated at the prototype (2026-09-15) |
| [0002](./0002-distribute-napkinstack-on-pypi.md) | Distribute NapkinStack on PyPI | Accepted, clarified (two channels), noted (repository renamed) | Validated at the v0.1.0 release (2026-09-15) |
| [0003](./0003-adopt-english-as-the-repository-language.md) | Adopt English as the repository language | Accepted; shrunk to the rule in force (2026-09-24) | Observed at the v0.2.0 to v0.4.0 releases, where the record holds the observation; a project's `init` to confirm — the pilot was set aside on 2026-10-15 |
| [0004](./0004-give-agents-their-own-github-identity.md) | Give agents their own GitHub identity, behind a human approval | Accepted, clarified (who verified; an approval covers what it read; two powers; an agent approves on `approval: agent`; the identity in one command, D196) | The pilot project, before 2026-12-31 — the pilot was set aside on 2026-10-15 |
| [0005](./0005-run-a-project-s-module-checks-in-one-job.md) | Run a project's module checks in one job | Accepted (2026-10-15) | Twenty pull requests of the third project, before 2026-12-31 |
| [0006](./0006-attest-checks-in-git-notes-bound-to-the-commit.md) | Attest checks in git notes, bound to the commit | Accepted (2026-10-20), the how of PDR-0013; built in D129; amended D223 (a check kept on the digest of its inputs) D242 (the records left out) and D296 (the root's Markdown files too) | Twenty pull requests of the third project, before 2027-03-31 |
| [0007](./0007-hold-a-deliverable-on-a-branch-of-its-own.md) | Hold a deliverable on a branch of its own | Accepted (2026-10-21), the how of PDR-0015; built in D137; clarified 2026-11-01 (D193): the record of a delivery | Two contributors on one project, and one bare git remote, before 2027-03-31 |
| [0008](./0008-show-the-plan-as-milestones-and-issues-applied-by-ci.md) | Show the plan as milestones and issues, applied by CI | Accepted (2026-10-21), the how of PDR-0016, after an independent review; clarified D253 (two runs at once) | The third project's next two cycles, before 2027-03-31 |
| [0009](./0009-audit-a-run-s-logs-in-its-evidence-folder.md) | Audit a run's logs in its evidence folder | Accepted (2026-10-21), the how of PDR-0017, after an independent review; clarified 2026-10-24 (#246) | The third project's window and recorder runs, before 2027-03-31 |
| [0010](./0010-name-the-forge-once-and-write-the-method-s-files-where-it-reads-them.md) | Name the forge once, and write the method's files where it reads them | Accepted (2026-10-21), the how of PDR-0018, after an independent review | A project rendered for each forge; a first project off GitHub before 2027-06-30 |
| [0011](./0011-commit-the-skills-generated-from-the-playbooks.md) | Commit the skills generated from the playbooks | Accepted (2026-11-20), built in D252 | 2027-03-31, an agent on a fresh clone loads the skills with no step of its own |
| [0012](./0012-import-an-existing-project-with-git-filter-repo-and-lock-its-equivalence.md) | Import an existing project with git filter-repo, and lock its equivalence | Accepted (2026-12-05), the how of PDR-0027 | 2027-02-28, PDR-0027's two rehearsals imported with no git command by hand, their locks green in CI |
| [0013](./0013-re-run-the-sheet-check-when-a-signed-sheet-is-posted.md) | Re-run the sheet check when a signed sheet is posted | Accepted (2026-12-06), D319; departs from D218 | 2027-03-31, the third project's comment-signed sheets judged with no label and no click |
| [0014](./0014-declare-the-agent-tools-and-write-an-adapter-only-where-one-is-needed.md) | Declare the agent tools, and write an adapter only where one is needed | Accepted (2026-12-07), the how of PDR-0028; built in D341 | 2027-01-31, a rehearsal project answering `claude-code, codex, gemini-cli` with no file written by hand |
| [0015](./0015-adopt-a-root-its-users-consume-in-place-with-no-verb-until-a-second-project-repeats-it.md) | Adopt a root its users consume in place, with no verb until a second project repeats it | Accepted (2026-12-11), the how of PDR-0027's in-place route (#623) | 2027-02-28, the next project adopted in place reaches its context pull request by hand |
