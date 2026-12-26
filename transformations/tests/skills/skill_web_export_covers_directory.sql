{{ config(meta={
    'owner': '@ekoepplin',
    'description': 'skill_web_export does not hold every Skill of skill_directory once; browser matching (#73) would miss or double Skills.'
}) }}

with dir as (select count(*) as n from {{ ref('skill_directory') }}),
exp as (select count(*) as n, count(distinct concept_id) as n_distinct from {{ ref('skill_web_export') }})

select dir.n as directory_rows, exp.n as export_rows, exp.n_distinct
from dir cross join exp
where dir.n != exp.n or exp.n != exp.n_distinct
