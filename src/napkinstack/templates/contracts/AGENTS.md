# contracts — local instructions

## Responsibility

Defines and versions the interface contracts between modules.

## Invariants

- A contract **never** contains a producer's internal structure.
- Every deprecated version carries a `removal_date`. Without a date, the pull request is
  refused.
- A breaking change goes through **4 pull requests** (expand/contract), never one.
- A version a module consumes, or marked stable, changes only with the merged `compat`
  command's approval (V1).
- Each side's contract test is **in its own module**, producer and consumer: a change to a
  module runs that module's checks, not these. `tests/` here judges the documents alone.
- A version's page (`<name>/v<n>/README.md`) is the contract once a module consumes the
  version or it holds a schema: a pull request changing it changes this module, and this
  module's test sheet is due — its prose is held by review and by nothing else.

## The main trap

Unchanged structure but **modified semantics** = a breaking change. A new enumeration
value, a change of unit, a nullable that becomes mandatory. No diff detects it; only
contract tests do.

## Before changing anything

Check who consumes it, read from the manifests: `nstack modules --changed-since <base>
--with-contract-sides` on the branch that changes it, and B6 for a version consumed and
provided by nobody. A version is only removed once
`consumers = 0`.
