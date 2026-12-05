#!/usr/bin/env bash
# Commit + push notes-repo paths onto origin/main without touching the shared index/worktree.
# Usage: tools/u2-notes-commit.sh "<commit message>" <path> [<path>...]
set -euo pipefail
[ $# -ge 2 ] || { echo "usage: $0 '<msg>' <path>..." >&2; exit 2; }
msg=$1; shift
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
for p in "$@"; do [ -e "$p" ] || { echo "missing: $p" >&2; exit 2; }; done
if grep -rIlE '(api[_-]?key|secret|password|token)[[:space:]]*[:=][[:space:]]*[A-Za-z0-9_\-]{16,}' -- "$@" >/dev/null 2>&1; then
  echo "possible secret in staged paths - refusing" >&2; exit 3
fi
for try in 1 2 3; do
  env -u GIT_INDEX_FILE git fetch -q origin main
  idx=$(mktemp /tmp/opencode/notes-idx.XXXXXX)
  GIT_INDEX_FILE=$idx git read-tree origin/main
  GIT_INDEX_FILE=$idx git add -- "$@"
  tree=$(GIT_INDEX_FILE=$idx git write-tree); rm -f "$idx"
  if [ "$tree" = "$(git rev-parse 'origin/main^{tree}')" ]; then echo "nothing to commit"; exit 0; fi
  c=$(git commit-tree "$tree" -p origin/main -m "$msg")
  git diff --stat origin/main "$c"
  if LUNI_PUSH_GATE=1 LUNI_PUSH_REASON="Betreiber-Auftrag $(date -u '+%Y-%m-%d %H:%M'): $msg" \
       git push -q origin "$c:refs/heads/main"; then
    echo "landed $(git rev-parse --short "$c") on origin/main"; exit 0
  fi
  echo "push rejected (race), retry $try" >&2
done
exit 1
