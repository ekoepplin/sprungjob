# Test conventions

Data tests live with the model they test, in the schema YAML next to the SQL:
`models/<layer>/_..._models.yml` (`data_tests:` per column or per model). Sources
(`_jobsuche__sources.yml`) declare columns and freshness only — no tests there.

## Severity

- **Staging** tests default to `severity: warn`, set once in `dbt_project.yml`
  (`data_tests: sprungjob: staging: +severity: warn`). A raw-layer contract break warns
  instead of blocking the build.
- **Intermediate / marts** tests use the default `severity: error` — a failing test there
  blocks the build.
- Exception: **fill-rate tests** on `jobs_current` (`dbt_utils.not_null_proportion`) are
  `severity: warn` per test — payload fill rates drift with BA's data, not with our code.

## Meta

Every data test carries `config.meta` so a warning says what is wrong and where it is tracked:

```yaml
data_tests:
  - dbt_utils.not_null_proportion:
      arguments:
        at_least: 0.98
      config:
        severity: warn
        meta:
          owner: "@ekoepplin"
          description: title fill rate fell below 98% (measured in #63); BA dropped, renamed or moved the field.
          warning_issue_url: "https://github.com/ekoepplin/sprungjob/issues/63"
```

- `owner` — who investigates a failure (`"@ekoepplin"` for all current tests).
- `description` — one line: what a failure means.
- `warning_issue_url` — only where a tracking issue exists; today: fill-rate tests → #63.
  Add it as soon as a warning gets its own issue.

The `meta` block ends up in `target/manifest.json` at `nodes[*].config.meta` (dbt 2.0.19),
which is what #64's `test_warnings_latest` table reads.

## Required tests per model (#68)

Every model needs at least one unique-type test (`unique` or
`dbt_utils.unique_combination_of_columns`) and at least one `not_null` test, or a
documented exception: `config.meta.required_tests_exempt: "<reason>"` on the model.
The CI workflow `dbt-model-tests` (`transformations/scripts/check_model_tests.py` over
`target/manifest.json`) enforces it and prints the coverage table. Fill-rate tests
(`dbt_utils.not_null_proportion`) do not count towards the not_null requirement.