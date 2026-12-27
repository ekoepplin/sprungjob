{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- jobs2web XML feed (adidas). The feed is global; `country` is an English country name. `date` looks like
-- "Fri, May 28, 2021 12:00 AM": the date part after the weekday is parsed.
-- Same columns as every stg_careers__<ats> model (#215); the payload itself stays in the raw layer.
with source as (
    select * from {{ source('careers_raw', 'postings') }} where ats = 'rss_j2w'
)

select
    {{ careers_envelope() }},
    {{ json_str('p.payload', '$.title') }}                                     as title,
    coalesce({{ json_str('p.payload', '$.company') }}, p.company)              as employer_name,
    {{ json_str('p.payload', '$.city') }}                                      as city,
    cast(null as {{ dbt.type_string() }})                             as postal_code,
    {{ json_str('p.payload', '$.country') }}                                   as country_raw,
    {{ careers_country_code(json_str('p.payload', '$.country')) }}           as country_code,
    {{ month_day_year(regex_group(json_str('p.payload', '$.date'), '^[A-Za-z]+, ([A-Za-z]+ [0-9]+, [0-9]{4})')) }} as posted_on,
    {{ json_str('p.payload', '$.url') }}                                       as url,
    {{ html_to_text(json_str('p.payload', '$.description')) }}                as description_text
from source p
