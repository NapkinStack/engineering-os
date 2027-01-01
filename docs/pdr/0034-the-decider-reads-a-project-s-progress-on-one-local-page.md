# PDR-0034 — The decider reads a project's progress on one local page

- **Status**: Accepted (2026-12-31, D442), from #830; clarified the same day and on 2027-01-01
- **Date**: 2026-12-31
- **Decision makers**: NapkinStack maintainers (`@NapkinStack/maintainers`)
- **Modules affected**: a new command `nstack dashboard` and its package, `PRODUCT.md` §6, the
  handbook, this repository's CI
- **Comes back on**: D397 (#767) and D412 (#794), which gave a page's data and left the page to each
  project. **Beside** PDR-0016, which shows the cycles on the forge

> The PDR describes **what the product must do and why**, never its implementation.
> The how belongs to an ADR.

---

## User problem

The person who decides on a project carried by agents cannot see at a glance what waits for them,
which lot unlocks which, or what the past cycles gave. `nstack plan` lists the present as text.
`nstack board` shows the cycles on GitHub (PDR-0016), but not off it, nor what waits for the person.
The rest is asked of an agent, at a cost each time.

nstack left the page out twice and gave its data instead (`nstack plan --json`), on the idea that a
page over it is small. One was then written over that data for a pilot project: about 9,000 lines
without its tests, none of them tied to that project. Every project would have to write it again.

#794 announced a trial of that page until 2027-01-31 before this question was reopened. It is reopened
earlier because the page is written and in use, and the projects that use nstack can judge it only once they
all have it: the success criterion below carries the trial on.

## Goal

One command and one page, which the decider reads without asking an agent, and which says
*not read* where it could not read.

## Out of scope

- A service, hosting, an account.
- Any writing: no approval, claim or edit from the page.
- An overall percentage, a score or a ranking, by person or by agent.
- In the first version, tokens and models: they can be read today from one agent tool's own files
  only. They may come later, as an optional addition for those who use that tool.

## Prior art

Read on 2026-12-31 from the projects' published descriptions; none was installed.

| Product / reference | Solution chosen | What we keep from it |
|---|---|---|
| [Playwright](https://playwright.dev/docs/test-reporters) | One command writes an HTML report, another serves it on localhost | **The two forms**: a file to read, a local address on demand |
| [Serenity/JS](https://serenity-js.org/handbook/reporting/html-reporter/) | A self-contained report, a page and its data beside it, that opens with no server; its serve command listens on every interface by default | **The file alone is enough.** Its default is the one not to take |
| [Backlog.md](https://github.com/MrLesk/Backlog.md) | Tasks as Markdown in the repository, one CLI, a command that opens a local web interface, which edits too | **The page ships with the tool that owns the data**; not the editing |
| [Spec Kitty](https://pypi.org/project/spec-kitty-cli/) | A local dashboard, a command of the CLI | The same choice as option C |
| [spec-view](https://pypi.org/project/spec-view/) | A separate dashboard over several frameworks' files, served locally | The need is shared; and option B's cost, following formats others own |
| [Beads](https://github.com/steveyegge/beads) | Dependencies and ready work as JSON in the core, viewers written by its community | **The data first**, the page on top of it |

**The convention the user already knows**: a command of the tool they have writes a report, or
opens a local page.

## Options considered

| Option | What it is | For | Against |
|---|---|---|---|
| A. The data only | As today | Nothing to maintain | Each project writes the page again, or has none |
| B. A separate tool | A second package over `plan --json` | The engine stays small | A second install, and two versions to keep in step |
| **C. A command of nstack** | The page in the engine's package | One install, one version, the engine's own readings | About 9,000 lines and browser tests to maintain here |

## Decision

**Option C.**

```mermaid
flowchart LR
    R["The repository<br/>cycles, holds, check records"]:::src --> P["nstack plan --json<br/>and the engine's readers"]:::eng
    F["The forge<br/>optional"]:::opt -.-> P
    P --> S["nstack dashboard"]:::eng
    S --> H["One HTML file<br/>read-only"]:::out
    S -->|"--live"| L["The same page, served<br/>while the command runs"]:::out

    classDef src fill:#1e3a5f,color:#fff
    classDef eng fill:#14532d,color:#fff
    classDef opt fill:#4b5563,color:#fff
    classDef out fill:#92400e,color:#fff
```

Legend: blue, what is read; grey, read when it is there; green, the engine; brown, what the person
opens. Nothing goes back from the page.

1. **A file.** `nstack dashboard` writes one HTML file, outside the repository unless the
   person names a place: it holds people's names. Opening it needs no network; writing it reads the
   remote, as `nstack plan` does, and the forge when there is one.
2. **One truth.** The page takes the plan from `nstack plan --json` and the rest from the engine's
   own readers. It decides no state the engine already gives. Without a forge the page is whole,
   and says what it did not read.
3. **`--live`** serves the same page, read-only, for as long as the command runs, at 127.0.0.1. The
   person may name another address of their machine (`--host`), to read it from another device; it
   is never the default. Every address carries a random token, 127.0.0.1's too.
4. **No new runtime dependency.** Browser tests run in a job of their own, on the pull requests that
   touch the page and every night.
5. **`PRODUCT.md` §6** keeps its exclusion, and names this one exception.

## Impacts

- **Users**: one more command, none changed. A project that never runs it sees nothing new.
- **Documentation**: the handbook says what the page shows, what it reads, and what `--host` exposes.
- **Personal data**: names, handles and titles already in the repository or its forge, gathered in one
  file on the person's machine. Nothing is sent anywhere.

## Success criterion

By **2027-02-28**, on one real project: the page was written or served during one day of intensive
work, and no state it shows differs from what `nstack plan --json` gives for the same commit. One such
day is enough: it shows the page's defects early, and they are fixed as they are reported.

Both are measured by a script on the workstation that holds the project. Nobody notes anything by
hand, nothing is sent, and nstack itself gains no usage tracking. How the day is recognised is
settled with the command. The limit: a page written is not a page read, and the measure does
not say whether the decider asks agents fewer questions.

## Removal condition

If, at that date, no project has had such a day, or a wrong state is still shown, the command goes,
and `PRODUCT.md` §6 loses its exception. The data stays, as does any field added for it.

## Risks and mitigations

- **A second truth**: decision 2; a figure the engine lacks is added to the engine, not to the page.
- **A page read by others on the network** (`--host`): it travels unencrypted, with no password. A
  random token in the address is the only key, and whoever has the whole address, or sees the
  traffic, reads names, titles and the tokens shown. Never the default, and said by the command when it starts.
- **A file published by mistake**: written outside the repository by default; the documentation
  names what it holds.
- **Text written by others** (a title, a pull request's author) shown in a page: escaped, under a
  content policy that runs the page's own script alone.
- **Upkeep**: an area new here, browsers and accessibility. The removal condition is its answer, and
  the page's tests never hide the engine's.

## Clarification of 2026-12-31: the command's name

Added in D455, before any version held the command. It was accepted as `nstack status-page`; it is
`nstack dashboard`. "Status page" commonly names the page that says whether a service is up, while
this one shows lots, people and history, and is called a dashboard by the two tools of the prior art
that have one. The rest of the decision is unchanged: one local, read-only page, never a service.

## Clarification of 2027-01-01: tokens and models, when they are found

Added in D469. *Out of scope* left tokens and models out of the first version and said they may come
later, as an optional addition for those who use the one agent tool whose files give them. They come
now: under *Who did what*, the tokens of the sessions a cycle's commits and holds name, one row per
model, read from Claude Code's files on the person's machine.

- **No option, and nothing said when nothing is found**: a project without that tool has no gap to
  read about. It is the one exception to *not read* in the goal above. Once a session is found, what is
  missing is said: how many were found, and how many could not be read.
- **An addition, never a base**: no state, count or advice of the page depends on it. Claude Code
  publishes no format for these files: if it changes, the sessions are said not read.
- **No total, no money, no person**: the exclusion of a score or a ranking stands, and the counts are by
  model alone.
- **Personal data**: of a session's file, only model names and counts reach the page, never its words,
  its identifier or its path. They are shown to whoever reads the page, with `--host` too.
- **One line on Overview leads to them** (D474, the same day): how many models and sessions, nothing when
  nothing is found. Read at the end of another tab alone, they were not seen to exist.

Still open, to be studied apart: a record of the model and the tokens at delivery, for any tool.

## Clarification of 2027-01-01: the project's decisions

Added in D471. The page also reads the decision records, `docs/adr` and `docs/pdr` at the project's
root, and shows them in a tab of their own: what was decided, and whether it still holds. The decision
is unchanged: one local, read-only page.

- **One reading**: the records are read by the same code as rule C10. A check date is the one it reads,
  in bold, and a reading is the line it accepts, shown with its outcome; nothing else is taken for one.
  The page counts days where C10 waits for a closure, and names the cycle a criterion waits for
  without saying that it has passed.
- **The file's word, never a guess**: *Proposed* is what the file says, never *waits for you*, since a
  file may be behind. A state or a date that is not read is said, and so is a record without a check date.
- **No verdict**: a date that passed with no reading found, or a criterion read as missed, is worth a look; the page does not say that
  the decision failed.

## Clarification of 2027-01-01: what moves

Added in D472. The page moves where a movement says something: where a panel comes from, which side a
choice was made on, what is new to the eye. The decision is unchanged.

- **The page is whole before anything moves**: a movement plays towards what the page already holds,
  takes no click, and lasts under half a second; what a tab plays as it opens is over in 0.6 second, the
  line drawn under a finished cycle in 0.8. A number that counts up is a drawing over the number, which a
  screen reader reads at once.
- **Never imposed**: for who uses the keyboard, only the side panel slides; nothing moves for who asks
  their system for less motion, prints, or reads the page without its script.

## Clarification of 2027-01-01: the rules a change to the page answers to

Added in D473. The page grew by four additions in one version. These nine rules are what each next one
is read against; they add to the decision and replace nothing in it. A change that cannot hold one says
so in its pull request.

1. **Deterministic.** The same repository, the same answers from outside it, the same nstack and the
   same moment give the same page. No model is called and nothing is guessed: what is not read is said
   *not read*, with the one exception above, tokens that are not found.
2. **Cheap.** Writing or reading the page costs no token. A new reading is local; one that needs the
   network is justified, kept and spaced out. What a change adds to the page's weight and to the time it
   takes to draw is measured.
3. **One source of truth.** States and figures come from nstack's own commands and readers, texts from
   where nstack already writes them. The page may count what it was given; it never
   decides a state again, and data that is missing is added to the engine.
4. **One question per tab.** What answers no question of the people on the project stays out; what is
   already said elsewhere is linked, not repeated.
5. **It explains itself.** Each word, figure and state says what it means and where it comes from, in
   the place where it stands. The handbook follows in the same pull request.
6. **Playful with a purpose.** A movement shows where a thing comes from or what changed, within the
   limits of *what moves*, above.
7. **For everyone.** Keyboard, screen reader, phone, dark theme, paper, and a page that reads whole
   without its script.
8. **Read-only and private.** It changes no file of the project, unless `--out` names a place there,
   and sends nothing the page holds anywhere; only `--host`, which the person asks for, lets another device read it.
9. **Lean code.** The existing parts first, no new dependency, no duplicate, no option without a need;
   tested in Chromium and Firefox.

## Clarification of 2027-01-01: the nstack used, and what each version changed

Added in D475. The page also says which nstack the project records and which one runs on the machine that
wrote it, in a tab of their own, with what the newest versions changed. The decision is unchanged: one
local, read-only page.

- **The CHANGELOG ships with the engine**: the page reads the one installed beside it, so it asks no
  network and gives the same answer each time. Nothing newer than the engine can be shown, and the page
  says so when the project is ahead; `nstack doctor` stays the one that asks what is published.
- **Two versions, compared only when both are published numbers**: a project on a commit between two
  versions is *not compared*, since nothing says how far it is. An engine run from its sources is compared
  by its number, and the page says where it runs from.
- **The command is said, never run**: taking a version stays a branch, a review and a merge.
- **Six versions, the rest linked**: the whole file would double the page.

## Clarification of 2027-01-01: the Guide shows how a team works

Added in D476. The Guide explained the page's signs; it now also answers how a team works with nstack, for
who joins a project. The decision is unchanged: one local, read-only page.

- **Nothing is written twice**: what a command is for comes from the text of its `--help`, a word's meaning
  from the page's own hints. The eight steps and the three roles are the only new text; the method itself
  stays in the kernel and the playbooks, and the Guide names no rule they do not hold.
- **An example, never the project**: the work followed, D7, is invented and says so. The project's own
  state stays in the other tabs, which each step links to.
- **Played only when asked**: the road stands still until *Play* is pressed, and stops when the reader acts,
  scrolls it out of sight, leaves the tab or asks for less motion. By the keyboard each step is there at once.
