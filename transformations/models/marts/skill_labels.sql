-- Every German label of every Skill in skill_directory (#184), one row per (concept, label): the
-- lookup a Job or CV phrase is matched against. One label can name several concepts; the matcher
-- decides between them, this table does not. label_source says who wrote the label: ESCO, or us
-- (sj: seeds and sj_esco_synonyms, our synonyms for ESCO skills).

with pinned_run as (
    select run_id from {{ ref('int_esco__pinned_run') }}
),

esco as (
    select
        l.esco_uri      as concept_id,
        l.label_de,
        l.label_type,
        'esco'          as concept_source,
        'esco'          as label_source
    from {{ ref('stg_esco__labels') }} as l
    inner join pinned_run as p on l.run_id = p.run_id
),

own_preferred as (
    select
        concept_id,
        trim(preferred_label_de)    as label_de,
        'preferred'                 as label_type
    from {{ ref('sj_skill_concepts') }}
),

own_alt as (
    select
        c.concept_id,
        trim(part)                  as label_de,
        'alt'                       as label_type
    from {{ ref('sj_skill_concepts') }} as c, {{ pipe_split_rows('c.alt_labels_de', 'part') }}
),

own as (
    -- an alt label equal to the preferred one is dropped; the preferred row wins
    select concept_id, label_de, label_type, 'sj' as concept_source, 'sj' as label_source from own_preferred
    union all
    select a.concept_id, a.label_de, a.label_type, 'sj' as concept_source, 'sj' as label_source
    from own_alt as a
    left join own_preferred as p
        on a.concept_id = p.concept_id and a.label_de = p.label_de
    where p.concept_id is null and a.label_de != ''
),

esco_synonyms as (
    -- our synonyms for ESCO skills; only for concepts in the directory, and not when ESCO has the label already
    select
        y.esco_uri                  as concept_id,
        trim(y.label_de)            as label_de,
        'alt'                       as label_type,
        'esco'                      as concept_source,
        'sj'                        as label_source
    from {{ ref('sj_esco_synonyms') }} as y
    inner join {{ ref('skill_directory') }} as d on y.esco_uri = d.concept_id
    left join esco as e on y.esco_uri = e.concept_id and trim(y.label_de) = e.label_de
    where e.concept_id is null
)

select * from esco
union all
select * from esco_synonyms
union all
select * from own
