{{ config(**{"pre-hook": gcs_pre_hook()}) }}
-- Detail pages with a schema.org JobPosting (Commerzbank, KfW, ING, HVB). jobLocation is a list or a single
-- object; the first location is read. HVB's JSON-LD has no jobLocation (country from careers_source_defaults).
-- Same columns as every stg_careers__<ats> model (#215); the payload itself stays in the raw layer.
with source as (
    select * from {{ source('careers_raw', 'postings') }} where ats = 'jsonld'
)

select
    {{ careers_envelope() }},
    {{ json_str('p.payload', '$.title') }}                                     as title,
    coalesce({{ json_str('p.payload', '$.hiringOrganization.name') }}, p.company)       as employer_name,
    {{ json_first('p.payload', ['$.jobLocation[0].address.addressLocality', '$.jobLocation.address.addressLocality']) }} as city,
    {{ json_first('p.payload', ['$.jobLocation[0].address.postalCode', '$.jobLocation.address.postalCode']) }} as postal_code,
    {{ json_first('p.payload', ['$.jobLocation[0].address.addressCountry', '$.jobLocation.address.addressCountry']) }} as country_raw,
    {{ careers_country_code(json_first('p.payload', ['$.jobLocation[0].address.addressCountry',
                                                     '$.jobLocation.address.addressCountry'])) }} as country_code,
    {{ iso_date(json_str('p.payload', '$.datePosted')) }}                     as posted_on,
    coalesce({{ json_str('p.payload', '$.url') }}, {{ json_str('p.payload', '$.source_url') }})        as url,
    {{ html_to_text(json_str('p.payload', '$.description')) }}                as description_text
from source p
