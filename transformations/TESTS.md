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
## Reconciliation tests (#66)

Checks that span several models live as singular tests in `tests/reconciliation/`, not in a
model's YAML: they belong to no single model, and `jobs_current`'s YAML is generated from its
contract (#89). Each file sets `config(meta=...)` like the YAML tests.

- `jobs_current_matches_active_intervals` — row count of `jobs_current` = active rows of
  `job_presence_intervals` (error).
- `job_versions_cover_observed_jobs` — distinct Jobs in `job_versions` = distinct non-geo Jobs
  observed in completed loads (error; geo-only Jobs have no version, #71).
- `latest_fetch_jobs_are_active` — every Job in the most recent complete fetch of its home cell (the
  catalog cell it was last seen in) is `active` (error, #121). Only the home cell counts: a Job that
  moved cells stays in the old cell's latest fetch until that cell is fetched again. Caught page timestamps lying before their own fetch's timestamp, which made
  the presence logic report 741k listed Jobs as missing.
- `daily_stock_brackets_ba_total` — on `is_final` days BA's `ba_reported_total` lies within
  `listed_jobs_low..high` ± 1 % (warn: an outside figure). The fixture has no final day, so
  it passes there trivially; `--vars '{cycle_days: 1}'` makes the fixture days final and the
  test warns, as it should with only one of seven Slices fetched.

## Unit tests: timestamps are not compared (dbt 2.0.19, DuckDB)

dbt 2.0.19 shows timestamp-with-time-zone columns as `[unsupported]` in a unit test diff and counts
them as equal: a wrong expected timestamp passes. Assert timestamp behaviour through a column dbt
does compare (status, counts, ids), or in a data test like `latest_fetch_jobs_are_active` (#121).
