# Changelog

What each published version changes, and what it costs to take it.

Every entry separates two things, because they are installed differently and **only one of
them is installed with the package**:

- **In the engine** — what `uv tool install napkinstack==X.Y.Z` brings. This is what the wheel
  and the source archive on PyPI contain.
- **In your project** — what `nstack update` merges into the files your project owns. This comes
  from the skeleton, which Copier reads **from this repository at the tag** (ADR-0001), and
  which the published package does not carry. Comparing the code of two releases cannot show
  it; this section is the only place it is written down. The package carries this file, which
  `nstack dashboard` reads.

A **Migration** paragraph appears whenever taking the version costs more than reading it.

Format: inspired by [Keep a Changelog](https://keepachangelog.com), dates are the tag's. There
is no `Unreleased` section: what `main` holds beyond the last tag is written up in the version's
own section, in its version pull request, and the release refuses a tag without it.
Versions are [semantic](https://semver.org): a version that turns a green project red is never
a patch.

---

## v0.58.0 — 2027-01-02

D478 to D480: a contract version keeps every module that provides it, and the graph of the modules follows the version each one reads.

A minor: in two cases, a green project can turn red. Both need one contract provided by several manifests, and the Migration says how to look at each first.

**In the engine**

- **`nstack modules --with-contract-sides`** lists every module that provides the contract version a change touches. When two manifests provided it — the one of `contracts/` and the one of the module that produces it, say —, only the last one read was kept, and the other's checks never ran (D478, #871).
- **B6** lets a consumer name any module that provides the version it consumes. It refused all of them but the last one read (D478).
- **B3** follows the version a module reads. When two modules each provide a version of one contract, the graph took the first version's, whichever was read: a real circle could go unseen, and one that does not exist be reported (D480).
- **B3 and B4** see a module that provides one version of a contract read another module's version, when it consumes it. Such a read was left out, and B4 said no file read it (D480).
- **B1** no longer takes a path to `v10` for a read of `v1`, and **B8** reports a deprecated provider named beside an active one (D480).

**In your project**

- The handbook: a change to a contract version runs the checks of every module that provides it (`03-contracts.md` §5), and a circle is looked for through the contract versions read (`02-modules.md` §8).
- `commands.md` and a comment of the `module-checks.yml` workflow say *every provider*, as the engine does. The workflow runs as before.

**Migration.** Nothing to do, unless one contract is provided by several manifests, for one version or for several. Then, before the update, this reads the project with the new engine and changes nothing:

```bash
uvx --from napkinstack==0.58.0 nstack boundaries --root .
```

A circle it reports (B3) was there already: these modules depend on each other. Merge them or split them differently (`02-modules.md` §9), or stay on your version until it is done. The second case does not show there: on a change of the contract, the checks of a provider, or of a consumer, that were left out now run, and can fail on what was not seen. Run `nstack check <module>` and `nstack test <module>` on each of them before the update.

## v0.57.1 — 2027-01-01

D477: `nstack dashboard --live --host 0.0.0.0` starts without asking the network for this machine's name.

A patch: nothing that was green turns red.

**In the engine**

- **`nstack dashboard --live`** no longer looks for the name of this machine as it starts. nstack never used that name, and with `--host 0.0.0.0`, where the network is slow to give it, as can happen on a Mac, the page could take more than ten seconds to open (D477).

**In your project**

Nothing changes.

**Migration.** Nothing to do.

## v0.57.0 — 2027-01-01

D473 to D476: `nstack dashboard` says which nstack is used and what each version changed, its Guide shows how a team works with nstack, and Overview leads to the tokens. The rules a change to that page answers to are for this repository alone (D473).

A minor: nothing green turns red.

**In the engine**

- **`nstack dashboard`** has a *Versions* tab: the version your project records beside the one on this machine; when they differ, which one is behind and what to run. Below, what each of the six newest versions changed. It reads the `CHANGELOG` that now comes with the package, so it asks no network and shows nothing newer than the engine; `nstack doctor` stays the one that says what is published. The header's *Powered by nstack* now names your project's version and opens this tab (D475).
- **The Guide opens on how a team works with nstack**: one invented piece of work followed in eight steps, from the idea to the end of its cycle, with who acts, what the decider does and the command. Then who does what, and one search over the main commands and the words of the page. *Play* walks the steps by itself, only when asked (D476).
- **Overview** says in one line, under the cycle's dates, that tokens were found, and leads to their table; when none is found, it says nothing (D474).
- **Two readings corrected**: bold text that holds code now shows as bold on every tab, and the notes `nstack update` writes no longer keep this repository's record numbers when they are given as a range (D475).

**In your project**

- **`project.md`** describes the three, and **`commands.md`** the *Versions* tab (D474 to D476).

**Migration.** Nothing to do beyond `nstack update`.

## v0.56.0 — 2027-01-01

D469 to D472: `nstack dashboard` shows the tokens used, gives a text to hand to one's agent, shows what the project decided, and moves to say where things come from.

A minor: nothing green turns red.

**In the engine**

- **`nstack dashboard`** has a *Decisions* tab, read from `docs/adr` and `docs/pdr`: which decisions are in force, replaced, abandoned or still proposed, which check date has passed, and what is worth a look (D471).
- **Under *Who did what*,** it shows the tokens used by the sessions of the open cycle, else of the last one that ended, one row per model, when Claude Code's files are on this machine; when none is found, it says nothing of them. The page takes the models and the counts, never a session's words. They are on the page you share, and with `--host` too (D469).
- **Under *History*,** each rule that found work that may have been done twice has a *Copy for my agent* button: a text with the facts, the links and one question, which asks the agent to change nothing before you answer (D470).
- **The page moves a little, and explains more**: a lot's letter goes from its card to the panel it opens, and a tab builds its drawing the first time it is seen. Nothing waits for it, and nothing moves on paper or when your system asks for less motion; by the keyboard, only the side panel slides, as before. *Copied* goes away after two seconds, *Checks run again* has a legend, and the Guide explains check date, reading and session (D472).

**In your project**

- **`project.md`** describes the four, and **`commands.md`** the tab and the tokens (D469 to D472).

**Migration.** Nothing to do beyond `nstack update`.

## v0.55.0 — 2027-01-01

D467: a delivery, the plan and a new module say what follows. D468: a change is read against the words it made false elsewhere.

A minor: nothing green turns red.

**In the engine**

- **`nstack deliver`**, once a delivery is recorded, ends on the work boundary, the playbook that says when to restart, and `nstack plan`; while the deliverable's lot is not whole, on what is left to record or to deliver instead (D467).
- **`nstack plan`** says that the clone holds a resume note, and its date, never its content. `--json` is unchanged (D467).
- **`nstack new-module --user-facing`** names `ux.md` among the next steps; for every module, the last step gives `nstack bootstrap` first (D467).

**In your project**

- **`verification.md`**: once the diff is read, the verifier searches the project for the words the change removed, renamed or contradicts, and reports each line now false (D468).
- **`documentation.md`**: the author makes the same search before the pull request (D468).
- **`project.md`** and **`commands.md`** describe what `nstack deliver`, `nstack plan` and `nstack new-module` now say (D467).

**Migration.** Nothing to do beyond `nstack update`.

## v0.54.0 — 2027-01-01

D442, D443, D445, D446, D449, D455 to D457: `nstack dashboard` writes a read-only page of a project's progress (PDR-0034). D461: `nstack update` says what it changes in the project. D440, D441: an issue's empty start branches are named and removed, and the hold branches of closed cycles are counted. D444, D452: where the work starts, and a text to give your agent. D451: refusals say what to do next. D462, D463: `nstack plan` names a deliverable that grew, `nstack doctor` a start command nobody wrote. D450, D458 to D460: playbooks corrected. D466: the last false sentences found by an audit. D465: a delivered job that can write restores no cache. D464 concerns the framework's repository alone.

A minor: nothing green turns red, but for one case: in the check records, a failed run whose output held U+2028 or U+0085 was not read, and now counts.

**In the engine**

- **`nstack dashboard`** reads the plan, git, the check records and, on GitHub, the pull requests and issues, and writes one page that loads nothing from the network; `--out` names its folder, `--no-open` leaves the browser shut. `--live` serves it on this machine and keeps it up to date until Ctrl-C; `--host` names another address, and says who can read it (D455, D457).
- **`nstack update`** prints *In your project* and *Migration* of every version crossed, puts them in its commit, and reminds that sessions already open must be ended. A text that cannot be read leaves the address and stops nothing (D461).
- **`nstack plan`** names an open deliverable past ten merges, as information (D462); names the empty start branches of issues, with or without a cycle, which `--prune` now removes too, and counts the holds of closed cycles (D440, D441). `--json`, still schema 1, gains `empty_starts`, `finished_holds`, and `delivered` on each deliverable (D440, D441, D443).
- **`nstack unclaim '#<n>'`** removes an issue's empty start branch once its hold is given back (D440).
- **`nstack doctor`** says, as information, that no start command is named for a verifier's session, where several agents' Apps commit or `approval` is `agent` (D463).
- **`nstack init`** ends on `AGENTS.md` and `nstack discover`; without a terminal, its refusal names `--forge none` (D444, D452).
- **Some thirty refusals** that only stated a fact now say what to do next (D451).
- **The check record** of `nstack pr-scope` gains `budget`; one whose output held U+2028 or U+0085 is now read (D443, D446).

**In your project**

- **`nstack dashboard`** shows the project's progress on one read-only page; `project.md` describes it (D455, D457).
- **`pause-and-resume.md`**: once an update is merged, a session already open stops; a new one reads the new rules (D461).
- **`verification.md`**: off GitHub, the verifier signs in the description; with no sheet owed, the verifier reviews (D450, D459).
- **`pull-request.yml`** and **`plan-on-the-forge.yml`**, whose token writes, no longer restore uv's cache on GitHub (D465).
- **`AGENTS.md`** sends a flaky test to `tests.md` §5 (D450).
- **Other playbooks**, corrected: `adoption`, `coordination`, `data-migration`, `discovery`, `framing`, `operations`, `security`, `tests`, `ux` (D450, D458, D459, D460, D463).

**Migration.** Nothing to do beyond `nstack update`. If `nstack doctor` says that no start command is named, write in `docs/project/rules/coordination.md` the line the coordination playbook describes, or *no start command: a person opens them*.

## v0.53.0 — 2026-12-27

D437: a cycle's lots — which deliverables go together in one pull request — are written in its front matter, and read when the decider accepts it (rule C13). D435: the pages say the lot where it is decided. D436: pages refer to a rule's owner instead of restating it. D438: `nstack board` reads every deliverable of a lot, and C3 refuses a goal still the form's. D439: Ctrl-C stops the script that calls the tests playbook's machine lock.

A minor: the next cycle a project accepts needs its lots, and a cycle whose `goal` still holds the form's words now fails C3.

**In the engine**

- **C13**, in `nstack pr-check`, refuses the pull request that gives a cycle the decider's word (`status: accepted`, or `accepted_on`) with no lots or lots that do not hold together: a deliverable with a module in no lot or in two, two modules in one, more than `lot_size`, a lot of one with no reason in `alone`, a loop. Each refusal says its Action, with the line to paste where only one correction exists. From then on, a pull request that changes the cycle keeps its lots so. A cycle that is closed, or was accepted without conformant lots, is never judged. The `out-of-cycle` label does not lift it (D437).
- **`nstack plan`** warns of a proposed cycle whose lots are not ready, and says each deliverable's lot; **`nstack claim`** says it too, and who holds the others. `--json`, still schema 1, gains `lots` and `lots_problem` in `cycles`, and `lot` in `holds.deliverables` (D437).
- **`nstack board`** shows a lot's pull request on the issue of each of its deliverables, no longer the first alone (D438).
- **C3** refuses a cycle's `goal` that still holds the form's `<placeholder>`, or opens with TODO (D438).
- **The help** of `nstack board` says GitHub, and that of `nstack feedback draft` says it is refused where `upstream_feedback` is off (D436).

**In your project**

- **The cycle form** holds `lots:`; `playbooks/framing.md` has a step *Lots*; `project.md`, `RULES.md` and `coordination.md` describe them (D435, D437).
- **A session and an author** take one deliverable or its whole lot; the kernel's step 5 sizes a lot whole; the budget's figures are named by their settings, no longer copied (D435).
- **The pages** no longer promise what a setting may change: on `approval: agent`, a dependency bot's major bump meets the approval the project asks for, not always a person; off GitHub, `nstack plan` is the display, and a missing row fails in `nstack attest` (D436).
- **`playbooks/tests.md`**: the machine lock dies of Ctrl-C once its command runs, and keeps the command's own exit code (D439).

**Migration.** `nstack update` touches no running cycle: one accepted without conformant lots is never judged, and its `lots` in the JSON is null, `lots_problem` saying why when some are written. Then, where it applies:

- **Before the next cycle is accepted**, write its `lots:` as the form shows; `nstack plan` warns while they are missing. Take this version before the pull request that accepts that cycle: a cycle accepted without conformant lots under an earlier one is never judged.
- **A `goal` still the form's**, closed cycles included: write it, in one sentence. One that names an element, such as `<select>`, puts it in backticks; one that opens with the word *todo* is reworded.
- **If you edited the figures of the budget's table in `05-workflow.md` §4**, the update marks a conflict there: keep the settings' names, and set yours with `nstack config review_budget_lines <n>` and `nstack config review_budget_files <n>`.
- **If your project copied `scripts/locked.sh`** from `playbooks/tests.md`, copy it again: the update does not touch your copy.
- **If a script of yours reads `nstack plan --json`**, the new keys come beside the others; none is renamed. `said` now names the lot too: read `lot`, never `said`.

## v0.52.0 — 2026-12-27

D431: NapkinStack's repository is renamed, `NapkinStack/engineering-os` to `NapkinStack/napkinstack`, and `nstack update` takes a project to the new address. The package, `napkinstack`, and the command, `nstack`, do not change. D432: when git cannot put HEAD back, the way back is given. D429: PDR-0033 keeps the lots. D430, D433 and D434 concern the framework's repository alone.

A minor: nothing green turns red.

**In the engine**

- **`nstack update`, `nstack update --forge` and `nstack config`** read the framework at its new address where the project records the former one (`_src_path` in `.copier-answers.yml`), write it in the change's own commit, in the form recorded, and say so, except where a conflict stops the update. `nstack update` does it even at the version the project already has. A mirror, or any other source, is never touched (D431).
- **A `_src_path` not on one plain line**, which Copier never writes, is refused where it names the former address, with the line to write (D431).
- **When git cannot put HEAD back** after such a change (a `HEAD.lock` left behind, say), the refusal gives git's words, what had stopped the merge first, and the command that returns the project to where it was (D432).
- **`nstack doctor`** (L7) says a former address; it is not a gap (D431).
- **`nstack feedback`** writes to the new repository, and searches it for related issues (D431).

**In your project**

- **`.copier-answers.yml`**: `_src_path` names the new address (D431).
- **`INSTALL.md`** says what the rename changes, and gives the command for a project that stays at its version (D431).
- **The titles** of `AGENTS.md` and of the handbook's `README.md` are *Engineering kernel* and *Engineering handbook*, in place of *AI Engineering OS*, and that `README.md` opens with *The OS: a system of rules* (D431).

**Migration.** Nothing to do beyond `nstack update`. If you edited the title of `AGENTS.md`, or the title or opening sentence of the handbook's `README.md`, the update may mark a conflict there: keep your line. A project that stays at its version changes one line, commits it, and any later update starts from it:

```bash
sed -i.bak -E '/^_src_path:/s#((//|@)github\.com[:/]|gh:)NapkinStack/engineering-os(\.git)?$#\1NapkinStack/napkinstack\3#' .copier-answers.yml && rm .copier-answers.yml.bak
```

A mirror you keep is yours to point at the new address. Engines up to v0.51.0 reach the framework through GitHub's redirection of the former name, and their `nstack feedback` finds no related issue: search by hand, or take this version. A clone of the framework itself: `git remote set-url origin https://github.com/NapkinStack/napkinstack.git` (D431).

## v0.51.0 — 2026-12-25

D423: a deliverable says which others of its cycle it waits for, and `nstack plan` shows it. D422: `nstack deliver` and `nstack unclaim` follow the default branch's cycle, as `claim` does. D424 and D425: `nstack attest` says what each module took, and whose end-to-end run did not run here. D421: B5 no longer reads a JavaScript import as a table. D427: an update says which engine to install before the push. D426 amends PDR-0029: `nstack runs`, `nstack land` and the trains are not built; the merge order stays as text. D428: the help, the pages and the code say the same thing, read whole.

A minor: a cycle file, closed ones included, that already holds an `after` key in another form now fails C4 (D423).

**In the engine**

- **C4** judges `after: [D1]` on a deliverable: a list of identifiers of the same cycle, with no loop (D423).
- **`nstack plan`** shows `after D1` beside a ready or held deliverable until D1 is accepted or delivered, and says one dropped or deferred. No claim is refused for it. `--json`, still schema 1, gains `after` in `cycles` and `waits_for` in `holds` (D423).
- **`nstack deliver`** reads the default branch's cycle, its criteria and the issues it names; the checkout's own where that branch has none. Its refusals say when a line counts only once merged there. **`nstack unclaim`** and a renewed claim read it too, from a checkout behind or without the cycle; `claim` judges a delivered record by it as well; a cycle this checkout has closed still ends its holds for `unclaim` (D422).
- **`nstack attest`** prints, under a passed *Module checks*, each module's seconds, and names those whose end-to-end run exited 77; the record keeps it as `e2e: "not run"`. A check it kept names only those whose end-to-end run did not run, never seconds (D424, D425).
- **B5** leaves out a JavaScript or TypeScript `import` or `export … from "…"` that opens its line, Vue, Svelte and Astro included. A query in the same file is still seen (D421).
- **`nstack update`** says what this workstation installs before `nstack attest` or the push, then what the others do after the merge; on a conflict, before `nstack skills` (D427).

- **`nstack deliver --help`** no longer says that a merge naming the deliverable is enough: the record is always made (D428).

**In your project**

- **The pages** say the same thing everywhere: `critical` adds three machine rows, a `deprecated` contract version is frozen too, the comparator also receives `NSTACK_CONTRACT` and `NSTACK_VERSION`, and `CONTRIBUTING.md` names `nstack feedback` (D428).
- **The cycle form**, `playbooks/framing.md`, `project.md` and `RULES.md` describe `after` (D423); `project.md` says whose cycle `deliver` and `unclaim` read (D422).
- **`07-governance.md`** §7 says how to leave one long end-to-end run to the forge and keep it a gate; `playbooks/tests.md` and `verification.md` point to it. `02-modules.md` says which forbidden links a check sees and which a review does (D424).
- **`08-quality.md`** §8 says an import names a package, never a table (D421). **`INSTALL.md`** gives the engine's step before the push (D427).

**Migration.** Search your cycle files, closed ones included, for an `after:` key: make it a list of that cycle's identifiers (`after: [D1]`), with no loop, or remove it; a key with no value (`after:`) fails too, `after: []` passes (D423). An acceptance issue counts for `nstack deliver` once the line naming it is merged on the default branch: merge it first (D422). A script that expected `deliver` or `unclaim` to fail from a checkout behind, or without the cycle, may now see them succeed (D422). One that reads `nstack plan --json` should read `state` and `waits_for`, never `said`, which ends with `· after D1` where a deliverable waits; `holds.differs` has a shorter text (D422, D423). One that reads the output of `nstack attest` or `nstack update` meets one more line, two where `update` could not commit, and `update` now says *each other workstation* (D424, D425, D427). If you renamed a table or reworded an import to quiet B5, you can undo it (D421).

## v0.50.0 — 2026-12-25

D414 and D420: B5 sees another module's table named with its schema and quoted, and its failure says
what to do. D412 and D418: `nstack plan --json` gives the cycles and each deliverable's merges as
data, and `nstack plan` judges the holds by the default branch's cycle, as `claim` does. D415: a
record says each module's result and seconds. D416: a forge that gives no answer is said as such.
D409, D410 and D417 are texts: who takes a deliverable, how to delegate, where a contract's tests
live. D419 corrects a reason the board gave.

A minor: a module that reads, quoted, a table its owner declares with its schema now fails B5, and so
does one that reads any other module's table with escaped quotes in a string (D414). In the hour of a
release, uv's index cache may not see it yet: add `--refresh` to `uv tool install`, or `--no-cache` to
`uvx`.

**In the engine**

- **B5** reads a table declared with its schema (`public.invoices`) whichever part is quoted, and a
  table whose quotes are escaped in a string. Python's `from invoices import total` is no longer read
  as a table (D414). Its failure has an Action: read the table through a contract its owner provides,
  or reword a line that names no table (D420).
- **`nstack plan --json`**, still schema 1, gains `cycles`, every cycle file with its deliverables,
  and in `holds`: `differs`, and `merges` for each deliverable. `needs_you` gives each gesture whole;
  the terminal still cuts it (D412, D418).
- **`nstack plan`** and `--prune` judge the holds by the default branch's accepted cycle. A NOTE says
  when this checkout has another or none, and what to do before `nstack deliver` (D418).
- **`nstack attest`**: the record's *Module checks* carries `modules`, each with its name, its result
  and its whole seconds; a kept check has no seconds (D415).
- **`nstack agent`**, git's helper and the `gh` shim: no answer, an HTTP 5xx or a 429 is said as *the
  forge gave no answer*, never as a removed App or a moved repository. Exit codes do not change (D416).
- **`nstack board`** says that an identifier is used twice or more in one cycle, in place of saying
  that one of those cycles accepted it or still runs (D419).
- **`nstack new-contract`** sends each side's contract test to its own module (D417). The module and
  contracts templates no longer hold `data.shared`, which nothing read (D420).

**In your project**

- **`.nstack/check-modules.sh`** writes each module's result and seconds where `nstack attest` asks
  (D415).
- **`03-contracts.md`** §5 and `playbooks/tests.md` §1: each side's contract test lives in its own
  module; `contracts/tests/` judges the documents alone (D417).
- **`04-ai-context.md`** §5 says when to delegate, what to brief, and that a report is a claim;
  `playbooks/ux.md` and its closing checklist ask that a new screen or a reworked journey whose test
  sheet is due be audited by a session that did not build it (D410).
- **`playbooks/framing.md`** and the cycle form: a cycle never names who takes a deliverable, a hold
  does (D409).
- **`project.md`**, `07-governance.md` and `08-quality.md` describe the above.

**Migration.** Where B5 turns red, read the data through its owner's contract; B5 has no exception
to declare. Where only a comment or a message matches, reword it. Where your queries name a schema,
add that name to the owner's `data.owns` (`public.invoices`): no check says it is missing (D414). By
hand, since `nstack update` leaves them alone: move the tests in `contracts/tests/` that read a
module's code or files into that module, added there first, then removed (D417); and drop `shared:`
from your module manifests, which exempts nothing (D420). An existing `contracts/AGENTS.md` keeps its
old line on contract tests: say there that each side's test is in its own module (D417). A script that
reads `nstack plan --json` may now find, on a checkout behind the default branch, `holds` where `cycle`
is null, or a `holds.cycle` other than `cycle.name`; and `needs_you` lines whose gesture is no longer
cut at 160 characters (D412, D418). The first `nstack attest` after the update runs the modules'
checks in full once (D415).

## v0.49.0 — 2026-12-25

D408: the fitness before a push judges the commit pushed, not the working tree. D406: an agent's
session is denied its siblings' keys. D411: the board shows a deliverable carried over in its latest
cycle. D404: whoever opens a verifier's session never steers it. D405, D407 and D413 repair the
tests playbook's lock, a false positive of B5 and a refusal of the pre-push hook.

A minor: a push that passed on a fix staged and not committed, or because another branch was checked
out, is now refused (D408), and from a sandboxed agent's session `nstack agent run` or `token` for a
peer now fails (D406). Nothing CI judged green turns red. In the hour of a release, uv's index cache
may not see it yet: add `--refresh` to `uv tool install`, or `--no-cache` to `uvx`.

**In the engine**

- **`nstack agent run`** denies a Claude Code session the reading of every sibling agent's `key.pem`
  and `gh` folder, by `Read` rules laid again at each run; its own key stays readable, and the
  person's other rules are kept. With the person's own `--settings` it adds none and says so. A key
  that cannot be used is said, with what to do, instead of a traceback; malformed `permissions` in
  the agent's `claude-settings.json` are set aside in a `.bak` beside it, and said (D406).
- **`nstack board`** shows a deliverable framed again under its id and its title in the latest
  cycle, when each earlier one left it unaccepted: its issue moves to that milestone and reopens.
  Under another title it is other work: not shown, and said (D411).
- **B5** no longer reads `invoices.py` or `invoices.items` as the table `invoices` of another
  module; `invoices.invoices` still is (D407).

**In your project**

- **`.nstack/fitness-before-push.sh`** judges the commit pushed. A clean tree at that commit is
  judged in place; any other, through a worktree of the commit in the clone's git folder, removed at
  the end. Where git cannot make it, as in an agent tool's sandbox, the files here are judged and
  the hook says so. The hook is `verbose` in `.pre-commit-config.yaml`: a push that passes shows
  what was judged (D408).
- **The same script**, in an agent's session, no longer refuses a push for another agent's commit on
  a branch or a tag the push does not name; a refusal names those refs and the commands that set
  them aside (D413).
- **`playbooks/coordination.md`** and `pause-and-resume.md`: whoever opens a verifier's session,
  coordinator or author, never steers it; a coordinator opens one only through the peer's fixed
  command, kept where only a person approves a change, or asks the person. `verification.md` says
  how a verifier finds its work itself. `07-governance.md` §7 says what independence is worth on one
  OS user (D404, D406).
- **`playbooks/tests.md`**: the example of a named machine lock holds the lock alone, so a daemon
  the command starts no longer keeps it; Ctrl-C and TERM reach the command (D405).

**Migration.** Commit a fix before pushing it: one only staged no longer lets the push pass. A
project that copied `scripts/locked.sh` from the playbook takes the new example by hand: `nstack
update` does not touch the copy. After the upgrade, start each agent again with `nstack agent run`:
a session already open keeps its old rules. With these rules, Claude Code may ignore the read and
write paths that the repository's own `.claude` settings open: put a path the agent needs in your
own settings (D406). On a project with several closed cycles, the first `nstack board` may create or
move several issues at once, those of deliverables carried over in the past (D411): `nstack board
--dry-run` lists them.

## v0.48.0 — 2026-12-14

D398: a test sheet that waits for its verifier is pending, not red. D399: a dependency bot's update
owes no deliverable and no hand-run sheet. D402: a deliverable names the open issues it takes up,
and the board closes each as a duplicate. D397: a hold names its agent, and `nstack plan --json`
gives the plan's reading as data. D393 to D396: K3, T2 and `new-module` say what they read.

A minor. Exit codes and messages change: `pr-check` and `attest` exit **3**, `WAITING [T2]` /
`WAITING [attest]`, on a sheet whose every result is empty; what is said of a hold names its agent;
the pull-request workflow's job is renamed on a same-repository pull request. Nothing green turns
red but a cycle whose `issues:` is not a list of `"#<n>"` (C4). In the hour of a release, uv's
index cache may not see it yet: add `--refresh` to `uv tool install`, or `--no-cache` to `uvx`.

**In the engine**

- **T2** — a sheet whose every result is empty (blank, a dash, `*—*` or the template's
  placeholder), with no signed sheet read, **waits**: `pr-check` says `WAITING [T2]` and exits 3;
  `attest` records the check `waiting`, says `WAITING [attest]`, exits 3 and shows its status
  pending. Any other finding, a row that does not read well, or a signed sheet with an empty result
  fails as before; A2 reads a record whose sheet only waits as no fault (D398).
- **`pr-check`** owes no deliverable (K1 to K5 not run) and no hand-run sheet on a dependency
  bot's update — every commit authored by one and the same of `dependabot[bot]`, `renovate[bot]`,
  `pre-commit-ci[bot]`, committed by it or the forge, co-authored by no one else, no merge but the
  forge's *Update branch*, opened by that bot where the forge says so — said in one
  `[dependency update]` line; a person's or an agent's commit ends it. The matrix's new machine row
  *A dependency bot's update carries the test sheet* keeps the sheet owed for `critical` modules
  (D399).
- **`nstack board`** — a cycle's deliverable names the open issues it takes up, `issues: ["#40"]`
  (**C4** refuses any other form); once the cycle is shown, the board comments on each issue
  (*Duplicate of* the deliverable's issue; its out-of-cycle holder told to claim the deliverable)
  and closes it as a duplicate, once. It never touches an issue tied to a deliverable dropped or
  deferred, and reopens the one it closed when the deliverable is cut, unless another planned
  deliverable takes it up; a person's own reopen or close is left alone. `--dry-run` lists every
  issue it would close; `nstack plan` says `takes #40` (D402).
- **What is said of a hold** (`plan`, `claim`'s and `deliver`'s refusals, K5) names its agent:
  `held by @alice, agent shop-dev[bot], session …` — the GitHub App accounts among its committers;
  a person's own address names none. **`nstack plan --json`**: the same reading as one JSON object,
  schema 1 (a field may be added, none renamed or removed without a new number); stdout is the JSON
  alone, the rest goes to stderr; the exit is the checks'; never with `--prune` (D397).
- **T2** reads a sheet whose heading goes on after the words — `## Test sheet — D161, verified at
  …` —, the first such section holding a table and a Verifier line (D394). **K3** names a
  `Deliverables: D1, D2` line it does not read and gives the form, one `Deliverable: D<n>` line each
  (D395); it reads each deliverable of no module as its own home, and warns of one already on record
  (D393). **`nstack new-module`**'s next steps name the tooling review before the first file of
  code (D396).

**In your project**

- **The pull-request workflow**, on a pull request from the repository, names its job *Test sheet
  and cycle — judge* and writes the required `Test sheet and cycle` as a commit status with its own
  token (`statuses: write`): pending, then success, pending while waiting, or failure. From a fork
  the job keeps its name and a wait shows as a failure (D398).
- **`05-workflow.md`** §7, the verification playbook, `RULES.md` (T2, T1, K3, C4), `INSTALL.md`,
  `10-measurement.md`, `pr-check`, `attest`, `board` and `plan` help, `commands.md` say the above;
  `project.md` gives the agent of a hold and the JSON schema; ADR-0008 decision 12, `project.md`
  *On the forge*, `framing.md` §2 and §5 and the cycle form say how a deliverable takes up an issue;
  the tooling-review playbook says `new-module` names it; `05-workflow.md` gains one advice
  sentence: a shared list that every pull request appends to conflicts, a file per change does not.
- **The workflows** pin `astral-sh/setup-uv` at v10.4.2. The glossary gains *Lot*; `AGENTS.md`'s
  Hold and Close steps and the coordination playbook say each of a lot's deliverables (D393).

**In this repository only**

- The suite runs on macOS on each push to the default branch, every night, on demand, and on a
  pull request touching what depends on the system; informative. Supported: Linux and macOS; on
  Windows, inside WSL (D401).
- Each pull request writes its register row as `docs/governance/workstreams.d/D<n>.md`; the version
  pull request folds them with `uv run python platform/register.py fold` (D403).

**Migration**

- A script that reads the check run `Test sheet and cycle`'s conclusion reads a commit status's
  `state` on a same-repository pull request. One that filters `ok` / `FAIL` lines of `pr-check` or
  `attest` sees `WAITING` lines and exit code 3: treat 3 as pending, not as a failure (D398).
- A script that parses what is said of a hold (`held by …, session …`) sees `, agent <login>[bot]`
  after the person: read `nstack plan --json` instead (D397).
- A cycle that named its issues otherwise than `issues: ["#40"]` is refused by C4. Once `board`
  runs on a shown cycle, each issue a deliverable takes up is closed as a duplicate (D402).
- NOT VERIFIED: that a status written with the workflow's token meets a required check pinned to
  GitHub Actions — rehearse on a throwaway repository before requiring it (D398).

---

## v0.47.0 — 2026-12-12

D389: a test flaky twice is said due for quarantine, and a quarantine is owned, dated and keeps the
cycle open past its date (PDR-0029 stage 3, second part). D390: pr-check judges every
`Deliverable:` line, and a lot is at most `lot_size` deliverables of one module. D391: `plan` and
`deliver --merged` read every id of a lot's merge. D392: a lot's test sheet ties each row to its
deliverable. D390 to D392 put PDR-0033 (a lot delivers several deliverables of one module in one
review) to its trial.

A minor. Three things can turn red that were green: a pull request whose second `Deliverable:` line
names a deliverable K3 refuses (out of the cycle, done, held by someone else), or whose lot exceeds
`lot_size` or spans two modules; a lot's sheet with a deliverable that has no row, or a row naming
none of the lot's; and the closure of a cycle that ends after a module's quarantine is due. In the
hour of a release, uv's index cache may not see it yet: add `--refresh` to `uv tool install`, or
`--no-cache` to `uvx`.

**In the engine**

- **`nstack attest`**, after writing its record, reads the records of the last 30 days and prints
  `quarantine due: <module>: <name> (flaky at <c1>, <c2>, within 30 days)` for a test flaky at two
  commits that the module does not quarantine; said, never a failure. A module's manifest declares
  `evidence.quarantined: [{test, issue, owner, until}]`: **M14** fails an entry missing one of the
  four, holding another key, or with an `until` before the day its line was written or more than
  30 days after it; past its `until`, a warning naming owner and issue on every `nstack manifests`
  and `nstack fitness` run. **`nstack plan`**'s *Needs you* lists it, and **C12** fails the latest
  closed cycle whose `ended_on` is after that `until`; a delivery pull request is never red by the
  date alone (D389).
- **K3** judges every `Deliverable:` line, not the first one only, and the title must name each as
  `deliver` reads a squash: `"<what it does> (D<n>, D<m>)"` (a list at the head, `D1, D2 — …`, is
  refused). It refuses a lot of more than `lot_size` deliverables — a new setting, 4 by default,
  read at the base, `nstack config lot_size <n>` — and a lot spread over several modules. **K5**
  judges each deliverable's hold (D390).
- **`nstack plan`** names the empty start branch of every deliverable a lot's merge landed, for
  `--prune`; **`nstack deliver --merged`** takes a merge naming this deliverable among others, and
  still refuses one that names others and not it (D391).
- **T2**, where the description names several deliverables, reads each sheet row's deliverable —
  its `Given · when · then` opening `D<n> —`, or an optional `Deliverable` column — and fails a row
  naming none of the lot's, one naming another, and a deliverable of the lot with no row
  (`D2 has no scenario in the sheet`). A single deliverable's sheet is unchanged (D392).

**In your project**

- **`tests.md`** §5, **`08-quality.md`**, **`commands.md`** and **`RULES.md`** (M14, C12) say
  how a test is quarantined and what nstack reads of it; skipping stays the runner's (D389).
- **The coordination playbook** gains *Group a lot*; the Author posture (`AGENTS.md`,
  `05-workflow.md`, `glossary.md`), `05-workflow.md` §4 and §7, `verification.md`, `project.md`'s
  *What CI checks*, `RULES.md` (K3, K5), `INSTALL.md`'s settings and the pull request template say
  what a lot is and how it is reviewed (D390).
- **`project.md`** says how `--merged` and the empty start branches read a lot's merge, and the
  coordination playbook how they are removed (D391).
- **`05-workflow.md`** §7, `RULES.md` (T2), the coordination and verification playbooks and the
  pull request template's sheet comment say a lot's rows open with their deliverable (D392).

**In this repository only**

- **PDR-0033**, accepted on 2026-12-12: a lot as a trial — one module, one review within the
  unchanged budget, one verifier, rows per deliverable, one squash, a red deliverable taken out;
  its measures and its criterion dated 2027-02-28.

**Migration**

- A pull request that carries several `Deliverable:` lines: name every id at the end of the title,
  `"<what it does> (D<n>, D<m>)"`, keep them within `lot_size` and one module, and open each sheet
  row with its deliverable, `D<n> — Given …`.
- A larger lot ceiling: `nstack config lot_size <n>`, committed before the pull request (it is read
  at the base).

---

## v0.46.0 — 2026-12-12

D384: `nstack agent add` refuses an engine that will be deleted, and an agent whose engine is
gone names its repair. D385, in this repository: the test suite runs outside the agent session it is started in.
D386: no delivered template mentions a real account. D387: a hold renewed at every restart says
its latest session. D388: a test passed only on its retry is named in the record, and fails a
`critical` module (PDR-0029 stage 3, first part).

A minor. Two things can turn red that were green: a pull request whose Verifier line is still the
template's placeholder now fails T2 (it was taken for a person named `handle`), and a `critical`
module whose `e2e` command writes a `flaky.txt` fails its run. In the hour of a release, uv's index
cache may not see it yet: add `--refresh` to `uv tool install`, or `--no-cache` to `uvx`.

**In the engine**

- **`nstack agent add`** refuses an engine running from uvx or `pipx run`, whose interpreter is
  deleted at exit, and names `uv tool install "napkinstack==<version>" --with-executables-from
  pre-commit` or `uv run nstack agent add` in a synced checkout. The agent's gh shim and git
  credential helper test their interpreter first and, when it is gone, print one line naming the
  repair; **`nstack agent status`** lists *engine gone* with who calls it (D384).
- **T2** reads a Verifier line made only of placeholders, the new one and the old `<@handle, …>`
  alike, as no verifier: it fails "no verifier named", and pr-check no longer says the sheet is
  signed (D386).
- **`nstack claim`**, **`nstack plan`** and a delivery's record name a hold's latest session, then
  `(+N earlier)`; a renewal from an earlier session makes it the latest again, sessions compared
  casefolded. The hold and its `Hold-Previous` trailer still keep every session; K5 still matches
  any of them (D387).
- **`nstack e2e`** reads the names a module's `e2e` command writes to `$NSTACK_EVIDENCE/flaky.txt`
  (one per line, any runner), prints `FLAKY [e2e] <module>: <names>`, keeps them in `audit.json`
  as `flaky`, and **`nstack attest`**'s record carries them. At `critical` (or an unknown
  criticality) a run with a flaky test fails, recorded `flaky_refused`; **`nstack new-module`**
  prints the row in the price of `critical` (D388).

**In your project**

- **`INSTALL.md`** says that `agent add` refuses a disposable engine and how an agent whose engine
  is gone is repaired (D384).
- **The pull request template** (GitHub, GitLab, Gitea/Forgejo, plain) and the discovery and
  adoption forms carry placeholders that mention nobody: GitHub no longer notifies a stranger
  named `handle` on every pull request (D386).
- **`project.md`** says what a renewed hold names (D387).
- **`05-workflow.md`** §7 has a machine row, *A test passed only on retry fails the run*, ✔ at
  `critical` alone; **`tests.md`** §5, `08-quality.md` and `09-platform.md` say how a runner hands
  its flaky names to nstack, and that a retry nstack does not see is the reviewer's (D388).

**In this repository only**

- **The test suite** (`platform/tests/run.sh`, pytest) drops the agent session's variables and gh
  shim before it runs, and keeps git's configuration without the person's: started inside
  `nstack agent run`, it runs as it does elsewhere (D385).

**Migration**

- A pull request opened with the old template line `Verifier: <@handle, …>` left as it is fails
  T2 once this version runs: write the verifier, a person's `@handle` or `session <id>`.
- An agent set up from a temporary interpreter: `uv tool install "napkinstack==0.46.0"
  --with-executables-from pre-commit`, then `nstack agent add <name>` again — the App and the clone
  are kept, nothing is clicked.

---

## v0.45.0 — 2026-12-12

D382: `nstack agent add` works in a repository `nstack init` did not make. D383: in an agent's
sparse clone, nstack's commits carry the skills they regenerate or withdraw.

A minor: no rule changes, nothing turns red. In the hour of a release, uv's index cache may not
see it yet: add `--refresh` to `uv tool install`, or `--no-cache` to `uvx`.

**In the engine**

- **`nstack agent add` and `nstack agent status`** read the repository from `origin` on the
  forge's host (https, ssh or scp-like) where there is no `.copier-answers.yml`, the framework's
  own clone among them; answers still win. A feedback draft made in the framework's own clone
  may name the framework (D382).
- **In a sparse clone**, `nstack update`, `nstack update --forge` and `nstack config` stage with
  `git add --all --sparse`, commit, then `git sparse-checkout reapply`: the skills they
  regenerate are in the commit and `.claude/skills/` leaves the working tree again; a failed
  reapply is a WARNING with its command; a git without `add --sparse` is told to upgrade
  (2.37 or later stated) (D383).
- **`nstack skills`** in a sparse clone reads the generated skills the checkout hides from the
  index, stages the removal of one whose playbook is gone or that no declared tool reads, and
  says the commit and the reapply (D383).

**In your project**

- **`INSTALL.md`** says that `agent add` reads `origin` without answers (D382), and what nstack
  commits in an agent's sparse clone and how a person finishes it by hand (D383).

**Migration**

An agent set up with `nstack agent add` from a temporary interpreter (`uvx --no-cache`) has a
`gh` and a git credential helper calling a path that is gone (#739): run `nstack agent add <name>`
again from the installed engine — the App and the clone are kept, nothing is clicked.

---

## v0.44.0 — 2026-12-12

D381: a friction already filed upstream goes there as a comment, and a draft can be withdrawn.

A minor: two `nstack feedback` gestures are added; no rule changes, nothing turns red. In the hour
of a release, uv's index cache may not see it yet: add `--refresh` to `uv tool install`, or
`--no-cache` to `uvx`.

**In the engine**

- **`nstack feedback draft --on <issue>`** drafts a comment on an open upstream issue — `## What
  is new` and `## Evidence` — checked like a report; it is refused when the issue is closed,
  absent or a pull request, and written with a note when the forge does not answer. `feedback
  send` posts it on the issue, or without a GitHub CLI opens the issue's page to paste it;
  `feedback list` names the issue (D381).
- **`nstack feedback drop <draft>`** moves a draft to a `dropped` folder, never sent (D381).
- **The `ask` refusal** says that a person's terminal is one outside any agent's session (D381).

**In your project**

- **`INSTALL.md`**'s feedback paragraph names `--on` and `drop` (D381).

---

## v0.43.0 — 2026-12-12

D380: a person's gesture typed through an agent's tool runs as the agent, and the agent's GitHub
CLI says so.

A minor: an agent's `gh pr merge` and `gh pr review` print a new line on the error output; no
rule changes, nothing turns red.

**In the engine**

- **The agent's GitHub CLI** (`nstack agent run`), on `pr merge` and `pr review`, says in one line
  on the error output that the forge records the agent's App, not a person's, and that a person's
  gesture is made in their own terminal — it refuses neither: an agent may merge or review where
  the project lets it. `nstack agent add` and `nstack agent status` say it (D380).

**In your project**

- **The kernel's *Identity* line** says that what the person types through the agent's tool
  (Claude Code's `!`) runs as the agent; **`INSTALL.md`** gains *Your gestures stay in your
  terminal* (D380).

---

## v0.42.0 — 2026-12-11

D374 to D379: an adoption's go no longer holds an assumption nobody settled; adopting a project
in place is a manual route with a record behind it, ADR-0015; the agent tells its person when a
restart is due; the board's texts say its boundary is the organisation's membership; an agent's
tokens reach every repository its App is installed on, and a run can narrow them; a project
reports a friction with nstack upstream through `nstack feedback`.

A minor: one rule can turn a project red — an adoption whose decision is go with an assumption
still open (C7); an agent may reach more repositories than before, where its App is installed on
more; a new setting, `upstream_feedback`, defaults to `ask`.

**In the engine**

- **`nstack plan`** (and so `fitness`) fails a `docs/project/adoption.md` whose decision is go
  while an assumption row has a question and no *Settled by* (the form's empty row asks
  nothing); **`nstack adopt import`** refuses the same go (D375).
- **An agent's token** asks for every repository its App's installation reaches — the
  installation, chosen by the person on the forge, is the boundary; `nstack agent add` still
  installs on the project's alone. **`nstack agent run --repo <name>`** (repeated, same owner)
  narrows a run to the agent's repository and those named — a guard against a mistake, not a
  boundary; the run checks its repository and those named once before it starts — the App
  still installed, a name the installation does not hold, or another owner's, failing there with
  the gesture; with the forge unreachable it starts and says it checked nothing. The run's start lines and `agent status` say the scope (D378).
- **`nstack feedback draft | check | list | send`** reports a friction with nstack itself upstream:
  the draft carries the request form's sections, the versions and `doctor`'s findings, lists the
  upstream issues that may already say it, and refuses an address, a home path, a secret or the
  project's names. **`upstream_feedback`**: `ask` (default), a person sends each from their
  terminal after reading it; `auto`, the drafter sends it at once with its GitHub CLI — an agent's
  App under `nstack agent run` —, what could not go waiting for the person, who reads and confirms
  it or gets the issue form pre-filled; `off`, nothing. **`nstack doctor`** says a report that
  waits (L12, never a gap) (D379).
- `board.py`'s source comment says what it reads: `MEMBER` is the organisation's membership, read
  access included, not write access (D374).

**In your project**

- **The adoption playbook's stages 2 and 3 and `RULES.md`**: every assumption of a go is
  settled; one nobody can settle is answered "not known", an `R`, its risk a debt (D375).
- **The kernel and `pause-and-resume.md`**: the playbook loads at a work boundary; *When to
  restart* says the agent tells its person — the boundary, what a restart buys, the gesture — and
  goes on if they do; with no budget written it proposes one once a session, the decider's word
  writing it, "none" included (D377).
- `project.md` says the board counts an issue made by an App or by an owner, member or
  collaborator — membership, not write access (D374).
- **`INSTALL.md`** says an agent's reach and `--repo` (D378), and *When the framework is wrong*:
  `nstack feedback` and the `upstream_feedback` setting; the kernel's *Commands* line names it;
  `RULES.md` gains L12; `commands.md` is regenerated; the answers file gains
  `upstream_feedback: ask`, not asked at init (D379).

**In this repository only**

- **ADR-0015, accepted**: a module is always a folder, the root holds only consumed entries
  pointing into it; no in-place verb or lock; a verb only once a second project in place repeats
  a step; `adopt check` with no lock passes, silently for one module (D376).
- ADR-0008 decision 5 clarified: the board's boundary is the organisation's membership, not
  write access (D374).
- ADR-0004 amended: the installation is an agent token's boundary (D378). **PDR-0032, accepted**:
  a project reports a friction with nstack, sent at once or by its person (D379).

**Migration** — only for a project adopted with a go and an assumption row left open: settle it
(*Settled by*), or record the decider's "not known" as an `R`, before `fitness` runs. An agent
whose App is installed on more repositories than its project's now reaches them: narrow a run
with `--repo`, or the installation on the forge.

---

## v0.41.0 — 2026-12-11

D367 to D373: every command says what it is for, when, and an example, and a generated reference
serves an agent that cannot run nstack; the board no longer takes an outsider's issue for the
display; adopting a project in place, on a branch of its own repository, gets its criteria from
the framework adopting itself.

A minor: no rule is added that can turn a project red; a new handbook file,
`.nstack/handbook/commands.md`, arrives with `nstack update`.

**In the engine**

- **Every command's `--help`** says what it does, "Use it when", and "Not for … (use nstack X)"
  where a neighbour is taken for it, then examples the parser accepts and the usual next
  command; command lines are short and carry no rule code, every argument is described (D371).
  `claim --person`: an agent asks its person's handle once, git's user being a person's own
  default; `adopt` is not for a project whose root its users consume (D372, D373).
- **`nstack board`**: a deliverable's marker counts only on an issue an App made or a person the
  forge reads as `OWNER`, `MEMBER` or `COLLABORATOR`; any other issue is a person's, never
  rewritten or closed. A hand run by a person whose membership is private is not counted: the
  workflow's run is the way (D367, D370).
- An update's warning no longer promises to remove a project's own `.gitignore` line (D369).

**In your project**

- **`.nstack/handbook/commands.md`**, new: every command's help, generated from the parser, for
  an agent that reads the repository without running nstack; the kernel's *Words* line names it
  beside `nstack <command> --help`; each `RULES.md` family names the command that runs it;
  `INSTALL.md` points at it (D371).
- **The adoption playbook and form**: a *Route* field and section 4 per route; on the route in
  place, a file both the source and the framework have gets a default for the decider to confirm
  in one table — a seat keeps the source's, a method file takes the generated one — and the
  route writes each module's description and the module map, `fitness` green before its pull
  request; the labels and token at setup (D368, D369, D373).
- **Adoption's stage 5**: each sentence checked against the files `04-ai-context.md` §7 names; an
  answer the agent settled is shown at the read-back, never cited as the decider's; what the
  adoption makes false in the source's own documents is corrected; one criticality per module;
  the fresh-session test asks only what a future task needs (D373).
- `project.md` and ADR-0008 say which issues the board counts (D367, D370);
  `pause-and-resume.md` runs `nstack agent status` only for an agent (D372).

---

## v0.40.0 — 2026-12-09

D361 to D366: PDR-0029's second stage — a re-read of the same commit keeps every step that reads
only the tree, the history and the base, so the sheet's re-read after the verifier signed takes
seconds —; PDR-0031's second stage, a tooling review; the coordinator posture for a project run by
several agents; heavy checks kept apart by a named machine lock; and an unframed project's
loading order.

A minor: no rule is added that can turn a project red; a new playbook pair and their skills
arrive with `nstack update`.

**In the engine**

- **`nstack attest`**: on the same commit, base commit, engine and person, a step that passed in
  the commit's record and reads only the tree, the history and the base is kept, each naming its
  run (`kept_from`): the hooks on every file, the secrets in the history, the review budget when
  the labels are the same, and the fitness functions on the same day only, since some of their
  rules read the date. The session-link step and the test sheet's check always run. A check all
  of whose steps are kept says *kept from the record of*; one partly kept names the steps run.
  `--again` runs everything; a void keeps nothing, and `pr-check` refuses a head whose record
  keeps a step from a voided run. Measured: a module whose checks take 5 minutes, re-read in
  0.5 s (D362).

**In your project**

- **The kernel** (`AGENTS.md`), still 250 lines: the loading order loads what exists — a file
  not written yet is skipped (D363); the *Posture* paragraph names the **coordinator** (D364);
  the trigger table gains `tooling-review.md` (D361) and `coordination.md` (D364).
- **`tooling-review.md`**, a new playbook and skill: the tools a product needs, at discovery and
  adoption, and agent-side tools only against a cost the project measured; live primary sources,
  "none" a valid answer, the decider's choice written in the tooling profile; an agent never
  installs. The discovery form gains *Product tools*; the glossary *Tooling review* (D361).
- **`coordination.md`**, a new playbook and skill: where several agents work, one may name each
  author its deliverable — which the author claims from its own session —, name each change's
  verifier (a fresh session, never its author), land in `05-workflow.md` §4's order, one at a
  time, and be the only voice to the decider, once per milestone. `05-workflow.md` §10 and the
  glossary carry the posture; PDR-0002 clarified (D364).
- `04-ai-context.md` §5, the boundary rule: **one writer per module's files at a time** —
  distinct modules, or distinct held deliverables of one module merged one at a time (D364).
- `04-ai-context.md` §3: a project fresh from `nstack init` loads nothing at steps 2 to 5; an
  unframed one loads what is there; discovery or framing is loaded only when the task is one (D363).
- The tests playbook: heavy checks other than `nstack e2e` — builds, browser-driven tests, whole
  suites — that collided on a machine run under a **named machine lock**, taken by the command
  the manifest declares with the machine's own tool, never by precaution; it waits and says for
  whom, lets go when killed, never waits for itself. A Linux `flock` example, tested; nstack
  ships none and checks none (D365, D366).
- `07-governance.md` §7, `05-workflow.md` §4 step 4 and `INSTALL.md` say what a re-read keeps (D362).

---

## v0.39.0 — 2026-12-09

D348 to D360: three product decisions accepted — PDR-0029 (many pull requests on one slow module
land in order), PDR-0030 (the forge gates only on what a listed party reports), PDR-0031 (a
project's tools are reviewed against its needs) —; their first stages: landing in order by hand,
verified once at the turn, with or without a forge, and an agent-side tool treated as a
dependency. `nstack attest` says why a module's checks ran, refuses before any check what would
fail after them, and a repository with no remote measures against its own `main`.

A minor: no rule is added that can turn a project red; a repository with no remote changes its
default base.

**In the engine**

- **`nstack attest`**: a module's checks that ran rather than being kept say `run in full —` and
  why — asked again, what they read could not be told, an engine whose code is not named, or no
  passed run of the same inputs by this engine and person within 7 days and 20 commits; a kept
  run already said `kept from` (D358).
- **`nstack attest`, `pr-check`, `pr-scope`, `compat`**: in a repository with no remote at all,
  `--base` defaults to its own `main` (`origin/main` otherwise, unchanged). A base not found says
  *no remote, `--base main`* there, the fetch depth elsewhere; `attest` refuses such a base before
  any check (D358).
- **`nstack attest`, `attest --void`**: with no git identity, nothing runs — the record is a note
  git writes in your name —, and the Action gives the two `git config` commands. Before, the run
  was spent, then a traceback (D360).

**In your project**

- `05-workflow.md` §4, *Many pull requests ready on one slow module*: one lander; first ready,
  first landed — reviewed, signed, its checks green, the author's *ready to land*; one turn at a
  time, the others untouched; a turn lapses after two hours idle; a red landing attest leaves the
  order, unless the failure is the default branch's own: its fix lands first, the turn kept. The
  order is never a file on the default branch (D355, D359).
- `05-workflow.md` §4, *Verify at the turn, once*: the default branch merged in, one landing attest
  — a module's checks kept when nothing they read moved and the same person attests —, the
  verifier re-signs on its record where a sheet is owed, running nothing again. With no forge: the
  lander's list holds the order, the lander squashes, the merge's message names the attested head
  and who approved (D355, D359).
- `08-quality.md`, the tests playbook: the runner may retry a failed test once, bounded and named
  in the pull request, never at `critical`; a test named twice in a month is quarantined (D355).
- The verification playbook: at a landing turn, re-sign on the landing attest's record; mutants
  only on what moved since the signed commit (D355).
- `04-ai-context.md` §3: an agent-side tool — hook, proxy, server, output filter — is a
  dependency, chosen by the decider, never installed by an agent. A project-shared `.mcp.json`
  stays ignored unless a decision record allows it: servers pinned, no secret, no workstation
  path, the `.gitignore` line removed in that record's pull request (D356). `nstack update` never
  adds that line back by itself; where the framework changed the lines next to it, the update
  stops on a conflict in `.gitignore`: keep the framework's new lines, without `.mcp.json` (D357).
- The tooling profile's choice criteria: for an agent tool, an effect measured by someone other
  than its vendor, and the declared agent tools it works with; `security.md`'s supply-chain table
  gains the row (D356).
- INSTALL: the no-forge section says the default base; the command list, that a record is a git
  note in your identity and module checks are kept for the same person (D358, D360).

**Migration.** None required. A project that shares `.mcp.json` by a decision record meets a
conflict in `.gitignore` on this update: keep the framework's new comment, without the
`.mcp.json` line.

---

## v0.38.0 — 2026-12-08

D344 to D354: the CI's required checks are taken only from GitHub Actions, a merge queue runs
them, a signed sheet's re-run no longer leaves the newest run cancelled, the pre-push identity
check reads only what a push can carry; a split deliverable may be a stack, whose parts are judged
by the default branch's rules; a session restarts at a work boundary; an intent file is read as an
input. Three product decisions are proposed, not yet accepted: PDR-0029 (many pull requests on one
slow module land in order), PDR-0030 (the forge gates only on what a listed party reports),
PDR-0031 (a project's tools are reviewed against its needs) — nothing of them is built (D348–D350).

A minor: G4 and G22 can turn a project red.

**In the engine**

- **`nstack settings`** writes each of the five CI jobs pinned to the GitHub Actions App, its id
  read from the forge (`/apps/github-actions`; GitHub Enterprise Server has its own); unread, they
  are written with any source and a G4 note says what to set (D345).
- **`nstack doctor`, G4**: fails a CI job required from any source or from another App — an agent
  App holding Commit statuses: write could otherwise post it green. A required
  `nstack / local checks` is said, never a gap: pinned, or any source where several identities
  attest (D345).
- **`nstack doctor`, G22**: accepts a merge queue only where the project's three workflows
  trigger on `merge_group`, else a gap whose action is `nstack update`; a queue with
  `nstack / local checks` required is a gap, since nothing posts that status on the commit a
  queue makes (D346).
- **`nstack pr-check`** on GitHub, for a pull request whose base no rule covers — a part of a
  stack, opened on the part below —: reads the default branch's rules to know whether
  `nstack / local checks` is required, as the part's landing will be judged. Before, it judged the
  record itself and failed A1 at the push of every part above the bottom (D351).

**In your project**

- `governance.yml`, `module-checks.yml` and `pull-request.yml` trigger on `merge_group`: on a
  queue entry the tree is judged again against the group's base, and the pull request's own jobs
  are skipped, counted passed (D346).
- `sheet-signed.yml`: after its re-run, a newer run of the check that the re-run cancelled is
  re-run in its place (D344).
- `.nstack/fitness-before-push.sh`: nstack's own push of one ref is read alone; a local branch
  whose upstream is gone is not read; a commit GitHub made (`GitHub <noreply@github.com>`) is not
  counted (D347).
- `05-workflow.md` §4: a split deliverable as a stack — each part reviewed, signed and attested
  against the part below (`nstack attest --base origin/<the part below>`), one turn for the stack,
  landed from the bottom; GitHub's stacked pull requests, gh-stack, Graphite, Git Town and Gerrit
  named as ways, none required (D351).
- The pause-and-resume playbook: the context budget is a signal, a fraction of the tool's window;
  past it a session restarts at the next work boundary — a pull request merged or handed to its
  verifier, a deliverable done, before a wait longer than the prompt cache; the note gains a
  *Hypotheses* line (D353).
- The discovery and adoption playbooks, 06-decisions, the glossary: an intent file
  (`intent/<change>.md`, `INTENT.md`) is an input, kept unchanged in `docs/project/inputs/`, never
  generated; it may be the idea file of `nstack discover` (D352, D354).
- RULES G4 and G22, `07-governance.md` §7, INSTALL (the checks' source, App permissions, the
  pre-push check's scope), the verification playbook.

**Migration.** Run `nstack doctor`: it names any CI check required from any source. Fix it with
`nstack settings --apply`, which writes a second ruleset, pinned (GitHub requires every rule
layered on the branch; remove the unpinned one by hand afterwards), or set each check's source to
GitHub Actions in the ruleset. `nstack update` brings the `merge_group` triggers; a queue with
`nstack / local checks` required is turned off.

---

## v0.37.0 — 2026-12-08

D343: a pull request's title must name its deliverable as the squash leaves it on the main line,
and a merge whose message names it in no way `deliver` reads can still be recorded, by name.

A minor: K3 can turn a pull request red.

**In the engine**

- **`nstack pr-check`, K3**: fails a title from which `deliver` would not read the deliverable,
  with the exact form as action — `D<n> — …` or `… (D<n>)`; `D<n> (k/n) — …` is read, a scope
  before the id (`shell D153: …`) is not. On GitHub, a pull request of one commit is checked on
  that commit's subject too, which the squash takes then. The title comes from `PR_TITLE` or
  `--title`; with neither, it is not checked. A `Revert`/`Reapply` title is read through what it
  reverts.
- **`nstack deliver D<n> --merged <commit>`**, repeatable: names a merge on the main line since
  the cycle started, alive, naming no other deliverable — one merge for two deliverables only as
  the cycle names its pull request. The record keeps it (`Hold-Merged: <commit> #<n>`) and cites
  it: a revert of it takes the record down, even beside another live merge. Only a commit id is
  taken, never a revert; `--write-states` refuses it. A refusal, a criterion's too, lists the
  cycle's merges that mention the id.

**In your project**

- The GitHub workflow `pull-request.yml` passes the title as `PR_TITLE`; the pull request
  template's title says the form. RULES K3, `project.md`, `framing.md` §4, the kernel's step 12,
  CONTRIBUTING, INSTALL.

**Migration.** Rename an open pull request whose title puts a scope before the id:
`shell D153: …` → `D153 — shell: …`. `nstack update` brings `PR_TITLE`; until then K3 does not
read the title. A deliverable merged under such a title is recorded with
`nstack deliver D<n> --merged <commit>`.

---

## v0.36.0 — 2026-12-08

D341, D342: a project declares the agent tools it uses, and its adapters, skills folders and
`doctor` L11 follow that one answer (PDR-0028, ADR-0014). D340: a project's context files are
kept by the events that change them, not only at adoption.

A minor: `nstack doctor` can turn red where it was green (L11).

**In the engine**

- **`nstack init --agents`, `nstack adopt start --agents`, `nstack config agents "<list>"`**: the
  `agents` answer, a comma-separated open list (`claude-code, codex, gemini-cli`…), asked at init
  at a terminal, empty otherwise. `nstack config agents ""` withdraws it; on a project that never
  answered, it changes nothing.
- **`nstack skills`**: `.claude/skills/` only when `claude-code` is declared, `.agents/skills/` when
  any other tool is, both while the answer is empty. Generated skills leave a folder no declared
  tool reads; a person's own stay. S3 fails on generated skills left there. `nstack config agents`
  regenerates them in its branch's commit.
- **`nstack doctor`, L11**: a declared tool's adapter missing or not naming `AGENTS.md`; a
  `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` at the root or in a module without an
  `@AGENTS.md` line, whatever the answer; an `agents` answer that is no comma-separated list. An
  unknown tool, or an adapter left behind, is said, never a gap.

**In your project**

- `copier.yml` asks `agents`. `.gemini/settings.json` is written only for `gemini-cli` and
  `.aider.conf.yml` only for `aider`, and removed when the tool leaves the answer.
- `04-ai-context.md` §3 says which tools read `AGENTS.md`; §7 says how a context file is written
  and the four events that change it (D340). Kernel §9 holds the correction rule. The ADR and PDR
  forms gain *Context files this changes*. The adoption interview asks the agent tools. The tooling
  profile gains *Agent tools* (Claude Code from v2.1.281). RULES L11, INSTALL, CONTRIBUTING.

**Migration.** Nothing until you answer: an update writes `agents: ''`, no adapter, both skills
folders. If `nstack doctor` names a `CLAUDE.md` under L11, add the line `@AGENTS.md` at its top
and keep the rules in `AGENTS.md`. Then, on a branch: `nstack config agents "<your tools>"`.

---

## v0.35.13 — 2026-12-07

D337: `doctor` and `settings` read every ruleset's `pull_request` rule as GitHub applies them,
the strictest of each, and a hold is covered by any one ruleset nobody bypasses. D339: T2 no
longer refuses a Dependabot, Renovate or pre-commit.ci pull request for commits that name no
session.

A patch: nothing that was green turns red.

**In the engine**

- **`nstack doctor`, `nstack settings`**: when several rulesets bring a `pull_request` rule to
  the default branch, each setting is read at its strictest — the highest count of approvals, a
  flag on when one rule turns it on (G2, G3, G13, G21). Before, the first rule alone was read:
  behind an older, laxer ruleset these said missing and `settings` planned the checklist again.
  G20 holds when, for each of deletion and force-push, one ruleset nobody may bypass refuses it
  on the holds — a ruleset of the project's own counts; one bypassable ruleset no longer makes
  it missing whatever another holds.
- **`nstack pr-check`, T2**: a commit of `dependabot[bot]`, `renovate[bot]` or
  `pre-commit-ci[bot]` without an `Agent-Session` trailer is no longer an agent's commit that
  names no session — that automation runs no session. Those accounts still count as authors.
  Any other bot, `github-actions[bot]` included (an agent run in a workflow commits as it),
  still fails.

**In your project** — 2 files

- **`.nstack/handbook/INSTALL.md`**: the claim that a ruleset's `**` stops at a slash is
  withdrawn; a ruleset of your own that already covers the holds counts, when nobody may bypass it.
- **`.nstack/handbook/05-workflow.md`** §7: names the automation whose commits need no session.

**Migration**

- None.

---

## v0.35.12 — 2026-12-07

D334: `nstack update` no longer says a version just published is not on PyPI yet. D335: a test
no longer fails when the run crosses midnight. D336: adoption's context files are written from
the interview, each sentence cited, read back, and kept by the corrections that follow.

A patch: nothing that was green turns red.

**In the engine**

- **`nstack update`**: whether the version it lays is published is asked of that version's own
  page on the registry, `/pypi/napkinstack/<version>/json`. The project page it read before is
  served by PyPI's CDN up to 15 minutes old, so the note "not on PyPI yet" could show right after
  a release.

**In your project** — 1 file

- **`.nstack/playbooks/adoption.md`** §5: the method files stay the template's, and a source's
  own `AGENTS.md` or `CLAUDE.md` is study material; every sentence of a context file cites an
  interview answer or a study claim, `(R2)`, `(C7)`; only what nothing else states; the decider
  reads the text back; the verifier, in a fresh session, answers the interview from the files
  alone; the context pull request adds to `docs/project/rules/always.md` the rule that a
  correction of an agent becomes a sentence of the context file.

**Migration**

- None.

---

## v0.35.11 — 2026-12-07

D333: what v0.35.10 changed is stated where a project reads it — no behaviour of the engine is
left to its code alone.

A patch: nothing that was green turns red.

**In the engine**

- Nothing changes in the code.

**In your project** — 4 files

- **`.nstack/handbook/project.md`**: code in backticks is never the template's words; on its start
  day, a cycle's merges count from the commit that accepted it that same day; what `nstack claim`
  does with an earlier cycle's branch of the same id (named, the way back, the archive command,
  never taken nor deleted).
- **`.nstack/handbook/02-modules.md`** §5 and **`.nstack/handbook/RULES.md`**: what the template's
  words are for M2 and C7; C10 leaves a decision's fallback paragraph out.
- **`.nstack/playbooks/framing.md`**: start-day merges before the accepting commit are carried over.

**Migration**

- None.

---

## v0.35.10 — 2026-12-06

D328: C4 reads code in backticks as code. D329: Sheet signed never waits on the runner. D330: a
cycle framed on its start day leaves that morning's merges to the cycle before. D331: `claim`
never takes an earlier cycle's branch of the same id. D332: C10 leaves a decision's fallback
paragraph out of the criterion it reads.

A patch: nothing that was green turns red.

**In the engine**

- **C4** sets code spans aside before it looks for the template's placeholder: a criterion naming
  `` `<select>` `` is no longer refused; a bare placeholder beside a code span still is (D328).
- **Merges of a cycle**: on its start day, a cycle's merges are those after the commit that made it
  `accepted` on the default branch, wherever merges are read — `claim`, `deliver`, `show`, the
  recorded delivery (D330).
- **`nstack claim`**: a `d<n>-` branch titled otherwise whose every copy, here and on the remote,
  holds only work from before the last closure is an earlier cycle's — named with the way back and
  a literal archive Action, never taken, never deleted; its pull request hears nothing of the hold
  (D331).
- **C10** leaves out a decision's fallback paragraph — *What we do if it is not*, *If the criterion
  is not met* — so a cycle or a date named there is never read as due (D332).

**In your project** — 5 files

- **`.github/workflows/sheet-signed.yml`**: a run not completed is cancelled, then re-run at once;
  the job never waits for a run and stops within 5 minutes; a cancel that does not land says to add
  the `verified` label (D329).
- **`.nstack/playbooks/verification.md`**: says the same (D329).
- **`.nstack/forms/adr.md`**, **`.nstack/forms/pdr.md`**, **`.nstack/handbook/06-decisions.md`**: the
  fallback paragraph is not read by C10 (D332).

**Migration**

- None.

---

## v0.35.9 — 2026-12-06

D325, D326: the adoption playbook adopts a project whose root its users consume, in its own
repository, and keeps a source already laid out in the engine's module folders. D327: the
product names the adopter of an existing project and three invariants.

A patch: nothing that was green turns red.

**In the engine**

- Nothing changes in the code. The package's description says who the product is for (D327).

**In your project** — 2 files

- **`.nstack/playbooks/adoption.md`**: a source whose root its users consume (a template rendered
  from its root, an Action, a package read at a tag) is cut into modules in its own repository,
  on a branch the decider merges, its consumed root entries kept and pointing into the modules,
  its equivalence proven from the oldest version it supports (D325). The study says first whether
  the source already maps onto the engine's module folders (`modules`, `services`, `apps`,
  `packages`, `contracts`, `platform`); such a source is kept as laid out (D326).
- **`.pre-commit-config.yaml`**: zizmor 0.40.0 and check-jsonschema 1.33.1, pinned by commit.

**Migration**

- None.

---

## v0.35.8 — 2026-12-06

D324: on a Mac, the format hook no longer refuses every commit. D323: adopting a project starts
reliably from an agent's run, and its interview goes from the product to the code. D321: T1
names the author's move for a scenario the signed sheet removes.

A patch: nothing that was green turns red.

**In the engine**

- **`init` and `adopt start` with no terminal** (D323): an agent's run is told which answers to
  give (`--project-name`, `--owner-team`, `--github-repo` or `--repository`) before anything is
  generated, instead of Copier's flagless refusal.
- **A commit git refuses at `init` undoes the generation** (D323): the folder is left as it was,
  and running again is the whole answer; `adopt start` no longer leaves its source unrecorded.
- **`adopt check`** says a change found during adoption waits as a debt until the context pull
  request (D323).
- **pr-check's T1** names the author's move, the description's edit, for a scenario the signed
  sheet removes, and the re-signature for the rest (D321).

**In your project** — 4 files

- **`.nstack/format-before-commit.sh`**: its `case` arms take the `(pattern)` form. macOS's
  `/bin/sh`, bash 3.2, refused the old form inside `$(…)` and failed every commit (D324).
- **`.nstack/playbooks/adoption.md`**, **`.nstack/forms/adoption.md`**: the study asks the decider
  only about the product and derives the technical; the interview announces itself, carries a
  proposal per question and a short example on request, and records each answer rewritten and
  confirmed; answers are numbered `R`, scenarios `S` (D323).
- **`.nstack/handbook/05-workflow.md`**: a scenario the signed sheet removes is the author's to
  take out of the description (D321).

**Migration**

- None. A project on a Mac that could not commit since 0.35.5 commits again after the update.

---

## v0.35.7 — 2026-12-06

D319: on GitHub, the verifier's gesture is the signature alone. Posting the signed test sheet
re-runs the sheet check; no label, no click (ADR-0013).

A patch: nothing that was green turns red. The new workflow is no required check, and the
`verified` label still starts the check.

**In the engine**

- **pr-check's G11 and T2 warnings say the new way** (D319): posting the sheet starts the check
  again on GitHub, the `verified` label where it does not.

**In your project** — 7 files, on GitHub only for the first

- **`.github/workflows/sheet-signed.yml`**: new. When a comment or a review holding a `Verifier:`
  line is posted, it re-runs the latest *Test sheet and cycle* run of the pull request's head,
  as an attempt of that run, so the signature is read. `actions: write` and
  `pull-requests: read`; no checkout, no action, no comment text in a shell. Off GitHub it is
  not written, and the description's sheet is judged as before.
- **`.github/workflows/pull-request.yml`**, **`.github/pull_request_template.md`**: a comment.
- **`.nstack/playbooks/verification.md`**, **`.nstack/handbook/05-workflow.md`**,
  **`.nstack/handbook/glossary.md`**, **`.nstack/handbook/INSTALL.md`**: what is above; a
  self-hosted runner (`NSTACK_RUNS_ON`) needs the GitHub CLI, `gh`.

**Migration**

- None. A verifier agent's procedure may drop the label step: signing is enough on GitHub. An
  organisation that caps workflow permissions below `actions: write` keeps the label.

---

## v0.35.6 — 2026-12-06

D317 and D318: an existing project is adopted, not rebuilt (PDR-0027, ADR-0012), and `deliver`
says whose merge an answer is.

A patch: nothing that was green turns red. `nstack adopt check` passes where there is no
adoption lock, which is every project not adopted with this version.

**In the engine**

- **`nstack adopt`** (D318, PDR-0027, ADR-0012). An existing project taken over from a source
  that is read, never written:
  - `nstack adopt start <source> <folder>` creates the project as `init` does and records the
    source, relative to the project, and what it is read at: a commit, or a date and a tree hash.
  - `nstack adopt import <name> --from <folder> --owner … --criticality …` imports one module of
    the decided cut into `modules/<name>/` on the local `main`, before its first push: unchanged,
    with its history rewritten by `git filter-repo` (a new pinned dependency), or as one commit
    for a folder with none. It writes the module's description beside the code and commits a
    lock: every file's digest and, with `--output '<build>'`, the digests of what the build
    writes, built in the module's folder of each side's whole tree. A difference of the output
    that the project around the module causes is refused unless the decider accepts it,
    `--accept '<path>=<why>'`. The import refuses anything short of the decider's go, dated, by
    one person's GitHub handle.
  - `nstack adopt check [module]` compares each imported module with its lock and names each
    difference; `Module checks` runs it.
- **`deliver` says whose merge an answer is** (D317). A merge of another deliverable that holds
  a criterion too is refused, naming its deliverable and the way: the cycle file names it in the
  deliverable's section, beside its state, or on a table's row with its id.

**In your project** — 7 files

- **`.nstack/playbooks/adoption.md`**, **`.nstack/forms/adoption.md`**: new — the study with
  evidence, the interview, the module cut, the import and its equivalence, the context.
- **`.nstack/check-modules.sh`**: `nstack adopt check` after a module's `test`.
- **`.nstack/skills.yaml`**, **`AGENTS.md`**, **`.nstack/handbook/project.md`**,
  **`.nstack/handbook/INSTALL.md`**: the adoption playbook named; what D317 says above.

**Migration**

- None. To take over an existing project: `nstack adopt start`, then
  `.nstack/playbooks/adoption.md` with your agent.

---

## v0.35.5 — 2026-11-30

D312 to D316: what a consumer project met with cycles, deliveries, updates, formatters and
attests. A cycle's approval says what it accepts; a deliverable's parts deliver it; a module's
formatter runs at the commit.

A patch: nothing that was green turns red. Every addition is a warning or optional.

**In the engine**

- **A cycle left proposed is said not accepted by its approval** (D312, C11, a warning on the
  check). A pull request that leaves a cycle `proposed` with no `accepted_on`, in a framed
  project, is told that approving it accepts nothing, with the gesture: `accepted_on` while a
  cycle runs, else `status: accepted` and its start.
- **The refusal off the default branch says the way back** (D313). `nstack update`,
  `update --forge` and `config` say: `git switch main`, or in a worktree beside the one that
  holds it `git switch --detach main`; the command makes its own branch, so make none before.
- **A deliverable's part titled after its id delivers it** (D314). `nstack deliver` and
  `nstack plan` read "D126 3c —", "D121 4a —", "D123 (a) —", "D122b-1:" and "(D126 3c)" as
  D126, D121, D123, D122. Words after the id stay a mention: "D12 is next —", "D7 (wip) —".
- **An attest or a pr-check that reads no pull request says which sheet it judged** (D315). On
  GitHub, with a sheet in play and no pull request read (no token, no number), the
  description's sheet is judged and this is said, not left silent; the forge's run judges the
  sheet the verifier signed in a comment.
- **A module's formatter runs at the commit** (D316). A new optional verb, `format`: the
  formatter's check alone, writing nothing, building nothing (`cargo fmt --check`,
  `ruff format --check`, `prettier --check .`). The pre-commit hook `nstack-format` runs it on
  the modules whose files are staged; `Module checks` runs it after `bootstrap`, before
  `check`. Where nstack, an engine without the verb, or the module's tool is missing, the hook
  says so and lets the commit go: CI judges.

**In your project** — 10 files

- **`.pre-commit-config.yaml`**: the `nstack-format` hook.
- **`.nstack/format-before-commit.sh`**: new.
- **`.nstack/check-modules.sh`**: `format` after `bootstrap`.
- **`.github/workflows/module-checks.yml`**: a comment.
- **`.nstack/handbook/09-platform.md`**, **`RULES.md`**, **`project.md`**, **`INSTALL.md`**,
  **`.nstack/playbooks/framing.md`**, **`.nstack/playbooks/verification.md`**: what is above.

**Migration**

- Optional: move each module's formatter check out of `commands.check` into
  `commands.format` (`cargo fmt --check`, `ruff format --check`, …), so it runs at the commit
  as well as in CI. A module that declares no `format` is unchanged.

---

## v0.35.4 — 2026-11-29

D311: what a consumer project met with its agents' clones. An agent's commit no longer stops in
the sandbox's mask over its skills.

A patch: nothing that was green turns red.

**In the engine**

- **An agent's skills get their skip-worktree bit back at each run** (D311). Since D261 a sparse
  checkout leaves `.claude/skills/` out of an agent's clone, which Claude Code's sandbox masks.
  git clears a skill's skip-worktree bit whenever its file is present, even for a moment. The
  skill then shows as deleted, and pre-commit's stash, writing it back into the mask, stopped the
  commit with "Device or resource busy". `nstack agent run` checked the patterns only. Now a skill
  outside them that is absent from the working tree gets its bit back, in the index alone, also
  while the sandbox's placeholder stands. A skill the working tree holds, or one in conflict,
  stays as it is and is said kept.

**In your project** — no file changes.

**Migration**

- None. An agent's clone whose skills lost the bit is healed at its next `nstack agent run`.

---

## v0.35.3 — 2026-11-29

D308 and D309: what a consumer project met with agents' merges and with signed sheets; setup-uv 10.4.0 (#577). An
agent's commit that names no session is refused before it leaves, even on a branch older than
the rule; a verifier's own tables after the sheet are no longer read as its rows.

A patch: nothing that was green turns red. What H2 refuses at a push, pr-check's T2 refused
already in CI; H3 is a warning.

**In the engine**

- **At a push in an agent's session, `nstack hygiene` refuses the agent's own commits that name
  no `Agent-Session`** (D308, H2). An agent's `git merge --no-edit`, on branches made before
  v0.35.0, made merge commits naming no session: the commit-msg hook a branch carries is as old
  as the branch, and T2 said it only at the sheet, a branch rebuilt. The pre-push script of every
  version calls `nstack hygiene` last, so the workstation's engine judges, whatever the branch
  carries: in an agent's session (`NSTACK_AGENT`), a commit the remote lacks, authored and
  committed by the agent's own identity, that names no session, merges included. A person's
  commits, and what the remote holds — `refs/nstack-remote/` included —, are not asked. Outside a
  push (CI, `nstack fitness`), nothing changes.
- **A branch that records an older NapkinStack version than the default branch is told to
  merge it** (D308, H3, a warning): its hooks and checks are its version's, not the project's.
- **The test sheet's rows are its own** (D309). In a comment no template heading ends the sheet:
  a table the verifier added after it — the mutants it killed — was read as scenarios, and T2
  failed. A table GitHub renders apart, its own header over a delimiter line, is left out now;
  rows after a blank line are still the sheet's, so a failed one fails. A comment written with
  CRLF line endings, as a browser may send it, no longer hides its sheet.

**In your project** — 7 files

- **`.nstack/handbook/RULES.md`**: H2 and H3.
- **`.nstack/handbook/07-governance.md`** §3: what is read at a push, and why there.
- **`.github/workflows/*.yml`** (5 files): `astral-sh/setup-uv` v10.4.0.

**Migration**

- None. An agent pushing commits that name no session is now refused at the push, with the way
  to name them, instead of at the sheet.

---

## v0.35.2 — 2026-11-29

D310: what a consumer project met running agents with Claude Code 2.1.332. An agent's session
starts with no one at the keyboard again.

A patch: nothing that was green turns red. Only the names of the project's skills change, in an
agent's session alone.

**In the engine**

- **`nstack agent run <name> -- claude` hands the project's skills to Claude Code as a plugin of
  the session** (D310, #578). Claude Code 2.1.332 asks its trust question — *Adding a new
  directory … Is this a directory you created or one you trust?*, `No, exit` the default — at
  every start for the folder the skills were given in with `--add-dir`, so an unattended agent
  never began. The default branch's skills are now laid in the agent's own folder as a plugin
  (`.claude-plugin/plugin.json`, `skills/<skill>/`) and passed with `--plugin-dir`, the path
  Claude Code documents for a program handing a session skills: no screen, nothing stepped
  around. A committed link that climbs out of the skills is refused, and the agent starts
  without them, said; so is an archive that holds no skill.

**In your project** — 1 file

- **`.nstack/handbook/INSTALL.md`**: in an agent's session, the project's skills are named
  `project:<skill>`, from their folder (`/project:tests`); Claude Code still picks one by its
  description.

**Migration**

- None. A person's own Claude Code session, outside `nstack agent run`, keeps the skills' names.

---

## v0.35.1 — 2026-11-29

D306 and D307: what a consumer project met taking v0.35.0. An update run in an agent's sandbox
refuses before it changes anything, and an update says what is left to people once merged.

A patch: nothing that was green turns red. The commands that refuse now did not work there
before (they left the project between two versions); the rest is said, or warned.

**In the engine**

- **`nstack update`, `nstack update --forge` and `nstack config` refuse in an agent's sandbox
  before they change anything** (D306, #572). Run inside a sandbox, an update merged around the
  paths it protects and broke at `git add` (`.mcp.json: can only add regular files`), with
  framework files deleted on the update branch. Each command now tries what the session can
  write — an entry made and removed in git's folder and the tree's root, each tracked file opened
  to append and never truncated, the devices a sandbox mounts beside tracked files — as any
  agent tool's sandbox decides it (a read-only mount, Landlock, Seatbelt), never by the
  permission bits alone. It names the paths, git's folder first, and the way out: a sandbox's
  protection, the person in a terminal of their own outside the agent's session, or the
  decider; a file its own mode closes, `chmod u+w`; a file another program holds (a running
  program of the tree, a file locked on Windows), close that program. Not asked: the skills
  folders, sparse paths, submodules, links, and the fifos and sockets a project's tools leave.
  `update` and the change of forge also undo a merge stopped midway, as `config` did.
- **An update says what is left to people once merged** (D307, #574): `nstack update` ends
  with *After the merge* — on each workstation `bash .nstack/install-engine.sh`, which pre-push
  otherwise refuses behind the project's version; on GitHub, `nstack settings` (`--apply` under
  your own credential) for what the new version adds, a label or a rule. A conflict's refusal
  says it too. pr-check reads whether the repository has the `verified` label, in the query it
  already makes, and warns `[G11]` on a pull request that owes a sheet while it is missing.

**In your project** — 1 file

- **`.nstack/handbook/INSTALL.md`**: the commands that rewrite the framework's files refuse in
  an agent's sandbox, and how they are run outside it; once an update is merged, each
  workstation runs `install-engine.sh`, and on GitHub `nstack settings --apply` makes what the
  version adds.

**Migration**

- **Run `nstack update` outside the agent's sandbox**, in a terminal of your own: inside it, the
  update now refuses and names the paths, instead of leaving a half-merged branch.

---

## v0.35.0 — 2026-11-28

D297 to D305: what a consumer project's agents met over two days. The verifier signs the test
sheet in a comment of their own; an agent's merge names its session; a contract named in a code
comment is no read; an agent follows its repository's rename and keeps its person's settings.

This is a minor version: a pull request that was green can turn red. An agent's merge commit
with no `Agent-Session` trailer now leaves a session verifier untold from the author (D301), and
a sheet signed in a comment must hold every scenario of the description in its words (D305).

**In the engine**

- **The verifier signs the sheet in a comment or a review of their own** (D305, #562, PDR-0026).
  The description is edited by author and verifier alike, and an edit made from an older copy
  erased a filled sheet. `pr-check` judges the latest comment or review holding a filled
  `## Test sheet` posted by a verifier it names — a collaborator's own account, or an agent's App
  for `session …` — never edited since (a correction is a new comment), not a dismissed or
  pending review. Every scenario the description lists must be in it, in the same words (T1);
  the verifier's earlier signatures are the sheet's history (T4). A sheet not counted is said,
  with why. The `verified` label starts the run, since a comment starts none (D218); it joins the
  forge's labels (G11). Where checks are attested, `nstack attest` reads the signed sheet itself,
  hands it to its pr-check and records its rows.
- **An agent's merge names its session** (D301, #557). T2 reads the pull request's merges for
  their session: a session that merged cannot verify, and an agent's merge naming none is
  unnamed, as an unnamed commit is. The forge's own "Update branch" merge is never asked. The
  `agent-session-trailer` hook says it earlier in an agent's session, with the forms to use.
- **`nstack deliver` counts a merge titled with a part letter or a scope** (D300, #560):
  `D125a — …`, `(D125b)`, `D120: …` and `D120 export: …` name D125 and D120, for `deliver` and for
  what `nstack plan` reads as landed.
- **B1 reads nothing in a line that is a code comment** (D302, #558): `//`, `///`, `//!` and
  `/* … */` in the C family; `#` in Python, Ruby, Elixir, PHP, shell, YAML and TOML. A string is
  still read.
- **An agent made before its repository was renamed follows the rename** (D303, #559): when the
  scoped token is refused, `mint` asks the forge where the repository is now, with a token limited
  to `metadata: read` and revoked after; same owner only.
- **`nstack agent run` keeps the person's keys in the agent's Claude Code settings** (D299, #561):
  it lays again only the keys it owns (`sandbox.network`, `sandbox.filesystem.allowWrite`, its
  `env` keys); `model`, `effortLevel` and the rest stay.
- **An `Out of cycle:` reason that names a deferred deliverable is told to re-frame** (D298,
  #555): a warning, never a refusal (K3).

**In your project** — 15 files

- **`.github/pull_request_template.md`**: the results go in the verifier's comment; the
  `Verifier:` line here is left as it is.
- **`.github/workflows/pull-request.yml`**: the header says where the sheet is signed and what
  starts the run; the triggers are unchanged.
- **`.nstack/handbook/05-workflow.md`** §7: where the sheet is signed and what counts as signed;
  a merge an agent makes is read for its session.
- **`.nstack/playbooks/verification.md`**: *Where you sign* — a new comment, from your own
  account, covering every scenario; the `verified` label; attest again where checks are attested.
- **`.nstack/handbook/RULES.md`** (T1), **`.nstack/handbook/glossary.md`**,
  **`.nstack/handbook/INSTALL.md`** (the `verified` label in G11; where a person sets an agent's
  model and effort).
- **`AGENTS.md`**: every commit, a merge too, carries its `Agent-Session` trailer.
- **`.pre-commit-config.yaml`**: the trailer hook says the merge forms.
- **`.nstack/playbooks/pause-and-resume.md`** and **`.nstack/skills.yaml`**: when to restart a
  session, and what to check once restarted.
- **`.nstack/playbooks/framing.md`** and **`.nstack/handbook/project.md`**: the title forms
  `deliver` reads; a deferred deliverable coming back is re-framed.
- **`.nstack/handbook/03-contracts.md`**: a comment line is no read.
- **`.nstack/handbook/02-modules.md`** §6: `proposed → active` is decided by the module's ADR.

**Migration**

- **Run `nstack settings --apply`** (or create the label by hand): `nstack doctor` reports G11
  until the `verified` label exists, and a verifier cannot add a label that does not exist. G11
  blocks nothing.
- **Sheets already signed in the description keep passing**, with a `[T2]` warning; nothing ends
  that. No open pull request needs signing again — unless a comment or a review on it already
  holds a filled `## Test sheet` posted, unedited, by the verifier it names: that one is then
  judged, and must hold every scenario of the description in the same words.
- **An agent's merge without its trailer**: on an open pull request whose verifier is a session,
  merge again with `git merge origin/main -m "<message>" -m "Agent-Session: <id>"`, or amend the
  merge's message, before its next run.

## v0.34.13 — 2026-11-26

D295 and D296: a verified row survives a merge that touches nothing its modules read. Both were
measured on a consumer project with attested checks, where each such merge cost an end-to-end
replay of up to an hour.

This is a patch version: nothing green turns red. T4 keeps more rows than before, and refuses
none it kept.

**In the engine**

- **An automated row stands at a commit with no record** (D295, #548). T4's relief (D223) needed a
  passing attest record of the row's commit; a project attests after verifying, so there was
  usually none. When the commit has no record at all, pr-check reads the inputs digest from git at
  that commit and at the head. The row stands when they are equal, the commit is in the head's
  history, and it is as fresh as a record must be. A record that exists but was voided or failed
  is refused as before. When the digests differ, T4 names what changed.
- **The Markdown files at the repository's root are records** (D296, #550): `README.md`,
  `CHANGELOG.md`, `CONTRIBUTING.md`, `AGENTS.md` and the like leave the inputs digest, as
  `docs/project/`, `docs/adr/` and `docs/pdr/` did in D242. A root README change no longer costs
  open pull requests their runs. The root `docs/`, `.nstack/`, `contracts/`, `platform/`,
  lockfiles, Markdown under a folder and symbolic links stay inputs. ADR-0006 is amended.

**In your project** — 2 files

- **`.nstack/handbook/05-workflow.md`** §7: when a row at a commit with no record stands, and the
  root's Markdown files among the records left out.
- **`.nstack/handbook/07-governance.md`**: the same records, in what a kept check reads.

## v0.34.12 — 2026-11-26

D291, D293 and D294: what a rehearsal with an outside contributor found. An outsider has a path,
the template's text left in a description is named, and the handbook says where a session's
trailer is read once merged. PDR-0025, who contributes, is proposed (D292) and builds nothing yet.

This is a patch version: nothing green turns red. pr-check gains a warning and a fork's K3 Action;
no rule refuses more than before.

**In the engine**

- **K3 on a pull request from a fork** (D293, #542): its Action says a member can hold the
  deliverable for the author, with `nstack claim D<n> --person @<author>`, and that leaving it
  unheld is acceptable. `nstack claim` needs write access, which an outsider has not. A member's
  pull request, and a run that does not set `PR_FROM_FORK`, keep the Action they had.
- **The template's text left in a description is named** (D294, #543). A paragraph outside the
  test sheet that is still wholly one of the template's `<…>` placeholders, such as
  `<one sentence per change>`, gets one `[template]` warning that names it. HTML, fenced blocks and
  the test sheet, whose placeholders T2 already refuses, are not read.

**In your project** — 6 files

- **`CONTRIBUTING.md`**: a section *From outside the organisation*, on a project with a forge. It
  says to take a `ready` deliverable of the current cycle, open the pull request from a fork with
  `Deliverable: D<n>`, write the scenarios and leave the results to a member. On GitHub, a fork's
  workflows wait for a maintainer's approval; off GitHub, a member runs the checks and records them.
- **`.github/pull_request_template.md`**: its first line points an outsider to that section.
- **`.github/workflows/pull-request.yml`** tells pr-check whether the pull request comes from a
  fork (`PR_FROM_FORK`).
- **`.nstack/playbooks/verification.md`**: the verifier confirms that the change delivers the
  deliverable it names, that a code change carries its oracle, and that the summary claims only
  what was run.
- **`.nstack/handbook/05-workflow.md`**: §7 says the example sheet is an example, and where the
  `Agent-Session` trailer is read: on the pull request's own commits. On the default branch, after
  a squash merge, `git log -E --grep '^Agent-Session: <id>$'` finds a session's changes (D291,
  #540).
- **`INSTALL.md`**: G9 says to approve a fork's workflows from the pull request's page, which
  releases all its runs; a run's own page releases that run only.

## v0.34.11 — 2026-11-25

D289 and D290: what an independent review of v0.34.10 found, an agent's update that names its
session, and a confirmation T4 reads in the form a person writes it.

This is a patch version: nothing green turns red. A pull request that changes the project's review
budget is measured by the base's budget, no longer by its own.

**In the engine**

- **The review budget is read at the base** (D289). `pr-scope` read the answers in the pull
  request's own tree, so a change could raise the budget it was measured by. It now reads them as
  the base holds them, as the forges read their rules from the target branch; a config pull
  request's budget measures the pull requests after its merge. A base whose answers file cannot be
  read is measured by the defaults, with a warning that names the base.
- **A value never ends in a traceback** (D289). A budget is a whole number as `int()` reads it:
  `²`, which `str.isdigit()` took, is refused with its Action, in `nstack config` and `pr-scope`.
- **A value is the same only of the same type** (D289). With `agent_sockets: 1` in the file,
  `nstack config agent_sockets true` said "already true" while the engine kept the sandbox closed;
  it now writes `true`.
- **`nstack config` leaves nothing behind** (D289): a render Copier stops half way is undone, and a
  refusal of `copier.yml`'s validator names the answer it refused, with its command.
- **An agent's update names its session** (D289, #533). In an agent's run, `nstack update` and
  `nstack update --forge` without `--session` refuse before anything is written: the commit would
  carry no `Agent-Session`, which pr-check's T2 refuses.
- **T4 reads `<sha>: why`** (D290, #532). A Confirmed clause's commit is its first word, backticks
  or not, followed by a space, a dash, a colon or a comma. T4's refusal quotes each unconfirmed
  scenario's cell, or says it has none.
- The Actions of doctor's L8 and of `update --forge` name `nstack config`.

**In your project** — 3 files

- **`.nstack/handbook/05-workflow.md`**: §4 says the budget is read at the base; §7 says a colon or
  a comma after the commit reads the same, and that a refusal quotes the cell it read.
- **`INSTALL.md`** lists `nstack config` among the commands, names it in the checklist's review
  budget, and says an agent's `update` without `--session` refuses.
- **`.copier-answers.yml`'s header comment** names `agent_sockets` among the decider's answers.

## v0.34.10 — 2026-11-24

D287 and D288. The project's settings get a default each and a command to change them, and a stopped `attest` never ends in a traceback.

This is a patch version: nothing green turns red. A project without the new answers keeps a review budget of 400 lines and 15 files.

**In the engine**

- **`nstack config`** (D287, #529). It lists the decider's settings with their value, whether it is the default, and what each means: `checks`, `approval`, `hold_days`, `agent_sockets`, `review_budget_lines` and `review_budget_files`. It reads one setting, and changes one:
  - the value is checked;
  - `checks forge` is refused off GitHub, where no CI is shipped;
  - the project is rendered again at its own version with the new answer, so the files written from it follow (the code owners file for `approval`) and the project's own lines are kept;
  - the result is committed on `nstack/config-<setting>`, for a pull request a human approves;
  - in an agent's run, only with `--session`.

  The answers set at init are listed, not changed: `nstack update --forge` moves the forge.
- **The review budget is the project's** (D287, #529). `pr-scope` reads `review_budget_lines` and `review_budget_files` from the project's answers, in CI and in `nstack attest` alike. `MAX_LINES` and `MAX_FILES` in the environment still override them for a run. The scope check says which source it took.
- **A stopped `attest` never ends in a traceback** (D288). A child of a stopped step could write in the run's temporary folder while it was removed. That folder is scratch, and is now removed as far as it can be.

**In your project** — 5 files

The template's questions, read by `nstack update` from this repository, gain `review_budget_lines` and `review_budget_files` (400 and 15 by default, not asked at init), and a validator that refuses `checks: forge` off GitHub.

- **`.copier-answers.yml`'s header comment** names `nstack config`.
- **`.nstack/handbook/05-workflow.md`** §4 says where the budget lives and how the decider changes it. It cites the default's source: SmartBear's study of 2,500 reviews at Cisco.
- **`.nstack/handbook/07-governance.md`**, **`INSTALL.md`** and **`glossary.md`** name `nstack config` where an answer is changed.

---

## v0.34.9 — 2026-11-24

D277 to D279 and D281 to D286 fix frictions that projects met downstream on v0.34.7 and v0.34.8, plus one playbook. Agents' clones reached the forge for nothing. A misplaced trailer was caught only at attest. `settings --apply` wrote nothing on a private repository. An attest cut by a timeout said nothing. A restarted session re-read its history.

This is a patch version: nothing green turns red.

**In the engine**

- **From an agent's clone, the forge is reached** (D283, #522). `nstack agent add` sets the clone's remote with a user, `https://x-access-token@github.com/…`, and the engine read that remote as no GitHub remote at all. Attest's status, the draft pull request a claim opens and `board` were all skipped without a word. A user in an `https://` or `ssh://` address is now read past, as git reads it. Another host is never read as GitHub, `https://evil.com?@github.com/…` included.
- **attest says each step as it starts, and a stopped run says where** (D286, #526). Each step, and each module a `::group::` line opens, is printed before it runs: `run  [attest] Module checks — modules/shell`. On SIGTERM or SIGINT, attest ends the step it started, says where it was and that it wrote no record, and exits 143 or 130.
- **`settings --apply` on a private repository** (D285, #523). G9, the approval of outside contributors' workflows, exists on public repositories only and is now judged there only, as G6 is. One rule `--apply` could not read no longer holds back the rest. Its calls are left out and named before the question, and the run fails, naming the credential to run it again with.
- **`deliver` removes the empty start branch its claim left** (D279, #516), here and on the remote, under a lease: a push since keeps it. `nstack plan --prune` removes the ones a delivery never meets. `plan` prints no delete command any more.
- **attest refuses a tree an agent's sandbox masks** (D278, #514). It names each tracked path the session cannot read, whatever git is told to ignore, with the way out: attest in the person's own terminal, or by the decider.
- **`init` says who approves a change** (D277), and how the decider changes it.

**In your project** — 11 files, and the two generated skills

- **`.nstack/fitness-before-push.sh`** and **`.pre-commit-config.yaml`** (D284, #521). The pre-push hook refuses a commit whose `Agent-Session:` git does not read as a trailer: a rebase or a cherry-pick never runs the commit-msg hook that refuses it at the commit. It names the commit and the correction. What the remote holds, a forge's squash included, is never the push's.
- **`.nstack/playbooks/pause-and-resume.md`**, its entry in **`.nstack/skills.yaml`**, a line in **`AGENTS.md`** and `.nstack/local/` in **`.gitignore`** (D282). Before a session stops, its work is committed and pushed, nothing is left running and its holds are kept. A note of fifteen lines at most, one per clone and never committed, says where to resume. A restart reads that note, renews its holds and runs `nstack plan` once.
- **`AGENTS.md`** step 12, **`.nstack/handbook/project.md`**, **`RULES.md`**, **`INSTALL.md`** and **`.nstack/playbooks/framing.md`** (D279) say that `deliver` removes the start branch and that `plan --prune` removes the rest.
- **`INSTALL.md`** (D278) says that attest runs outside an agent's sandbox. **`RULES.md`** and **`INSTALL.md`** (D285) say that G9 applies to a public repository.
- **`.nstack/playbooks/verification.md`** (D281): a verifier checks out the pull request's branch, a branch tracking it, or the head detached. A record made on a branch of another name counts as another pull request's.

---

## v0.34.8 — 2026-11-23

D274 to D276: three frictions a multi-agent project met downstream on v0.34.7:
- T5 read the test sheet of the pull request a branch started on;
- T4 said that what a module reads had changed, but never what;
- `init` committed under a person's own identity without saying so.

This is a patch version: nothing green turns red.

**In the engine**

- **T5 reads only the records made for this pull request** (D274, #508). Each record now names the pull request it was made for:
  - its number, where the forge gives it (the event's ref in CI, or the pull request that attest already reads for its labels);
  - its branch: the one the checkout tracks, else its own name.

  T5, and the sheet history T4 uses, read only this pull request's records. The number decides where both sides name one, else the branch. A branch started on another pull request's branch, which was then squash-merged, no longer reads that pull request's sheet. A record naming neither (made before this version, or by a detached checkout with no forge) is read as before.
- **T4 names what its modules read that changed** (D275). An automated row is not kept when the inputs digest moved; its reason now says what moved among what the digest reads:
  - each folder read whole, with how many of its files changed, e.g. `modules/send (3 files)`, a module consumed;
  - each other path;
  - five names at most, folders included, then how many more;
  - or, when no file differs, that the modules run, the engine or who runs it changed.

  The digest itself is unchanged, byte for byte, so every record keeps its relief.
- **`init` says who its first commit is by** (D276, #510). On GitHub, an address that is not a `users.noreply.github.com` one is warned of before the first push publishes it. The warning gives the command that sets GitHub's private address and re-authors the commit.

**In your project** — 1 file

- **`.nstack/handbook/05-workflow.md`** (D274, D275). §7 says:
  - which records the sheet's history reads, and that a verifier attests on the pull request's branch, on a branch tracking it, or detached;
  - what T4 names when a digest differs.

---

## v0.34.7 — 2026-11-23

D273: a friction a multi-agent project met downstream on v0.34.5. An agent's claim read the cycle from its checkout, which was behind. Its workaround, a claim from a `--shared` copy of its clone, pushed the hold into that clone, where nobody else saw it.

This is a patch version. Nothing green turns red, except a claim or a read against somebody's working clone, which is refused on purpose.

**In the engine**

- **A claim reads the remote's cycle and never pushes into a working clone** (D273, #505).
  - `nstack claim` reads the accepted cycle on the remote's default branch, which it has just fetched, not the checkout's. A checkout that is behind can take what the default branch made ready. A cycle changed only in the checkout gives nothing to take, and the refusal says the checkout differs. With no remote, `claim` reads the checkout, as before.
  - A local remote that is a working clone of another repository is refused as "not the shared remote", whatever it holds. A local hub stays a shared remote: a bare repository, or a working tree cloned from nowhere. Network remotes are never examined, whatever the forge.

**In your project** — 1 file

- **`.nstack/handbook/project.md`** (D273). *Who holds a deliverable* says which cycle a claim reads, and which remote is refused.

---

## v0.34.6 — 2026-11-23

D268 to D271: four frictions multi-agent projects met downstream on v0.34.5:
- an agent's push still refused a merge the forge had made;
- the forge's T4 failed before the head was attested;
- the review budget counted files the project declares generated;
- an agent restarted under a new session lost its own hold.

D272 is a review of this version before its release: the code checked against every page, and the path from each failure message to its answer, for a person and for an agent.

This is a patch version: nothing green turns red.

**In the engine**

- **T4 on the forge waits for the head's record where attest's status is required** (D269, #495). The forge's job runs at the push, before `nstack attest` writes the head's record. Where the ruleset requires `nstack / local checks`, an automated row that waits only for that record now stands on the forge's run, and pr-check says so with its Action. This is how A1 already leaves the record to that status (D221). Attest's own run then keeps the row, or fails T4 and blocks the merge. A row whose commit has no record still fails, as does a head record without an inputs digest.
- **pr-scope leaves out what `.gitattributes` marks `linguist-generated`** (D270, #497). The review budget (P2) now skips every changed path that the `.gitattributes` of the commit measured marks `linguist-generated`, which is the convention GitHub uses to fold generated files in its diffs. Any value but `false` counts, `=1` included; `=false` and `-linguist-generated` keep a path counted.
- **An agent restarted under a new session renews its own hold** (D271, #498). In `nstack agent run`, `nstack claim` renews a hold that another session of the same person holds when every event that put a session on it was committed under this session's identity, which comes from the agent's global git configuration, not a clone's local one. The renewal states that identity and records the session it leaves (`Hold-Previous`). Another agent of the same person, or a person's sessions outside `nstack agent run`, still need `--take-over` on the decider's word (#315). K5's Action now gives the full command: `nstack claim <id> --person <p> --session <it>`.
- **What v0.34.6 ships can be found from where an agent stands** (D272):
  - `nstack unclaim` from a restarted agent's new session gives its own hold back, by the same test as `claim`;
  - K5's Action says the renewal works in `nstack agent run`;
  - the commands that K5, `claim` and `unclaim` print quote a person git names (`Name <email>`);
  - `claim`'s refusal says when no `--person` was given;
  - P2's warning points to `linguist-generated`;
  - `--base` and `--take-over` have help that says when each applies.

**In your project** — 8 files

- **`.nstack/fitness-before-push.sh`** (D268, #484). Before refusing a push for commits that do not carry the agent's identity, the hook fetches the default branch of the remote it pushes to into `refs/nstack-remote/base`, the ref `nstack claim` writes, and counts again. This covers a forge's merge that reached the clone through no ref the hook reads, such as a merge of main brought in as `FETCH_HEAD` and pushed by its sha. A clean push fetches nothing, and neither a remote-tracking branch nor `FETCH_HEAD` moves. Its refusal says where its reason is written (D272).
- **`.nstack/handbook/05-workflow.md`** (D269, D270). §4 lists what the review budget leaves out, `linguist-generated` included. §7 says which automated row waits for the head's record on the forge.
- **`.nstack/handbook/07-governance.md`** (D269). The forge's run leaves T4 to the required status for a row that waits only for the head's record, as it does A1 and A2.
- **`.nstack/handbook/project.md`** (D271, D272). An agent restarted under a new session renews its own hold with `nstack claim <id> --person <p> --session <it>`, and gives it back with `nstack unclaim` from that session. Another agent's session, or any session outside `nstack agent run`, still takes it with `--take-over`.
- **`AGENTS.md`** (D272). Two changes:
  - an agent held out by its own restarted session renews the hold instead of stopping;
  - when a gate blocks, the agent applies the `Action:` the failure prints when it fixes the cause and is the agent's to take. A label, a take-over or a decider's choice is the person's to make, so the agent reports it.
- **`.nstack/handbook/RULES.md`** (D272). It says what `[hold]`, `[nstack]` and `[labels]` are. C4, T1–T5 and K1–K4 point to the sections that explain them.
- **`.nstack/handbook/INSTALL.md`** and **`.nstack/handbook/README.md`** (D272). The command list says when `--take-over` applies. The handbook's index says that INSTALL lists every `nstack` verb.

---

## v0.34.5 — 2026-11-21

D266 and D267: two frictions a multi-agent project met downstream on v0.34.2. A module's CI machine prerequisite had no place the handbook named, and T4 asked for automated rows to be run again without saying why their unchanged inputs did not keep them.

This is a patch version: nothing green turns red.

**In the engine**

- **T4 says why an automated row is not kept by its inputs** (D267, #491). After a merge of main, an automated row run at an earlier commit stands when the records of its commit and of the head hold the same inputs digest (D223). When it does not stand, T4 now names the reason, row by row:
  - its commit has no passing record: run `nstack attest` with that commit checked out, and the row stands while what its modules read is unchanged;
  - the head has no record yet;
  - what its modules read changed;
  - its run is past 7 days or 20 commits.

  The rule is unchanged.

**In your project** — 2 files

- **`.nstack/handbook/09-platform.md`** (D266, #489). What a module's checks need from the CI machine (a kernel setting, a system package) goes in its `bootstrap`, guarded to CI. `Module checks` runs `bootstrap` before `check` and `test`, and the module's manifest is the project's file, which `nstack update` keeps. It never goes in the framework's workflow, which the next update rewrites.
- **`.nstack/handbook/05-workflow.md`** (D267, #491). §7 says the case to know: a commit with no passing record of its own. T4 says so, and attesting that commit keeps its rows.

---

## v0.34.4 — 2026-11-21

D264 and D265: two frictions a multi-agent project met downstream on v0.34.2. A merge the forge made was refused as another's identity at an agent's push, and a scenario's removal that was said in the description could not clear T5's warning.

This is a patch version: nothing green turns red.

**In the engine**

- **A scenario's removal said under the sheet clears T5's warning** (D265, #485). `pr-check` warned about a row a record held that the sheet no longer shows, and nothing read the reason. A line `Removed: S3, S4 — <why>` under the sheet now clears the warning for those ids. A line with no reason says nothing. Whoever edits the sheet writes the line, and the approver judges it.

**In your project** — 2 files

- **`.nstack/fitness-before-push.sh`** (D264, #484). In an agent's session, the identity check no longer counts a commit the remote already holds:
  - **The cause.** A squash merge that GitHub committed could reach the clone through `nstack claim`'s own fetch (`refs/nstack-remote/`) while `origin/main` was stale. The push and the claim were then refused as another's identity, and the Action said to re-sign a commit already on main.
  - **The fix.** What claim fetched now counts as the remote's, like the remote-tracking branches.
  - **The refusal.** It now adds: a commit the remote holds is never re-signed. Run `git fetch`, then push again.
- **`.nstack/handbook/05-workflow.md`** (D265): the `Removed:` line, who writes it, who judges it.

---

## v0.34.3 — 2026-11-21

D263: a coherence pass read the documents against the engine. Where a page said more than the engine does, or something else, the page now says what the engine does. Off GitHub, a claim says where its hold is seen.

This is a patch version: nothing green turns red.

**In the engine**

- **Off GitHub, a claim says where its hold is seen** (D263). The hold has always worked on any forge, and with none: it is a branch of the shared remote. Only the draft pull request that shows it is GitHub's. Where the forge shows nothing, `nstack claim` now ends with *nstack plan shows who holds what*.

**In your project** — 5 files

- **`.nstack/handbook/RULES.md`** (D263): M9 names what it checks (`AGENTS.md`, `README.md`, `tests/` unless the module is a prototype). C4 owes acceptance criteria from `ready` on. T5 is lifted by a `human only — <reason>`. S2 also refuses an empty description. B4 points at `02-modules.md` §5.
- **`.nstack/handbook/02-modules.md`** (D263): the envelope says which of its files M9 and M8 require.
- **`.nstack/handbook/00-overview.md`** (D263): `SECURITY.md`, a seat, is rewritten when the forge changes, the project's text merged in.
- **`.nstack/handbook/INSTALL.md`** (D263): in `.copier-answers.yml`, the `_` lines are `nstack update`'s; the answers are the decider's, changed by hand in a pull request.
- **`.nstack/handbook/project.md`** (D263): the hold works the same on any forge; only GitHub shows it as a draft pull request.

---

## v0.34.2 — 2026-11-21

D260 and D261: a false refusal at the push, found by a verifier, and a blocker met by a multi-agent project, downstream, the day it took v0.34.1 — committed Claude Code skills stopped every merge in its agents' sandboxed sessions.

This is a patch version: nothing green turns red.

**In the engine**

- **Committed Claude Code skills never stop a merge in an agent's sandbox** (D261, #477). Claude Code's sandbox write-protects `.claude/skills/` for every process, git included, so that an agent never rewrites its own instructions. In an agent's clone, a merge or a checkout bringing the skills committed since v0.34.0 (ADR-0011) stopped: *untracked working tree files would be overwritten*.
  - ADR-0011 stands: Claude Code's documentation asks for `.claude/skills/` to be committed, and Claude Code reads no other project folder.
  - `nstack agent run <name> -- claude`, outside the sandbox, leaves `.claude/skills/` out of the clone's working tree (a sparse checkout: the files stay in every commit, the agent's git never writes or drops them) and hands Claude Code the default branch's skills from a folder of the agent's own (`--add-dir`), laid again at each run.
  - `nstack skills` where `.claude/skills/` cannot be written writes `.agents/skills/` and says it; a playbook an agent changes waits for a person's regeneration, S3 saying it.
- **A JavaScript, TypeScript or Go import is judged on its specifier, not its binding** (D260, #475). With a module `platform`, `import platform from 'os'` (or Go's `import platform "os"`) failed B2: the word after `import` is the file's own name for what it imports. In a `.js`, `.jsx`, `.ts`, `.tsx` or `.go` file, only the quoted specifier names a module; a path into its folder still counts.

**In your project** — 1 file

- **`.nstack/handbook/INSTALL.md`** (D261): the agent's sandbox and `.claude/skills/`; an agent that changes a playbook leaves the regeneration to a person.

**Migration**

- **A project that untracked `.claude/skills/` to get its agents merging again**: in the update's pull request, take back the `.claude/skills/` line its `.gitignore` gained (and its `.gitattributes` line), run `nstack skills` and commit — the update says the folder git ignores. Then start each agent once more with `nstack agent run <name> -- claude`.
- **Every Claude Code agent**: its next `nstack agent run` makes its clone sparse. A session started before that stops at a merge that changes the skills: start it again.

---

## v0.34.1 — 2026-11-20

D255, D256, D257, D258 and D259: five frictions met by a multi-agent project, downstream, on 2026-11-20 — two that misled agents about who holds what, one that lost a commit's session, two false refusals at the push.

This is a patch version: nothing green turns red. The new `commit-msg` hook refuses only a message that already named no session to git.

**In the engine**

- **K3 never says *nobody holds it* of holds it could not read** (D256, #466). A verifier's clone of a working clone has that clone as its remote; the clone keeps the holds it fetched, never as branches of its own, so the fetch brought none and K3 said *nobody holds it*.
  - A local remote whose refs hold fetched holds is a clone, not the forge: K5 says the holds are not read and why, `nstack claim` refuses rather than push a hold into it.
  - K3 names the remote it read; a branch tracking a local branch reads `origin`.
- **The holding session gives a deliverable back for the hold's person** (D257, #467). `nstack unclaim <id> --session <s>` with no `--person` read git's user — on an agent's workstation, the agent's own identity — and refused the holding session itself. Where `<s>` is one of the hold's sessions, the hold's person releases it; a refusal names the hold's person.
- **A Python import of the standard library is not a module of the same name** (D258, #469). In a Python file, `import platform` (or `json`, `logging`…) is Python's own, not the code of a project module `platform` (B2). The rooted forms, a path into the module's folder and other languages' imports still count.
- **A contract's bare name in an unrelated string is no undeclared read** (D259, #471). A contract's quoted name alone is the read of a contract the module consumes; for one it does not, a read (B1) only beside a quoted version or `"contracts"` — the path written in pieces. An event or label that happens to bear a contract's name reads nothing.

**In your project** — 3 files

- **`.pre-commit-config.yaml`** (D255, #464): a `commit-msg` hook refuses an `Agent-Session:` line that git does not read as a trailer — a blank line between it and `Co-Authored-By:` — at the commit, not after the push. It uses `sh` and git only.
- **`AGENTS.md`** (D255): the trailer goes in the message's last paragraph.
- **`.nstack/handbook/project.md`** (D257): `nstack unclaim D30 --session <session>`, the hold's person read from the hold.

**Migration**

None: `commit-msg` hooks were already installed by `default_install_hook_types`. A verifier that ran `pr-check` in a clone of a working clone sees K5 where it saw *nobody holds it*: point that clone's `origin` at the forge.

---

## v0.34.0 — 2026-11-20

D250, D252, D253 and D254. Two (D253, D254) come from the same multi-agent project, downstream, on 2026-11-20; D252 is a decision (ADR-0011); D250 brings the records level with the engine.

This is a minor version.
- **What it adds:** the generated skills are committed in a project, so an agent starting from a fresh clone has them, and S3 runs in CI.
- **What changes for a project:** after the update, a pull request that changes a playbook without running `nstack skills`, or edits a generated skill by hand, fails S3 in CI — the gate intended. The update itself is green: it commits the skills it generates.

**In the engine**

- **The skills generated from the playbooks are committed** (D252, ADR-0011). They were git-ignored: a workstation had them, a cloud agent or a new contributor's clone did not, and S3 never applied in CI.
  - `nstack init` generates them before the initial commit, `nstack update` before its own: a project that never committed them gets them in the update's pull request.
  - The review budget leaves them out; `nstack skills` warns where git still ignores a skills folder.
- **Two runs of `nstack board` at once no longer leave each issue twice** (D253). Each deliverable and cycle is keyed on the oldest issue or milestone carrying its marker; a later run closes the others (*not planned*), takes them out of their milestone and labels, and says which it kept. A second milestone is said, never deleted.
- **T4 lets an explored row go back to an ancestor no record held** (D254, #460). A Commit cell set back to an ancestor of the commit the first record names stands, the head confirmed beside it; a move to a commit that is not its ancestor is still said.
- **The records say what the engine does** (D250): `pr-check`'s help and its module's rule list name A1, A2, C1, C9, R1 and R2; `nstack init` says *credential* where a `gh` login is taken, and `nstack settings --apply`'s refusal names `GITHUB_TOKEN` beside `GH_TOKEN`.

**In your project** — 7 files, and the generated skills

- **`.gitignore`** (D252): no longer names `.claude/skills/` and `.agents/skills/`.
- **`.gitattributes`** (D252, new): marks both folders `linguist-generated`, folded in review diffs.
- **`.claude/skills/`, `.agents/skills/`** (D252): committed by the update's own commit.
- **`.github/workflows/plan-on-the-forge.yml`** (D253): by hand is *Run workflow*, never `nstack board` beside it.
- **`.nstack/handbook/05-workflow.md`** (D254): an explored row set back to an ancestor.
- **`.nstack/handbook/06-decisions.md`** and **`CONTRIBUTING.md`** (D252): the skills are generated, committed and checked against the playbooks.
- **`.nstack/handbook/INSTALL.md`** (D250, D252, D253): `GITHUB_TOKEN` beside `GH_TOKEN`; after *Executable already exists*, the X.Y.Z install again; the skills committed; the board's command line.

**Migration**

- **A project whose own `.gitignore` lines differ from the skeleton's** may keep a skills folder ignored: `nstack skills` says so. Remove the line, then commit what `nstack skills` generates.
- **Downstream after D253**: the first fixed run keeps the oldest copy of each issue, even where a person closed it and kept the newer one: it reopens the oldest where the deliverable is open, and closes the newer (*not planned*) — what was said on the newer one stays there, closed.
- **A second milestone of a cycle**, made by two runs at once: `nstack board` names it; a person deletes it on the forge — the display's issues are on the first already.

---

## v0.33.1 — 2026-11-20

D249 and D251: two defects met by a multi-agent project the day it took v0.33.0 — one left a workstation with no engine, the other published the workstation's own identity in an agent's commits.

This is a patch version: it fixes, and adds nothing. For a person, no check that was green turns red; an agent's push under another identity than its own is now refused.

**In the engine**

- **An agent commits and pushes under the App's identity, never one git makes up** (D251, #456). On a public repository, an agent pushed 31 commits whose author was git's guess from the workstation — its user and host name. `nstack agent add` wrote the App's identity into its clone only; the agent's own git configuration was created empty, so a second clone the agent made had none.
  - `nstack agent add` writes the App's name and address into the agent's own configuration, with `user.useConfigOnly`: every repository it works in commits as the App, and one with no identity refuses the commit.
  - `nstack agent run` writes it from the clone for an agent made before; `nstack agent status` says an agent whose configuration lacks it.
  - The person's `GIT_AUTHOR_*`, `GIT_COMMITTER_*` and `EMAIL`, which override any configuration, are kept out of the agent's environment.

**In your project** — 3 files

- **`.nstack/fitness-before-push.sh`** (D251): in an agent's session, the pre-push hook refuses a commit the remote does not hold yet — of every local branch and tag — whose author or committer, address or name, is not the agent's. It names the count, never the address. A person's session is not read.
- **`.nstack/install-engine.sh`** (D249, #453). Over an engine installed without `pre-commit` among its own executables — from its sources, say — uv removed the former engine, then refused `pre-commit`'s link (*Executable already exists*), and the script said "not published yet". The workstation kept neither `nstack` nor `pre-commit`.
  - A link that points nowhere — the engine's own, just removed — is deleted, and the same install runs again, said. Never `--force`: uv still guards every other executable.
  - A link to anything that exists belongs to another installation: it is never touched. The script says the engine is not installed until you choose, and names the command with `--force`, ready to run as printed.
  - A failure other than a missing version is said as uv's own, never "not published".
- **`.nstack/handbook/INSTALL.md`** (D249, D251): what *Executable already exists: pre-commit* means, and what to run; how an agent's identity holds, and a checklist line.

**Migration**

- **A workstation that failed taking v0.33.0** has no `nstack`: `uv tool install "napkinstack==0.33.1" --refresh-package napkinstack --with-executables-from pre-commit --force` first, then `nstack update --ref v0.33.1`.
- **Every agent made before**: start it once with `nstack agent run <name> -- <command>` — its identity is written into its own configuration — and check with `nstack agent status`. Commits already pushed keep their author; whether to rewrite a published history is the repository owner's call.

---

## v0.33.0 — 2026-11-19

D240–D246 and D248. Four come from the same multi-agent project's work on v0.32.0; the rest from the framework's own repository.

This is a minor version.
- **What it adds:** `nstack settings --apply` under the person's `gh` login, the skills in `.agents/skills/`, and `pr-check`'s R2.
- **What changes for a project:**
  - `nstack settings --apply` now asks for a `y` at the keyboard, and refuses without a terminal;
  - `nstack skills` writes a second folder, `.agents/skills/`, which the project's `.gitignore` takes with this version.
- No check that was green turns red: R2 is a warning, and S3 reads `.agents/skills/` only where it holds a skill `nstack skills` generates (D248) — never a folder of a project's own skills.

**In the engine**

- **The forge's settings under the person's own login** (D244). `nstack settings --apply` takes the token in `GH_TOKEN` (or `GITHUB_TOKEN`) when one is set, otherwise the person's `gh` login for the API's host. Measured on a new public repository: that login's token made every call, and `doctor` read every setting in place.
  - The plan is shown with the account it acts as and the credential's source, and applied only on a `y` typed at a terminal.
  - Refused in CI and under an App's token, as before, and now in an agent's session (`nstack agent run`); none of them reaches the person's `gh` login. The plan alone never reads it.
  - `doctor` reads the result back with the same credential. A token given for the run is to be revoked; a `gh` login stays as it was.
  - With no credential, the refusal prints GitHub's fine-grained token form filled in: one day, the repository's owner, Administration and Issues write.
  - G4 is no longer named as a step by hand once the forge took the ruleset with its checks: the rulesets API took five checks it had never seen run.
- **The skills for every agent tool** (D245, D248). `nstack skills` writes each SKILL.md in `.claude/skills/` (Claude Code) and `.agents/skills/` (Codex, and the tools that read the open layout), the same bytes. S3 reads each folder that holds a skill it generates — named after a playbook, or with its banner —: a project's own skills there, committed, are never asked for every playbook. A generated skill whose playbook is gone leaves both. A folder git would track is said, by the command and after `nstack update`.
- **An approval by Copilot alone is said** (D246). Since 2026-10-28 GitHub may count Copilot's code review approval toward the required ones, a setting its API does not expose. Where every approval of a pull request is Copilot's, `pr-check` warns, as R2, with an annotation on the check: it ran no test sheet and names no session.
- **T4 lets an explored row go back to its commit** (D243, #444). An explored row moved to the head, recorded by an attest, then put back with the head confirmed — what T4's own Action asks — was refused again, "moved from" the head. T4 now measures the row against the commit the first record of its evidence names.
- **K5 reads the holder's session on a merge** (D241, #439). After a take-over, the holder's only commit can be the merge that brings the former session's work; K5 read non-merge commits only, and refused it.
- **A change to the project's records keeps the module checks** (D242, #441). `attest`'s inputs digest leaves out `docs/project/`, `docs/adr/` and `docs/pdr/`; the rest of `docs/` stays an input. A records merge no longer costs every open pull request its end-to-end runs.
- **M12's message** names the per-user kernel limits a sealed run must stay under (D240, #419).
- **The commands say what they do** (#446): `nstack init`'s next steps name `nstack settings` and `--apply`; the help of `claim --take-over` and of `pr-check` (R1–R2) is completed.

**In your project** — 13 files: text, `.gitignore` and a workflow comment

- **`.gitignore`** (D245): `.agents/skills/`.
- **`.nstack/playbooks/tests.md`** (D240): the sealed table's sixth row, per-user kernel limits — file watchers and process count —, with its check.
- **`.nstack/handbook/05-workflow.md`** (#443, D242, D243): an update of an approved pull request asks its approval again where stale approvals are dismissed, and the approval comes after that update; the inputs digest leaves out the records; T4 measures a row against its first record.
- **`.nstack/handbook/07-governance.md`** (D242, D246, coherence): the digest's inputs, assembled modules included; who approves under `approval: agent`, a merge of the default branch dismissing it; the cycle rules named; Copilot's code review is not the approving agent, and the toggle to leave off.
- **`.nstack/handbook/INSTALL.md`** (D244, D245, coherence): `settings --apply` with `GH_TOKEN` or the `gh` login; *Agent skills*; the App's Commit statuses permission; the commands list completed.
- **`.nstack/handbook/RULES.md`** (D241, D245, D246, coherence): R2; twenty-two checklist lines; M12's `sealed`; K5's merge; S1–S4 point to *Agent skills*.
- **`.nstack/handbook/project.md`** (D241, coherence): a merge counts for the hold; the cycle rules named K1 to K3 and K5.
- **`.nstack/handbook/09-platform.md`**, **`glossary.md`**, **`.nstack/skills.yaml`**, **`.nstack/tooling-profile.md`**, **`CONTRIBUTING.md`** (D245, coherence): the code owners line under `approval: agent`; the skills' two folders.
- **`.github/workflows/pull-request.yml`** (D246): a permission comment.

**Correction to v0.32.0.** Its Migration said that where stale approvals are dismissed, the forge "may" ask for the approval again after an update. Measured since (#443): it does, even when the merge left the tree as approved. The approval comes after the last update.

**Migration**

- **`settings --apply` in a script** (D244): it now waits for a `y` at a terminal. Print the plan without `--apply` and run its calls instead.
- **The skills** (D245): run `nstack skills` once to write `.agents/skills/`. Where `.gitignore` did not take the new line — rewritten by hand —, the command says so: add `.agents/skills/`.
- **Copilot's approvals** (D246): where R2 shows, a human code owner approves, or the verifying agent on `approval: agent`; turn *Allow Copilot approvals to count toward merge requirements* off.

---

## v0.32.0 — 2026-11-18

D234–D239. Four come from the same multi-agent project's day on v0.30.0; two come from the framework's own repository.

This is a minor version.
- **What it adds:** `nstack attest --void`, and `doctor`'s G22.
- **What changes for a project:**
  - `nstack doctor` reports a new gap where the ruleset does not ask branches to be up to date before merging (G22);
  - `nstack settings` now asks for it.
- No check that was green turns red.

**In the engine**

- **Branches up to date before merging** (D239, #430). Two pull requests each green on their own base turned main red together, and no check ever judged them together.
  - `nstack doctor` G22 reads whether the ruleset asks branches to be up to date (`strict_required_status_checks_policy`), or has a merge queue. It reads every ruleset GitHub layers on the branch; G4 now does too.
  - `nstack settings` asks for the required checks up to date. It asked for them not up to date before.
- **A record known to be unsound is voided** (D238, #429). `nstack attest --void <commit> --reason "<why>"` adds a line to the commit's note naming who, why and every run it voids.
  - None of those runs is a record any more, and no check is kept from them, on the commit or through another commit's record.
  - `pr-check` refuses a head whose record is voided, or that keeps a check from a voided run, until it is attested again.
  - A void passes the record's identity rule, and fails when it is not pushed.
- **A failed module check says what failed** (D237, #428).
  - Under its FAIL line, `nstack attest` shows the last lines the module's own command wrote, where a test runner names the failed test.
  - It keeps the check's whole output in `.git/nstack/attest/<commit>-<check>.log`, never in the tree and never pushed.
  - Output that is not UTF-8 no longer crashes the attest.
- **A refused push is said as refused** (D236, #427). After a refused push, `claim`, `unclaim` and `deliver` read the remote again. A hold that did not move gets the refusal's own words, on both streams, and what can refuse it, instead of « hold moved meanwhile … run nstack plan ». A remote that cannot be read again is said as not known.
- The framework's own CI audits its lock for known vulnerabilities (D234), and the lock moved past 32 advisories (#425). The published package carries no lock, so no project was exposed.

**In your project** — 5 files, text and the pre-push script

- **`.nstack/fitness-before-push.sh`** (D236): nstack's own records go through without judging the project: a hold's event on `refs/heads/nstack/hold/…`, and an attested record on `refs/notes/nstack/…`. A red default branch no longer stops a deliverable from being given back.
- **`.nstack/handbook/05-workflow.md`** (D239): *Up to date before merging*, three habits that keep it cheap:
  - update at the last moment;
  - update by merging the default branch in, never by a rebase;
  - one merge at a time.
- **`.nstack/handbook/07-governance.md`** §7 (D237, D238, D239):
  - a failed check's output and where it is kept;
  - voiding a record;
  - the up-to-date row, which replaces the merge queue's.
- **`.nstack/handbook/INSTALL.md`** (D238, D239): the `attest --void` line, and the checklist's new line.
- **`.nstack/handbook/RULES.md`** (D239): G22.

**Migration**

- **Branches up to date** (D239): run `nstack doctor`. Where it reports G22, run `nstack settings --apply`, or tick the setting by hand: Settings → Rules → the ruleset of the default branch → Require status checks → Require branches to be up to date before merging. Then follow the three habits in `05-workflow.md`.
  - Where stale approvals are dismissed, the forge may ask for the approval again after an update; the approver then reads only what the update brought.
  - Where checks are attested, the updated head is attested again. A module's checks are kept while nothing they read moved.
- **A record known to be unsound** (D238): `nstack attest --void <commit> --reason "<why>"` on each affected commit, then attest the heads again.

---

## v0.31.0 — 2026-11-18

D225–D233, from a fourth project's first cycles: what its team had to catch by hand, written where the next one reads it.

This is a minor version: it adds the shorter appetite, R1 and the board's preview. No check that was green turns red. `nstack init`, `new-module` and `new-contract` now refuse an owner they used to write (D225), and `nstack doctor` may report a new gap (L10). The pre-push hook now refuses a workstation whose engine is behind the project's version (D232): run `bash .nstack/install-engine.sh` once after taking it.

**In the engine**

- **An organisation's name is no code owner** (D225, #382):
  - on GitHub, `nstack init --owner-team`, `new-module` and `new-contract` refuse a bare handle that GitHub says is an organisation, before anything is written, and name `organisation/<team>` or a user instead;
  - a forge that does not answer lets the handle pass, and says so;
  - `nstack doctor` L10 reads GitHub's own validation of the code owners file: each owner GitHub does not know is a gap; unread, it is said and never counted.
- **An update opened right after a release** (D226, #376): when uv says the version is not listed yet, `install-engine.sh` asks again, 6 attempts 30 s apart, each said, then fails as before. Any other failure fails at once.
- **An approval the head moved past is said** (D227, #377):
  - on GitHub, `nstack pr-check` reads each reviewer's latest approval and its commit;
  - as R1, it warns about each approval given before commits other than the base branch's, and the forge shows the warning as an annotation on the check;
  - a warning, never a failure: a review starts no run, so a red check would outlive the approval of the head.
- **A cycle shorter than a week** (D228, #370): a cycle sets `appetite_weeks` or `appetite_days`, never both (C3), and `end` = `start` + the appetite in either unit.
- **A proposed cycle previewed as a board** (D231, #372): `nstack board --dry-run` also shows each proposed cycle's milestone and issues, and what its acceptance would collide with, marked *previewed, nothing made*. It needs no forge.
- **What sealed means, in M12's message** (D233, #419): the same list as `tests.md`.

**In your project** — 15 files: text, the engine's install script, and one new script for the pre-push hook

- **`.nstack/fitness-before-push.sh`**, new, and **`.pre-commit-config.yaml`** (D232, #420): the pre-push hook compares the workstation's `nstack --version` with the `_commit` the project records, an unpublished pin included, and refuses an engine behind it before any check, naming both versions and `bash .nstack/install-engine.sh`. Level or ahead judges as before. It is plain sh in the project, so it holds for an engine older than this version.
- **`CONTRIBUTING.md`** (D232): run `install-engine.sh` again after each update.
- **`.nstack/playbooks/tests.md`** (D233, #419): what a sealed end-to-end run does not share — session and devices, ports, the files it writes, processes, timings whatever the load — each with its check; the lock keeps unsealed runs apart, not sealed ones.
- **`.nstack/install-engine.sh`** (D226): the retry while PyPI's index lags.
- **`.github/workflows/pull-request.yml`** (D227): a permission comment.
- **`.nstack/forms/cycle.md`** (D228) and **`.nstack/handbook/glossary.md`** (D228): `appetite_days`.
- **`.nstack/handbook/RULES.md`** (D225, D227): L10, and the new R family with R1.
- **`.nstack/handbook/INSTALL.md`** (D225, D226, D231): the doctor token's Contents: read, the index retry, `board --dry-run`.
- **`.nstack/handbook/05-workflow.md`** (D227): where a forced push dismisses an approval, and where R1 says it.
- **`.nstack/handbook/06-decisions.md`** §9 (D229): the log issue defined, titled `Log`, or `docs/project/log.md` with no forge.
- **`.nstack/handbook/07-governance.md`** §7 (D225, D227, D230): code owners GitHub knows, approvals behind the head, and the route for a dependency bot's pull request under attested checks.
- **`.nstack/playbooks/discovery.md`** (D229): the intake asks what was already asked of, promised to or received from someone outside the team.
- **`.nstack/playbooks/framing.md`** (D228, D229, D231): the appetite in days, requests that start from the log, the board's preview in the framing pull request.

**Migration**

- **Code owners on GitHub** (D225): run `nstack doctor`. If L10 names an unknown owner, such as `@<organisation>` alone, replace it in `.github/CODEOWNERS` with `@<organisation>/<team>` or a user. On a private repository, doctor's token needs Contents: read to read it.
- **A short cycle** (D228): a cycle written `appetite_weeks: 1` for fewer days may take `appetite_days: N` and the `end` it sets, in the pull request that changes it.
- **Every workstation** (D232): run `bash .nstack/install-engine.sh` after the update merges. Until then the pre-push hook refuses the push and says so; a workstation without nstack still pushes, and CI judges.
- **A module declared `evidence.sealed: true`** (D233): read it against the table in `tests.md`. A row that does not hold — a shared build folder, a teardown by executable path, a wait for a quiet machine — means removing `sealed` until it does.
- **The log** (D229): nothing to do. Where requests to outside parties live elsewhere, copy them into the `Log` issue as its first entries, never a secret.

---

## v0.30.0 — 2026-11-17

D222–D224, from the same multi-agent project: the checks that cost its team the most time, and the labels taken on the caller's word.

This is a minor version: a workstation run of `pr-check` or `nstack attest` given a label its open pull request does not carry was green, and is now refused (D224). Nothing else turns red.

**In the engine**

- **A sealed end-to-end run neither waits for nor holds the machine** (D222, #402):
  - a module declares `evidence.sealed: true` when its run brings its own session, sound server and ports; its run starts at once and says so;
  - undeclared stays locked, one run at a time, as before;
  - a run that waits says so again every minute, with the holder and how long.
- **A passed module check is kept while what it reads is unchanged** (D223, #406, ADR-0006 amended):
  - `nstack attest` records the digest of what `Module checks` reads: the modules it runs and those they consume from or assemble, every file outside the modules (`contracts/` and `platform/` included), the engine and the person;
  - a merge of the default branch that touched none of it keeps the check, for 7 days and 20 default-branch commits at most; `--again` runs it;
  - where checks are attested, T4 lets an automated sheet row run before such a merge stand.
- **The labels judged are the pull request's own** (D224, #368): off the forge's own run, with a token and one open pull request at the head, `nstack attest` and `pr-check` read its labels. None given, they are used. A label given that it does not carry is refused, and nothing is recorded. Both say where their labels came from, and the record keeps it.

**In your project** — 5 files, text

- **`.nstack/handbook/05-workflow.md`** §7 (D223): an automated row stands when nothing its modules read moved.
- **`.nstack/handbook/07-governance.md`** §7 (D223): module checks kept across commits on the same inputs.
- **`.nstack/handbook/09-platform.md`** (D222): `e2e` one at a time unless sealed, the wait said every minute.
- **`.nstack/handbook/INSTALL.md`** (D222, D223, D224): the `e2e`, `pr-check` and `attest` lines.
- **`.nstack/playbooks/tests.md`** (D222): when to declare `evidence.sealed`, and why only then.

**Migration**

- **Labels on a workstation** (D224): put a label on the pull request, where the reviewer sees it, rather than passing it with `--labels` or `PR_LABELS`. A run given a label the open pull request lacks is refused; before the pull request exists, the labels given still stand.
- **A sealed end-to-end run** (D222): add `sealed: true` under `evidence:` in a module's manifest only when its run shares no device of the machine. Two runs that share a sound server or a display would see each other's.
- **Kept module checks** (D223): nothing to do. A module that reads another one outside `consumes` should declare it; the default branch's `Module checks` run catches what is missed. Records made before this version carry no digest and are never kept from across commits.

---

## v0.29.1 — 2026-11-17

D220–D221, from the same multi-agent project taking v0.29.0: an update and an attested record, each of which left a step to someone's memory.

This is a patch: nothing green turns red. D221 helps only once a gesture at the forge is made (Migration).

**In the engine**

- **`nstack update` generates the skills again** (D220): where the person generated skills (`.claude/skills/`), the update regenerates them from the updated playbooks and says so. A first `nstack attest` no longer fails Fitness on S3. `nstack skills` removes a generated skill whose playbook is gone, and never removes one a person wrote.
- **A required record status keeps an attested pull request moving** (D221, #399): the record is made after the description's last edit, and its notes start no run. Where the base branch's ruleset requires `nstack / local checks`, the status `nstack attest` posts with the record, the pull request's run leaves A1 and A2 to that status and says so. Otherwise it judges the record as before, and A1's action names both ways out. An agent's App made by `nstack agent add` gets Commit statuses: write.

**In your project** — 3 files, text

- **`.pre-commit-config.yaml`**: `zizmor` 1.32.0.
- **`.github/workflows/pull-request.yml`**: a comment, the record's status as its event (D221).
- **`.nstack/handbook/07-governance.md`** §7 (D221): requiring `nstack / local checks` in an attested project, and the token that posts it.

**Migration**

- **An attested project on GitHub** (D221): add `nstack / local checks` to the required status checks of the default branch's ruleset (Settings → Rules → the ruleset → Require status checks). Until then, the author still edits the description after the last `nstack attest`.
- **An agent App made before this version** (D221): give it Commit statuses: write in its settings, and accept the change on its installation. Without it, `nstack attest` says the status is *not shown*, and a ruleset requiring the status waits.

---

## v0.29.0 — 2026-11-14

D210–D219, from a multi-agent project: four agent sessions and a coordinator on one repository, and what they met.

This is a minor version: a pull request whose explored sheet row was moved to a new head with its evidence unchanged was green and is now red (T4, D214). Two changes need a gesture without turning anything red:
- C10's warning now reads a due date only in bold (D211);
- a pull request blocked by a review's failed run is no longer unblocked by a new review, only by a new push (D218).

**In the engine**

- **`nstack claim` never takes an earlier cycle's start branch** (D210): an empty start branch a claim made for another title of the same id is that cycle's, and the claim makes its own; renewing a hold whose branch is gone starts one.
- **A criterion's due date is the one written in bold** (D211, PDR-0023): C10 reads only `**YYYY-MM-DD**` as due. A plain date, an amendment's or a reference's, is not read; a reached plain date is warned: put the due date in bold.
- **An agent builds and tests inside its sandbox** (D212):
  - `nstack agent run` sets the clone's `branch.autoSetupMerge=false` and `push.default=current`, so the agent branches and pushes without writing `.git/config`;
  - the agent's Claude Code settings open a cache of its own (`XDG_CACHE_HOME`), while uv and pre-commit keep the person's;
  - Unix sockets open only on the project's answer `agent_sockets: true`, the risk said as the agent starts;
  - `nstack claim`'s hints say `git push <remote> <branch>`, never `-u`.
- **`nstack agent status` shows this project's agents** (D213); `--all` shows the workstation's. One workstation may serve several clients.
- **A sheet row is bound to what was attested** (D214):
  - `nstack attest` keeps in its record each sheet row's kind, result, commit and a digest of its evidence;
  - `pr-check` fails T4 on an explored row whose Commit cell moved to another commit with the same evidence, and warns of a row a record held that the sheet no longer shows.
- **The limits an agent meets are said ahead** (D215): `nstack agent add` says that a workflow dispatch, and without `--workflows` a workflow change, are the person's; K3 says when a run read no label.
- **An issue no cycle plans is held as a deliverable is** (D216):
  - `nstack claim '#<n>'` (or `<n>`, `issue-<n>`) holds it on `nstack/hold/issues/issue-<n>`, its work on branches `issue-<n>-…`, in a framed project or not;
  - on GitHub, a comment on the issue names the holder, never an address;
  - `nstack unclaim '#<n>'` gives it back, and `nstack plan` lists the issues held.
- **`nstack doctor` says a workflow red on the default branch run after run** (D219, N2): read workflow by workflow, the branch's own events only. It is information that never changes the exit code, and it needs a token with Actions: read.

**In your project** — 19 files, text

- **`.copier-answers.yml`**: `_commit`, and the new answer `agent_sockets` (default `false`, D212).
- **`.github/workflows/pull-request.yml`** (D218): « Test sheet and cycle » runs on `pull_request` events only, no longer on a submitted review.
- **`.github/workflows/*.yml`**: `astral-sh/setup-uv` v10.3.3. **`.pre-commit-config.yaml`**: `check-jsonschema` 0.39.0.
- **`AGENTS.md`** (D216): an issue no cycle plans is held with `nstack claim '#<n>'`, and unclaimed once its work is merged.
- **`.nstack/handbook/`**:
  - `05-workflow.md` §7 (D214): what the record keeps of the sheet, and that evidence names its run;
  - `06-decisions.md`, `RULES.md`, `glossary.md` and `forms/adr.md`, `forms/pdr.md` (D211): the due date in bold;
  - `07-governance.md` §7 (D212, D215): the agent's sandbox, and the workflow gestures that are the person's;
  - `INSTALL.md` (D212, D213, D219): `~/.cargo` in the person's `allowWrite`, `agent status --all`, and Actions: read for doctor;
  - `project.md` (D210, D216): issue holds.
- **`.nstack/playbooks/`**: `verification.md` (D215, D218), a copy of one's own under a sandbox, and a review read at the next run; `framing.md` (D211).

**Migration**

- **A criterion whose due date is plain** (D211): `nstack plan` warns, C10 « no due date C10 can read ». Write the due date in bold: `**2026-12-19**`. A criterion that mixes a plain reference date and a due date needs the due one in bold, or the reference date is no longer mistaken for it.
- **Agents in a sandbox** (D212): restart them with `nstack agent run <name> -- claude` to get the clone settings and their own cache. A Cargo build writing `~/.cargo` needs that folder in your own sandbox's `allowWrite`. Keep `agent_sockets: false` unless an end-to-end test needs audio or a display: `true` also opens every socket of the host, the person's audio and a container engine included.
- **An open pull request whose explored row was moved to the head** (D214): it turns red on T4. The verifier explores it at the head with that run's own evidence, or puts the earlier commit back and confirms the head in the Confirmed column. The check needs the earlier state attested by this version: rows attested by 0.28.0 are not compared.
- **A pull request already blocked by a review's failed run** (D218): after the update, no review starts the check any more. A new push unblocks it — `git commit --allow-empty -m "Re-run the pull request check" && git push` — and so does a new review, before you take this version. An edit of the description does not, nor does a re-run, which replays the old review's payload and fails again.
- **`nstack doctor`** (D219): add Actions: read to its token to see the « Default branch » section.

---

## v0.28.0 — 2026-11-07

D209, from the fourth project: in a project whose checks are attested, the forge's CI reads the record it judges.

This is a minor version: a pull request whose head has no attested record, or a failed one, was green on the forge and is now red (A1, A2).

**In the engine**

- **An attested project's CI reads the record it judges** (D209): `nstack pr-check` under GitHub Actions fetches the remote's notes (`refs/notes/nstack/checks`) and judges the head as a workstation does — no record refused (A1), a failed or incomplete one refused (A2). The fetch carries the job's token in git's environment, masked for the runner, only towards GitHub and only under GitHub Actions; on a workstation the remote's own credential answers. A remote that cannot be read is a warning naming git's reason, never the silent `judged where nstack attest runs, not in CI` line it replaces.

**In your project** — 4 files, text

- **`.copier-answers.yml`**: `_commit`.
- **`.github/workflows/pull-request.yml`** (D209): the comment on `contents: read` says it covers the attested record.
- **`.nstack/handbook/07-governance.md`** §7, **`.nstack/handbook/RULES.md`** (D209): A1 and A2 are judged in CI too.

**Migration**

- **An open pull request red on `FAIL [A1] no record of the head`** after the update: run `nstack attest` on its head, push — the check reads the record again at its next run, a push or an edit of the description.

---

## v0.27.0 — 2026-11-07

D208, from the third project: a person named verifier of a test sheet must have a hand on the pull request.

This is a minor version: a pull request whose sheet names a person, `Verifier: @<handle>`, who has neither edited its description, nor reviewed it, nor commented on it, was green and is now red (T2) — once the project has taken its `pull-request.yml`, which gives the check what it reads.

**In the engine**

- **A person named verifier has a hand on the pull request** (D208): `nstack pr-check` reads, in one GraphQL query, the description's editors, the reviewers and the commenters, and T2 refuses each person named verifier who is none of them; a bot named with its `[bot]` suffix is the same account. Unread — no token, no answer, a field refused, more than one page — it is a warning, never a failure; on a workstation, under `nstack attest` and for `Verifier: session <id>`, it is not read.

**In your project** — 5 files, text

- **`.copier-answers.yml`**: `_commit`.
- **`.github/workflows/pull-request.yml`** (D208): the job receives `PR_NUMBER` and its token, with `pull-requests: read`, and runs again on a submitted review; `BASE_REF` is read from the pull request's event.
- **`.nstack/handbook/RULES.md`**, **`.nstack/handbook/05-workflow.md`** §7, **`.nstack/playbooks/verification.md`** (D208): each person named verifier must have written the sheet into the description, reviewed the pull request or commented on it, under their own account.

**Migration**

- **An open pull request red on `FAIL [T2]` "the verifier @<handle> left no trace on this pull request"**: the person named reviews the pull request, or writes the sheet into its description themselves — either starts the check again; a comment is read at the next run. If the sheet was not theirs, name the session or the person who actually verified it.

---

## v0.26.0 — 2026-11-05

D204, D205, D206 and D207, from the third project: a merge whose link the forge lost no longer keeps the commit record red, a criterion held by several merges keeps each one, a spike whose product is a record has its door named, and an attested project's screenshots have a route.

This is a minor version: `nstack deliver` records every answer of a criterion given more than once. Nothing green turns red; a record red on a lost link turns green.

**In the engine**

- **W1 reads a merge whose link the forge lost** (D204): a commit the forge lists no pull request for is read from the one its subject names — `… (#N)` or `Merge pull request #N` — when that pull request's `merged` event names this commit. A subject naming another, or a `referenced` event, proves nothing: the commit is still recorded.
- **A criterion held by several merges keeps each one** (D205): `--held '1=#603' --held '1=#605'` writes `Hold-Criterion: 1 #603 #605`, each answer checked; it was the last one alone. The record stands while any of them does, and `nstack plan` closes the row for any.
- **`nstack deliver` refusing a spike with no merge names its door** (D206): a spike whose product is a record, not shipped code, is a spike outside the code, `module: null`, and the closure accepts it from its line.

**In your project** — 8 files, text

- **`.copier-answers.yml`**: `_commit`.
- **`.nstack/handbook/RULES.md`** (D204): W1's row.
- **`.nstack/handbook/project.md`** (D205): a criterion held by two, in the example.
- **`.nstack/playbooks/framing.md`**, **`.nstack/forms/cycle.md`** (D206): a measure whose product is a record is a spike outside the code, even about one module; the closure reads it from the log issue it was run under, the project's or its module's.
- **`.nstack/playbooks/verification.md`**, **`.nstack/playbooks/tests.md`**, **`.gitignore`** (D207): where checks are attested, the verifier commits screenshots and videos on its own branch, `evidence/<pull request>`, never on the change's; each is linked from the sheet at that branch's commit, holds made-up data only, and is read before it is pushed.

**Migration**

- **A record red on a merge the forge lost** (`FAIL [W1]` on a commit whose subject ends with its pull request): nothing to do — the next run on `main` after the update reads it, and catches up from the last commit it recorded.
- **A spike measured outside the code, refused by `nstack deliver`**: on the decider's word, re-frame it `module: null` and accept it at the closure from its log line.

---

## v0.25.0 — 2026-11-05

D201, D202 and D203, from the third project: an update ahead of its release says its CI will fail, a session committing as an App is never told it is the person's, and a next cycle accepted while one runs has a state.

This is a minor version: a new optional field in a cycle's front matter, `accepted_on`. Nothing green turns red.

**In the engine**

- **`nstack update` ahead of the release** (D201): updating to a `vX.Y.Z` the registry does not list yet says so — the project's CI installs its engine from PyPI and stays red until the release is published. Said only when the registry answered.
- **`nstack agent status` reads who the checkout commits as** (D202): without `NSTACK_AGENT`, a `user.name` or `user.email` naming a bot is an agent, never the person. An App not made by `nstack agent add` is said so, its `gh` and hooks unknown to nstack; an agent's own App, committed as without `nstack agent run`, is named with the command that starts it.
- **A next cycle accepted while one runs** (D203): `accepted_on: YYYY-MM-DD` on a cycle still `proposed`. While a cycle runs, `nstack plan` no longer lists it under *Needs you* and says it starts at the running cycle's closure; with none running, it asks the decider to approve its `status: accepted` and its start, and K1's action names it. C3 refuses an `accepted_on` that is not a date; C5 is unchanged.

**In your project** — 8 files, text

- **`.copier-answers.yml`**: `_commit`.
- **`.nstack/install-engine.sh`** (D201): a published version it cannot install is explained, with its page; never a fall back to the repository.
- **`.nstack/handbook/INSTALL.md`** (D201): the registry's one other question.
- **`.nstack/playbooks/framing.md`** (D203): §3, when to write `accepted_on`; §5, a completed or shipped closure accepts the next cycle and moves its `start` to the closure's day, a reframed or stopped one leaves it to the decider again.
- **`.nstack/forms/cycle.md`**, **`.nstack/handbook/RULES.md`**, **`.nstack/handbook/project.md`**, **`.nstack/handbook/glossary.md`** (D203): the field, C3, *Needs you*, the cycle's states.

**Migration**

- **A next cycle the decider already accepted while the current one runs**, left `proposed` with their word quoted: add `accepted_on: <the day of the word>` to its front matter. `nstack plan` then stops asking for it.

---

## v0.24.0 — 2026-11-03

D199 and D200, from a reviewer agent on the third project: an agent knows who it is, and its tool works from the first run. D196 tried on the forge: two clicks.

This is a minor version: a new command, `nstack agent status`, and a kernel line. Nothing green turns red.

**In the engine**

- **`nstack agent run` says what the agent gets** (D199): as it starts, on the error output, what is removed — the person's tokens, SSH agent and git configuration — and what is kept: the agent tool's own configuration, and the person's files. The agent's own output is untouched.
- **For `claude`, settings of the agent's own** (D199, D200): `agent run` adds `--settings <agent folder>/claude-settings.json`. When the person's sandbox is on, it lets the agent reach the forge — on github.com, the host of a run's logs too — and write its `gh` folder, and sets `GIT_HTTP_PROXY_AUTHMETHOD=basic`. It never turns the sandbox off, nor touches a hook or a permission. Given the person's own `--settings`, it adds none and names the hosts their sandbox must open.
- **`nstack agent status [name]`** (D199): for an agent, who it is, whether this session is its, its `gh` and its hooks; for a person, the agents of the workstation.

**In your project** — 4 files, text

- **`.copier-answers.yml`**: `_commit`.
- **`AGENTS.md`** (D199): when `NSTACK_AGENT` is set, the agent is an nstack agent, and `nstack agent status` says which.
- **`.nstack/handbook/INSTALL.md`** (D199, D200): the agent's tool keeps the person's configuration; what the settings open.
- **`.nstack/handbook/07-governance.md`** (D199): the one test a person's guard hook against `gh` needs to let an agent's own through.

**Migration**

- **A guard hook of yours that refuses `gh`** refuses an agent's too, until it takes the test in `07-governance.md` §7.

---

## v0.23.0 — 2026-11-02

PDR-0022's third part, D196 and D198: an agent gets its own identity in one command, and its clone runs the project's hooks. D197: the pages say what the engine does, and the kernel no longer has an agent wait for approval before writing.

This is a minor version: a new command, `nstack agent`, a new dependency, PyJWT, and a kernel that drops one human turn, as **Migration** says. Nothing green turns red.

**In the engine**

- **`nstack agent add <name>` gives an agent its identity** (D196): run by a person, it makes a GitHub App from a manifest (*Create GitHub App*, one click), waits for its installation on the repository (*Install*, a second), keeps its key in a folder of the agent's own, readable by that person alone, and clones the project beside it, `<project>-<name>`, to commit and push as the App. Tokens are minted per call for that repository alone, valid one hour, never written to disk; git's credential helper and a `gh` that refuses `gh auth` use them. A push is tried without writing. `--mine` makes the App on the person's account when they cannot create one for the repository's owner; `--workflows` asks Workflows: write. Refused inside an agent's session.
- **`nstack agent run <name> -- <command>`** (D196) starts the agent in its clone without the person's tokens, SSH agent or git configuration, and refuses while their `~/.netrc` holds a login for the forge. It is not a sandbox, and says so.
- **The agent's clone runs the project's hooks** (D198): `agent add` installs them — gitleaks among them — with the engine's own pre-commit, outside the person's git configuration, and stops when it cannot. A project without `.pre-commit-config.yaml` gets none, said. CI's scan of the history stays the barrier: `--no-verify` skips a local hook.
- **A new dependency**: `PyJWT[crypto]`, which signs the App's tokens. `uv tool install` brings it.

**In your project** — 27 files, text and pinned actions

- **`AGENTS.md`** (D197, PDR-0022 §9): steps 1 to 5 go in the pull request's description, where its approver reads them; **an agent waits for no one before writing** — the cycle approved the scope, the merge approves the change. *Close* gives `nstack deliver` its `--session`.
- **`.nstack/handbook/INSTALL.md`** (D196): the agent's identity by `nstack agent add`, in place of an App made by hand.
- **`.nstack/handbook/07-governance.md`**, **`09-platform.md`**, **`.nstack/tooling-profile.md`** (D196, D198): the identity by command; its clone runs the project's hooks.
- **`.nstack/handbook/` `00-overview.md`, `03-contracts.md`, `04-ai-context.md`, `05-workflow.md`, `06-decisions.md`, `README.md`, `RULES.md`, `glossary.md`, `project.md`**, **`.nstack/forms/cycle.md`**, **`.nstack/playbooks/` `data-migration.md`, `documentation.md`, `framing.md`, `operations.md`**, **`CONTRIBUTING.md`**, **`.github/ISSUE_TEMPLATE/05-acceptance.yml`** (D197): one account of a deliverable's state — written at framing and at the closure, read in between; *What needs a person* and *Closure* in the glossary; what an agent loads said once, in the kernel; the checks required by `nstack settings --apply`; playbook codes apart from deliverable ids.
- **`.github/workflows/`** — `commits-on-main.yml`, `governance.yml`, `module-checks.yml`, `plan-on-the-forge.yml`, `pull-request.yml`: `astral-sh/setup-uv` v10.3.2, pinned by digest (#331); `governance.yml` says the checks are required by `nstack settings --apply`.
- **`.copier-answers.yml`**: `_commit`.

**Migration**

- **Your agents stop waiting for approval before writing.** If your team wants that turn, say so in your project's own instructions to its agents; the kernel no longer asks for it. The plan now goes in the pull request's description.
- **An agent's App made by hand keeps working.** To move to `nstack agent add`, run it with a new name: it makes a new App; uninstall the old one at the forge.
- **D194's *cannot say*** is unchanged: a cycle without *What needs a person* still reads it until the section is added.

---

## v0.22.0 — 2026-11-01

PDR-0022's second part, D194, and D195 from a pilot's issue: `nstack plan` opens with what needs a person.

This is a minor version: a new opening to `plan`, a new section in the cycle form, and what **Migration** says. Nothing green turns red.

**In the engine**

- **`nstack plan` opens with what needs a person** (D194): a charter or a cycle waiting for the decider's word, a cycle at its end or with nothing left to deliver, and each row of the cycle's *What needs a person* still open. A row goes when its deliverables are accepted, deferred or dropped; delivered, only a plain row whose gesture names what the record answers with. A row saying more than its ids stays until then: a delivery proves a merge, never a person's answer.
- **It says *Nothing needs you* only when that is certain** (D194): with no such section in the cycle, or checks that fail, it says it cannot say.

It reads the repository: a pull request waiting for a human approver is not in it yet.

**In your project** — 5 files, text only

- **`.nstack/forms/cycle.md`**: the section *What needs a person*, each row with its literal gesture.
- **`.nstack/handbook/project.md`**: what `plan` opens with, and when it cannot say.
- **`.nstack/playbooks/framing.md`**: fill the section while framing, and keep it true.
- **`.nstack/handbook/03-contracts.md`** (D195, #337): a test that a consumer refuses a later version names one never declared, `minutes/vnext`, never the next number. B1 reads any declared version a module names, refused or not.
- **`.copier-answers.yml`**: `_commit`.

**Migration**

- **A cycle already running reads *cannot say* until it has the section.** Nothing turns red. To get the answer, add *What needs a person* to the accepted cycle, from the form, by the way your project changes a cycle.
- **A consumer's test naming the next number** still fails B1 once the producer declares it: rename that version `vnext` in the test. No rule changed.

---

## v0.21.0 — 2026-11-01

PDR-0022, D192 and D193: agents deliver alone, and a person is asked only where it matters. Its first part.

This is a minor version: one more gesture at a kernel's *Close*, a new state the plan and the forge's display show, and what **Migration** says.

**In the engine**

- **`nstack deliver` records a delivery with no pull request** (D193). `nstack deliver D30 --held '#412'`, or `--held '1=#412' --held '2=#415'` criterion by criterion, writes an event on the deliverable's hold. It is refused with no merge of the deliverable on the default branch since the cycle started, with a criterion unanswered, or with an answer that is no merge of it nor the acceptance issue the cycle names for it. A session on the hold, its person or the decider records it. A deliverable carried over from an earlier cycle is recorded only by that issue.
- **`delivered` is computed, one way, everywhere** (D193). `plan` counts it, `claim` and `--take-over` refuse it, a record never goes stale, `board` closes its issue, and `pr-check` K3 warns when a pull request delivers it again. A merge it names reverted, or every merge, and it reads as back in work; its recorder or the decider withdraws a wrong record with `nstack unclaim`.
- **`nstack deliver --write-states`** (D193) writes the records in the cycle file at a closure, read back before anything is written: it refuses a change beyond the states.
- **`nstack plan`**: *Merged, not recorded* replaces D191's section. What it reads: a revert acting on what its body names, else on its title, by parity; **not read**, a revert in other words, or another forge's merge commit. A commit git cannot decode no longer stops it.

The rule sees that a merge exists, never that a criterion is met. A false record passes it; the closure's reading is what catches one.

**In your project** — 6 files, text only

- **`AGENTS.md`**: step 12 records the delivery.
- **`.nstack/handbook/project.md`**: `nstack deliver`, what it refuses and what it cannot see; a record's withdrawal; the cycle's diagram and the issues' closing.
- **`.nstack/playbooks/framing.md`** §4, §5: nobody writes a state during a cycle; `accepted` is written at the closure, the decider's word quoted once there where approval is waived; `--write-states` comes first at any ending, while the cycle is still accepted.
- **`.nstack/handbook/glossary.md`**: `delivered`; the decider reads the closure.
- **`CONTRIBUTING.md`**: delivered is recorded, not requested.
- **`.copier-answers.yml`**: `_commit`.

**Migration**

- **States already written stay true**: nothing to move by hand. A deliverable merged and still open appears under *Merged, not recorded*: its session runs `nstack deliver`. Until then, its hold goes stale as before.
- **Before closing or stopping a cycle, `nstack deliver --write-states`.** Nothing enforces it yet: a cycle closed without it keeps its records out of the file, and its issues read as not planned.
- **An agent's write access to `nstack/hold/*`** is what recording needs, as `claim` does: nothing to change where agents already claim.

---

## v0.20.1 — 2026-11-01

Two workstreams, D190 and D191, from the issues a second agent's first day on a project filed.

This is a patch: nothing green turns red.

**In the engine**

- **`nstack plan` says what is merged and not yet recorded** (D191, #328). `0 of 24 accepted` hid approved merges, and an agent told its decider an acceptance was owed for each. Below the holds, the plan names each deliverable still open whose commits on the default branch name it since the cycle started, in a title or a `Deliverable:` line, and how many, a revert taken off. It reads titles, checks no approval and moves no state: several pull requests may deliver one deliverable.

**In your project** — 4 files

- **`.pre-commit-config.yaml`**: the zizmor hook runs without `GH_TOKEN`, `GITHUB_TOKEN` and `ZIZMOR_GITHUB_TOKEN` (D190, #327). An empty one, as an agent's environment sets to keep a person's token away, made zizmor refuse its option before `--offline` counted: every commit and `nstack attest` touching a workflow failed before reading it. `env -u` has to exist where the hooks run.
- **`.nstack/handbook/project.md`**: the plan's new section, and what it does not check (D191).
- **`.nstack/playbooks/framing.md`** §4: a deliverable one approved pull request delivered, its sheet run, owes the decider no further request; the plan's own pull request may record several states together (D191).
- **`.copier-answers.yml`**: `_commit`.

---

## v0.20.0 — 2026-10-31

Six workstreams, D184 to D189, from the issues projects filed.

This is a minor version: it turns a green project red in two places, which **Migration** says.

**In the engine**

- **A manifest that moves what its module owes touches it** (D184, #319). Raising a module to `critical` said *Modules touched: 0, test sheet not required*; lowering it the same. A manifest moving `criticality` or `user_facing` now counts in `pr-check` and `pr-scope`, so T1, P1 and the cycle rules apply. The rest of a manifest stays a description.
- **Another session of one person does not renew a hold** (D185, #315). Two agents of one person flipped a hold with no one told. A session renews only a hold it is on, or one naming no session; another is refused by `claim`, and by `unclaim` unless the hold is stale or that person is the decider. It takes the hold with `--take-over` on the person's word, stale or not, recorded with the session it leaves, and its open pull requests are told. K5's advice says the command as it runs. A person with no `--session` still renews.
- **B6's action names the order of a new contract version** (D186, #318). No rule is relaxed.
- **A row whose columns moved is T2, not *passed without evidence*** (D187, #317). A bare `|` ends a cell, in a code span too; the message names it and its escape. A row that reads well stays untouched, cells beyond the header included.
- **`doctor`'s L6 counts as an agent identity a bot address on a commit naming a session** (D188, #310). One Dependabot commit no longer hides the notice that every change waits for a human.
- **`nstack plan` names the empty start branches a claim left** (D189, #316), with the commands that delete them, once the delivery is recorded on the default branch, the state moved on, or the deliverable belongs to another cycle with no live hold. It deletes nothing.

**In your project** — 10 files, text only

- **`.nstack/handbook/03-contracts.md`** §4: *Declaring a version is not writing it*: the producer declares and goes on writing v1, the consumer reads both, the producer writes v2 (D186).
- **`.nstack/handbook/project.md`**: two agents of one person are two holders, and the command a new session runs (D185); the empty start branch (D189); a manifest moving what its module owes (D184).
- **`AGENTS.md`**: another agent's session is someone else, even for your person (D185); step 12 names the empty start branch (D189).
- **`.nstack/handbook/02-modules.md`**, **`.nstack/handbook/05-workflow.md`**, **`.github/pull_request_template.md`**: a manifest moving criticality or the user-visible surface changes its module (D184).
- **`.nstack/playbooks/verification.md`**, **`.nstack/handbook/RULES.md`** (T2, B6): how to write a `|` in a cell; where B6 points (D186, D187).
- **`CONTRIBUTING.md`**: two agents of one person are two holders (D185).
- **`.copier-answers.yml`**: `_commit`.

**Migration**

- In a framed project, a pull request that only moves a module's `criticality` or `user_facing` is delivery work: it names a ready or in-progress deliverable of the accepted cycle, or carries `out-of-cycle` with its `Out of cycle: <reason>` line. In any project, it owes a sheet when the stricter of the two values asks one.
- Moving one module's value while changing another module, its code or its value, fails P1: one pull request each, or the `cross-module` label.
- An agent resuming under a new session name no longer renews its hold: `nstack claim D<n> --take-over --person <the person the refusal names> --session <it>`, on that person's word. `nstack unclaim` from that session is refused too, unless the hold is stale or that person is the decider. An agent always passes `--session`: without it, it renews as a person would.
- After a take-over, the session it left is off the hold: a pull request carrying only that session's commits fails K5 until a commit names the new one.
- `nstack plan` may list empty start branches on the first run: reading the list and running its commands is optional.

---

## v0.19.4 — 2026-10-29

Three workstreams, D181 to D183, from the third project's first day with a second agent approving.

This is a patch version: it turns no green project red — a warning says less, nothing refuses more.

**In the engine**

- **`pr-check` no longer tells a delivery to edit the cycle file** (D183). On a deliverable still `ready`, K3 said *set its state: in-progress in the cycle file, in this pull request*: on `approval: agent` that file is under `docs/`, which a human approves, so no agent could approve such a delivery. Now K3 says nothing when someone holds the deliverable — the hold records that work started — and, when nobody does, its action is `nstack claim`. The cycle file changes in the plan's own pull requests, never in a delivery's.
- **Messages say *another agent***, not *another contributor's agent* (D181): `doctor`'s L6 and M13, `nstack new-module`'s note.

**In your project** — 9 files, text only

- **`.nstack/handbook/07-governance.md`** §7:
  - **independence is the identity's, not the person's** (D181): two agents one contributor runs, each under its own App, approve each other's changes; what no agent may approve — what a human must, what it pushed — is unchanged;
  - **two agents never loop** (D182): the reviewing agent approves or comments, never *request changes*, never pushes to the change it reviews; one round, then it approves or hands the change to a human.
- **`AGENTS.md`**: an agent approves another agent's change — one round, never pushing to it, never *request changes*.
- **`.nstack/playbooks/framing.md`**: `in-progress` is said by the hold; the cycle file follows in the plan's own pull requests, never in a delivery's (D183).
- **`CONTRIBUTING.md`**, **`.nstack/handbook/INSTALL.md`** (*one App per agent*), **`.nstack/handbook/05-workflow.md`**, **`.nstack/handbook/RULES.md`** (G21), **`.github/CODEOWNERS`**'s comment on `agent`: *another agent*.
- **`.copier-answers.yml`**: `_commit`.

**Migration**: nothing to do. A delivery pull request no longer needs to change the cycle file's state.

---

## v0.19.3 — 2026-10-28

One workstream, D180: a review of the whole after v0.19.2 found pages written before `approval: agent` that still said a human always approves.

This is a patch version: it changes no behaviour, and turns no green project red.

**In the engine**: nothing.

**In your project** — 6 files, text only

- **`AGENTS.md`**: on `approval: agent`, an agent approves another contributor's change to a `prototype` or `standard` module as its verifier — or, where no sheet is owed, its reviewer — saying in the approval its session and what it is expert in. It named the verifier alone.
- **`.nstack/handbook/07-governance.md`**:
  - the table's agent identity and default code owner rows, and §7's point 2, are qualified by the answer;
  - §7 lists every path kept for a human on `agent`, as `doctor` reads them: `CONTRIBUTING.md`, `SECURITY.md`, the code owners file and the hooks' configuration were missing.
- **`.nstack/handbook/05-workflow.md`**: who approves is a human code owner — or, on `agent`, another contributor's agent for a `prototype` or `standard` module. It said *the same for every project*.
- **`.nstack/handbook/09-platform.md`**, **`.nstack/tooling-profile.md`**: changes arrive *behind the approval the project asks for*, not *a human approval*.
- **`.nstack/handbook/RULES.md`**: GitHub's checklist has twenty-one lines, G21 among them.
- **`.copier-answers.yml`**: `_commit`.

**Migration**: nothing to do.

---

## v0.19.2 — 2026-10-28

Three workstreams, D177 to D179, from the third project's first day on v0.19, before its colleagues' agents join it.

This is a patch version: it turns no green project red.

**In the engine**

- **`nstack doctor` says when no second agent identity can approve** (D178, #304). On `approval: agent`, L6 says, as information, how many agent identities the recent history shows when there are fewer than two. Until another contributor's agent works under an identity of its own, every change waits for a human: an identity never approves what it pushed.

**In your project** — 5 files on `approval: human`; on `agent`, the code owners file's comment too

- **`CONTRIBUTING.md`**: a new first section, *Joining the project* (D179). Its seven steps point to where each is said in full:
  1. access;
  2. the engine at the project's version, and the hooks;
  3. the agent's identity — whose act it is, the session's name, one per contributor on `agent`;
  4. `doctor`, its forge part the decider's;
  5. `plan`;
  6. who approves;
  7. a friction reported, a private project kept out of the framework's public tracker.

  `claim` is shown with `--person` and `--session`.
- **`AGENTS.md`**: an agent approves a pull request only on `approval: agent`, as the verifier of another contributor's change to a `prototype` or `standard` module (D179). It said *never*.
- **`.nstack/handbook/07-governance.md`** §7 (D178, D179):
  - on `agent`, a change to a `prototype` or `standard` module is approved by a human **or** another contributor's agent;
  - the answer changes nothing until a second agent identity exists;
  - where the forge cannot guard, neither answer is enforced.
- **`.nstack/handbook/INSTALL.md`** (D177, D179):
  - a version published minutes ago may not be served yet by PyPI's CDN: wait, then run the command again;
  - the agents' App checklist asks for one App per contributor's agent on `agent`.
- **`.copier-answers.yml`**: `_commit`.
- **`.github/CODEOWNERS`**, on `agent` only: its comment says a human or another contributor's agent approves the paths it does not name.

**Migration**: nothing to do.

---

## v0.19.1 — 2026-10-28

One workstream, D176, found by the third project the day v0.19.0 came out.

This is a patch version: it turns no green project red.

**In the engine**

- **Every install nstack prints reads the index afresh** (D176, #301). An hour after v0.19.0 was published, `uv` answered from its cached index that the version did not exist. The commands nstack prints now carry `--refresh-package napkinstack`:
  - `doctor`'s workstation line and its newer-version line;
  - the engine provenance's action, when the project needs another version;
  - `update`'s refusal to go back.

  CI's `.nstack/install-engine.sh` already did.

**In your project** — 2 files

- **`.nstack/handbook/INSTALL.md`**: *Receiving a new version* installs with `--refresh-package napkinstack`.
- **`.copier-answers.yml`**: `_commit`.

**Migration**: nothing to do. To take this version the day it comes out:

```
uv tool install "napkinstack==0.19.1" --refresh-package napkinstack --with-executables-from pre-commit
```

---

## v0.19.0 — 2026-10-28

Two workstreams, D174 and D175: who approves a change becomes the project's answer (PDR-0021), raised by the third project before a second contributor joins it.

It is a minor version because the engine does more: a new answer, `approval`, a new rule of the manifests, M13, and a new setting, G21. A project that answers nothing approves as today, and turns nothing red.

**In the engine**

- **The project answers who approves a change to a `prototype` or `standard` module** (D175, PDR-0021): `approval: human`, the default and today's behaviour, or `agent`. The answer is not asked at `nstack init`; the decider changes it in `.copier-answers.yml`, in a pull request a human approves.
- **On `agent`, the code owners file keeps a human where one must approve.**
  - It names an owner for the project's rules (`AGENTS.md`, `CONTRIBUTING.md`, `SECURITY.md`, `.nstack/`, the forge's folder, the code owners file), its records (`docs/`), its answers, its hooks' and lint's configuration, and every module neither `prototype` nor `standard`. It names no default owner: what it does not name is approved by another contributor's agent.
  - The file is read as the forge reads it: gitignore patterns, the last rule matching a path deciding it.
  - **`nstack doctor` L6** names each path left without an owner, and a default owner if one is there.
  - **Rule M13**, run by `nstack fitness` and CI, refuses the same. The forge reads the code owners file from the base branch, so a pull request raising a module's criticality brings its line.
  - **`nstack new-module`** writes no code owner line for a `prototype` or `standard` module.
- **G21**: the most recent push approved by someone other than its pusher. `nstack doctor` asks it on `agent` alone, where it blocks; `nstack settings` plans it; elsewhere it is *not applicable*, and `init` does not print it.
- **A compliant repository on `human`** reads *compliant, 1 not applicable*, and guarded.
- `pathspec`, already installed through Copier, is now a declared dependency.

**In your project** — 9 files on `human`; on `agent`, the code owners file too

- **`.github/ISSUE_TEMPLATE/02-bug.yml`**: the bug form asks for the pull request that brought the defect, or *unknown*. Escaped defects replace the approver's findings beyond the verifier, a measurement no project could take.
- **`.github/pull_request_template.md`**: the verifier line asks what it is expert in, for the module, on `approval: agent`.
- **`.nstack/handbook/07-governance.md`** §7: *Where another contributor's agent approves*: the answer, the code owners file, G21, what the approving agent says, a contributor alone.
- **`.nstack/handbook/05-workflow.md`**: the approver of a `prototype` or `standard` module may be the verifier, another contributor's agent; the postures' table says so.
- **`.nstack/handbook/10-measurement.md`**: *Escaped defects* replaces *Findings beyond the verifier*.
- **`.nstack/handbook/RULES.md`**: M13 and G21; L6 on `agent`.
- **`.nstack/handbook/INSTALL.md`**: G21 in the checklist.
- **`CONTRIBUTING.md`**: who approves, on either answer.
- **`.copier-answers.yml`**: `approval: human`, and `_commit`.
- **`.github/CODEOWNERS`**, on `agent` only: no default owner; `docs/`, `CONTRIBUTING.md`, `SECURITY.md`, the hooks' and lint's configuration named. On `human` it is unchanged.

**Migration**: nothing to do on `human`. To move to `agent`, in one pull request a human approves:

1. Set `approval: agent` in `.copier-answers.yml`.
2. Remove the `*` rule from the code owners file, and name an owner for each path `nstack doctor` lists under L6 (`nstack fitness` says the same, as M13).
3. On GitHub, require the approval of the most recent push (G21) beside the rules already in place: `nstack settings` prints the call.
4. Give each contributor's agent an identity of its own; on GitHub, an App that may write contents. Whether GitHub counts an App's approval toward the required ones is reported in practice, not documented: the first cross-approved pull request is its proof.

---

## v0.18.1 — 2026-10-27

Three workstreams, D171 to D173; D173 was found by the third project.

This is a patch version: it turns no green project red.

**In the engine**

- **An attested record keeps each module's results** (D173, #295). `nstack attest` keeps 64 KiB of a step's output, and `Module checks` is one step for every module: one cut across the whole fell inside the middle module, its build and its `test result:` lines with it.
  - An output over the cap is now cut within each log group the module script prints, one per module: a quarter from the group's head, its commands, and the rest from its tail, its results.
  - The room a small group leaves goes to the others; a small module is kept whole.
  - The cap, the hash of the whole and the record's format are unchanged. An output with no group keeps its head and tail, the tail now the larger part.
- **The command help** names what v0.18.0 added (D171): `manifests` M1-M12, `pr-check` A1-A2 and C9, `release` empties `dist/<module>` first, `unclaim` on a closed cycle's hold.

D172 changes only this repository: a test fails when a rule of the rules' page is named by no test.

**In your project** — 9 files, the docs read against the code after v0.18.0 (D171)

- **`.nstack/handbook/06-decisions.md`**: an overdue review is warned of at each cycle's closure (C10), not at a quarterly ritual; the review's diagram says *Met* and *Missed*.
- **`.nstack/handbook/10-measurement.md`**: the decision review is at each cycle's closure, as C10 names them, read in one line: *met · missed · superseded*.
- **`.nstack/handbook/RULES.md`**: the pull request's rules in the diagram include A and C9.
- **`.nstack/handbook/project.md`**: the pull request check row names C9.
- **`.nstack/handbook/glossary.md`**: a new row, *Reading · met · missed · superseded*; a hold lasts its cycle.
- **`.nstack/handbook/INSTALL.md`**: `nstack plan` shows the decisions due at a closure; `nstack e2e` runs one at a time on a machine.
- **`.github/pull_request_template.md`**, **`.nstack/playbooks/verification.md`**: a second confirmation goes after a `;`.
- **`.copier-answers.yml`**: `_commit`.

**Migration**: nothing to do.

---

## v0.18.0 — 2026-10-27

This version holds eight workstreams, each from an issue the third project raised or a decision taken on one:

- **D162**: an attested record names no path of the machine that ran it (#277).
- **D163**: `nstack release` says what it empties (#276).
- **D164**: where approval is waived, the decider's word quoted stands for it (#278).
- **D165**: a hold lasts its cycle, and `unclaim` says so (#280).
- **D166**: `attest` keeps a passed module check for the same commit, base and engine (#275).
- **D168**: a closure is told which decisions are due, rule C10 (PDR-0020, #279).
- **D169**: T4 reads every confirmation in a Confirmed cell (#288).
- **D170**: one end-to-end run at a time on a machine (#287).

D161 and D167 change only this repository: the register's open table, and PDR-0020 accepted.

It is a minor version because the engine does more: a new rule, C10, that only warns; `attest --again`; the e2e lock. Its own changes turn nothing red; the e2e audit's judgement, announced by v0.17.0, reaches the projects it named (see Migration).

**In the engine**

- **A closure is told which decisions are due** (D168, PDR-0020). Rule C10 is a warning of the plan, shown by `nstack plan`, `nstack fitness` and CI, and it never fails anything.
  - **When a record is due.** An accepted record of `docs/pdr/` or `docs/adr/` is due at a closed or stopped cycle's closure when its success criterion section names the cycle (by its file, `03-the-window`, or as *cycle 03*), or names a `YYYY-MM-DD` date that the cycle's `ended_on` reached.
  - **Which closure.** A date is due at the first closure that reaches it. A reading dated on or after a date answers it. A closure before the record's own date is not one it could be read at.
  - **What clears it.** One line under the criterion, dated on or after the closure:

    ```
    Read at 03-the-window's closure, 2026-10-27: met
    ```

    Only the criterion section is read. Comments and the reading lines themselves are not read for dates.
- **`nstack attest` keeps a passed module check** (D166, #275). It keeps it when it attests the same commit again, typically after the verifier filled the sheet, with the same base commit, the same person, and the same engine — published, or named by a commit with no change of its own.
  - A kept check says where it comes from (`kept_from`) and carries that run's evidence.
  - `nstack attest --again` runs every check.
  - An untracked file now marks a local engine `-dirty`, in every judging command's first line too.
- **A record names no path of the machine that ran it** (D162, #277). Every string of an attested record is written with the checkout's root as `<root>` and the home folder as `~`, whole folders only. Records already pushed keep their paths.
- **`nstack release` says what it empties** (D163, #276). Before emptying `dist/<module>`, it names the files it removes:

  ```
  -> install: dist/install emptied first, 6 files: a, b, c, d, e, and 1 more
  ```

- **`nstack unclaim` on a hold of an ended cycle** (D165, #280) says that the hold ended with its cycle, and exits 0. It writes no event, and the branch is kept as the hold's record.
- **T4 reads every confirmation** (D169, #288). Each clause of a Confirmed cell, separated by `;`, starts with the commit it confirms. The head at the start of any clause confirms the scenario.
- **One end-to-end run at a time on a machine** (D170, #287). `nstack e2e`, and `nstack attest` through it, take an advisory lock, `flock(2)`, in `$XDG_RUNTIME_DIR`, else in the temporary folder, per user.
  - A second run waits, and says which module, folder and process holds the lock.
  - One lock per machine and user, whichever project started the run: what an e2e drives is the machine's.

**In your project** — 11 files

- **`.nstack/forms/pdr.md`, `.nstack/forms/adr.md`**: the reading line, commented, under the success criterion (D168).
- **`.nstack/playbooks/framing.md`**:
  - §3: where the project's rules waive approval, the decider's word quoted in the page it accepts stands for it (D164).
  - *Decisions*: the closure reads what C10 names (D168).

  Run `nstack skills` afterwards so that the framing skill says it too.
- **`.nstack/handbook/06-decisions.md`** §6: the decision loop's review happens at each closure (D168).
- **`.nstack/handbook/05-workflow.md`** §7: a later confirmation joins an earlier one, after a `;` (D169).
- **`.nstack/handbook/07-governance.md`**:
  - a record is published with the repository, and what `attest` replaces in it (D162);
  - what `attest` keeps, and `--again` (D166).
- **`.nstack/handbook/09-platform.md`**:
  - what `release` empties, and one release for two packages from one checkout (D163);
  - one e2e at a time (D170).
- **`.nstack/handbook/project.md`**: *A hold lasts its cycle* (D165), and C10 in the plan's row (D168).
- **`.nstack/handbook/RULES.md`**: C10's row.
- **`.nstack/handbook/INSTALL.md`**: the holds ruleset keeps a hold's branch (D165), and `attest` keeps a passed check (D166).
- **`.copier-answers.yml`**: `_commit`.

**Migration**

- **Records a closure left unread now show a C10 warning,** one per record and closure. Read each, then write its line under the criterion. Nothing turns red. A reading written elsewhere in the record, or in another shape, is not read: the line is the record's one addition (PDR-0020).
- **The e2e audit now judges** a project made at v0.17, and one that jumped to v0.17 from v0.14 or earlier, as v0.17.0 announced, starting with the update's own pull request. Both of its judgements apply there:
  - **the audit itself:** an undeclared error in a run's logs fails it, and an undeclared warning too from criticality `high`;
  - **a silent run:** a run the audit read no log of fails it.

  Before taking v0.18.0, run `nstack e2e` on v0.17.0 and read what its audit reports. Declare in `evidence.provoked` each line a scenario provokes on purpose, and apply v0.16.0's migration to each module that declares it.

---

## v0.17.0 — 2026-10-25

This version holds five workstreams, asked by the maintainer or found by an independent verifier:

- **D155**: `nstack plan` says the project across its cycles.
- **D157**: the cycle form, copied as it comes, is readable by the plan's check again.
- **D158**: a front matter nobody can read is refused as C1, never a traceback (#268).
- **D159**: the charter's success criteria are recorded where a cycle closes (PDR-0019).
- **D160**: a value of the wrong kind in a front matter is refused, never a traceback.

D154 and D156 change only this repository: the register's rows, and PDR-0019 proposed.

It is a minor version because `nstack plan` says more, and because C6 now checks a cycle's `success:` key, which can turn a green project red.

**In the engine**

- **`nstack plan` says the project across its cycles** (D155). The view comes after the plan's checks, and is printed even when they fail. Who holds what comes after it. It is read from `docs/project/` and kept nowhere:

  ```
  Project: 0 of 3 success criteria met · criterion 1 observed since 2026-10-17 · 3 cycles: 1 accepted, 1 closed, 1 stopped
    01-first-meeting  stopped (reframed) on 2026-10-13 · 1 of 7 accepted · 6 deferred
    02-the-audio      closed (completed) on 2026-10-17 · 9 of 9 accepted
    03-the-window     in progress, ends 2026-11-07 · 18 of 20 accepted · 2 in progress
    Later in 03-the-window, for the next framing: 9 candidates
  ```

  - **Each cycle is counted as its own line counts it.** Deliverables are never added up across cycles: one that a cycle deferred is often framed again in the next, and a total would count it twice.
  - ***Later*** is the running cycle's. Between two cycles, it is the last ended cycle's, and with none ended yet, the last cycle's. A list is counted one item each, and prose is said as prose.
  - **A status or an outcome the plan's rules refuse is said as unknown,** and a date they refuse is left out. None is printed raw.
  - **`nstack fitness`, CI and the forge are unchanged.** The view is a display and never fails.
- **The project's success is recorded where a cycle closes** (D159, PDR-0019).
  - **Where it is recorded.** A closed or stopped cycle's front matter may carry `success:`: for each charter criterion the closure moved, its number in the charter's list (from 1), its state (`met` or `observing`), and for `observing` the day observation started (`since`).
  - **How a criterion's state is read.** It is the latest record, in the order of the cycles. A criterion never recorded is not yet met. A criterion still holding the form's words keeps its number but is never counted. The charter is unchanged (C9).
  - **When every criterion is met,** the line says the charter's goal is reached and that the decider says whether the project is finished. The tool never closes the project.
  - **What C6 refuses:**
    - a record in a cycle that is not closed or stopped;
    - a value that is not a list of mappings;
    - a criterion that is not a whole number from 1;
    - the same criterion twice in one closure;
    - a number the charter does not fill;
    - an unknown state;
    - `observing` with no day.
- **A value of the wrong kind is refused, never a traceback** (D160). This covers a list or a mapping where a rule expects one word, such as `state: [met]` or `status: {a: 1}`. It is refused under its own rule (C2, C3, C4, C6 or C7), and a deliverable in that case is not taken (`claim`) or delivered (K3). Until now, it raised `TypeError: unhashable type` in the same commands as D158's.
- **A front matter that cannot be read is refused as C1** (D158, #268). This covers a file that is not UTF-8 and a date that does not exist, such as `2026-02-30`. Each is named with its file and an action. Until now, every command that reads the plan stopped on a traceback: `plan`, `fitness`, `doctor`, `claim` and `board`.

**In your project** — 8 files

- **`.nstack/forms/cycle.md`**:
  - D157: the glossary's line leaves the front matter for the heading. It was broken since v0.11.0: inside, it opened a YAML folded scalar, so a cycle copied from the form failed C1 before a word of it was written. Cycles already written are untouched.
  - D159: a commented `# success:` block, after `# ended_on`.
- **`.nstack/handbook/project.md`**: the section *The project across its cycles*.
- **`.nstack/playbooks/framing.md`** §5: where a closure records `success:`, and what to present when the goal is reached. Run `nstack skills` afterwards so that the framing skill says it too.
- **`.nstack/handbook/RULES.md`**: C6's row names the success records.
- **`.nstack/handbook/glossary.md`**: the row *met · observing*.
- **`.nstack/handbook/INSTALL.md`**: `nstack plan`'s line in the command list.
- **`.pre-commit-config.yaml`**: zizmor v1.31.1.
- **`.copier-answers.yml`**: `_commit`.

**Migration**

- **A cycle that already holds a `success:` key of its own is now checked by C6.** Rename that key, or make it a closure's record. `success:` is optional, and a cycle without it is read as before.
- **The e2e audit judges a silent run for every project whose history recorded v0.15.x or v0.16.x,** starting with the update's own pull request. This newly covers a project made at v0.16, and one that jumped to v0.16 from v0.14 or earlier. Before taking v0.17.0, apply v0.16.0's migration to each module that declares `evidence.provoked`. A project that jumps straight to v0.17 from v0.14 or earlier, or is made at v0.17, is only reported, and is judged from v0.18.

---

## v0.16.0 — 2026-10-24

This version holds four workstreams:

- **D150**: the forge allows no credential that administers a repository without being able to commit to it. PDR-0008 is clarified, and the decider chose that a person runs the apply mode.
- **D151**: `nstack settings --apply`.
- **D152**: `doctor` reads the rules of the default branch.
- **D153**: `nstack update` names what holds its working tree.

It also takes D144's second step: the e2e audit, which reported a run it read nothing of since v0.15.0, now judges it.

It is a minor version because it adds a command option and can turn a green project red.

**In the engine**

- **`nstack settings --apply`** (D151, PDR-0008): the settings in one gesture of the person who holds administration, never delegated.
  - **What it does.**
    - It makes the calls the print mode shows, under the person's `GH_TOKEN` (else `GITHUB_TOKEN`).
    - It prints each call with the forge's answer. A refusal is named, and the remaining calls are still made.
    - When at least one call was made, `nstack doctor` then reads the result back and the person is told to revoke the credential. The exit code is 1 when a call was refused, otherwise `doctor`'s own (0, 1 or 2).
    - With nothing to make, it says so and exits 0.
  - **When it refuses.**
    - Before any call: in CI, without a token, and when the token it would use is a GitHub App's (`ghs_`, `ghu_`).
    - Before any write: when a rule within the plan's reach could not be read.
  - **What it changes.** It adds and strengthens:
    - it deletes or rewrites no ruleset: a ruleset name already taken gets a free one;
    - it adds no bypass actor;
    - it never turns on Actions that are disabled;
    - it never follows a redirect on a write.

    The one setting it changes rather than adds is G19: it renames the default branch to `main` when it is not, which moves open pull requests and clones' upstream to the new name.
  - **When the forge refuses a ruleset** that holds the required checks, whatever the reason, it is tried again without them, and G4 is named as the step left. The forge may refuse a check it has never seen run (D26).
- **`nstack settings`, print mode.** It now reads the rulesets in place and plans a free name. It no longer plans G7 and G8 when Actions are disabled, and says why.
- **`nstack doctor` and `nstack settings` read the rules of the repository's default branch** (D152), where the checklist's ruleset applies. On a repository whose default branch is not yet `main`, that ruleset was never seen in place.
- **`nstack update` says what holds its working tree, and starts from a worktree** (D153, #261).
  - **The refusal names the files.** It names up to five of them and says whether each is *modified* or *untracked*. Its action works on what is there: commit, `git stash -u` then `git stash pop`, or a worktree at the default branch's tip, with the command given.
  - **A worktree detached exactly at the default branch's tip is accepted,** local or remote-tracking. Any other detached HEAD, or a feature branch, is still refused. `update --forge` follows the same rules.
  - **Copier's *Make sure Git >= 2.24* line is no longer shown.** On a recent git it misread as a broken workstation.
- **The e2e audit judges a silent run** (D144).
  - **Where it applies:** a module that declares `evidence.provoked`, whose command exits 0.
  - **What makes a run silent:** it left in `$NSTACK_EVIDENCE` no `.log` or `.jsonl` file holding a line whose level the engine reads. The engine reads JSON level keys, a leading level word, GLib's `Domain-WARNING`, `level=`, or the module's own `evidence.levels`. Neither the command's output (`output.txt`) nor a link counts.
  - **When it fails:** for a project whose history recorded v0.15.x and that is now at v0.16.x, starting with the update's own pull request.
  - **When it is only reported:** for a project that jumps from v0.14 or earlier, or was made at v0.16. Such a project is judged from v0.17.
  - **Unchanged:** a run that exits non-zero already failed, and a run that exits 77 is still recorded *not run*.

**In your project** — 2 files

- **`.nstack/handbook/INSTALL.md`**:
  - on GitHub, the gesture: `nstack settings --apply` in your own terminal, never through your agent's session, the token read without echo (`read -rs GH_TOKEN`) and unset afterwards;
  - on every forge, the command list names `--apply`.
- **`.copier-answers.yml`**: `_commit`.

**Migration**

- **Before taking v0.16.0, for each module that declares `evidence.provoked`:**
  - every path where the e2e cannot run on the machine ends with `exit 77`, not `exit 0`;
  - a run that does run writes its logs into `$NSTACK_EVIDENCE` (subfolders included) as `.log` or `.jsonl`, in lines whose level the engine reads. A module that writes only to its output, or in a format of its own, declares `evidence.levels`. The v0.15 run already lists a file whose lines carry no level as *not read*;
  - the e2e command never exits 77 on a real failure: a 77 passes `nstack e2e` whatever its logs say.
- **`nstack settings --apply` is optional.** The printed calls and the checklist by hand stay valid.

---

## v0.15.1 — 2026-10-24

Four workstreams, D146 to D149, all found by the third project.

This is a patch version: it turns no green project red.

**In the engine**

- **`attest` and `pr-check` take a pull request's labels the same way** (D147, #244).
  - **`--labels`** now works on both commands.
  - **`PR_LABELS`** is read by both when the option is not given, so v0.13.0's `PR_LABELS=out-of-cycle nstack attest` works again: v0.14.0 recorded it 4 of 5.
  - **A failed `attest` step says why.** It prints its `FAIL` lines and the action under each. A step that prints no `FAIL` line shows its last eight lines.
- **`nstack claim` makes no second work branch** (D149, #232).
  - **Any existing `d<n>-…` branch is the work**, the way the hold already counts it. The claim takes the one checked out, else the remote's, else this checkout's.
  - **A branch that exists here only** is said, with the push that keeps the hold fresh.

**In your project** — 5 files, for a project on GitHub

- **`.github/workflows/pull-request.yml`** (D146, #248): a later event of a pull request cancels the earlier event's run (`concurrency`). The verdict shown is therefore the last event's, never a stale one that finished last.
- **`.nstack/playbooks/verification.md`** (D148, #243): a new *Mutants* section.
  - The language's tool first: `cargo-mutants`, `mutmut`, Stryker or PIT.
  - By hand, each run under `timeout`; a timeout counts as killed.
  - The source restored on every exit.
  - The counts reported: killed, survived, timed out.
- **`.nstack/handbook/INSTALL.md`**: `pr-check` and `attest` are shown with `--labels`.
- **`.nstack/handbook/project.md`**: `claim` makes the work branch *unless one exists*.
- **`.copier-answers.yml`**: `_commit`.

**Migration**: nothing to do. A cancelled run of *Test sheet and cycle* shows as *cancelled*; the run of the later event gives the verdict.

---

## v0.15.0 — 2026-10-24

Five workstreams:

- **D141** (PDR-0018, ADR-0010): git is required and the forge is the project's choice;
- **D142**: `attest` never publishes an unknown identity;
- **D143**: the ignore list keeps source code in;
- **D144**: the e2e audit, before it judges;
- **D145**: an update from v0.14 keeps the lines a project added under `.github/`.

A minor version, because it turns some green projects red:

- **The audit judges.** The e2e audit brought by v0.14.0 now judges, for a project whose history recorded v0.14.
- **The identity is checked.** `attest` refuses an identity the project's history does not show.

**In the engine**

- **The forge is named once** (D141).
  - **The `forge` answer.**
    - `nstack init --forge github|gitlab|forgejo|gitea|other|none`, GitHub by default.
    - `--github-repo` is asked only on GitHub, `--repository` at a named forge (not for `none`).
  - **What a project off GitHub gets:**
    - checks `attested` by default;
    - no GitHub workflow;
    - the ownership file at the root;
    - the pull request form where its forge reads it.
  - **Every command says what it cannot verify or show off GitHub:**
    - `doctor` reads no G rule, lists what the forge should refuse (read by no version yet), says the repository is unguarded and that the record of commits on main does not run, and exits on the workstation's rules alone;
    - `settings` says it has nothing to apply — it writes GitHub's settings only;
    - the hold's display, `board` and the attested status say *not shown — forge <name>*;
    - `pr-check` says how T2 compared the verifier;
    - `landed` does not run.

    GitHub Enterprise Server is read through `github_repo` and `GITHUB_API_URL`.
  - **`nstack update --forge <name>`** moves a project to another forge at its own version, on a branch.
    - The ownership file, the pull request form and `SECURITY.md` are carried, the project's lines kept and a conflict marked.
    - Leaving GitHub turns `checks: forge` into `attested`.
    - A `forge` changed by hand is refused by `update` and reported as gap L9.
    - `--forge` is refused with `--ref`, and `--github-repo` or `--repository` without `--forge`.
- **`nstack attest` records only an identity the project already shows** (D142).
  - **Before any check**, the identity it would record is compared with the addresses in the project's history, up to its base.
  - **An unknown identity is refused**, naming it and the remote it would reach, unless `--accept-identity` is passed (a new contributor's first record).
  - **Never refused:**
    - GitHub's noreply addresses, matched whole;
    - a checkout with no remote, where nothing travels.
- **The e2e audit judges** (D140, PDR-0017).
  - **When.** A project whose history recorded v0.14.x and is now at v0.15.x is at the judging step.
  - **What fails:**
    - an undeclared error line;
    - from criticality `high`, an undeclared warning line — and for a module whose criticality is missing or unknown, judged as `critical`.
  - **A project from v0.13 or earlier** reports in this version and is judged from the next minor.
- **A run the audit read nothing of** (D144).
  - **It is now said.** A module that declares `evidence.provoked` but whose run left no readable log in `$NSTACK_EVIDENCE` is *silent*.
  - **It is reported in this version and fails from the next minor.**
  - **Exit 77**, Automake's and Meson's skip code, is a run's own *not run here*: the audit records `not run`, nothing is judged, and `nstack e2e` passes, pointing at the output.
  - **Nothing read:** a declaration is no longer said to have *matched nothing* when no log was read.

**In your project** — 12 files, for a project on GitHub

- **The update itself** (D145, `copier.yml`): a project made before the `forge` question keeps the lines it added under `.github/`. Without it, the third project's `CODEOWNERS` came back in conflict.
- **`.copier-answers.yml`**: `_commit`, and `forge: github` written for a project made before the question.
- **`.gitignore`**: `secrets.*` becomes `secrets.env`, `.json`, `.yaml`, `.yml`, `.toml`, `.ini` and `.txt` (D143). Where git ignores case, as on macOS, the old pattern left `Secrets.swift` out of commits.
- **`.nstack/playbooks/tests.md`**:
  - a provoked line is declared even when its scenario asserts it;
  - a run that cannot run here exits 77;
  - a module that declares lines and whose run wrote no log the audit reads fails when judged.
- **`.nstack/playbooks/verification.md`**: a `not run` audit verified nothing.
- **`AGENTS.md`**, **`.nstack/handbook/README.md`**, `05-workflow.md` and `glossary.md` (*Forge*): forge-neutral wording.
- **`.nstack/handbook/07-governance.md`**:
  - what being off GitHub means;
  - the identity `attest` records.
- **`.nstack/handbook/RULES.md`**: L6 where no forge reads the ownership file, L8 (`checks: forge` off GitHub), L9 (a `forge` answer the files were not written for); the G rules read on GitHub only.
- **`.nstack/handbook/09-platform.md`**: the `e2e` row says exit 77; the layout says where the ownership file sits off GitHub.
- **`.pre-commit-config.yaml`**: its comment says Dependabot is GitHub's and which hooks are skipped off GitHub.
- **Unchanged on GitHub:** `CONTRIBUTING.md` and `INSTALL.md` are now templates but render as before, and `SECURITY.md` stays the project's own.

**Migration**

- **The audit judges your e2e runs from this version** if your project took v0.14.
  - **Before updating**, run `nstack e2e` on v0.14 for each module that has an `e2e` command.
  - **Every undeclared line it lists** goes into the module's `evidence.provoked`, written as the line shows, or the run is fixed.
  - **Declare a provoked line even when the scenario asserts it.**
- **A run that cannot run on a machine exits 77, not 0.**
  - **In this version**, a module that declares lines and leaves no log in `$NSTACK_EVIDENCE` is reported.
  - **From the next minor it fails**, and so does such a module's run that skips itself with exit 0.
- **Exit 77 now passes `nstack e2e`**, locally and in CI, where v0.14 failed any non-zero exit. Check that your `e2e` command never exits 77 on a real failure — some tools use 77 for a refused permission.
- **The `.gitignore`.** After the update, run `git status`:
  - **a source file named `secrets.*`** that was ignored now shows: commit it;
  - **a file of secrets in another format** (`.cfg`, `.conf`, `.properties`, `.tfvars`) is no longer ignored: add it to the project's own lines in `.gitignore`.
- **`nstack attest` checks the identity first.**
  - Under an address the base's history does not show, it is refused until a commit of that address is on the base: pass `--accept-identity` on each attest until your first change lands, after checking that the address is the one meant to be public.
  - A base that cannot be found is now refused before any check, with no record written.
- **A GitHub project keeps its pull request form at `.github/pull_request_template.md`.** The forge the files were written for is read from where that form is: a GitHub project holding it only elsewhere gets L9 from `doctor`, and `update` refuses.

---

## v0.14.0 — 2026-10-21

One workstream — D140 (PDR-0017, ADR-0009): a change's end-to-end runs show what their logs said
— and a wording of D139's display. A minor version: a new manifest rule, M12, and an audit that
**only reports** in this version; the project's next minor version of NapkinStack judges.

**In the engine**

- **`nstack e2e` keeps what the run said** (D140): each run gets its folder, `NSTACK_EVIDENCE`
  (`<module>/.evidence/e2e/`, refused if a link, a second run refused while one lives), and its
  output is kept there as `output.txt` — live, in bytes, a traceback included, a child left
  holding the output said after two seconds, an interrupt passed on.
- **The audit**, whatever the command's exit code: the `.log` and `.jsonl` files the run wrote
  there are read — each line's level from JSON keys (words, or pino's 40/50/60), a leading level
  word after colour codes and timestamps, GLib's `Domain-WARNING/CRITICAL`, `level=` (logfmt), or
  the module's own `evidence.levels`. A warning or an error the module did not declare is quoted
  with `file:line` and a declaration, ready to paste, that matches it again. **In this version
  every verdict is reported**; from the project's next minor version an undeclared error fails
  the run, and an undeclared warning from criticality `high`. A declaration nothing matched, and a
  file whose lines say no level, are said.
- **M12** in `nstack manifests`: an `evidence` section that checks something — known keys, text
  patterns that compile and accept no empty line, a level, a scenario.
- **`nstack attest`** records each module's audit of the commit (`evidence`), folders relative,
  ten undeclared lines at most.
- **`nstack new-module`**'s manifest shows a commented `evidence` section.
- **`nstack board`** says *updated* — it cannot tell the plan moving from a hand edit — and once
  what an update means.

**In your project** — 6 files

- `.nstack/playbooks/tests.md`: *What the run said* — write logs and screenshots to
  `$NSTACK_EVIDENCE`, log a page's errors there, declare what the scenarios provoke, assert what
  they expect — never both.
- `.nstack/playbooks/verification.md`: for a visible change, read the run's screenshots and logs
  and cite them.
- `.nstack/handbook/RULES.md`: M12. `.nstack/handbook/09-platform.md`: the `e2e` line.
- `.nstack/handbook/project.md`: *On the forge* says an update may be the plan moving.
- `.copier-answers.yml`: `_commit`.

**Migration** — none to take it: the audit reports only. Before the next minor version, a module
with an `e2e` command writes its logs into `$NSTACK_EVIDENCE` and declares, in its manifest, the
warnings and errors its scenarios provoke — each run lists them, ready to paste. What changes for
an `e2e` command now:

- its output is a pipe, not a terminal — standard error merged into standard output: a script
  that tests for a terminal (colour, a progress bar, a prompt) sees none;
- `.evidence/e2e/` is emptied before each run: what a module kept there from an earlier run is
  removed — keep it elsewhere;
- the run is refused when `.evidence` or `.evidence/e2e` is a link or a file, when another run of
  the module is in progress, or when a file there cannot be removed — each said, with its action;
- a declaration that cannot be read stops the run even while the audit only reports: run
  `nstack manifests` (M12) after writing one; an undeclared or unknown criticality is judged as
  `critical`.

---

## v0.13.0 — 2026-10-21

Two workstreams — D138 and D139 (PDR-0016, ADR-0008): a cycle's progress said in one line, and
shown on the forge where the decider looks — one way, the cycle files staying the only plan. A
minor version: K2 now refuses delivery work on the cycle's end date itself, and a new workflow
writes issues and milestones.

**In the engine**

- **`nstack plan` says the accepted cycle in one line** (D138): deliverables accepted of those
  that count, in progress, ready, proposed, deferred, other — a dropped one counts in nothing —
  and the day of the appetite with the days left, or the circuit breaker fallen. Read from the
  front matter, never written. The holds' header counts held, of which stale. A cycle whose
  `deliverables` is not a list is reported (C4), never a crash.
- **K2 refuses from the end date** — the first day the cycle is over, as the cycle form always
  defined `end`; it let that day through.
- **`nstack board [--dry-run]`** (D139): each accepted, closed or stopped cycle as a milestone —
  keyed on its number, titled by its heading, due on its end date, its counts in the description —
  and each deliverable as an issue in it — keyed on its identifier: acceptance criteria as a
  checklist, module, state, holder (assigned when the repository can), the pull requests naming
  it; closed *completed* when accepted, *not planned* when dropped, deferred or left by a closed
  cycle. Its own objects found by a marker in their body; a person's never touched; a person's
  milestone holding a title, or a person's items in a milestone, said; existing labels used in
  any case. A hand edit put back and said; writes paced; whatever is not shown said in the output,
  the job's summary and a warning — the run always succeeds.
- **The holds are read in CI** with the job's token for that one fetch, masked; never on a
  workstation.

**In your project** — 5 files

- `.github/workflows/plan-on-the-forge.yml` (new): `nstack board` on every merge to `main` — as
  every workflow of the skeleton watches it (G19) —, once a day (holders), and by hand; `issues: write`, `pull-requests: read`,
  `contents: read` at its one job.
- `.nstack/handbook/project.md`: *A cycle's progress* and *On the forge*.
- `.nstack/handbook/RULES.md`: K2 "from the cycle's end date — its first day over".
- `.nstack/handbook/INSTALL.md`: the commands `claim` and `board`.
- `.copier-answers.yml`: `_commit`.

**Migration** — none to take it. The first run of *Plan on the forge*, after the update merges,
creates an issue per deliverable of the accepted, closed and stopped cycles — about sixty writes
on a project with thirty deliverables — and the repository's watchers get a notification for each.
On the cycle's end date, delivery work is now refused until the decider decides (K2).

---

## v0.12.0 — 2026-10-21

One workstream — D137, PDR-0015 and ADR-0007: several contributors, each with the agent of their
choice, take a deliverable before its first change, and nobody delivers it twice. A minor
version: rule K5 can turn a pull request red, and `nstack doctor` reports a new gap, G20.

**In the engine**

- **`nstack claim D<n> [--session S] [--person @you] [--take-over]`** takes a ready or
  in-progress deliverable of the accepted cycle. The hold is a branch of the shared remote,
  `nstack/hold/<cycle>/<id>`, whose empty commits are its events (claim, renew, take-over,
  release; person and session as trailers): pushed without force, so the remote takes the first
  of two claims and refuses the second, which is told who won. The holder claiming again renews;
  a hold with no work — no event, no commit on a branch `d<n>-…` — for `hold_days` is stale and
  may be taken over, recorded with whom it was taken from, their branches untouched. The first
  work branch `d<n>-<slug>` is made from the remote's default branch.
- **`nstack unclaim D<n>`** gives a hold back: its holder, the charter's decider, or anyone once
  stale.
- **On GitHub with a token**, a claim opens a draft pull request from its first work branch,
  naming the deliverable; a claim that makes no new branch — a take-over, or a claim after a
  release — comments the new holder on the open pull requests of the deliverable's branches. No
  token, or a refusal: said; the hold, git's, stands.
- **`nstack plan`** says, after its rules, each deliverable of the accepted cycle free, held
  (person, session, since, last worked on) or stale — never a failure; `nstack fitness` stays
  offline.
- **K5** in `pr-check`: delivery work for a deliverable someone holds comes from one of the
  hold's sessions, or its person — a commit's author or committer, or the opener's account. Nobody
  holds it: nothing is asked. The holds unreadable: a warning. Lifted by `out-of-cycle`, silent
  when unframed, as K1 to K3.
- **G20** in `doctor` and `nstack settings`: forced pushes and deletion refused on
  `refs/heads/nstack/hold/**/*`, by a ruleset of its own, `nstack-holds`, nobody on its bypass
  list. Out of reach on a private repository without a paid plan, as G17 and G18.
- **`hold_days`**, a new answer of the project (7 at init and at update), the decider's.

**In your project** — 9 files

- `CONTRIBUTING.md`: *Working with several contributors* — the work shared by module and its
  owner, a deliverable taken first, any agent reading `AGENTS.md`, joining, who checks whom; its
  first step takes the deliverable.
- `AGENTS.md`: *Hold* — take the deliverable before the first change, with the person's forge
  handle, asked once; stop on someone else's hold, never force a hold's branch; a stopping rule.
- `.nstack/handbook/project.md`: *Who holds a deliverable*, and the pull request check's K5.
- `.nstack/handbook/05-workflow.md`: the Definition of Ready asks the deliverable held.
- `.nstack/handbook/09-platform.md`: the newcomer's step 6 takes it.
- `.nstack/handbook/RULES.md`: K5, G20; the cycle rules "K1 to K3 and K5".
- `.nstack/handbook/glossary.md`: *Hold · stale*.
- `.nstack/handbook/INSTALL.md`: the checklist's second ruleset, on `nstack/hold/**/*` — and why
  not `**`.
- `.copier-answers.yml`: `hold_days: 7`; its header names it beside `checks`.

**Migration** — none to take it. To be protected, a project claims its deliverables
(`nstack claim`); until it does, K5 asks nothing. `nstack doctor` reports G20 until the holds'
ruleset exists: `nstack settings` plans it.

---

## v0.11.1 — 2026-10-20

One workstream — D136. A patch: nothing green turns red.

**In the engine**

- **A contributor's checkout is `SOURCES`, not a gap** (D136): `nstack doctor` run from an
  editable checkout of the framework that holds the project's version — the tag known and an
  ancestor of the checkout's head — says `SOURCES [L1]`: the workstation judges with rules ahead
  of CI's, and the line gives the command to judge as CI does. A checkout that does not hold
  the project's version stays `FAIL [L1]`, saying why (behind, another branch, no tags) and how
  to fix it. The first line of every judging command still says *UNPUBLISHED* (PDR-0005).

**In your project** — 1 file

- `.nstack/handbook/glossary.md`: *Sources*.

**Migration** — none.

---

## v0.11.0 — 2026-10-20

Four workstreams — D131, D133, D134, D135. A minor version: a pull request that changes only
the page of a contract version a module consumes now owes its test sheet (D133).

**In the engine**

- **A contract's page is the contract once someone relies on it** (D133): the page of a version
  a module consumes, or that holds a schema, is a change of the module holding it — `pr-scope`
  counts it, `pr-check` asks that module's test sheet. A version nobody relies on yet keeps its
  page a description (PDR-0012).
- **`nstack update --session <id>`** (D135): the commit an update makes carries an agent's
  `Agent-Session` trailer.
- **A judging command that fails** ends with where its codes and words are explained (D131).
- The contracts module's template (new contracts modules) says a consumed version's page is
  reviewed as the contract.

**In your project** — 12 files

- `.nstack/handbook/glossary.md` (new): the framework's words in plain sentences, where you
  meet them, an example (D131); `00-overview.md` §6 points to it; the handbook's index.
- `AGENTS.md`: *Words* — use these words facing a person, explain one at first mention.
- `.nstack/forms/` (adr, charter, cycle, discovery, pdr): a pointer to the glossary.
- `.copier-answers.yml`: its header tells Copier's lines from the project's answers — `checks`
  is the decider's, changed by hand in a pull request (D134); `.yamllint.yaml`'s comment agrees.
- `.nstack/handbook/INSTALL.md`: an agent passes `--session` to `nstack update`.

**Migration** — none. One pull request may turn red where it passed: one changing only a
consumed contract's page now asks the contracts module's test sheet and a deliverable — what the
contracts module's own instructions already asked.

---

## v0.10.0 — 2026-10-20

Four workstreams — D128, D129, D130, D132 — and the framing of a fifth, D131. A minor version:
`nstack doctor` turns G11 into a gap until the issue templates' labels exist.

**In the engine**

- **`nstack attest`** (D129, PDR-0013, ADR-0006): when the forge cannot run a pull request's
  checks, the team runs them where it works. The command runs the CI's own checks — one list,
  bound to the skeleton's workflows by a test — on a clean head, every one even after a
  failure, and appends the run to the commit's note under `refs/notes/nstack/checks`, one JSON
  line per run (who, which engine, the session, each step's exit code and output, the whole
  output hashed). The note is merged line by line and pushed with the branch's remote; with a
  token it is shown on GitHub as `nstack / local checks`, a name no CI job has.
- **`checks: forge | attested`**, a new answer of the project (`forge` at init). Where it is
  `attested`, `pr-check` requires a complete, passed record of the head: **A1** none, **A2** a
  check missing or failed. Elsewhere a record is shown as information. Under GitHub Actions the
  A rules do not judge: CI's checkout cannot fetch the notes. Run by `nstack attest` itself, `pr-check`
  does not ask for the record being made (D132, found rehearsing this version).
- **G11** (D128) asks for the five labels the issue templates declare — `request`, `bug`,
  `architecture`, `debt`, `acceptance` — beside the three exceptions; `nstack settings` creates
  them, each meaning its template's own words.
- **`--root`** (D130): with none given, the engine takes the nearest folder holding the
  project's answers, this one or above — run from inside a module, a command finds its project.

**In your project** — 5 files

- `.copier-answers.yml`: `checks: forge`, written by the update.
- `.nstack/handbook/07-governance.md` §7: *And when the forge cannot run the checks*.
- `.nstack/handbook/RULES.md`: family A (A1, A2); G11's line.
- `.nstack/handbook/INSTALL.md`: the checklist's labels.
- `AGENTS.md`: *Done* names the record where the checks are attested.

**Migration** — `nstack doctor` reports G11 until the five issue labels exist (`bug` usually
does): run `nstack settings` and the calls it prints, or create them under Issues → Labels.
Nothing a pull request needs turns red: G11 is not blocking, and `checks: forge` keeps the
forge as the judge.

---

## v0.9.6 — 2026-10-18

One workstream, D127: what ships is assembled from release artefacts, never from another
module's folder.

**In the engine**

- **`nstack release [module]`** runs each module's `commands.release` with `NSTACK_DIST` naming
  its own folder of the project's `dist/`, emptied first; what follows a named module goes to its
  command (a platform, a target). With no module named, each runs after what it assembles; a
  named module without the verb fails, the run of all skips it.
- **`assembles: [<module>, …]`** in a manifest: the modules whose artefacts this one's release
  reads, in `$NSTACK_DIST/../<module>/`. **M11** refuses one naming no module, itself, or a loop;
  **B9** refuses another module's artefacts read without it — in its files or its manifest's
  commands; what is left of such a line is still B2's.
- A `dist` or `dist/<module>` that is a link or a file is refused, never emptied through.

- New modules' manifests (`nstack new-module`) carry `assembles` and `release`, commented.

**In your project** — 3 files

- `.nstack/handbook/09-platform.md` §2: the verb, the folder, assembling, one target through the
  environment; `02-modules.md` §8: artefacts as a declared channel; `RULES.md`: M11, B9.

**Migration** — none. Nothing green turns red: no module declares `assembles` yet, and B9 reads
only `$NSTACK_DIST/../<module>` and relative paths landing in the project's `dist/`.

---

## v0.9.5 — 2026-10-18

One workstream, D126: a push from a linked worktree was refused by the fitness functions.

**In the engine**

- **A push from a linked worktree is judged on that worktree's project** (D126): git hands a
  hook of a linked worktree its `GIT_DIR`, and the engine's own git calls followed it — the
  `pre-push` fitness hook said a module held the whole repository, and refused the push. The
  engine now drops the variables by which git names a repository when it starts; it names its
  project with `--root`.

**In your project** — nothing.

---

## v0.9.4 — 2026-10-18

Four workstreams, D122 to D125: what the third project's cycle 03 met, the maintainer's question
on how an agent spends its context, and four dependency updates.

**In the engine**

- **An editable engine says the version its checkout is at** (D122): an install made with `-e`
  reads its checkout's `pyproject.toml`, where its metadata, written once at install, fell
  behind — every command told a contributor's workstation it was behind a project it was level
  with. The warning, `--version`, the first line of each judging run, `doctor`'s L1 and the ref
  `init` and `update` default to all follow. Any other install is unchanged.
- `uv_build` accepted up to 0.13 (#179); the built package is unchanged.

**In your project** — 11 files

- **A command's output is context** (`.nstack/handbook/04-ai-context.md` §3): its quiet form when
  it has one, a failure read in full, the filtering tool the workstation's or the project's rules'
  — the framework requires none. **One session, one task**: when the task changes, write what the
  next one needs and start a fresh session. The kernel's summary leads with the result
  (`AGENTS.md` §8).
- **What a comparator guards** (`.nstack/handbook/03-contracts.md` §3): consumers, not a version's
  exact shape, which its tests hold, nor its page's promises. A promise reversed is breaking when
  a consumer relied on it; the pull-request template's *additive* box names it.
- **Stacked pull requests after a squash** (`.nstack/handbook/05-workflow.md`): note the merged
  branch's last commit, `git rebase --onto`, push with `--force-with-lease`, which dismisses an
  approval already given.
- **A change with a shape is drawn** in a pull request's description
  (`.github/pull_request_template.md`).
- **A self-hosted runner** (`.nstack/handbook/INSTALL.md`): it needs each module's toolchain;
  a stopped one keeps its queued runs, cancelled by whoever holds Actions: write.
- **A push runs its own hooks** (`.pre-commit-config.yaml`): `default_stages: [pre-commit]`, and
  three hooks whose own definition added the push pinned to the commit; the fitness functions
  alone run at push.
- Actions updated in the workflows: `astral-sh/setup-uv` v10.3.0, `actions/upload-artifact`
  v7.0.2.

**Migration** — pre-commit 3.2.0 or later (`minimum_pre_commit_version`), the first that knows
the stage names; `pre-commit --version` says it. Nothing else; nothing green turns red.

---

## v0.9.3 — 2026-10-17

One workstream, D121: a drawing the decider spent their eye on lived outside the project.

**In the engine** — nothing.

**In your project** — 2 files

- **A spike's drawing is kept in the project** (`.nstack/playbooks/framing.md` §2): when a
  spike's product is a drawing — the screens, the journey the user will see — it is committed
  under `docs/project/drawings/<deliverable>-<name>/` with its date, and frozen. What the decider
  accepts in it becomes criteria; once built, the product and its screenshots are the truth. A
  new round is a new folder.
- **A drawing of a screen is no diagram** (`.nstack/playbooks/documentation.md`): it is an image,
  frozen; diagrams stay text.

**Migration** — none; nothing green turns red.

---

## v0.9.2 — 2026-10-17

One workstream, D120: four frictions the third project's agent work met in one day.

**In the engine** — nothing.

**In your project** — 4 files

- **The fitness functions run before a push** (`.pre-commit-config.yaml`): a `pre-push` hook runs
  `nstack manifests`, `boundaries`, `plan` and `hygiene` — the checks CI runs on every pull
  request — so a contract used and not declared, or a path from a home directory, is seen before
  the push, with its rule, file and line. The skills are left to CI: what they are generated into
  follows the engine's version. Where nstack is not installed, the hook says so and lets the push
  go. `pre-push` joins `default_install_hook_types`.
- **The verifier's own ground** (`.nstack/playbooks/verification.md`): a copy of one's own;
  shared state put back after each run, also on failure; what one starts stopped by its process
  number, nothing left running; the pull request's description fetched again just before it is
  written.
- **A spike's imitation checked first** (`.nstack/handbook/05-workflow.md`): a spike that
  measures a step through an imitation of what it sends first shows it sends the same, byte for
  byte.
- **A deliverable added mid-cycle** (`.nstack/playbooks/framing.md` §4): the decider may add one
  that fits what is left of the appetite, the end date unchanged; its section says on whose word
  and on what it entered.

**Migration** — run `pre-commit install` once in each clone: an install made before this version
put no `pre-push` hook in place. Nothing else; nothing green turns red.

---

## v0.9.1 — 2026-10-15

One workstream, D119, found by the first project to take v0.9.0.

**In the engine** — nothing.

**In your project** — 1 file

- **`.nstack/install-engine.sh` reads the registry afresh for the engine** (D119): it installs a
  published version with `--refresh-package napkinstack`. A self-hosted runner keeps uv's cache
  across jobs, and a page of the registry read before a release said the version did not exist —
  every job of an update pull request failed, minutes after v0.9.0 was published, until the cached
  page expired. Hosted runners are untouched.

**Migration** — none.

---

## v0.9.0 — 2026-10-15

Four workstreams, D115 to D118: what an agent reads before its first line of work, when it asks
for approval, and the words the method uses — one list each.

```mermaid
flowchart LR
    V["v0.9.0"]:::v --> A["A session reads its own deliverable,<br/>not the whole cycle (D116)"]:::project
    V --> B["The plan approved before any file<br/>is written (D116)"]:::project
    V --> C["One list of triggers, the kernel's (D115)"]:::project
    V --> D["A fact has one home (D117);<br/>one vocabulary (D118)"]:::project
    V --> E["K3 warns a ready deliverable;<br/>skills say when from their playbook"]:::engine

    classDef v fill:#374151,color:#fff
    classDef engine fill:#065f46,color:#fff
    classDef project fill:#1e3a8a,color:#fff
```

**Legend** — green: in the engine · blue: in your project.

**In the engine** — 2 files, and the module templates

- **`pr-check` K3 warns** a delivery pull request whose deliverable is still `ready`: set it
  `in-progress` in the cycle, in that pull request (D116). A warning: the state is the decider's.
- **`nstack skills` takes a skill's "when" from its playbook's trigger** — the kernel's words —
  and appends it to the description `skills.yaml` gives, which now says only what the playbook
  holds (D115).
- `nstack new-module` writes a page and local instructions that point at the manifest for the
  responsibility, the owner and the criticality, and one line per known trap (D116, D117).

**In your project** — 20 files

- **The kernel** (234 lines, as before):
  - a session reads the charter, and of the current cycle **its front matter and its own
    deliverable's section** — not the whole cycle;
  - **before writing any file**, the plan — steps 1 to 3, the oracle to write, the size — goes to
    whoever gave the task, who may waive it for that task; no project rule waives it; *trivial*
    has a criterion;
  - a defect of the framework is reported to the decider, who assigns its fix; a flaky test is
    quarantined, never disabled;
  - **the trigger table is the only list** of when a playbook loads — a new dependency now loads
    security; a deployment and a call to another system, operations; a pull request's description,
    documentation (D115, D116).
- **Each playbook's header** says its trigger in the kernel's words (D115).
- **The cycle's form** gives each deliverable its own section, and sends what was tried, what it
  cost and what was refuted to the project's log issue (D116).
- **The documentation standard has a fifth rule: a fact has one home** — the file a check or a
  command reads; every other document links to it (D117).
- **One vocabulary** (D118): one list of standard verbs; who provides and consumes a contract is
  `nstack modules --with-contract-sides` and B6, where a "generated matrix" was promised; the
  manual's commands say what each runs and name `--user-facing`; layering and budgets are the
  project's to build.
- `05-workflow.md` §2's diagram, `04-ai-context.md`, `09-platform.md`, `framing.md`,
  `skills.yaml`, `RULES.md` follow.

**Migration**

1. **Move your cycle's prose.** What each deliverable tried, cost and refuted goes to the project's
   log issue; give each deliverable a `### D<n>` section holding what binds it. Until then a
   session reads only its own deliverable's section, and the rest of the prose is not read.
2. **Set the deliverables in progress** that are: K3 now says so on their next pull request.
3. **A playbook header or a skill description you adapted** meets a conflict on that line: keep
   your words in the kernel's table too, or the header and the table say two things again.
4. Copies of a module's owner, criticality or responsibility already written in your module pages
   or your module map are yours: the fifth rule says to link instead.
5. **An update that crosses several versions** — a project still on v0.7.x taking this one —
   changes about thirty framework files and passes the review budget: label its pull request
   `over-budget`, a mechanical migration.

---

## v0.8.0 — 2026-10-15

Four workstreams, D111 to D114: the CI bills less without judging less, the record of commits
on main has no gap, and decisions have one register the agent knows how to fill.

```mermaid
flowchart LR
    V["v0.8.0"]:::v --> A["Module checks in one job:<br/>five billed jobs per pull request, not seven (D113)"]:::project
    V --> B["The record reads what no run read;<br/>G19, the default branch (D112)"]:::engine
    V --> C["One register of decisions;<br/>C9, a charter changed without its PDR (D114)"]:::project
    V --> D["This repository's own template (D111)"]:::repo

    classDef v fill:#374151,color:#fff
    classDef engine fill:#065f46,color:#fff
    classDef project fill:#1e3a8a,color:#fff
    classDef repo fill:#92400e,color:#fff
```

**Legend** — green: in the engine · blue: in your project · orange: in this repository only.

**In the engine** — 5 files, and the module template

- **`nstack landed` reads from the last commit it recorded** (D112): a push whose run never
  started — CI out of minutes, a runner down — is read by the next run that does, which says how
  many commits no run had read. A record that never succeeded reads the push alone.
- **`doctor` G19**: a default branch other than `main`, which no workflow watches, is a gap; read
  on the repository's own object, any plan, no Administration permission. `nstack settings` plans
  the rename (D112).
- **`pr-check` C9, a warning**: a pull request that changes an accepted charter and carries no
  decision record is told so (D114).
- **`nstack new-module` writes no register of decisions in the module**: its page points at the
  project's `docs/adr/` and `docs/pdr/`, with `Scope: module <name>` (D114).

**In your project** — 9 files

- **`Module checks` is one job** (D113, ADR-0005), running the new `.nstack/check-modules.sh`: each
  changed module in turn — bootstrap, check, test; compat even after a failure; e2e on a green
  module; clean on a self-hosted runner. A failure does not stop the next module; the job fails at
  the end, naming them. The required name is unchanged, so no ruleset moves; the run on `main` and
  every verdict are kept. A pull request changing one module bills five jobs instead of seven, and
  a self-hosted runner needs `git` alone. The pull request's page shows one line for the modules;
  read a failure in the job's log groups. The evidence is one archive, a folder per module.
- **`Commits on main` reads its own past runs** (`actions: read`, still read only) (D112).
- **INSTALL**: the checklist's nineteenth line, the default branch; a runner needs `git`; what a
  pull request costs (D112, D113).
- **`framing.md` says when a decision is due** — an accepted charter changes through a PDR, a
  framing choice is an ADR, a cycle's closure reads again the decisions anchored to it or past their
  date — and the charter's form sends open questions to the cycle (D114).
- `RULES.md` (G19, C9, W1), `06-decisions.md` (one register), `09-platform.md` (the module tree, the
  module checks' cleaning).

**Migration**

1. **The first run of *Commits on main* after the update may be red**: it reads back to the last
   commit it recorded, and names any commit that reached `main` outside a pull request while no run
   could start. Read each one; it is the record keeping its promise late.
2. **A default branch other than `main`** is now a gap (G19): rename it — `nstack settings` prints
   the call.
3. **A module that keeps a `docs/adr/` of its own** keeps it: an update never touches a module. To
   have one register, move its records into the project's `docs/adr/`, numbered there, with
   `Scope: module <name>`.
4. A script that read a job of the matrix by its module's name (`evidence-<module>`, a job per
   module) reads `Module checks` and the `evidence` archive now.

**In this repository only**

- The pull request template is a workstream's, and holds the only definition of done (D111).

---

## v0.7.7 — 2026-10-15

Ten workstreams, D100 to D110 (D103 and D104 stay open); most of them found by a third project
and a contributor's private one, in their first week.

```mermaid
flowchart LR
    V["v0.7.7"]:::v --> A["The manual installs the way CI does;<br/>L1 says where a pin stands (D108)"]:::project
    V --> B["Every refusal names its file,<br/>its line and its action (D109)"]:::engine
    V --> C["CI on the project's own runner,<br/>a module job that cleans up (D105, D106)"]:::project
    V --> D["Once merged, a branch is gone (D100)"]:::project
    V --> E["What the third project showed (D102)"]:::engine

    classDef v fill:#374151,color:#fff
    classDef engine fill:#065f46,color:#fff
    classDef project fill:#1e3a8a,color:#fff
```

**Legend** — green: in the engine · blue: in your project.

**In the engine** — 5 files, and the module and contracts templates

- **`doctor` L1 says where an unpublished pin stands** (D108). A fix may be pinned while it is
  reviewed; its squash then gives the framework's default branch another commit and leaves the
  pinned one on no branch. L1 now says when the framework's default branch does not hold the
  pinned commit, with the gesture that moves the pin once it is merged, asking the forge without
  a token; when the forge is silent, it says what it said before. L1 stays a gap. Its first
  wording called a commit still in review "left behind by its squash"; corrected before the tag
  (D110).
- **An action never names a version no installer accepts** (D108): for a project pinned to a
  commit, `doctor` says `bash .nstack/install-engine.sh`, not `napkinstack==<version>-<n>-g<commit>`.
- **`nstack --version` says where the engine came from**; `--ref` is documented as a tag or a
  commit (D108).
- **Every manifest refusal names its file, its line and its action** (D109): M2 to M10 named the
  module and not the place, and six of them offered no action.
- **`nstack run <module> <arguments>`** passes the arguments to the module's command (D102).
- **The manifests check warns (V1)** when contracts are consumed and the contracts module declares
  no comparator — the moment it can still be met (D102). A warning: no exit code moves.
- **The hygiene check says how many files it did not read** because they are not yet added (D102).
- **`commands.clean`**, an optional standard verb: `nstack clean <module>` (D106). The module
  template names it.

**In your project** — 17 files

- **`.nstack/handbook/INSTALL.md`'s first command is `bash .nstack/install-engine.sh`**, the script
  CI runs (D108): for a project pinned to a commit, the old line asked for a version no installer
  accepts. The manual now says, like the contributing guide, that a fix may be pinned while it is
  reviewed, and that the pin moves once it is merged.
- **`.nstack/install-engine.sh` reads the answers file without a YAML tool** (D108): a runner with
  the wrong one was told its source was "a path on one machine".
- **Every job runs on `vars.NSTACK_RUNS_ON`** (D105) — GitHub's hosted Ubuntu when the variable is
  unset, so nothing changes for a project that sets nothing. INSTALL says what a self-hosted runner
  needs, and why never on a public repository.
- **A module job starts clean and ends clean on a self-hosted runner** (D106): `clean: true` on its
  checkout, and the module's `clean` verb as its last step, even after a failure. Hosted runners
  are untouched.
- **The kernel's working loop ends with *Close*** (D100): once merged, the branch is gone — on the
  forge, on the workstation, and its worktree.
- **The security playbook's rules are `SEC1` to `SEC5`** (D109), so that `S1` means the skills rule
  of `RULES.md` only; `RULES.md` marks M4 and V1's notice as warnings.
- Pages corrected where they no longer agreed with the engine or with each other (D101); the
  handbook says that expand/contract holds for a version's name in a consumer's tests (D102).

**Migration** — none for a project on a published version: no rule turns a green project red.
A project pinned to a commit of a pull request that has since merged moves to this version:
`nstack update --ref v0.7.7`.

---

## v0.7.6 — 2026-10-14

Four workstreams, three of them found by a second contributor's first days: D96 to D99.

```mermaid
flowchart LR
    V["v0.7.6"]:::v --> A["H1 accepts ~/Library,<br/>a Mac's folder for software's files (D97)"]:::engine
    V --> B["A branch is brought current<br/>before its pull request (D98)"]:::project
    V --> C["After a fix, an automated scenario's<br/>Commit cell takes the head (D96)"]:::project
    V --> D["The framework's own tests<br/>run past a Mac's sed (D99)"]:::repo

    classDef v fill:#374151,color:#fff
    classDef engine fill:#065f46,color:#fff
    classDef project fill:#1e3a8a,color:#fff
    classDef repo fill:#92400e,color:#fff
```

**Legend** — green: in the engine · blue: in your project · orange: in this repository only,
shipped to nobody.

**In the engine** — 1 file

- **H1 accepts `~/Library`** (D97). The hygiene check refused the folder every Mac keeps
  software's own files in — where a macOS app documents its storage — while it accepted the
  dot-directories, its Linux counterpart. A project building a macOS app went red on its
  design document. A real folder of the home directory — downloads, the desktop — is
  still refused, and so is a name that only begins with `Library`. Nothing a green project
  had turns red.

**In your project** — 5 files

- **A branch is brought current before its pull request** (D98). Two pull requests each took
  the next number of a register on the same morning; the second conflicted after it had been
  approved, and was settled by someone who had not written it. The kernel's working loop has
  a step for it, and the handbook says why:

| | |
|---|---|
| Before the pull request | Merge the default branch into yours; a conflict is settled there, by its author |
| What is numbered in sequence | A decision record, a register's row: takes its number then, not when the work started |
| While it waits | A conflict the forge shows is its author's to settle again. No check asks for a branch to be current |

- **After a fix, an automated scenario's Commit cell takes the head** (D96). The handbook said
  so; the pull request template and the verification playbook — what a verifier reads — did
  not, and a verifier wrote the head in `Confirmed` for an automated scenario, which
  `pr-check` refused. The three texts now say the same: an automated scenario is run again
  and its Commit cell takes the head, never confirmed; an explored one keeps its commit and
  is confirmed.
- The handbook's paragraph on H1 names `~/Library` (D97).

**In this repository only**

- `platform/tests/run.sh` edits files in place through one function that both GNU's sed and
  a Mac's take (D99): the oracle stopped on a Mac at its first `sed -i`. Not verified on a
  Mac.

**Migration**

None. Measured on a copy of a project running the v0.7.5 skeleton: `nstack update` merged
without a conflict, 7 files — the five above, the manual's version line and the recorded
version; fitness green afterwards. A project whose `AGENTS.md` was adapted around the working
loop may have that one step to place by hand.

## v0.7.5 — 2026-10-13

**In the engine** — nothing

`src/napkinstack/` is unchanged since v0.7.4.

**In your project** — 2 files

- **An acceptance issue is one trial, closed when it is answered** (D95). The form shipped in
  v0.7.4 said what an acceptance issue holds, and nothing of when it is closed: the first one
  stayed open with every step answered, waiting for a deliverable that needed a second module
  and two other systems. The form and the handbook now say it:

| | |
|---|---|
| One issue | One trial: a person, a system, a set of steps |
| Closed | When each step has its answer — met or not — by whoever ran it, or by the pull request that records the last one |
| The deliverable's state | In the cycle, never read from an issue being open or closed |

**Migration**

None. Measured on a copy of a project running the v0.7.4 skeleton: `nstack update` merged
without a conflict, 2 files, the manual's version line and the recorded version; checks green
afterwards. An acceptance issue left open "until the deliverable is accepted" can be closed
once its steps are answered.

## v0.7.4 — 2026-10-13

Four workstreams, each found by using the framework on a project: D91 to D94.

```mermaid
flowchart LR
    V["v0.7.4"]:::v --> A["doctor names a newer<br/>published version (D91)"]:::engine
    V --> B["The check of a test sheet says<br/>what it read (D93)"]:::engine
    V --> C["No link into a private<br/>assistant session (D92)"]:::project
    V --> D["A deliverable tried by a person:<br/>the acceptance issue (D94)"]:::project

    classDef v fill:#374151,color:#fff
    classDef engine fill:#1e3a8a,color:#fff
    classDef project fill:#065f46,color:#fff
```

**Legend** — blue: in the engine · green: in your project.

**In the engine**

- **`nstack doctor` names a newer published version** (D91). Nothing told a project that a
  version had been published. The command that already reads the network, on demand, asks the
  registry one question, without a token:

| The registry answers | `nstack doctor` says |
|---|---|
| A version newer than the project's | `NEWER VERSION`, with the address of its notes and the way to take it, at a cycle's boundary |
| The project's version, or an older one | `LATEST` |
| Nothing | `NOT READ` |

  It is information, never a gap: no exit code moves. **No other command opens a
  connection.** `NSTACK_REGISTRY_URL` names another registry than `https://pypi.org`.

- **`nstack pr-check` says what it read of a test sheet** (D93): the scenarios by result, the
  verifier, what it was compared with. It notes, before anyone verifies, a change whose agent
  commits name no session — one only a person could sign — and its refusal names the two ways
  out. **A sheet's commit stands when the head holds exactly the same files**: a merge of the
  default branch that brings nothing no longer sends every automated scenario back.

**In your project** — 9 files

- **No link into a private assistant session** (D92), in a file or in a commit message: one
  hook, `no-session-link`, and one step of the "Hooks and secrets" job that reads again the
  commit messages of a pull request and its description, where a hook cannot be bypassed. Only
  a session, a conversation or a share is refused; a link to an assistant's site is a link, and
  a co-author line stays.
- **A deliverable tried by a person has a place** (D94): an **Acceptance** issue form. It
  tracks a deliverable, copies none of its criteria and sets none of its state — both stay in
  the cycle. The handbook's sources of truth and the test sheet's rules name it; the framing
  playbook says what *accepted* means when several pull requests deliver one deliverable.
- **Verifying a library** (D93): the verification playbook names the `test` verb where a
  module declares no `e2e`, and what a module with nothing to start does. The pull request
  template gains a line, **`Verifier's remarks:`**, under the sheet.
- **Pull requests that sit on one another** (D93): the handbook says what the first merge costs
  the next one.

**Migration**

1. **Run `pre-commit install` once more** in each checkout: the new hook also reads the commit
   message, and that stage is installed by the same command.
2. **A commit message or a tracked file that holds a link into an assistant's session is
   refused from now on.** CI reads the messages of a pull request's own commits, never the
   history before it: nothing already merged turns red.
3. Nothing else. Measured on a copy of a project running the v0.7.2 skeleton, crossing v0.7.3:
   `nstack update` merged without a conflict, 9 files and the recorded version; the guardrails
   and the new hook, run on every file, passed afterwards. A project that adapted its pull
   request template near the test sheet, or its hooks' configuration, may conflict there.

## v0.7.3 — 2026-10-12

**In the engine**

- **An engine older than its project says so, on every command** (D90). Once a teammate's
  update is merged, every other workstation is behind: a command the project's manual names
  answered `invalid choice`, and a verdict came from rules the project had left. Every command
  now says first, on the error stream, the two versions and the install command — a command
  this engine does not know included. An engine ahead of its project says nothing: an update
  starts there.

```mermaid
flowchart LR
    C["Any nstack command"]:::cmd --> Q{"Engine older<br/>than the project?"}
    Q -->|"yes"| S["Said first: the two versions,<br/>the install command"]:::say
    Q -->|"level, or ahead"| P["The command runs,<br/>or is refused as unknown"]:::cmd
    S --> P

    classDef cmd fill:#1f2937,color:#fff
    classDef say fill:#92400e,color:#fff
```

**Legend** — grey: the command, unchanged · orange: the new line.

An engine already installed cannot learn this: the line appears on workstations at this
version or later, when the project moves past them.

**In your project** — 1 file

- The manual, `.nstack/handbook/INSTALL.md`, says under *Receiving a new version* that everyone
  else installs the same version once the update's pull request is merged.

**Migration**

None. Measured on a copy of a project running the v0.7.2 skeleton: `nstack update` merged
without a conflict, 1 file and the recorded version, checks green afterwards. A project that
adapted its copy of the manual near *Receiving a new version* may conflict there.

## v0.7.2 — 2026-10-12

**In the engine** — nothing

`src/napkinstack/` is unchanged since v0.7.0.

**In your project** — 2 files

- **A defect of the framework has a way back to the framework** (D89). The kernel gains one
  stopping rule: when the framework itself is wrong — a message, a check, a page — stop, say
  so, never a workaround.
- The manual, `.nstack/handbook/INSTALL.md`, gains the section *When the framework is wrong*:
  clone the framework's sources beside the project, judge the project with them, propose the
  fix there. A private project is described, never named.

**Migration**

None. Measured on a copy of a project running the v0.7.0 skeleton: `nstack update` merged
without a conflict, 2 files and the recorded version, checks green afterwards. A project that
adapted its copy of the manual near *Receiving a new version* may conflict there.

## v0.7.1 — 2026-10-12

**In the engine** — nothing

`src/napkinstack/` is unchanged since v0.7.0. What changes is the page the registry shows:
v0.7.0 was published with a front page still saying *"Status: v0.6.2"*, and that page is
frozen at the tag. This version carries the right one, and a version can no longer be
prepared with a front page naming another.

**In your project** — nothing

`skeleton/` is unchanged since v0.7.0. `nstack update` lays down a branch that bumps the
recorded version and merges no file, so it cannot conflict.

**Migration**

None from v0.7.0. **Coming from v0.6.2 or below, read the v0.7.0 section**: it moves the
framework's files and carries its own migration.

## v0.7.0 — 2026-10-12

The framework charges what a failure costs, and nothing more (PDR-0011); a project's tree is
the project's (PDR-0010, PDR-0012).

```mermaid
flowchart LR
    subgraph before["A project on v0.6.2"]
        direction TB
        B1["playbooks/ · docs/os/<br/>six _TEMPLATE.md<br/>docs/tooling-profile.md"]:::fw
        B2["README.md, SECURITY.md,<br/>modules/README.md:<br/>the framework's words"]:::fw
        B3["contracts/, docs/project/,<br/>four empty folders"]:::fw
    end
    subgraph after["The same project on v0.7.0"]
        direction TB
        A1[".nstack/<br/>playbooks/ · handbook/ · forms/"]:::fw
        A2["Its own front page, policy<br/>and module map — never<br/>touched by an update again"]:::pr
        A3["Created by what needs them:<br/>a contract, a discovery, a rule"]:::pr
    end
    B1 -->|"moved, adaptations carried"| A1
    B2 -->|"become seats"| A2
    B3 -->|"gone when empty, kept when used"| A3

    classDef fw fill:#374151,color:#fff
    classDef pr fill:#065f46,color:#fff
```

**Legend** — grey: the framework's files · green: the project's.

**In the engine**

- **Four criticality values, four regimes.** `prototype` joins `standard`, `high` and
  `critical`. A test sheet is owed at `high` and `critical`, and at `standard` only for a module
  a user sees; a runbook from `high`. Every refusal names the value that produced it and what
  the value below would change. `nstack new-module --help` says what each value means, and the
  command prints what the chosen one costs before it creates anything.
- **A fix costs a confirmation, not a round** (T4). An automated scenario is green at the head;
  an explored or human one keeps the commit its evidence was produced on, with the verifier's
  line confirming it at the head. At `critical`, every scenario is confirmed.
- **A deliverable nobody can meet is shown its two doors** (C4): a spike, whose refuted result
  is a delivered one, or a dependency with a date.
- **A project that has framed nothing is *unframed*, not in violation.** The cycle rules (K1 to
  K3) apply from an accepted charter; `fitness`, `doctor` and `pr-check` say which state they
  judged.
- **A document is due at its moment** (C8): one sentence on the front page at a discovery's
  *go*, the whole front page at an accepted charter, the module map at a module's first code.
- **`nstack doctor`**: G14 to G18 — auto-merge, squash only, head branch deleted, default branch
  neither deleted nor rewritten. It exits 1 on a gap and 2 when nothing could be read.
- **`nstack settings`** prints the forge calls that would close each gap, and changes nothing.
- **`nstack new-contract <name>`** writes a contract's first version and, the first time, the
  module that holds them all.
- **`nstack update`** starts from the default branch or refuses (D74); carries what a project
  adapted in a file the framework moved (D84); rewrites the old addresses the project wrote in
  its own pages (D85) and **leaves a module's code as written, naming it** (D88); keeps the
  contracts module of a project that holds a contract.
- A page at any depth of a module is description: changing it changes no module.

**In your project** — 65 files, most of them moved

- **One folder for the framework: `.nstack/`.** `playbooks/` → `.nstack/playbooks/`, `docs/os/`
  → `.nstack/handbook/`, each `_TEMPLATE.md` → `.nstack/forms/`, `docs/tooling-profile.md` →
  `.nstack/tooling-profile.md`. The installation manual leaves the front page for
  `.nstack/handbook/INSTALL.md`.
- **Seats.** `README.md`, `SECURITY.md`, `modules/README.md` and the two decision indexes are
  created once as forms and belong to the project: an update never writes in them again.
- **Nothing created empty.** `contracts/` and four placeholder folders leave the skeleton.
- **The project's own rules have a place**: `docs/project/rules/<subject>.md`, read with the
  playbook of the same name, and `always.md`. A new playbook, `documentation.md`: a diagram and
  its legend before the text.
- The handbook's matrix (`05-workflow.md` §7) gains `prototype` and says of each row who judges
  it, a check or a human. The pull request template's sheet gains the `Confirmed` column.
- Issue forms: `01-request.yml` replaces `01-feature.yml`; the spike form is gone;
  `05-debt.yml` becomes `04-debt.yml`.
- A CI step that printed a sentence and could not fail is removed from `module-checks.yml`.

**Migration**

Written from the update run on a fresh copy of each of the two projects created before this
version, on 2026-10-12 — not predicted from the diff (D73).

| | A project with two modules, no contract (v0.6.2) | A project with two modules and a contract (v0.6.0) |
|---|---|---|
| `nstack update` | **1 conflict**, in `.nstack/handbook/project.md` | merged, no conflict |
| Size of its pull request | 74 files | 69 files |
| Modules it changes | 0 | 0 |
| Test sheet owed | no | no |
| `fitness` afterwards | green | green |

1. **Run it from the default branch, at a cycle's boundary.** It changes the rules a running
   cycle is judged by.
2. **A page you had adapted in a moved file can conflict**, as above: the project had added a
   row to a table the framework rewrote. The conflict is marked; keep both rows.
3. **Read the list the update prints.** The old addresses in your own pages are rewritten, in
   the same pull request. Those in a module's code — a comment naming `docs/os/…` — are listed
   and left: each is a one-line change for that module's next pull request.
4. **The pull request is far over the review budget** (P2, a warning): add the `over-budget`
   label. It is a mechanical migration, which is what the label is for.
5. **`nstack doctor` turns red on both projects**: each allows merge commits and keeps merged
   branches (G15, G16), and neither has auto-merge (G14). `nstack settings` prints the calls
   that close them; the settings are yours to change.
6. **Your front page is now yours**: the update no longer writes in it. If it still carries
   the framework's installation manual, that copy stops following the framework; the current
   one is `.nstack/handbook/INSTALL.md`. No check asks you to remove it — both projects stay
   green with theirs.

Not measured: the update's pull request running on either project's real CI. Both take the
version themselves, and what they meet is recorded in this repository.

## v0.6.2 — 2026-09-23

**In the engine**

- **What a version changes is published.** This file is the source: the release workflow refuses
  to publish a version whose section is missing, then posts that section as the tag's release
  page. `nstack update` names where to read it once the branch is laid down (D62).
- Every entry separates **what changes in the engine** from **what changes in your project**,
  because the published package carries `src/napkinstack/` and not `skeleton/`: comparing two
  releases of the package is structurally blind to what `nstack update` merges (D63).
- Those notes name **every version crossed**, not the target alone. One update can cross several
  versions, and the change that conflicts with your own files may come from any of them; a
  release page holds one version and cannot answer for the others (D66).
- A refusal carrying an `errno` names the filesystem and says to read what it names, instead of
  reporting every `OSError` as *"Template unreachable"* with an action about `--source`, `--ref`
  and the network (D65).

**In your project** — nothing

`skeleton/` is unchanged since v0.6.1. `nstack update` lays down a branch that bumps the
recorded version and merges no file, so it cannot conflict.

**Migration**

None from v0.6.1. **Coming from v0.6.0 or below, read the sections above your own version**:
v0.6.1 changes `.gitignore` and carries its own migration note — which is exactly the case D66
exists for.

## v0.6.1 — 2026-09-22

**In the engine**

- A refusal caused by something local names the line git wrote, instead of guessing which local
  cause it was (D55).
- `nstack init` refusing a folder that is not empty now names what fills it — usually hidden
  files left by an editor or an agent — and offers, as a command to copy, the folder inside
  (D56).

**In your project** — 1 file

- `.gitignore` ignores what an agent's runtime writes as it runs: `.mcp.json`, and the
  per-machine files under `.claude/`. `.claude/settings.json` and `.claude/hooks/` stay
  **tracked**, because a team shares its project-level settings and hooks on purpose (D58).

**Migration**

A project that already wrote its own ignore rules for its agent **will conflict on
`.gitignore`**: the same lines changed on both sides. The conflict is marked and left to the
team, which keeps whichever version it prefers — they are nearly identical.

## v0.6.0 — 2026-09-20

**In the engine**

- A document still holding its template's words is refused: the charter's success criteria
  (C2), a deliverable's title and acceptance criteria (C4), a discovery's challenger (C7), a
  module's responsibility (M2). For a module the rule waits until its first file of code, so a
  freshly generated module stays green (D51).
- Every consumer of a deprecated module is named, with the producer's removal date — a warning;
  M5 is what turns red (D52, rule B8).
- `nstack modules --with-contract-sides`: a change to a contract version also lists the module
  that provides it and every module that declares it in `consumes` (D53).
- A Copier refusal keeps every `error:` and `fatal:` line git wrote, instead of the last one
  alone (D54).

**In your project** — 8 files

- The module workflow asks for the contract's sides, so a pull request touching `contracts/`
  now runs the producer's and the consumers' checks — the two sides `03-contracts.md` §5 has
  always promised.
- The handbook: `02-modules.md` §6 names the rule behind each of its four verdicts,
  `03-contracts.md` §5 says what the CI actually runs, `09-platform.md` says the skeleton ships
  fitness functions 1 to 9 rather than 1 to 3, `05-workflow.md` says where the review budget is
  set, and a reference to a file no project holds is gone.
- The module template loses its `review_budget` block: nothing has ever read it.

**Migration**

`nstack update`, then fill in whatever the new rules name. A project whose `docs/project/` or
module manifests still hold the template's words turns red on its next run: that is the rule
working. Measured on the validation project, which was already right: nothing fired.

## v0.5.0 — 2026-09-20

**In the engine**

- The contract proof runs in the **base's tree**, so a change cannot rewrite what judges it; of
  the change it is handed exactly one file, the document judged (D44).
- V1 says *"did not prove the change compatible"* instead of asserting a break it may not have
  seen, and names the command once (D45).
- `nstack doctor` answers **guarded** or **unguarded**, keeps what a plan forbids apart from
  what is not yet done, and stops reporting a project as faulty for what its plan forbids
  (PDR-0006).
- `nstack landed` (rule W1): a commit that reached the default branch outside a pull request is
  recorded. It records, it never refuses, and it needs no write access.

**In your project** — 5 files

- A new workflow, `commits-on-main.yml`, which runs the record above.
- The `compat` step runs even when an earlier step failed, so a pull request that breaks a
  frozen version *and* its tests hears about both at once (D46).

## v0.4.0 — 2026-09-19

**In the engine**

- The boundaries read the contracts a module's files use, and refuse any reference to another
  module's code (D29, rules B1 to B7).
- `nstack compat` (rule V1): a contract version someone consumes, or its producer marks stable,
  changes only with the project's own merged comparator (D30).
- A verifier is compared with the change's authors (D32, rule T2); an approval is dismissed by
  a new push (D31, checklist rule G13); the module checks become a required check (D35).
- Every verdict names the framework that gave it, and a project may run an unpublished fix
  without being judged by it in silence (PDR-0005).

**In your project** — 17 files

- The module workflow gains its `compat` step and the `Module checks` job that the ruleset can
  require; the checklist gains G13.

## v0.3.1 — 2026-09-17

**In the engine**

- A module is touched when a change goes beyond its description — its manifest, `AGENTS.md`,
  `README.md`, `docs/`. A NapkinStack update is therefore neither delivery work nor a reason
  for a test sheet (D24).

**In your project** — 3 files

## v0.3.0 — 2026-09-17

**In the engine**

- The test sheet, read from the pull request's description: scenarios written before the code
  and run by a verifier who is not the author (`nstack pr-check`, PDR-0003).
- The framing: `nstack discover`, `nstack plan`, a charter and bounded cycles with an appetite
  and a circuit breaker (PDR-0002).

**In your project** — 29 files

- `docs/project/` and its templates, the `Test sheet and cycle` workflow, the pull request
  template's sheet, and the playbooks for discovery, framing and verification.

## v0.2.0 — 2026-09-16

**In the engine**

- English throughout — code, identifiers, machine values, messages (ADR-0003).

**In your project** — 60 files

- The whole skeleton, translated. Lifecycle and criticality values change with it.

## v0.1.0 — 2026-09-15

The first published version: `nstack init`, `update`, `doctor`, `new-module`, the module verbs
and the first fitness functions, distributed on PyPI with a provenance attestation (PDR-0001,
ADR-0001, ADR-0002).
