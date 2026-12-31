#!/usr/bin/env bash
# Run from an exact, clean trusted base. Never run or source candidate files.
set -euo pipefail
base=$1
head=$2
merge=$3
[[ $base =~ ^[0-9a-f]{40}$ && $head =~ ^[0-9a-f]{40}$ && $merge =~ ^[0-9a-f]{40}$ ]]
[[ $(git rev-parse HEAD) == "$base" && -z $(git status --porcelain --ignored) ]]
[[ $(git show -s --format=%P "$merge") == "$base $head" ]] || {
  echo "Expected the two parents of the PR integration, in order" >&2
  exit 1
}
root=$(mktemp -d)
trap 'git worktree remove --force "$root/tree" >/dev/null 2>&1 || true; rmdir "$root"' EXIT
git worktree add --quiet --detach "$root/tree" "$merge"
[[ $(git -C "$root/tree" rev-parse HEAD) == "$merge" ]]
[[ -z $(git -C "$root/tree" status --porcelain --ignored) ]]
echo "Checking base=$base head=$head merge=$merge"
python3 -ISB .agents/tools/check_repository_scope.py "$root/tree" --require-scope --base "$PWD"
python3 -ISB .agents/tools/check_repository_boundary.py "$root/tree" --require-boundary --base "$PWD"
