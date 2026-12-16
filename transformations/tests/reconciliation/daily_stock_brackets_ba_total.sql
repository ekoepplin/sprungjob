-- Reconciliation (#66): on final days, BA's own total lies within our stock range
-- [listed_jobs_low, listed_jobs_high], give or take a tolerance for BA's intraday drift and the
-- ~0.001 % the partition plan can't reach (docs: jobsuche.md §11). Non-final days (first cycle,
-- last cycle + 1 day) are skipped: the range is incomplete there by design.
-- warn: BA's total is an outside figure; a miss needs a look, not a blocked build.
{% set tolerance = 0.01 %}
{{ config(severity='warn', meta={
    'owner': '@ekoepplin',
    'description': "BA's reported total lies outside our listed_jobs_low..high range by more than 1 % on a final day; the pipeline misses Jobs or the marts lose or invent them.",
}) }}

select run_date, ba_reported_total, listed_jobs_low, listed_jobs_high
from {{ ref('fct_daily_job_stock') }}
where is_final
  and (ba_reported_total < listed_jobs_low  * (1 - {{ tolerance }})
    or ba_reported_total > listed_jobs_high * (1 + {{ tolerance }}))
