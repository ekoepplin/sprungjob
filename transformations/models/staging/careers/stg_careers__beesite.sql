{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- Deutsche Bank job platform (Beesite search API). The list item has no text; the detail (jobhtml) is not
-- fetched yet, so description_text and url are NULL: PositionURI (/index.php?ac=jobad&id=…) answers 404 on
-- careers.db.com (checked 2026-12-27); the detail JSON (jobhtml/<PositionID>.json) has html and apply_uri.
-- Same columns as every stg_careers__<ats> model (#215); the payload itself stays in the raw layer.
with source as (
    select * from {{ source('careers_raw', 'postings') }} where ats = 'beesite'
)

select
    {{ careers_envelope() }},
    {{ json_str('p.payload', '$.PositionTitle') }}                             as title,
    p.company                                          as employer_name,
    {{ json_str('p.payload', '$.PositionLocation[0].CityName') }}              as city,
    cast(null as {{ dbt.type_string() }})                             as postal_code,
    {{ json_str('p.payload', '$.PositionLocation[0].CountryName') }}           as country_raw,
    {{ careers_country_code(json_str('p.payload', '$.PositionLocation[0].CountryName')) }} as country_code,
    {{ iso_date(json_str('p.payload', '$.PublicationStartDate')) }}           as posted_on,
    cast(null as {{ dbt.type_string() }})                             as url,
    cast(null as {{ dbt.type_string() }})                             as description_text
from source p
