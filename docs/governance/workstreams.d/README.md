# The register's fragments

Each pull request writes its workstream's row of [`../workstreams.md`](../workstreams.md) here,
as a file of its own named after it — `D403.md` holds the one row `| D403 | … | … |` —, never
in the shared table: two pull requests open at once then never conflict on one line, and a
merge never sends the other back for a new approval (D403, #775).

The register's tests read the register with these rows folded in, so a number a pull request
cites resolves the day it merges. The version pull request folds them:
`uv run python platform/register.py fold`, which refuses a file named otherwise than its row,
holding other than one row, or a row the record already holds (its sub-tables included; a line
of the *Open* table is no row of the record).

An open workstream still adds its line to the register's *Open* table by hand.
