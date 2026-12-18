#!/usr/bin/env bash
# Local prototype (#144): one-off export of career-changer Jobs with tags from BigQuery
# into web/data/jobs-web.json. Temporary — replaced by the dbt model export_jobs_web.
# Read-only query on jobs_current (~100 MB scanned, inside the free tier).
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data
bq query --use_legacy_sql=false --format=json --max_rows=200000 --quiet '
select
  job_id,
  title,
  employer_name,
  main_occupation,
  city,
  postal_code,
  region,
  cast(first_published_on as string) as first_published_on,
  salary_unit,
  salary_type,
  salary_from,
  salary_to,
  salary_fixed,
  array_concat(
    if(is_full_time, ["vollzeit"], []),
    if(is_full_time = false, ["teilzeit"], []),
    if(contract_type = "UNBEFRISTET", ["unbefristet"], []),
    if(contract_type = "BEFRISTET", ["befristet"], []),
    if(is_minijob, ["minijob"], []),
    if(is_home_office, ["homeoffice"], []),
    if(salary_unit in ("STUNDENLOHN", "JAHRESGEHALT"), ["gehalt"], [])
  ) as tags
from `dbt-bigquery-core.sprungjob.jobs_current`
where is_career_changer_friendly
  and date(last_seen_at) >= date_sub(current_date(), interval 8 day)
' > data/jobs-web.json
echo "wrote data/jobs-web.json ($(du -h data/jobs-web.json | cut -f1))"
