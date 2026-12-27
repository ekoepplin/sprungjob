{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- Greenhouse job boards (N26, Trade Republic). Boards are global: the country is the last part of the first
-- office's location ("Berlin, Berlin, Germany"). `content` is HTML escaped once.
-- Same columns as every stg_careers__<ats> model (#215); the payload itself stays in the raw layer.
with source as (
    select * from {{ source('careers_raw', 'postings') }} where ats = 'greenhouse'
)

select
    {{ careers_envelope() }},
    trim({{ json_str('p.payload', '$.title') }})                               as title,
    coalesce({{ json_str('p.payload', '$.company_name') }}, p.company)         as employer_name,
    coalesce({{ json_str('p.payload', '$.offices[0].name') }}, {{ json_str('p.payload', '$.location.name') }}) as city,
    cast(null as {{ dbt.type_string() }})                             as postal_code,
    trim({{ regex_group(json_str('p.payload', '$.offices[0].location'), '([^,]+)$') }}) as country_raw,
    {{ careers_country_code(regex_group(json_str('p.payload', '$.offices[0].location'), '([^,]+)$')) }} as country_code,
    {{ iso_date(json_str('p.payload', '$.first_published')) }}                as posted_on,
    {{ json_str('p.payload', '$.absolute_url') }}                              as url,
    {{ html_to_text(json_str('p.payload', '$.content')) }}                    as description_text
from source p
