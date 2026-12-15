#!/usr/bin/env bash
# Usage: contracts/check_breaking.sh <base-file> <head-file>
# Exits non-zero when <head-file> breaks a guarantee of <base-file> (#88).
set -euo pipefail
if [ "$#" -ne 2 ]; then echo "usage: $0 <base-file> <head-file>" >&2; exit 2; fi
exec uvx --from "datacontract-cli[duckdb]==1.2.12" datacontract breaking "$1" "$2"