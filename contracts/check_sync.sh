#!/usr/bin/env bash
# Drift gate for the data contracts (#89): `datacontract dbt sync` writes contracts/*.odcs.yaml
# into the dbt YAML and the generated tests, so the committed state must equal what a fresh sync
# produces. `--dry-run` is not enough: it always exits 0.
#
#   contracts/check_sync.sh        # run from anywhere; compares the current checkout with a fresh sync
#
# Exits 0 when a fresh sync changes nothing; 1 when it does (drift: someone edited the dbt YAML by
# hand, or changed a contract without syncing); 2 on a usage error or a failing sync.
#
# The checkout is compared with itself, not with the base branch: on a pull request the base has no
# synced files, and the base's tree is not drift. A PR that changes a contract without committing the
# sync output fails this check; a PR that changes nothing about the contracts passes.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
CLI=(uvx --from "datacontract-cli[duckdb]==1.2.12" datacontract)

contracts=(contracts/*.odcs.yaml)
[ -e "${contracts[0]}" ] || { echo "no contracts/*.odcs.yaml — nothing to check" >&2; exit 0; }

work="$(mktemp -d "${TMPDIR:-/tmp}/contract-sync.XXXXXX")"
trap 'rm -rf "$work"' EXIT
rsync -a --exclude .git --exclude .local --exclude target --exclude logs \
      --exclude README.md --exclude knowledge-extraction "$ROOT/" "$work/proj/"

for f in "${contracts[@]}"; do
  "${CLI[@]}" dbt sync "$f" --project-dir "$work/proj/transformations" >/dev/null 2>&1 \
    || { echo "datacontract dbt sync $f failed" >&2; exit 2; }
done

if diff -ru --exclude=.git --exclude=.local --exclude=target --exclude=logs \
     --exclude=README.md --exclude=knowledge-extraction "$ROOT" "$work/proj" > "$work/drift.diff"; then
  echo "no drift: contracts/*.odcs.yaml match the dbt YAML and the generated tests"
  exit 0
fi

echo "drift: a fresh \`datacontract dbt sync\` would change these files:" >&2
awk '/^--- /{sub(/^--- /,""); sub(/\t.*$/,""); print}
     /^\+\+\+ /{sub(/^\+\+\+ /,""); sub(/\t.*$/,""); if ($0 != "/dev/null") print}' \
  "$work/drift.diff" | sed -e "s|^$ROOT/||" -e "s|^$work/proj/||" | sort -u >&2
echo >&2
echo "fix: \`datacontract dbt sync contracts/<file>.odcs.yaml --project-dir transformations\` and commit it." >&2
exit 1
