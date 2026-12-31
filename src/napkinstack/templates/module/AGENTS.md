# {{MODULE_NAME}} — local instructions

> Only what is **specific to this module**.
> Never duplicate a kernel rule (`/AGENTS.md`): that is wasted context and a source of
> divergence.
>
> Indicative budget: 100 lines. The decisions about this module: `nstack modules --docs {{MODULE_NAME}}`.

## Responsibility

The one sentence of `MANIFEST.yaml` (`module.responsibility`); not repeated here.

## What this module does not do

<The likely confusions, and which module to point at instead.>

## Internal conventions nobody could guess

<Naming, layout, choices that would surprise an outsider.>

## Business invariants

<What must stay true in every circumstance. Ideally each one has a test.>

## Known traps

<One line per trap — the situation, then what to do. Every entry becomes a test
(.nstack/handbook/10-measurement.md §4); a story of what happened goes to the log issue.>

## Areas not to change without approval

<What, and why.>

## Non-standard commands

<Only what departs from the MANIFEST verbs.>
