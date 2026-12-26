-- The skill directory (#184, ADR 0010 stages 1-3): one row per Skill concept. A Skill is always an
-- id, never free text (transformations/SKILLS.md): an ESCO skill URI of the pinned version, or an
-- own sj: id where ESCO has no concept. Labels to match Job and CV phrases against: skill_labels.

with pinned_run as (
    select run_id, esco_version from {{ ref('int_esco__pinned_run') }}
),

esco as (
    select
        s.esco_uri                                      as concept_id,
        s.preferred_label_de,
        'esco'                                          as concept_source,
        -- ESCO's transversal skills are the soft skills; everything else is trade/domain knowledge.
        case
            when s.esco_reuse_level = 'Querschnittsfähigkeiten und -kompetenzen' then 'ueberfachlich'
            else 'fachlich'
        end                                             as skill_kind,
        s.esco_skill_type,
        s.esco_reuse_level,
        s.description_de,
        s.broader_uris_json,
        p.esco_version
    from {{ ref('stg_esco__skills') }} as s
    inner join pinned_run as p on s.run_id = p.run_id
),

own as (
    select
        concept_id,
        preferred_label_de,
        'sj'                                            as concept_source,
        skill_kind,
        cast(null as string)                            as esco_skill_type,
        cast(null as string)                            as esco_reuse_level,
        source_note                                     as description_de,
        case
            when broader_esco_uri is null or broader_esco_uri = '' then '[]'
            else concat('["', broader_esco_uri, '"]')
        end                                             as broader_uris_json,
        cast(null as string)                            as esco_version
    from {{ ref('sj_skill_concepts') }}
)

select * from esco
union all
select * from own
