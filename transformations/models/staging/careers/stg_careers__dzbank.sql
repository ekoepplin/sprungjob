{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- DZ Bank job-search API (ats = dzbank): one call carries every job, the payload includes the full HTML
-- description, so url (the SuccessFactors joblink) and description_text are populated without detail fetches.
-- `standort` is "City, DE" and `publiziert` is DD.MM.YYYY; the API lists German jobs only.
-- Same columns as every stg_careers__<ats> model (#215); the payload itself stays in the raw layer.
with source as (
    select * from {{ source('careers_raw', 'postings') }} where ats = 'dzbank'
)

select
    {{ careers_envelope() }},
    {{ json_str('p.payload', '$.stellenbezeichnung') }}                          as title,
    p.company                                          as employer_name,
    nullif(trim(split_part({{ json_str('p.payload', '$.standort') }}, ',', 1)), '') as city,
    cast(null as {{ dbt.type_string() }})                             as postal_code,
    nullif(trim(split_part({{ json_str('p.payload', '$.standort') }}, ',', 2)), '') as country_raw,
    {{ careers_country_code("nullif(trim(split_part(" ~ json_str('p.payload', '$.standort') ~ ", ',', 2)), '')") }}
                                                                     as country_code,
    {{ day_month_year(json_str('p.payload', '$.publiziert')) }}                 as posted_on,
    {{ json_str('p.payload', '$.joblink') }}                                     as url,
    {{ html_to_text(json_str('p.payload', '$.beschreibung')) }}                  as description_text
from source p
