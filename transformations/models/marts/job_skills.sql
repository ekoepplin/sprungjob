{#- One MERGE source = only (job, text version) pairs the table does not have yet, so the MERGE never
    matches and the target filter is safe; it keeps BigQuery from billing the whole target (#198).
    Same pattern as int_jobsuche__job_payloads. -#}
{%- set run_date = modules.datetime.datetime.now(modules.datetime.timezone.utc).strftime('%Y-%m-%d') %}
{%- set max_words = var('skill_match_max_words') | int %}
{{
  config(
    materialized = 'table' if target.type == 'duckdb' else 'incremental',
    incremental_strategy = 'merge',
    unique_key = ['job_id', 'payload_hash', 'concept_id'],
    incremental_predicates = [
      'DBT_INTERNAL_DEST.fetched_date >= ' ~ date_sub_days("'" ~ run_date ~ "'", var('lookback_days'))
    ],
    partition_by = {'field': 'fetched_date', 'data_type': 'date'},
    cluster_by = ['concept_id'],
    on_schema_change = 'fail'
  )
}}

-- The Skills a Job text asks for (#184, #73; schema in SKILLS.md "Metadata schema"): one row per
-- Job text version x Skill. This is the first, free extraction stage, provenance `lexical`: a label
-- of int_skills__match_labels that appears word for word in the normalised description. Where a
-- longer label covers a shorter one ("Führerschein Klasse B" over "Führerschein"), only the longer
-- counts. A mention near a wish marker ("von Vorteil", "idealerweise") is `wunsch`; a Skill is
-- `pflicht` when any of its mentions is. Inflected or paraphrased skills are not found here; that is
-- the LLM stage of #73, which adds rows with its own provenance.

with details as (
    select
        job_id,
        payload_hash,
        fetched_at,
        fetched_date,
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

texts as (
    select
        job_id,
        payload_hash,
        fetched_at,
        fetched_date,
        {{ normalize_text('description') }}  as txt
    from details
    where fetch_no = 1
),

words as (
    select
        t.job_id,
        t.payload_hash,
        t.fetched_at,
        t.fetched_date,
        w_no                                        as pos,
        {{ word_item('t.txt', 'w', 'w_no') }}       as word
    from texts as t, {{ word_rows('t.txt', 'w', 'w_no') }}
),

{# Each CTE below is read exactly once: BigQuery does not materialise CTEs, so every extra reference
    would scan the Job texts again (a self-join version billed 1.4 GiB for one day of details). #}
grams as (
    select
        job_id,
        payload_hash,
        fetched_at,
        fetched_date,
        pos,
        max(case when word in ('{{ var("skill_wish_markers") | join("', '") }}') then 1 else 0 end) over (
            partition by job_id, payload_hash order by pos
            rows between {{ var('skill_wish_window') | int }} preceding and {{ var('skill_wish_window') | int }} following
        )                                           as near_wish,
        word                                        as g1
        {%- for n in range(2, max_words + 1) %},
        word
        {%- for k in range(1, n) %}
            || ' ' || lead(word, {{ k }}) over w
        {%- endfor %}                               as g{{ n }}
        {%- endfor %}
    from words
    window w as (partition by job_id, payload_hash order by pos)
),

{% set ns = namespace(gram_cols=[]) %}{% for n in range(1, max_words + 1) %}{% set ns.gram_cols = ns.gram_cols + ['g.g' ~ n] %}{% endfor %}
phrases as (
    select
        g.job_id,
        g.payload_hash,
        g.fetched_at,
        g.fetched_date,
        g.pos,
        g.near_wish,
        k + 1                                       as word_count,
        {{ list_item(ns.gram_cols, 'phrase', 'k') }}   as phrase
    from grams as g, {{ list_rows(ns.gram_cols, 'phrase', 'k') }}
),

matches as (
    select
        p.job_id,
        p.payload_hash,
        p.fetched_at,
        p.fetched_date,
        p.pos,
        p.word_count,
        p.near_wish,
        p.phrase,
        l.concept_id
    from phrases as p
    inner join {{ ref('int_skills__match_labels') }} as l
        on p.word_count = l.word_count and p.phrase = l.label_norm
),

flagged as (
    -- covered = inside a longer match: one that starts earlier and reaches at least as far, or one
    -- that starts at the same word and is longer. Windows instead of a self-join (one scan).
    select
        *,
        max(pos + word_count) over (
            partition by job_id, payload_hash order by pos
            range between unbounded preceding and 1 preceding
        )                                           as reach_before,
        max(word_count) over (partition by job_id, payload_hash, pos) as longest_here
    from matches
),

per_skill as (
    select
        job_id,
        payload_hash,
        concept_id,
        min(fetched_at)                             as fetched_at,
        min(fetched_date)                           as fetched_date,
        min(phrase)                                 as source_phrase,
        count(*)                                    as mention_count,
        min(near_wish)                              as all_near_wish
    from flagged
    where word_count = longest_here
      and (reach_before is null or reach_before < pos + word_count)
    group by job_id, payload_hash, concept_id
)

select
    s.job_id,
    s.payload_hash,
    s.concept_id,
    'exact'                                         as match_type,
    case when s.all_near_wish = 1 then 'wunsch' else 'pflicht' end as requirement,
    d.skill_kind,
    s.source_phrase,
    s.mention_count,
    'lexical'                                       as provenance,
    'lexical-v1'                                    as model_version,
    cast(null as {{ dbt.type_float() }})            as confidence,
    s.fetched_at,
    s.fetched_date,
    {{ dbt.current_timestamp() }}                   as extracted_at
from per_skill as s
inner join {{ ref('skill_directory') }} as d on s.concept_id = d.concept_id
