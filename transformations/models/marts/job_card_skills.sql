{#- Same incremental pattern as job_skills: the MERGE source holds only (job, text version) pairs the
    table does not have yet, so it never matches and the target filter keeps the scan small (#198). -#}
{%- set run_date = modules.datetime.datetime.now(modules.datetime.timezone.utc).strftime('%Y-%m-%d') %}
{{
  config(
    materialized = 'table' if target.type == 'duckdb' else 'incremental',
    incremental_strategy = 'merge',
    unique_key = ['job_id', 'payload_hash', 'label'],
    incremental_predicates = [
      'DBT_INTERNAL_DEST.fetched_date >= ' ~ date_sub_days("'" ~ run_date ~ "'", var('lookback_days'))
    ],
    partition_by = {'field': 'fetched_date', 'data_type': 'date'},
    cluster_by = ['job_id'],
    on_schema_change = 'fail'
  )
}}

-- What a Job card shows from the Job text (#73): one row per Job text version x label, from the rules
-- in macros/job_card_skills.sql (`voraussetzung` or `koennen`, in everyday words).
--
-- Only the title and the sections on tasks and profile count: a skill word in the company text, the
-- benefits or the contact part says nothing about the work. Sections are read off the headings; a text
-- without such headings counts as a whole, minus the sections that are clearly something else.
-- is_plus: every clause naming it says so ("von Vorteil", "kein Muss").
--
-- Each CTE is read once: BigQuery does not materialise CTEs, a second reference would scan the texts again.

{%- set rules = job_card_skill_rules() %}
{%- set hits = [] %}
{%- for r in rules %}
  {%- set text = re_replace('clause', r['exclude'], ' ') if r.get('exclude') else 'clause' %}
  {%- set hit = re_match(text, r['pattern']) | trim %}
  {%- if r['drawer'] == 'koennen' %}{% set hit = '(' ~ hit ~ ' and not is_background)' %}{% endif %}
  {%- if r.get('title') %}{% set hit = '(' ~ hit ~ ' or (is_title and ' ~ (re_match('clause', r['title']) | trim) ~ '))' %}{% endif %}
  {%- do hits.append(hit) %}
{%- endfor %}

with details as (
    select
        job_id,
        payload_hash,
        fetched_at,
        fetched_date,
        coalesce(title, '') as title,
        description,
        row_number() over (partition by job_id, payload_hash order by fetched_at) as fetch_no
    from {{ ref('stg_jobsuche__job_details') }}
    where status = 'ok'
      and description is not null
    {% if is_incremental() %}
      and fetched_date >= {{ date_sub_days(today(), var('lookback_days')) }}
      and concat(job_id, '|', payload_hash) not in (
          select distinct concat(job_id, '|', payload_hash) from {{ this }}
      )
    {% endif %}
),

-- Line 0 is the title without its brackets ("(m/w/d)", "(Friseurbedarf)"). Some employers send bullets without line breaks: break before each bullet and
-- around a heading that stands directly in front of one.
texts as (
    select
        job_id,
        payload_hash,
        fetched_at,
        fetched_date,
        {{ re_replace('title', '\\([^)]*\\)|\\s+', ' ') }} || {{ newline() }}
        || {{ re_replace(
                re_replace(
                    re_replace('description', '&(nbsp|#160|amp);', ' '),
                    '([.!?✓\\s])([A-ZÄÖÜ][^.:!?✓\\n]{3,60}[:?.]{1,3})\\s*✓', '\\1\\n\\2\\n✓'
                ),
                '([^\\n])([✓✔•●▪])', '\\1\\n\\2'
           ) }} as txt
    from details
    where fetch_no = 1
),

lines as (
    select
        t.job_id,
        t.payload_hash,
        t.fetched_at,
        t.fetched_date,
        line_no,
        {{ fold_text(line_item('t.txt', 'line', 'line_no')) }} as line,
        trim({{ re_replace(line_item('t.txt', 'line', 'line_no'), '[*_#>]+', '') }}) as bare,
        {{ re_match(line_item('t.txt', 'line', 'line_no'), '^\\s*(#|\\*\\*)') }} as is_marked
    from texts as t, {{ line_rows('t.txt', 'line', 'line_no') }}
),

-- A heading is a short line that is marked up, ends like one, is all capitals or has at most six words.
headings as (
    select
        *,
        line_no > 0
        and length(bare) between 3 and 70
        and not {{ re_match('bare', '^[-•·✓✔➤►]\\s*\\S') }}
        and not {{ re_match('bare', '[^.]\\.$') }}
        and not {{ re_match('bare', '(\\S+\\s+){10}\\S') }}
        and (
            is_marked
            or {{ re_match('bare', '(:|\\?|!|…|\\.\\.\\.)$') }}
            or (bare = upper(bare) and length(bare) > 5)
            or not {{ re_match('bare', '(\\S+\\s+){6}\\S') }}
        ) as is_heading
    from lines
),

marked as (
    select
        *,
        case
            when not is_heading then null
            else {{ job_text_section('line') }}
        end as starts_section
    from headings
),

sectioned as (
    select
        *,
        last_value(starts_section ignore nulls) over (
            partition by job_id, payload_hash order by line_no
            rows between unbounded preceding and current row
        )                                           as section,
        max(case when starts_section in ('task', 'profile') then 1 else 0 end) over (
            partition by job_id, payload_hash
        )                                           as has_job_sections
    from marked
),

-- Dropped as a whole: headings, lines that offer something (the employer pays or teaches it) and
-- contact lines ("telefonisch erreichbar" is not a skill).
clauses_raw as (
    select
        job_id,
        payload_hash,
        fetched_at,
        fetched_date,
        line_no = 0                                 as is_title,
        {{ job_text_clause_breaks('line') }}        as txt
    from sectioned
    where (
        line_no = 0
        or section in ('task', 'profile')
        or (section is null and has_job_sections = 0)
      )
      and not (starts_section is not null and not {{ re_match('bare', '(\\S+\\s+){6}\\S') }})
      and (line_no = 0 or not {{ job_text_ignored_line('line') }})
),

split_clauses as (
    select
        c.job_id,
        c.payload_hash,
        c.fetched_at,
        c.fetched_date,
        c.is_title,
        {{ line_item('c.txt', 'part', 'part_no') }} as clause
    from clauses_raw as c, {{ line_rows('c.txt', 'part', 'part_no') }}
),

clauses as (
    select
        *,
        not is_title and {{ job_text_is_background('clause') }} as is_background
    from split_clauses
),

hits as (
    select
        c.job_id,
        c.payload_hash,
        c.fetched_at,
        c.fetched_date,
        rule_no,
        {{ list_item(hits, 'is_hit', 'rule_no') }}  as is_hit,
        {{ job_text_is_plus('clause') }}         as is_plus
    from clauses as c, {{ list_rows(hits, 'is_hit', 'rule_no') }}
    where length(clause) > 1
),

per_rule as (
    select
        job_id,
        payload_hash,
        rule_no,
        min(fetched_at)                             as fetched_at,
        min(fetched_date)                           as fetched_date,
        min(case when is_plus then 1 else 0 end)    as is_plus,
        count(*)                                    as mention_count
    from hits
    where is_hit
    group by job_id, payload_hash, rule_no
),

labelled as (
    select
        *,
        {{ job_card_rule_attr('rule_no', 'label', "''") }}          as label,
        {{ job_card_rule_attr('rule_no', 'drawer', "''") }}         as drawer,
        {{ job_card_rule_attr('rule_no', 'family', 'null') }}       as family,
        {{ job_card_rule_attr('rule_no', 'family_rank', '0') }}     as family_rank
    from per_rule
),

ranked as (
    select
        *,
        min(is_plus) over (
            partition by job_id, payload_hash, family order by family_rank desc
            rows between unbounded preceding and 1 preceding
        )                                           as higher_is_plus
    from labelled
)

select
    job_id,
    payload_hash,
    label,
    drawer,
    is_plus = 1                                     as is_plus,
    mention_count,
    rule_no                                         as display_order,
    'card-v2'                                       as rules_version,
    fetched_at,
    fetched_date,
    {{ dbt.current_timestamp() }}                   as extracted_at
from ranked
where family is null
   or higher_is_plus is null
   or (family_rank > 0 and higher_is_plus > is_plus)
