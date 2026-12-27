{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- Sparkassen-Finanzgruppe job board (sparkasse.de API). The board only lists German jobs, so the country comes from
-- seed careers_source_defaults. `client.name` is the individual Sparkasse; contact data (names, e-mail) is not read.
-- The text is the content sections in board order (aboutUs, yourTasks, yourProfile, weOffer, moreInfo).
-- Same columns as every stg_careers__<ats> model (#215); the payload itself stays in the raw layer.
with source as (
    select * from {{ source('careers_raw', 'postings') }} where ats = 'sparkasse'
)

select
    {{ careers_envelope() }},
    {{ json_str('p.payload', '$.title') }}                                     as title,
    {{ json_str('p.payload', '$.client.name') }}                               as employer_name,
    {{ json_str('p.payload', '$.address.city') }}                              as city,
    {{ json_str('p.payload', '$.address.zipCode') }}                           as postal_code,
    cast(null as {{ dbt.type_string() }})                             as country_raw,
    cast(null as {{ dbt.type_string() }})                             as country_code,
    {{ iso_date(json_str('p.payload', '$.createdAt')) }}                      as posted_on,
    cast(null as {{ dbt.type_string() }})                             as url,
    {{ html_to_text(json_texts('p.payload', ['$.contentSections[0].content', '$.contentSections[1].content',
                                             '$.contentSections[2].content', '$.contentSections[3].content',
                                             '$.contentSections[4].content', '$.contentSections[5].content'])) }} as description_text
from source p
