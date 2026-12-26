{{ config(meta={
    'owner': '@ekoepplin',
    'description': 'A review-list phrase is marked as decided, but it is not a label of its Skill in skill_labels: the decision was recorded, not applied to the seed.'
}) }}

-- A decided phrase of sj_skill_review_list (#184) must be a label of the Skill it names, case- and
-- whitespace-insensitive. Skills missing from skill_directory are left to the relationships test
-- (warn), because the fixture has no real ESCO URIs.

with decided as (
    select r.phrase_de, r.concept_id
    from {{ ref('sj_skill_review_list') }} as r
    inner join {{ ref('skill_directory') }} as d on r.concept_id = d.concept_id
    where r.status in ('esco_synonym', 'sj_alt', 'sj_concept')
),

labels as (
    select concept_id, lower(trim(label_de)) as label_key
    from {{ ref('skill_labels') }}
)

select d.phrase_de, d.concept_id
from decided as d
left join labels as l
    on d.concept_id = l.concept_id and lower(trim(d.phrase_de)) = l.label_key
where l.concept_id is null
