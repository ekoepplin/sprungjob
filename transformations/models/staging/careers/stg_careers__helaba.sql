{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- Helaba career API (list only). German jobs only: the country comes from careers_source_defaults. The list has
-- no text; the detail page is not fetched.
-- Same columns as every stg_careers__<ats> model (#215); the payload itself stays in the raw layer.
with source as (
    select * from {{ source('careers_raw', 'postings') }} where ats = 'helaba'
)

select
    {{ careers_envelope() }},
    {{ json_str('p.payload', '$.title') }}                                     as title,
    p.company                                          as employer_name,
    {{ json_str('p.payload', '$.location') }}                                  as city,
    cast(null as {{ dbt.type_string() }})                             as postal_code,
    cast(null as {{ dbt.type_string() }})                             as country_raw,
    cast(null as {{ dbt.type_string() }})                             as country_code,
    {{ iso_date(json_str('p.payload', '$.datetime')) }}                       as posted_on,
    concat('https://www.helaba.com', {{ json_str('p.payload', '$.url') }})     as url,
    cast(null as {{ dbt.type_string() }})                             as description_text
from source p
