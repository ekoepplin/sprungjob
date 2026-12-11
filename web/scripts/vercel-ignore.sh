#!/usr/bin/env bash
# Vercel Ignored Build Step: exit 0 = skip the deployment, exit >= 1 = build.
# Skip when the push changed nothing outside data/ (the pipeline; the web app is unaffected).
# Every uncertain case builds: no previous deployment SHA, a missing base commit, a git error.
set -u

prev="${VERCEL_GIT_PREVIOUS_SHA:-}"
[ -n "$prev" ] || exit 1

# Bring the base commit into the checkout if it is missing (precaution; depth unconfirmed).
git cat-file -e "${prev}^{commit}" 2>/dev/null \
  || git fetch --depth=1 origin "$prev" 2>/dev/null \
  || exit 1

root=$(git rev-parse --show-toplevel 2>/dev/null) || exit 1
git diff --quiet "$prev" HEAD -- "$root" ":(exclude)$root/data"
