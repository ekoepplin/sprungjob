#!/usr/bin/env python3
"""CI check (#68): every model of this project must carry its required tests.

A model needs at least one unique-type test (`unique`,
`dbt_utils.unique_combination_of_columns`) and at least one not_null-type test
(`not_null`, `dbt_utils.not_null_proportion`), or an explicit exception via
`config.meta.required_tests_exempt: "<reason>"` on the model in its YAML.

Reads a dbt manifest (`dbt parse` is enough, no connection needed):
    python3 scripts/check_model_tests.py [target/manifest.json]

Prints a markdown coverage table (append it to $GITHUB_STEP_SUMMARY); exits 1
listing the offenders. Stdlib only.
"""
import json
import sys

PROJECT = "sprungjob"
UNIQUE_TESTS = {"unique", "dbt_utils.unique_combination_of_columns"}
NOT_NULL_TESTS = {"not_null", "dbt_utils.not_null_proportion"}


def test_type(nodes, uid):
    """Name of a generic test ("dbt_utils.not_null_proportion" style), None for anything else.

    Test nodes carry the project as package_name, so the defining package comes from the test
    macro they dispatch to: macro.dbt_utils.test_not_null_proportion -> dbt_utils.not_null_proportion;
    built-in macros (macro.dbt.test_unique) reduce to the plain test name.
    """
    node = nodes.get(uid) or {}
    metadata = node.get("test_metadata") or {}
    name = metadata.get("name")
    if not name:
        return None  # singular test or non-test node
    for macro in (node.get("depends_on") or {}).get("macros") or []:
        parts = macro.split(".")
        if len(parts) == 3 and parts[2].startswith("test_") and parts[1] != "dbt":
            return f"{parts[1]}.{parts[2][len('test_'):]}"
    return name


def main():
    manifest_path = sys.argv[1] if len(sys.argv) > 1 else "target/manifest.json"
    with open(manifest_path) as f:
        manifest = json.load(f)
    nodes, child_map = manifest["nodes"], manifest["child_map"]

    rows, offenders = [], []
    for uid, node in nodes.items():
        if node.get("resource_type") != "model" or node.get("package_name") != PROJECT:
            continue
        types = {t for t in (test_type(nodes, c) for c in child_map.get(uid, [])) if t}
        unique = sorted(types & UNIQUE_TESTS)
        not_null = sorted(types & NOT_NULL_TESTS)
        exempt = (node.get("config") or {}).get("meta", {}).get("required_tests_exempt")
        missing = [what for covered, what in ((unique, "unique test"), (not_null, "not_null test"))
                   if not covered]
        if missing and exempt:
            status = f"exempt: {exempt}"
        elif missing:
            status = "MISSING: " + " and ".join(missing)
            offenders.append((uid, status))
        else:
            status = "ok"
        rows.append((uid, unique, not_null, status))

    rows.sort()
    print("| Model | unique | not_null | status |")
    print("| --- | --- | --- | --- |")
    for uid, unique, not_null, status in rows:
        cells = (", ".join(unique) or "—", ", ".join(not_null) or "—")
        print(f"| {uid.split('.')[-1]} | {cells[0]} | {cells[1]} | {status} |")

    if offenders:
        print("\nModels without required tests and without "
              "`config.meta.required_tests_exempt` (#68):", file=sys.stderr)
        for uid, status in offenders:
            print(f"- {uid}: {status}", file=sys.stderr)
        return 1
    return 0


sys.exit(main())