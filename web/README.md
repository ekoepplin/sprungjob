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

The same job also writes the skill directory, `skill_web_export`, to
`gs://sprungjob-web/skills-web.json.gz` (#184): one row per Skill with its German labels and implied
Skills, for matching CV and Job phrases in the browser (#73). The app does not read it yet. Showing it
requires the ESCO attribution: "This service uses the ESCO classification of the European Commission."

## Analytics report

`scripts/analytics-report.mjs` prints a short Web Analytics report, formatted for a phone
(lines ≤ 32 characters, no tables). Read-only, production only, via `vercel metrics`; needs the
Vercel CLI logged in (`vercel whoami`) and the project link in `web/.vercel/`.

```bash
npm run analytics            # report as text
npm run analytics -- --json  # raw numbers
npm run test:analytics       # node:test, no network
```

Sections:

- **Monat bis heute** vs. the same length of the previous month: visitors (unique `visitorId`),
  page views, share of mobile visitors.
- **7 Tage** vs. the 7 days before.
- **Weg durch die Seite** (30 days): visitors on `/` → `/jobs` → `/cv`, each step as a share of the one before.
- **Herkunft** (30 days): page views by referrer; `Direkt` = none; under 3 views are left out.
- **⚠️ spike**: a UTC day with ≥ 30 views and ≥ 15 views per visitor, usually our own testing.
  Own visits cannot be filtered out: Vercel's `visitorId` is an anonymous daily hash.

Limits: the Hobby plan only returns the last 31 days. A period that starts earlier shows `n/a`, so
the month comparison is only available on the 1st of a month whose previous month has 30 days. Day boundaries are
Europe/Berlin for the periods, UTC for the spike days (the API buckets in UTC).

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.
