#!/usr/bin/env bash
# Drift gate for the data contracts (#89): `datacontract dbt sync` writes contracts/*.odcs.yaml
# into the dbt YAML and the generated tests, so the committed state must equal what a fresh sync
# produces. `--dry-run` is not enough: it always exits 0.
#
#   contracts/check_sync.sh            # compare the working tree, run from the repo root
#   contracts/check_sync.sh --base REF # compare REF (CI: origin/<base_ref> vs HEAD)
#
# Exits 0 when a fresh sync changes nothing; 1 when it does (drift: someone edited the dbt YAML by
# hand, or changed a contract without syncing); 2 on a usage error.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
CLI=(uvx --from "datacontract-cli[duckdb]==1.2.12" datacontract)
BASE=""
if [ "${1:-}" = "--base" ]; then
  [ "${2:-}" ] || { echo "usage: $0 [--base REF]" >&2; exit 2; }
  BASE="$2"
fi

contracts=(contracts/*.odcs.yaml)
[ -e "${contracts[0]}" ] || { echo "no contracts/*.odcs.yaml — nothing to check" >&2; exit 0; }

work="$(mktemp -d "${TMPDIR:-/tmp}/contract-sync.XXXXXX")"
trap 'rm -rf "$work"' EXIT
if [ -n "$BASE" ]; then
  git clone -q --no-local --shared . "$work/proj"
  # `git clone --shared` carries the refs of this repo, but not necessarily origin/<base_ref>
  # (GitHub Actions detaches HEAD to the PR commit); resolve the ref to a SHA here instead.
  sha="$(git -C "$ROOT" rev-parse --verify --quiet "$BASE^{commit}")" \
    || { echo "cannot resolve $BASE (try: git fetch origin $BASE)" >&2; exit 2; }
  git -C "$work/proj" checkout -q "$sha"
  # The contracts under test are the PR's, not the base's.
  for f in "${contracts[@]}"; do cp "$f" "$work/proj/$f"; done
else
  cp -R "$ROOT" "$work/proj"
fi
rm -rf "$work/proj/.local" "$work/proj/target" "$work/proj/logs"

for f in "${contracts[@]}"; do
  "${CLI[@]}" dbt sync "$f" --project-dir "$work/proj/transformations" >/dev/null 2>&1 \
    || { echo "datacontract dbt sync $f failed" >&2; exit 2; }
done
rm -rf "$work/proj/.git"

if diff -ru --exclude=.git --exclude=.local --exclude=target --exclude=logs \
     --exclude=README.md --exclude=knowledge-extraction \
     "$ROOT" "$work/proj" > "$work/drift.diff"; then
  echo "no drift: contracts/*.odcs.yaml match the dbt YAML and the generated tests"
  exit 0
fi

echo "drift: a fresh \`datacontract dbt sync\` would change these files:" >&2
awk '/^--- /{sub(/^--- /,""); sub(/\t.*$/,""); print} /^\+\+\+ /{sub(/^\+\+\+ /,""); sub(/\t.*$/,""); if ($0 != "/dev/null") print}' \
  "$work/drift.diff" | sed -e "s|^$ROOT/||" -e "s|^$work/proj/||" | sort -u >&2
echo >&2
echo "fix: \`datacontract dbt sync contracts/<file>.odcs.yaml --project-dir transformations\` and commit it." >&2
exit 1
