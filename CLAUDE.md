# CLAUDE.md

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:

- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:

- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:

- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:

- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:

```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

## 5. Subagent Strategy

- Use subagents liberally to keep main context window clean.
- Offload research, exploration, and parallel analysis to subagents.
- One task per subagent for focused execution.
- Don't duplicate effort — if a subagent is researching something, don't search for the same thing yourself.

## 6. Self-Improvement Loop

- After ANY correction from the user: append to `tasks/lessons.md` with the pattern. Don't ask — just log.
- Write rules that prevent the same mistake.
- Review lessons at session start for relevant context.

## 7. Task Management

For multi-step tasks, write a plan to `tasks/todo.md` before starting:

```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
```

Canonical task file paths:

- `tasks/todo.md` — task list and success criteria
- `tasks/plan.md` — current implementation plan. Overwrite when a new plan supersedes the previous one. Read before starting any non-trivial task.
- `tasks/lessons.md` — append-only lessons learned

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.

## Agent skills

### Issue tracker

GitHub Issues on `ekoepplin/sprungjob`, added to the kanban project board. See `docs/agents/issue-tracker.md`.

When the owner shares an idea in conversation ("I have an idea..."), capture it as a GitHub issue
in `ekoepplin/sprungjob` labeled `idea`: title = the idea in a few words, body = the idea in the
owner's own terms plus open questions. Do not research, refine, or promise anything yet. The
owner promotes it when they want it acted on.

Status label lifecycle — every issue carries exactly ONE of these at a time, moved forward only
on the owner's word:

1. `idea` — raw idea, no research, no commitment.
2. `in-deep-research` — promoted: needs a `deep_research` run (or an equivalent subagent research
   run whose findings are posted as a comment). When asked to "create an issue for deep research"
   (any wording), create it directly at this stage. Title should name the topic plus the decision
   the research must support, e.g. `Embeddings: group similar Jobs by text similarity (value,
   input, model, BigQuery vs pipeline)`. Do not run the research itself unless asked.
3. `out-deep-research` — research done and findings posted as a comment on the issue (with
   confidence and open gaps). Only label `out-deep-research` when the findings are actually in the
   issue; otherwise it stays `in-deep-research`.

When research on an issue is done: move the label (`in-deep-research` off, `out-deep-research`
onto), post the findings as a comment, and propose the actionable findings to the owner as new
issues labeled `enhancement` (feature requests), each referencing its source research issue
("Derived from #N") — create them only with the owner's approval. Findings that are not actionable
get a comment on the research issue instead. Do not invent a separate "feature request" label —
`enhancement` is the tag for new features.

### Triage labels

Default mattpocock/skills vocabulary (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context — `CONTEXT.md` + `docs/adr/` at repo root. See `docs/agents/domain.md`.

### Integration repository

`/Users/ekoepplin/repos/dlt-information-retrieval-utils` is the shared integration repo for most projects. It holds their data pipelines (dlt). The GCP infrastructure of the whole project `dbt-bigquery-core` (buckets, datasets, service accounts, WIF, including the dlt resources) lives as Terraform in the Sprungjob repo under `infra/` (`infra/README.md`, `docs/adr/0006-gcp-infrastructure-as-terraform-in-sprungjob.md`). Change it there, not by hand. Sprungjob is the exception: its Jobsuche pipeline lives in this repo under `data/` and its dbt project under `transformations/`, with its own bucket `gs://sprungjob-prod` (`docs/adr/0003-data-pipeline-and-dbt-live-in-sprungjob.md`, plan in `docs/sources/jobsuche.md`). Before any work on data ingestion, Google Cloud, GCS buckets, BigQuery, or credentials, still read the integration repo's `README.md`, `PROJECT-INFO.md`, `CONTEXT.md`, `docs/adr/` and `agentic-workflow/tasks/lessons.md`, because the patterns and the GCP setup come from there.

- GCP project: `dbt-bigquery-core`. Local CLI auth: the user's ADC login (`gcloud auth application-default login`). CI auth: Workload Identity Federation with `dlt-ir-pipeline@dbt-bigquery-core.iam.gserviceaccount.com`.

### dbt best practices

Work in the dbt project (`transformations/`) follows the dbt Labs best-practice guides for dbt v2:
<https://docs.getdbt.com/best-practices?version=2>. Read the relevant guide before adding or changing
models, tests, macros or materializations:

- Structure (staging → intermediate → marts, `stg_<source>__<entity>` naming, `_<dir>__models.yml`):
  <https://docs.getdbt.com/best-practices/how-we-structure/1-guide-overview?version=2>
- Style (SQL, YAML, Jinja, model naming): <https://docs.getdbt.com/best-practices/how-we-style/0-how-we-style-our-dbt-projects?version=2>
- Materializations and incremental models: <https://docs.getdbt.com/best-practices/materializations/1-guide-overview?version=2>
- Custom generic tests: <https://docs.getdbt.com/best-practices/writing-custom-generic-tests?version=2>
- Jinja: <https://docs.getdbt.com/best-practices/dont-nest-your-curlies?version=2>
- Idempotence: <https://docs.getdbt.com/best-practices/idempotence?version=2>
- Static analysis (the project runs `static_analysis: strict`): <https://docs.getdbt.com/best-practices/optimize-static-analysis-for-development-and-deployment?version=2>

Where an ADR in `docs/adr/` or `transformations/README.md` decides otherwise, the project decision wins;
say so in the PR instead of silently following either.

### GCP changes

Change GCP through Terraform in `infra/`: branch → edit `*.tf` → PR → `terraform plan` → apply. Use `gcloud`, `bq` and `gsutil` for reads only.

- Every new resource goes into `infra/`. If something had to be done by hand (owner break-glass), add an `import` block in the same change, so `terraform plan` reports no changes again.
- IAM goes only through `*_iam_member`. The project is shared with the dlt pipelines.
- `.pi/extensions/gcp-terraform-guard/` makes this session read-only. GCP calls run as `agent-reader` (impersonation), so writes fail with 403, REST calls included. The extension also blocks write commands (`gcloud … create`, `bq mk`, `terraform apply`, …) up front. Only the owner can allow one command at a time; it then runs with the owner's login. A block or a 403 means: write Terraform instead.
- Local `terraform plan` needs `-lock=false`, because the state is read-only for `agent-reader`.
- `billing.tf` and `infra/billing-killswitch/` control the armed billing kill switch. Get the owner's review before any apply that touches them.
