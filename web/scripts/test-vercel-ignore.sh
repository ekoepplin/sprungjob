#!/usr/bin/env bash
# Local validation of web/scripts/vercel-ignore.sh in purpose-built scratch repos.
# Vercel always diffs VERCEL_GIT_PREVIOUS_SHA against HEAD (the commit being deployed).
set -u
SCRIPT=/Users/ekoepplin/repos/sprungjob/web/scripts/vercel-ignore.sh
fail=0

mkrepo() {  # $1 = dir; creates base commit, prints nothing
  rm -rf "$1"; mkdir -p "$1/web/scripts" "$1/data"
  cp "$SCRIPT" "$1/web/scripts/vercel-ignore.sh"
  cd "$1"; git init -q; git config user.email t@t; git config user.name t
  echo a > data/a; echo w > web/app.txt; git add -A; git commit -qm base
}
run() {  # $1 = prev SHA, $2 = want, $3 = label
  got=0
  (cd "$REPO/web" && VERCEL_GIT_PREVIOUS_SHA="$1" bash scripts/vercel-ignore.sh) || got=$?
  if [ "$got" = "$2" ]; then echo "ok   $3 (exit $got)"
  else echo "FAIL $3 (exit $got, want $2)"; fail=1; fi
}

# Case A: data-only push
REPO=/tmp/vt-a; mkrepo $REPO; B=$(git rev-parse HEAD)
echo b >> data/a; git commit -qam data1
run "$B" 0 "data-only push -> skip"

# Case B: push that also changes web/
REPO=/tmp/vt-b; mkrepo $REPO; B=$(git rev-parse HEAD)
echo b >> data/a; git commit -qam data1; D=$(git rev-parse HEAD)
echo w2 >> web/app.txt; git commit -qam web
run "$D" 1 "HEAD=web commit, prev=data1 -> build"
run "$B" 1 "HEAD=web commit, prev=base -> build"

# Case C: uncertain cases build
REPO=/tmp/vt-c; mkrepo $REPO
run "" 1 "no previous SHA -> build"
run 0000000000000000000000000000000000000000 1 "unreachable SHA -> build"

# Case D: first deployment is always built (empty diff would still skip -> prev empty check must fire)
REPO=/tmp/vt-d; mkrepo $REPO
run "" 1 "empty diff but no prev -> build"

# Case E: only docs/infra outside data changed -> build (only data/ is excluded)
REPO=/tmp/vt-e; mkrepo $REPO; B=$(git rev-parse HEAD)
mkdir -p infra; echo x > infra/x.tf; git add -A; git commit -qm infra
run "$B" 1 "infra-only push -> build"

rm -rf /tmp/vt-a /tmp/vt-b /tmp/vt-c /tmp/vt-d /tmp/vt-e
exit $fail
