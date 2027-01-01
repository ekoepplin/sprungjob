{# Helpers for the careers staging models (#215): one stg_careers__<ats> model per ATS adapter, all with
   the same columns (careers_posting_columns). Dialect differences go through portable.sql. #}

{# First capture group of a regex, NULL when it does not match. BigQuery: regexp_extract returns the group;
   DuckDB: regexp_extract(x, re, 1) returns '' on no match, hence nullif. #}
{% macro regex_group(expr, pattern) %}
{{ return(adapter.dispatch('regex_group')(expr, pattern)) }}
{% endmacro %}
{% macro default__regex_group(expr, pattern) %}regexp_extract({{ expr }}, r'{{ pattern }}'){% endmacro %}
{% macro duckdb__regex_group(expr, pattern) %}nullif(regexp_extract({{ expr }}, '{{ pattern }}', 1), ''){% endmacro %}

{# Every match of a regex replaced, case-insensitive and across lines. #}
{% macro regex_replace_all(expr, pattern, replacement) %}
{{ return(adapter.dispatch('regex_replace_all')(expr, pattern, replacement)) }}
{% endmacro %}
{% macro default__regex_replace_all(expr, pattern, replacement) %}regexp_replace({{ expr }}, r'(?is){{ pattern }}', '{{ replacement }}'){% endmacro %}
{% macro duckdb__regex_replace_all(expr, pattern, replacement) %}regexp_replace({{ expr }}, '{{ pattern }}', '{{ replacement }}', 'gis'){% endmacro %}

{# HTML (escaped or not) as plain text, for the lexical skill stage (normalize_text) and display snippets.
   Some feeds escape their HTML once or twice (RSS CDATA with &lt;p&gt;, Greenhouse `content`, &amp;nbsp;):
   &amp; and the markup entities are decoded first, then style/script blocks and tags dropped, then the
   entities seen in the prod snapshot of 2026-12-27 decoded; any other entity (emoji &#x1f680; and the like)
   becomes a space. Whitespace collapsed. Apostrophe-like entities (`none` in the list) become a plain ' via apostrophe(). #}
{% macro html_to_text(expr) %}
{%- set markup = [('&amp;', '&'), ('&amp;', '&'), ('&lt;', '<'), ('&gt;', '>'), ('&quot;', '"')] -%}
{%- set entities = [('&nbsp;', ' '), ('&#xa0;', ' '), ('&#160;', ' '), ('&shy;', ''), ('&auml;', 'ä'), ('&ouml;', 'ö'),
                    ('&uuml;', 'ü'), ('&Auml;', 'Ä'), ('&Ouml;', 'Ö'), ('&Uuml;', 'Ü'), ('&szlig;', 'ß'), ('&eacute;', 'é'),
                    ('&#64;', '@'), ('&#43;', '+'), ('&sect;', '§'), ('&euro;', '€'), ('&ndash;', '–'), ('&mdash;', '—'),
                    ('&hellip;', '…'), ('&#x2026;', '…'), ('&bull;', '•'), ('&apos;', none), ('&#39;', none), ('&rsquo;', none),
                    ('&lsquo;', none), ('&acute;', none), ('&ldquo;', '"'), ('&rdquo;', '"'), ('&bdquo;', '"'), ('&#34;', '"')] -%}
{%- set s = namespace(v=expr) -%}
{%- for old, new in markup %}{% set s.v = "replace(" ~ s.v ~ ", '" ~ old ~ "', '" ~ new ~ "')" %}{% endfor -%}
{%- set s.v = regex_replace_all(s.v, '<(style|script)[^>]*>.*?</(style|script)>', ' ') -%}
{%- set s.v = regex_replace_all(s.v, '<[^>]+>', ' ') -%}
{%- for old, new in entities %}{% set s.v = "replace(" ~ s.v ~ ", '" ~ old ~ "', " ~ (apostrophe() if new is none else "'" ~ new ~ "'") ~ ")" %}{% endfor -%}
{%- set s.v = regex_replace_all(s.v, '&#?[a-z0-9]+;', ' ') -%}
nullif(trim({{ regex_replace_all(s.v, '\\s+', ' ') }}), '')
{%- endmacro %}

{# ISO-8601 date or timestamp string ('2026-12-14', '2026-12-14T11:07:00-05:00') -> date of its first 10 chars. #}
{% macro iso_date(expr) %}{{ dbt.safe_cast("substr(" ~ expr ~ ", 1, 10)", api.Column.translate_type('date')) }}{% endmacro %}

{# Country as ISO 3166-1 alpha-2 where it can be told: a two-letter code as is (upper case), the German
   and English names of Germany as DE. Other country names stay NULL in country_code (the raw value is kept
   in country_raw); the product only needs to know "Germany or not" (#159 DE filter). #}
{% macro careers_country_code(expr) %}
case
    when upper(trim({{ expr }})) in ('DE', 'DEU', 'DEUTSCHLAND', 'GERMANY') then 'DE'
    when length(trim({{ expr }})) = 2 then upper(trim({{ expr }}))
end
{%- endmacro %}

{# The envelope every stg_careers__<ats> model starts with; `p` is the source alias. #}
{% macro careers_envelope() %}
    concat('careers:', p.source_id, ':', p.native_id)  as job_id,
    p.source_id,
    p.company                                          as source_company,
    p.ats,
    p.native_id,
    p.run_id,
    p.fetched_at,
    p.dt                                               as fetched_date,
    p.payload_hash,
    p._dlt_load_id                                     as load_id
{%- endmacro %}

{# "Dec 5, 2026" (abbreviated English month, day, year) -> date, NULL when it does not parse. #}
{% macro month_day_year(expr) %}
{{ return(adapter.dispatch('month_day_year')(expr)) }}
{% endmacro %}
{% macro default__month_day_year(expr) %}safe.parse_date('%b %d, %Y', {{ expr }}){% endmacro %}
{% macro duckdb__month_day_year(expr) %}cast(try_strptime({{ expr }}, '%b %d, %Y') as date){% endmacro %}

{# "19.10.2026" (German day.month.year, e.g. the DZ Bank `publiziert`) -> date, NULL when it does not parse. #}
{% macro day_month_year(expr) %}
{{ return(adapter.dispatch('day_month_year')(expr)) }}
{% endmacro %}
{% macro default__day_month_year(expr) %}safe.parse_date('%d.%m.%Y', {{ expr }}){% endmacro %}
{% macro duckdb__day_month_year(expr) %}cast(try_strptime({{ expr }}, '%d.%m.%Y') as date){% endmacro %}

{# A one-character string literal holding an apostrophe: BigQuery escapes with a backslash ('' would start a
   triple-quoted string), DuckDB doubles it. #}
{% macro apostrophe() %}{{ return(adapter.dispatch('apostrophe')()) }}{% endmacro %}
{% macro default__apostrophe() %}'\''{% endmacro %}
{% macro duckdb__apostrophe() %}''''{% endmacro %}

{# Several JSON string fields of `col` joined with spaces (missing ones as ''), e.g. the text sections of a job ad. #}
{% macro json_texts(col, paths) %}
concat({% for path in paths %}coalesce({{ json_str(col, path) }}, ''){% if not loop.last %}, ' ', {% endif %}{% endfor %})
{%- endmacro %}

{# The first of several JSON string paths that is set. #}
{% macro json_first(col, paths) %}
coalesce({% for path in paths %}{{ json_str(col, path) }}{% if not loop.last %}, {% endif %}{% endfor %})
{%- endmacro %}
