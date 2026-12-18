This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](https://nextjs.org/docs/app/api-reference/cli/create-next-app).

## Sprungjob web

Next.js app, deployed on Vercel (push to `master` deploys).

## Job search (#144)

`/jobs` has two modes, selected by `JOBS_DATA_FILE`:

- **unset (production):** searches the Jobsuche API live (`lib/jobsuche.ts`). No tags.
- **set to a JSON file:** searches our own export of career-changer Jobs in memory (`lib/jobs.ts`).
  Tag filter chips with counts, tag labels on cards, sort over all jobs.

Build the export locally with `web/scripts/export-jobs-local.sh` (read-only BigQuery query, needs
gcloud ADC), then run: `JOBS_DATA_FILE="$PWD/data/jobs-web.json" npm run dev`. `web/data/` is
gitignored. Production does not need the export.

Tag rules live in dbt now (`transformations/models/intermediate/int_jobsuche__job_tags.sql`), and
so does the export model `job_tags_web_export`. The local script still holds its own SQL copy until
the daily GCS export exists (step 2 of #144): Terraform bucket + a job in the jobsuche workflow that
writes the file, then the app reads it instead of the live API (ADR 0008, proposed).

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.
