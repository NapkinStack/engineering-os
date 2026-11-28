# PDR-0026 — The verifier signs the sheet in a record of their own

- **Status**: Accepted (2026-11-28, on the decider's word), from #562; built as D305
- **Date**: 2026-11-28
- **Decision makers**: NapkinStack maintainers (`@NapkinStack/maintainers`)
- **Modules affected**: `pr-check` (T1, T2), the pull request workflow and template, the
  verification playbook, the workflow handbook (§7), the forge's labels (G11)

> The PDR describes **what the product must do and why**, never its implementation.
> The how belongs to an ADR.

---

## User problem

The test sheet lives in the pull request's description. The author edits that description
(summary, oracle) and the verifier edits it too: they fill the results and sign `Verifier: …`.
Nothing serialises the two writes. A consumer project met it twice on 2026-11-28:

- An edit made from an older copy of the description **silently erased a verifier's filled
  sheet**.
- On another pull request, the author's edit **changed rows the verifier had signed**.

pr-check saw a valid-looking sheet both times: it judges the description as it stands, and the
description no longer said what the verifier had run. The playbook's remedy, to fetch the
description again just before writing it, is best-effort: between the fetch and the write the
forge keeps no precondition.

## Goal

What a verifier signs is theirs alone. No edit of the author's can erase it or change it
unseen, and an author's later change to the scenarios shows as a scenario the signature does
not cover.

## Out of scope

- Where the author's scenarios live: the description keeps them, written before the code.
- Starting a run from a comment or a review. A review's failed run stays beside the later ones
  and blocks the merge (D218): the workflow keeps its triggers.
- Judging a sheet off GitHub: the description's sheet is judged there, as before. Where checks are
  attested on GitHub, `nstack attest` reads the signed sheet as CI does, and its record holds it.

## Prior art

| Product / reference | Solution chosen | What we keep from it |
|---|---|---|
| GitHub reviews | One object per reviewer: a review has its own author and body, which nobody else edits | **One object per verifier**: a comment or a review's body, never shared |
| Gerrit labels | `Verified +1` is given by each person, and a new patch set asks for it again | **A signature is per person and per state**: the latest one stands, and a change asks for it again |
| Linux kernel | `Acked-by` and `Reviewed-by` are given by each reviewer, in their own mail | **The record is in the reviewer's own hand**, not written by the author over theirs |
| Prow (Kubernetes) | `/lgtm` in a comment becomes a label, which the merge reads | **A comment says it, a label starts the check**: the gesture the forge already runs on |
| GitLab | A description edited by two people shows a conflict warning | Rejected: it warns the second writer, who may overwrite anyway |
| GitHub's description | The last write wins | Rejected: it is the failure observed |

**The convention the user already knows**: a reviewer's verdict is their own comment or review,
and the author's edits to the description never touch it.

## Options considered

1. **One signed object, a comment or a review's body, of the verifier's own** (chosen). The check
   judges the latest one in place of the description's sheet, and every scenario the description
   lists must be in it.
2. **nstack edits only the sheet's section, with a re-read before each write**. Rejected: it is
   best-effort. The forge's API has no precondition on a description's write, so two writers
   still race in the gap, and the engine would write what a person should.
3. **Detect the loss from the description's edit history**. Rejected: it tells after the fact,
   the history is a GitHub feature (`userContentEdits`), and it does not give back what was
   erased.

## Decision

1. **The verifier signs the sheet in a comment of their own, or the body of a review.** It holds
   a `Test sheet` section, the `Verifier:` line and the results, as the description's does.
2. **pr-check judges the latest such comment or review** in place of the description's sheet
   (T1 to T5). The comment's author is that person's hand (T2): a sheet counts only posted by the
   verifier it names — a collaborator's own account, or an agent's App for a session — and last
   edited by them, since anyone may comment and a collaborator may edit another's comment; a
   dismissed review signs nothing; a review dates from its submission. A sheet not counted is said.
3. **Every scenario the description lists must be in the signed sheet, in the same words** (T1).
   An author's later edit of the rows shows as a scenario missing or reworded; the verifier signs
   again, in a new comment.
4. **A sheet signed in the description is read while no comment holds one**, with a warning
   that names the new place. Where the pull request is not read (no pull request number, a
   forge other than GitHub), the description's sheet is judged as before, with no warning; with
   no token, as before with a warning. `nstack attest` reads the signed sheet itself and hands it
   to its pr-check, so a record of attested checks judges what CI would.
5. **A comment or a review starts no run.** The verifier's gesture is the label `verified`:
   added after signing, removed and added again for a later signature. The label is one of the
   forge's declared labels (G11).

## Expected behaviour

The author opens the pull request with the scenarios in the description. The verifier runs them,
posts the sheet in a comment, and adds `verified`: the check runs and judges the comment. The
author edits the description (a sentence, or a new scenario S4): the description's edit starts a
run; a sentence changes nothing, and S4 fails T1 until the verifier signs again, covering it.

## Success criterion

We will consider this was the right call if, before **2027-01-31**, on the consumer project
that met it, no verifier's sheet is erased or changed by an edit of the description, and a
pull request's sheet is signed in a comment at least 10 times.

How it is observed: the pull requests of the project between 2026-11-28 and that date, read for a
signed sheet in a comment and for a description edit after one.

If the criterion is not met: the transition's warning stays, and the cause is read before any
other rule is added.

## Removal condition

Removed if the forge gives a description a write precondition (an entity tag, a compare-and-swap),
or if the signed sheet is read as a check run or a status the forge keeps per author.

## Impacts

- **Projects**: a verifier signs in a comment and adds a label. The label is declared by
  `nstack settings`; a project whose forge lacks it fails G11 until the settings are applied.
- **The engine and the skeleton**: one more read of the pull request, the T1 coverage rule, and
  the guidance of the playbook, the handbook and the template.
- **Attest**: on GitHub with a token and an open pull request, it reads the signed sheet itself,
  hands it to its pr-check and records its rows; otherwise it judges the description's sheet, as before.
