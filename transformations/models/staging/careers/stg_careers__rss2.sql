{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- RSS 2.0 feeds with Google-Base fields (SAP SuccessFactors jobs2web: DKB, BayernLB, LBBW, NordLB, NRW.BANK,
-- VW group). g:location is "City, ST, CC[, postal code]"; the title repeats it in brackets, which is cut off.
-- No posting date in the feed. g:employer is the group ("Volkswagen AG"), so the source company is the employer.
-- Same columns as every stg_careers__<ats> model (#215); the payload itself stays in the raw layer.
with source as (
    select * from {{ source('careers_raw', 'postings') }} where ats = 'rss2'
)

select
    {{ careers_envelope() }},
    trim(coalesce({{ regex_group(json_str('p.payload', '$.title'), '^(.*?)\\s*\\([^()]*,[^()]*\\)\\s*$') }}, {{ json_str('p.payload', '$.title') }})) as title,
    p.company                                          as employer_name,
    trim({{ regex_group(json_str('p.payload', '$."g:location"'), '^([^,]+)') }}) as city,
    {{ regex_group(json_str('p.payload', '$."g:location"'), ',\\s*[A-Z]{2},\\s*([0-9][0-9-]*)\\s*$') }} as postal_code,
    {{ regex_group(json_str('p.payload', '$."g:location"'), ',\\s*([A-Z]{2})\\s*(?:,\\s*[0-9][0-9-]*)?\\s*$') }} as country_raw,
    {{ regex_group(json_str('p.payload', '$."g:location"'), ',\\s*([A-Z]{2})\\s*(?:,\\s*[0-9][0-9-]*)?\\s*$') }} as country_code,
    cast(null as date)                                 as posted_on,
    {{ json_str('p.payload', '$.link') }}                                      as url,
    {{ html_to_text(json_str('p.payload', '$.description')) }}                as description_text
from source p
