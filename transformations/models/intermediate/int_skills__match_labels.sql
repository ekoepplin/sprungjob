-- The labels the lexical matcher looks for in Job texts (#184): skill_labels normalised with
-- normalize_text(), one row per (concept, normalised label). Dropped: labels longer than
-- var skill_match_max_words (the matcher builds phrases up to that length), single words shorter
-- than three characters (a lone "r" or "c" is markup, not a skill) and the sj_lexical_stoplist.

with labels as (
    select
        concept_id,
        label_de,
        {{ normalize_text('label_de') }}    as label_norm
    from {{ ref('skill_labels') }}
),

counted as (
    select
        concept_id,
        label_de,
        label_norm,
        {{ word_count('label_norm') }}      as word_count
    from labels
    where label_norm != ''
)

select
    c.concept_id,
    c.label_norm,
    min(c.label_de)                         as label_de,
    min(c.word_count)                       as word_count
from counted as c
left join {{ ref('sj_lexical_stoplist') }} as s on c.label_norm = s.label_norm
where s.label_norm is null
  and c.word_count <= {{ var('skill_match_max_words') }}
  and (c.word_count > 1 or length(c.label_norm) >= 3)
group by c.concept_id, c.label_norm
