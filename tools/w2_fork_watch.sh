#!/usr/bin/env bash
set -euo pipefail
repo=/srv/community-repos/speedy-sglang
for fork in donor pennyroyal hyperburst lesilva hyudryu; do
  echo "## $fork"
  git -C "$repo" for-each-ref --sort=-committerdate --format='%(refname:short)|%(committerdate:short)|%(objectname:short)' "refs/remotes/$fork" |
  while IFS='|' read -r ref date sha; do
    echo "### $ref $date $sha"
    git -C "$repo" log --since=2026-11-15 --format='%h|%ad|%s' --date=short --name-only "$ref"
  done
done
