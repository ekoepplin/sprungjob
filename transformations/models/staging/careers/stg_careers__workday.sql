{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- Workday CXS detail answers (Airbus, Heidelberg Materials, Postbank, Openbank). hiringOrganization.name carries
-- a cost-centre prefix ("3763 Tesat-Spacecom GmbH & Co. KG"), which is cut off.
-- Same columns as every stg_careers__<ats> model (#215); the payload itself stays in the raw layer.
with source as (
    select * from {{ source('careers_raw', 'postings') }} where ats = 'workday'
)

select
    {{ careers_envelope() }},
    {{ json_str('p.payload', '$.jobPostingInfo.title') }}                      as title,
    coalesce(trim({{ regex_group(json_str('p.payload', '$.hiringOrganization.name'), '^[0-9]*\\s*(.+)$') }}),
             p.company)                                as employer_name,
    {{ json_first('p.payload', ['$.jobPostingInfo.jobRequisitionLocation.descriptor', '$.jobPostingInfo.location']) }} as city,
    cast(null as {{ dbt.type_string() }})              as postal_code,
    {{ json_first('p.payload', ['$.jobPostingInfo.jobRequisitionLocation.country.alpha2Code',
                                '$.jobPostingInfo.country.descriptor']) }} as country_raw,
    {{ careers_country_code(json_first('p.payload', ['$.jobPostingInfo.jobRequisitionLocation.country.alpha2Code',
                                                     '$.jobPostingInfo.country.descriptor'])) }} as country_code,
    {{ iso_date(json_str('p.payload', '$.jobPostingInfo.startDate')) }}       as posted_on,
    {{ json_str('p.payload', '$.jobPostingInfo.externalUrl') }}                as url,
    {{ html_to_text(json_str('p.payload', '$.jobPostingInfo.jobDescription')) }} as description_text
from source p
