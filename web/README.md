This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](https://nextjs.org/docs/app/api-reference/cli/create-next-app).

## Sprungjob web

Next.js app, deployed on Vercel (push to `master` deploys).

## Job search (#144)

`/jobs` searches our own export of career-changer Jobs in memory (`lib/jobs.ts`: tag filter chips
with counts, tag labels on cards, sort over all jobs) when it has a source:

- `JOBS_GCS_OBJECT=sprungjob-web/jobs-web.json.gz` (Vercel, Production only, set 2026-12-19): the private bucket,
  read through Vercel OIDC → GCP Workload Identity Federation (`infra/sprungjob_web.tf`, ADR 0008).
  Needs OIDC Federation enabled in the Vercel project, issuer mode **Team**. A changed variable only
  takes effect with a new build; `vercel redeploy` of the same commit is skipped by
  `scripts/vercel-ignore.sh` (no change since the previous deployment).
- `JOBS_DATA_FILE=<path>` (local): a JSON file.
- neither (previews): searches the Jobsuche API live (`lib/jobsuche.ts`). No tags.

Build the export locally with `web/scripts/export-jobs-local.sh` (read-only BigQuery query, needs
gcloud ADC), then run: `JOBS_DATA_FILE="$PWD/data/jobs-web.json" npm run dev`. `web/data/` is
gitignored.

Tag rules live in dbt (`transformations/models/intermediate/int_jobsuche__job_tags.sql`), and so
does the export model `job_tags_web_export`; the daily job `web-export` in `jobsuche.yml` writes it
to GCS. The local script still holds its own SQL copy.

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.
