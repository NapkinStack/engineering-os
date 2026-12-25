#!/bin/sh
# Before a push, the fitness functions CI runs on every pull request: the pre-push hook of
# .pre-commit-config.yaml. Judged by an engine at the project's version or ahead of it, never
# behind: an older engine refuses what the project's version defines, and can pass what it
# refuses. An engine ahead is where an update starts. A project pinned to an unpublished commit
# (vX.Y.Z-N-g<sha>) is ahead of vX.Y.Z: an engine behind that is refused; one at it or ahead
# judges, and every run of nstack says what it is. A version this cannot read — no answers
# file, a pre-release — leaves the judging to the engine here, as before, and to CI.
#
# Plain sh, with sed and awk: the workstation's engine may predate this file.
# What nstack records beside the code — a hold's event (claim, unclaim, deliver) on
# refs/heads/nstack/hold/…, an attested record in refs/notes/nstack/… — moves no file of the
# project: a red default branch never stops it being recorded (#427). Every other hook still
# runs on it, and CI judges every pull request.
# In an agent's session (nstack agent run), nothing is pushed under another identity than the
# agent's own (#456): a commit git made up from the machine would publish its user and host name.
# Read: every commit of the ref pushed, the local branches and the tags that the remote does not hold
# yet — pre-commit names only the first ref of a push of several (#679 scopes it to what can be pushed):
# - nstack's own push (a hold's event, a record) is always one ref: that ref alone is read, its own
#   unpushed chain included — a person's record made in this clone is pushed from their session;
# - a local branch whose upstream is gone or unknown here — merged and deleted on the forge, once a
#   fetch pruned it — is not read: what it holds is no part of a push, unless named, then it is read;
# - a commit GitHub made (committer GitHub <noreply@github.com>: a merge, Update branch) is not counted:
#   it was public the moment it was made, and this check guards against publishing by accident.
#   Another forge's merges are not recognised: they are counted, and git fetch clears them;
# - on a ref the push does not name, another agent's commit — author and committer both a GitHub App's
#   noreply address — is not counted: neither names a person or a machine (#787). Read on every ref, as
#   before, are those two alone: not a Co-authored-by line, not who made a tag.
# What a fetch brought — the remote-tracking branches, the attested records fetched beside them,
# and what nstack claim fetched
# under refs/nstack-remote/ (the default branch, holds, work branches) — is the remote's already (#484).
# A merge of the forge's can still reach here through no such ref: a merge of main made in another
# clone and fetched into FETCH_HEAD, origin/main stale. Before refusing, the hook fetches the default
# branch of the remote it pushes to into refs/nstack-remote/base, as claim does, and counts again:
# a clean push fetches nothing; no remote-tracking branch of the person's moves, nor FETCH_HEAD.
if [ -n "${NSTACK_AGENT:-}" ]; then
  MINE=$(git config --global user.email)
  NAME=$(git config --global user.name)
  if [ -z "$MINE" ] || [ -z "$NAME" ]; then
    echo "FAIL [nstack] agent ${NSTACK_AGENT} declares no identity in its own git configuration: nothing is pushed."
    echo "      Action: nstack agent run ${NSTACK_AGENT} -- <command> writes it; then amend the commits' author."
    exit 1
  fi
  FROM=""
  case "${PRE_COMMIT_FROM_REF:-}" in ""|*[!0]*) FROM=${PRE_COMMIT_FROM_REF:-} ;; esac
  # The local branches a push may carry: not nstack's own push, nor a branch whose upstream is gone.
  # Each gone one becomes an --exclude, which git applies to the --branches that follows.
  SCOPE="--branches --tags"
  case "${PRE_COMMIT_REMOTE_BRANCH:-}" in refs/heads/nstack/hold/*|refs/notes/nstack/*) SCOPE="" ;; esac
  PUSHED=${PRE_COMMIT_TO_REF:-${PRE_COMMIT_LOCAL_BRANCH:-}}  # a first push from a root names no TO_REF
  GONE=$(git for-each-ref --format='%(upstream:track) %(refname:lstrip=2)' refs/heads 2>/dev/null |
    sed -n 's/^\[gone\] /--exclude=/p')
  # <bots: yes or empty> <revisions…>: the commits the remote does not hold that are not the agent's
  others_of() {
    bots=$1; shift
    git log --format='%ae%x09%ce%x09%an%x09%cn%x09%H' "$@" \
        --not --remotes --glob='refs/nstack-remote/*' --glob='refs/notes/nstack-remote/*' ${FROM:+"$FROM"} 2>/dev/null |
      awk -F '\t' -v me="$MINE" -v name="$NAME" -v bots="$bots" '
        function bot(mail, who) { return mail ~ /^[0-9]+\+[A-Za-z0-9-]+\[bot\]@users\.noreply\.github\.com$/ &&
          substr(mail, index(mail, "+") + 1) == who "@users.noreply.github.com" }
        $2 == "noreply@github.com" && $4 == "GitHub" { next }
        bots && bot($1, $3) && bot($2, $4) { next }
        $1 != me || $2 != me || $3 != name || $4 != name { print $5 }'
  }
  # On the ref pushed, any other identity counts. On the other refs, read only in case the push carries
  # them too, another agent's commit does not: its App's name and noreply address are no person's.
  beside() {
    # shellcheck disable=SC2086 # SCOPE and GONE are lists of options, split on purpose
    [ -z "$SCOPE" ] || others_of yes $GONE $SCOPE "^$PUSHED"
  }
  foreign() {
    if [ -n "$PUSHED" ]; then
      others_of "" "$PUSHED"
      beside
    else
      # shellcheck disable=SC2086
      others_of "" ${SCOPE:+$GONE} $SCOPE
    fi
  }
  counted() { printf '%s' "$FOREIGN" | grep -c . ; }
  FOREIGN=$(foreign)
  COUNT=$(counted)
  FETCHED=""
  if [ "${COUNT:-0}" -gt 0 ] && GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND="${GIT_SSH_COMMAND:-ssh} -o BatchMode=yes" \
      git fetch --quiet --no-tags --no-write-fetch-head "${PRE_COMMIT_REMOTE_NAME:-origin}" \
      "+HEAD:refs/nstack-remote/base" </dev/null >/dev/null 2>&1; then
    FETCHED=yes
    FOREIGN=$(foreign)
    COUNT=$(counted)
  fi
  if [ "${COUNT:-0}" -gt 0 ]; then
    echo "FAIL [nstack] ${COUNT} commit(s) the remote does not hold yet are not agent ${NSTACK_AGENT}'s identity"
    echo "      ($NAME <$MINE>) as author or committer: pushed, they would publish another — this machine's"
    echo "      user and host, or a person's name."
    echo "      Action: the agent's own commits under a made-up identity: git rebase --exec 'git commit --amend"
    echo "      --no-edit --reset-author' <their base>. Another's work brought here keeps its author: it is"
    echo "      pushed from that person's own session, never re-signed. Commits the remote already holds"
    if [ -n "$FETCHED" ]; then
      echo "      (a merge made on the forge) are never re-signed either: this hook fetched the remote's"
      echo "      default branch already; a merge on another branch of the forge: git fetch, then push again."
    else
      echo "      (a merge made on the forge) are never re-signed either: git fetch, then push again."
    fi
    # The other refs that hold one, the ref pushed apart: a push of several names the first alone.
    HOLDING=""
    [ -z "$PUSHED" ] || HOLDING=$(beside | tail -n 1000 | sed 's/^/--contains=/')
    if [ -n "$HOLDING" ]; then
      # The oldest thousand, since a command line has a limit: a ref left out is named at the next push.
      # shellcheck disable=SC2086 # one option a commit, split on purpose; a branch gone is not read
      BESIDE=$({ git for-each-ref $HOLDING refs/heads --format='%(if:equals=[gone])%(upstream:track)%(then)%(else)branch %(refname:lstrip=2)%(if)%(worktreepath)%(then) (checked out)%(end)%(end)'
        git for-each-ref $HOLDING refs/tags --format='tag %(refname:lstrip=2)'; } | sed '/^$/d; s/$/, /' | tr -d '\n')
      echo "      On refs this push does not name: ${BESIDE%, }. All are read, for a push of several"
      echo "      refs shows this hook the first alone. Set one aside, its commits kept — a branch, a tag"
      echo "      (a branch checked out: git switch --detach there first):"
      echo "        git update-ref refs/parked/heads/<name> refs/heads/<name> '' && git branch -D <name>"
      echo "        git update-ref refs/parked/tags/<name> refs/tags/<name> '' && git tag -d <name>"
      echo "      Refused, that name is set aside already: give another under refs/parked/."
    fi
    echo "      Why: .nstack/handbook/INSTALL.md, *The agent commits as the App*."
    exit 1
  fi
fi
case "${PRE_COMMIT_REMOTE_BRANCH:-}" in
  refs/heads/nstack/hold/*|refs/notes/nstack/*) echo "nstack's own record: no file of the project to judge."; exit 0 ;;
esac
# A commit naming an Agent-Session that git does not read as a trailer — above a blank line, apart
# from Co-Authored-By — names no session, and pr-check says so only after the push. The commit-msg
# hook refuses it at the commit, but git never runs that hook on a rebase or a cherry-pick (#521):
# the ref pushed is read here, for anyone — pre-commit names the first of several; CI's T2 reads the
# rest. What the remote holds already is not the push's (a forge's squash keeps each message above its
# co-authors); fetched first, as above, before refusing. A ref with no ancestor on the remote comes
# without TO_REF: its local branch is read.
TIP=${PRE_COMMIT_TO_REF:-${PRE_COMMIT_LOCAL_BRANCH:-HEAD}}
START=""
case "${PRE_COMMIT_FROM_REF:-}" in ""|*[!0]*) START=${PRE_COMMIT_FROM_REF:-} ;; esac
unread() {
  git log --format=%H -i -E --grep='^agent-session[[:blank:]]*:' "$TIP" \
      --not --remotes --glob='refs/nstack-remote/*' ${START:+"$START"} 2>/dev/null |
    while read -r commit; do
      [ -n "$(git log -1 --format='%(trailers:key=Agent-Session,valueonly)' "$commit")" ] ||
        git log -1 --format='  %h %s' "$commit"
    done
}
UNREAD=$(unread)
REFETCHED=""
if [ -n "$UNREAD" ] && GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND="${GIT_SSH_COMMAND:-ssh} -o BatchMode=yes" \
    git fetch --quiet --no-tags --no-write-fetch-head "${PRE_COMMIT_REMOTE_NAME:-origin}" \
    "+HEAD:refs/nstack-remote/base" </dev/null >/dev/null 2>&1; then
  REFETCHED=yes
  UNREAD=$(unread)
fi
if [ -n "$UNREAD" ]; then
  echo "FAIL [nstack] $(printf '%s\n' "$UNREAD" | wc -l | tr -d ' ') commit(s) name an Agent-Session git does not read as a trailer:"
  printf '%s\n' "$UNREAD"
  echo "      Its line is not in the message's last paragraph: git reads no session, and pr-check refuses it."
  echo "      Action: put Agent-Session with Co-Authored-By and any other trailer, one block, no blank line"
  echo "      between them — git rebase -i <their base>, \`reword\` on each; on the last commit alone,"
  echo "      git commit --amend. Why here: a rebase or a cherry-pick never runs the commit-msg hook that"
  echo "      refuses it at the commit."
  if [ -n "$REFETCHED" ]; then
    echo "      A commit the remote holds — a merge made on the forge — is never rewritten: this hook fetched"
    echo "      the remote's default branch already; one of another branch of the forge: git fetch, then push again."
  else
    echo "      A commit the remote holds — a merge made on the forge — is never rewritten: git fetch, then push again."
  fi
  exit 1
fi

command -v nstack >/dev/null 2>&1 || { echo "nstack is not installed: CI judges"; exit 0; }

# The commit pushed is judged, never the working tree: a fault left uncommitted refuses no clean
# commit, a fix left uncommitted lets no faulty one through, and a branch pushed from another one
# checked out is judged as itself. A clean tree at that commit is judged in place; any other, through
# a detached worktree of the commit in the clone's own git folder, made with the project's hooks off
# and removed when the script ends or is stopped. Where git cannot make it (an agent tool's sandbox
# keeps .git/worktrees read-only), the files here are judged and the script says so: CI judges the
# commit. Outside git, the folder is judged. A commit's hooks are handed the index being committed:
# kept, the checkout made apart would be written over what a person staged.
unset GIT_INDEX_FILE
JUDGED=.
PUSHED_COMMIT=$(git rev-parse --verify --quiet "$TIP^{commit}" 2>/dev/null) || PUSHED_COMMIT=""
if [ -n "$PUSHED_COMMIT" ] && { [ "$PUSHED_COMMIT" != "$(git rev-parse --verify --quiet HEAD)" ] ||
    [ -n "$(git status --porcelain 2>/dev/null)" ]; }; then
  APART=""
  # no `git worktree prune`: it would forget a worktree of the person's whose drive is not mounted
  trap '[ -z "$APART" ] || { git worktree remove --force "$APART" >/dev/null 2>&1; rm -rf "$APART"; }' EXIT
  trap 'exit 1' HUP INT TERM
  OWN=$(CDPATH="" cd "$(git rev-parse --git-common-dir)" && pwd)/nstack
  if mkdir -p "$OWN" 2>/dev/null && APART=$(mktemp -d "$OWN/pushed-XXXXXX" 2>/dev/null) &&
      git -c core.hooksPath=/dev/null worktree add --quiet --detach "$APART" "$PUSHED_COMMIT" >/dev/null 2>&1; then
    JUDGED=$APART
    echo "Judged: the commit pushed, $(git rev-parse --short "$PUSHED_COMMIT"), not the working tree."
  else
    echo "Judged: the files here, not the commit pushed, $(git rev-parse --short "$PUSHED_COMMIT"): git could not"
    echo "        check it out apart, as in an agent tool's sandbox. CI judges the commit."
  fi
fi

RECORDED=$([ -f "$JUDGED/.copier-answers.yml" ] && tr -d '\r' < "$JUDGED/.copier-answers.yml" |
  sed -n "s/^_commit: *['\"]\{0,1\}\(v[0-9]*\.[0-9]*\.[0-9]*\(-[0-9]*-g[0-9a-f]*\)\{0,1\}\)['\"]\{0,1\} *$/\1/p")
WANTED=${RECORDED%%-*}
WANTED=${WANTED#v}
HERE=$(nstack --version | sed -n 's/^nstack \([0-9]*\.[0-9]*\.[0-9]*\).*/\1/p')
if [ -n "$WANTED" ] && [ -n "$HERE" ] && awk -v here="$HERE" -v wanted="$WANTED" 'BEGIN {
    split(here, h, "."); split(wanted, w, ".")
    for (i = 1; i <= 3; i++) { if (h[i] + 0 < w[i] + 0) exit 0; if (h[i] + 0 > w[i] + 0) exit 1 }
    exit 1 }'; then
  echo "FAIL [nstack] This workstation runs nstack $HERE; the project is on $RECORDED. Its rules are not"
  echo "      the project's: it would refuse what $RECORDED defines, and could pass what it refuses."
  echo "      Action: bash .nstack/install-engine.sh   # the version the project records, then push again"
  exit 1
fi

for check in manifests boundaries plan hygiene; do
  nstack "$check" --root "$JUDGED" || exit 1
done
