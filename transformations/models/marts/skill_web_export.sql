-- The skill directory as the web app reads it (#184, for browser matching in #73): one row per Skill,
-- its German labels and the Skills it implies (sj_skill_implications, direct edges; the app computes
-- the closure). Small enough for one file (~14k rows); the app never queries BigQuery itself (#144).
-- job_count (#184) lets the app rank Skills and gaps by demand. Lists are `|`-joined and sorted, so the file is stable between builds that change nothing.

with directory as (
    select concept_id, preferred_label_de, concept_source, skill_kind
    from {{ ref('skill_directory') }}
),

labels as (
    -- every label except the preferred one, which has its own column
    select l.concept_id, {{ pipe_agg('l.label_de') }} as labels_de
    from {{ ref('skill_labels') }} as l
    inner join directory as d on l.concept_id = d.concept_id
    where l.label_de != d.preferred_label_de
    group by l.concept_id
),

occurrences as (
    select concept_id, job_count from {{ ref('skill_occurrences') }}
),

implications as (
    select concept_id, {{ pipe_agg('implies_concept_id') }} as implies_concept_ids
    from {{ ref('sj_skill_implications') }}
    group by concept_id
)

select
    d.concept_id,
    d.preferred_label_de,
    d.concept_source,
    d.skill_kind,
    -- empty, never NULL: the export must hold a string in every cell (as job_tags_web_export)
    coalesce(l.labels_de, '')               as labels_de,
    coalesce(i.implies_concept_ids, '')     as implies_concept_ids,
    -- listed Jobs asking for the Skill (skill_occurrences); 0 when none or not read yet
    coalesce(o.job_count, 0)                as job_count
from directory as d
left join labels as l on d.concept_id = l.concept_id
left join implications as i on d.concept_id = i.concept_id
left join occurrences as o on d.concept_id = o.concept_id
