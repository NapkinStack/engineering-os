#!/bin/sh
# At a commit, the formatter each module declares (commands.format), on the modules whose files are
# staged: the pre-commit hook nstack-format of .pre-commit-config.yaml (.nstack/handbook/09-platform.md
# §2). pre-commit sets aside the changes not staged; a file git does not track stays, and a formatter
# that reads its whole folder (`prettier --check .`) judges it too.
# Module checks runs the same command in CI: this one only says it sooner. Where nstack, an engine
# that knows the verb, or the module's own tool (exit 127) is missing here, it says so and lets the
# commit go: CI judges.
#
# Plain sh: the workstation's engine may predate this file.
command -v nstack >/dev/null 2>&1 || { echo "nstack is not installed: formatting is judged in CI"; exit 0; }
nstack format --help >/dev/null 2>&1 || { echo "this nstack has no format verb: formatting is judged in CI"; exit 0; }

STAGED=$(git -c core.quotePath=false diff --cached --name-only --no-renames)  # `café.txt` as it is, never quoted
[ -n "$STAGED" ] || exit 0
TAB=$(printf '\t')
FAILED=$(nstack modules --root . | while IFS="$TAB" read -r MODULE FOLDER; do
  printf '%s\n' "$STAGED" | awk -v folder="$FOLDER/" 'index($0, folder) == 1 { found = 1 } END { exit !found }' || continue
  nstack format "$MODULE" </dev/null >&2
  case $? in
    (0) ;;
    (127) echo "-> $MODULE: its formatter is not installed here: judged in CI" >&2 ;;
    (*) printf '%s ' "$MODULE" ;;
  esac
done)
if [ -n "$FAILED" ]; then
  echo "FAIL [nstack] not formatted: ${FAILED% }."
  echo "      Action: run the module's formatter (its AGENTS.md says which), git add, then commit again."
  exit 1
fi
