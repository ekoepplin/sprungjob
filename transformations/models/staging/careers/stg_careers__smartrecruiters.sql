{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- SmartRecruiters postings (SAP). The text is the four job-ad sections in order.
-- Same columns as every stg_careers__<ats> model (#215); the payload itself stays in the raw layer.
with source as (
    select * from {{ source('careers_raw', 'postings') }} where ats = 'smartrecruiters'
)

select
    {{ careers_envelope() }},
    {{ json_str('p.payload', '$.name') }}                                      as title,
    coalesce({{ json_str('p.payload', '$.company.name') }}, p.company)         as employer_name,
    {{ json_str('p.payload', '$.location.city') }}                             as city,
    {{ json_str('p.payload', '$.location.postalCode') }}                       as postal_code,
    {{ json_str('p.payload', '$.location.country') }}                          as country_raw,
    {{ careers_country_code(json_str('p.payload', '$.location.country')) }}  as country_code,
    {{ iso_date(json_str('p.payload', '$.releasedDate')) }}                   as posted_on,
    {{ json_str('p.payload', '$.postingUrl') }}                                as url,
    {{ html_to_text(json_texts('p.payload', ['$.jobAd.sections.companyDescription.text', '$.jobAd.sections.jobDescription.text',
                                             '$.jobAd.sections.qualifications.text',
                                             '$.jobAd.sections.additionalInformation.text'])) }} as description_text
from source p
