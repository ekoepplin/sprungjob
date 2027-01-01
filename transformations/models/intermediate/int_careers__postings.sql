{#- Literal run date, not current_date(): a constant BigQuery can prune the external table's dt partitions on (#198). -#}
{%- set run_date = modules.datetime.datetime.now(modules.datetime.timezone.utc).strftime('%Y-%m-%d') %}
{{
  config(
    materialized = 'table' if target.type == 'duckdb' else 'incremental',
    incremental_strategy = 'merge',
    unique_key = 'job_id',
    cluster_by = ['source_id', 'job_id'],
    on_schema_change = 'fail'
  )
}}

-- Every careers posting ever seen, one row per posting (#215), with the fields of its latest sighting.
-- The JSON is parsed in the stg_careers__<ats> views over the last `careers_lookback_days` partitions (scan
-- cost: see the var in dbt_project.yml); the MERGE then rewrites only the postings seen in that window. first_seen_at survives the MERGE.
-- Whether a posting is still listed depends on its source's latest good snapshot, which changes without a
-- new row here: that is int_careers__listed_postings.

{%- set ats_models = ['sparkasse', 'beesite', 'jsonld', 'rss2', 'greenhouse', 'helaba', 'dzbank', 'workday',
                      'smartrecruiters', 'rss_j2w'] %}

with sightings as (
    {% for ats in ats_models %}
    select * from {{ ref('stg_careers__' ~ ats) }}
    {% if is_incremental() %}
    where fetched_date >= {{ date_sub_days("'" ~ run_date ~ "'", var('careers_lookback_days')) }}
    {% endif %}
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
),

latest as (
    select
        *,
        min(fetched_at) over (partition by job_id) as window_first_seen_at
    from sightings
    qualify row_number() over (partition by job_id order by fetched_at desc, payload_hash) = 1
)

select
    l.job_id,
    l.source_id,
    l.source_company,
    l.ats,
    l.native_id,
    l.title,
    l.employer_name,
    l.city,
    l.postal_code,
    l.country_raw,
    l.country_code,
    l.posted_on,
    l.url,
    l.description_text,
    l.payload_hash,
    {% if is_incremental() %}
    coalesce(least(t.first_seen_at, l.window_first_seen_at), l.window_first_seen_at) as first_seen_at,
    {% else %}
    l.window_first_seen_at as first_seen_at,
    {% endif %}
    l.fetched_at as last_seen_at,
    l.run_id     as last_seen_run_id
from latest l
{% if is_incremental() %}
left join {{ this }} t using (job_id)
{% endif %}
