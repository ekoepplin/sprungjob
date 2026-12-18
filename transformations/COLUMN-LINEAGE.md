# Column-level lineage with dbt v2: requirements, IDE setup, troubleshooting

A self-contained guide, written so it can be reused in other dbt v2 projects. The first part is
generic; [How this project applies it](#how-this-project-applies-it) covers Sprungjob.

Tested on 2026-12-18 with dbt 2.0.19 (CLI) and 2.0.20 (bundled with the dbt VS Code extension
`dbtLabsInc.dbt` 0.134.0), DuckDB targets, inside a VS Code devcontainer. Statements marked
*(dbt docs)* are quoted from the dbt documentation; statements marked *(verified)* were reproduced in
this repo (see [Evidence](#evidence)); anything else is labelled as unverified.

## What column lineage needs

dbt v2 (Fusion engine) computes column lineage during static analysis of the compiled SQL. Locally
it "requires strict static analysis" *(dbt docs, [column-level lineage][cll])*. In practice:

1. **`static_analysis: strict`** for the models: in `dbt_project.yml` (`+static_analysis: strict`) and/or
   `--static-analysis strict` on the command line. `baseline` never produces column lineage
   *(dbt docs, [new concepts][concepts]: feature table)*.
2. **Every source's schema must be readable from the warehouse.** Strict analysis needs the real column
   names and types of each source; the SQL alone doesn't say what `select *` from a raw table returns. dbt
   downloads these schemas from the target's connection at compile time. If a download fails, dbt sets
   that source to `static_analysis: off` (`dbt1014 Failed to download source schema`) *(verified)*.
3. **No `off` upstream.** "A model can keep the same mode or relax it — it can't be stricter than its
   parent" *(dbt docs, [new concepts][concepts])*. One unreadable source therefore switches off analysis,
   and column lineage, for every model downstream of it. With a single bad source the whole DAG can be
   affected *(verified)*.

So a warehouse connection is required even though lineage looks like a pure SQL feature: it supplies
the source schemas. Which warehouse doesn't matter, as long as the sources exist there as relations
with the right columns (a local DuckDB with views over sample files works; see below).

## Getting lineage

| Where | How *(dbt docs, [column-level lineage][cll])* |
|---|---|
| Command line / artifact | `dbt compile --generate-info-schema --static-analysis strict`, then `dbt show --info column_lineage`, or read `target/info_schema/v1/dbt.column_lineage.parquet` |
| dbt Docs v2 (local site) | the strict compile above **first**, then `dbt docs generate --no-compile` (`docs generate` has no `--static-analysis` flag) |
| VS Code extension | right-click a filename or a model's SQL → **dbt: View Lineage → Show column lineage** |
| dbt platform Catalog | Enterprise plans; refreshed after each prod/staging job run on v2 |

The **Lineage** tab of the extension's panel shows *model* lineage. Column lineage has to be opened
through the context menu above.

## The VS Code extension runs its own dbt

This is the non-obvious part *(verified)*:

- The extension starts its own binary as a language server (here `~/.local/bin/dbt lsp …`, a different
  version from the CLI on `PATH`). It does not run shell wrappers or aliases around `dbt`.
- Its environment is the editor's, not your terminal's. `export FOO=…` in a terminal never reaches it.
  In a devcontainer the language server got no variable that a wrapper would have set.
- It compiles against the profile's default target unless told otherwise.

Consequence: a setup that works on the CLI (e.g. a wrapper that mints a short-lived cloud token for the
warehouse connection) can fail inside the IDE. Sources can't be read → `off` → cascade → no column lineage,
with no error popup. Only the logs show it.

Extension settings that control this (from the extension's `package.json`; only `dbt.targetName` was
tested here):

| Setting | Purpose |
|---|---|
| `dbt.targetName` | target the language server compiles against |
| `dbt.profileName` | profile override |
| `dbt.environmentVariables` | env vars passed to dbt (object). Static values only, so a poor fit for expiring tokens |
| `dbt.dbtPath` | custom dbt binary |

Put them in `.vscode/settings.json` or, for a devcontainer, in `devcontainer.json` under
`customizations.vscode.settings`. Unverified: whether a running container picks up the latter without a rebuild.

## Troubleshooting

Logs: **Output** panel → channels **dbt LSP** and **dbt LSP Trace** (on disk in a devcontainer:
`~/.vscode-server/data/logs/<session>/exthost*/output_logging_*/`). Search the trace for
`Static analysis off`.

| Symptom | Cause | Fix |
|---|---|---|
| Right-click "Show column lineage" does nothing; graph stays model-level | static analysis is `off` for that model | find the root cause in the trace (rows below) |
| Trace: `Static analysis off: upstream failure on ref('…')` | cascade from an upstream model or source | follow the `ref` up to the first failing source |
| Trace: `TableNotFound (dbt0214)`, CLI: `dbt1014 Failed to download source schema` | source relation missing on the target, **or** present but unreadable (e.g. a view over cloud files without credentials) | create the relation; give the language server a target it can read (`dbt.targetName`) |
| CLI: `column-level lineage requires --static-analysis strict; no column lineage written` | running under `baseline` | `--static-analysis strict` |
| CLI lineage works, IDE doesn't | extension's own binary/env (see above) | `dbt.targetName` / `dbt.environmentVariables` |

## How this project applies it

- Raw data is parquet in GCS. The DuckDB targets expose it as views `sprungjob_raw.*`, created by
  `dbt run-operation create_raw_views` (`macros/raw_views.sql`), so the sources resolve to relations.
- `dev` reads `gs://` and needs a GCS bearer token (`GCS_TOKEN`). In the devcontainer, `/usr/local/bin/dbt` is a
  wrapper that mints it from the gcloud ADC login on every call (`.devcontainer/dbt-wrapper.sh`).
- The extension bypasses that wrapper, so on `dev` all five sources failed and the whole DAG lost lineage.
  Fix: `.devcontainer/devcontainer.json` sets `"dbt.targetName": "fixture"`. The `fixture` target reads
  synthetic local files (`testdata/raw`) and needs no credentials. Trade-off: IDE diagnostics and previews
  run on fixture data. Build it once per fresh checkout: `make image fixture-build`.
- CLI artifact, offline: `make image fixture-build lineage`.
- Side finding *(verified)*: in container **login** shells `~/.local/bin` comes first on `PATH`, so `dbt`
  there is the extension's copy, not the token-minting wrapper.

## Evidence

Reproduced in the devcontainer with the CLI binary called directly (bypassing the wrapper),
`dbt compile --static-analysis strict`:

| Case | Result |
|---|---|
| language-server process environment | no `GCS_TOKEN` |
| target `dev`, no token | 5 × `dbt1014 Failed to download source schema` |
| target `dev`, with token | no source failures |
| target `fixture`, no token, `--generate-info-schema` | no source failures; `dbt.column_lineage` = 558 rows |

In the IDE with `dbt.targetName: fixture`, "Show column lineage" works.

[cll]: https://docs.getdbt.com/docs/explore/column-level-lineage
[concepts]: https://docs.getdbt.com/docs/fusion/new-concepts
