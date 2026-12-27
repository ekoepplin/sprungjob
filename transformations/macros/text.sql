{# Text helpers for lexical skill matching (#184, #73). Job texts and skill labels are normalised
   the same way, so a phrase and a label match as token sequences: lower case, every run of
   characters that is not a letter, digit, `+` or `#` becomes one space (C++, C# survive; hyphens,
   slashes and Markdown split words: "CNC-Drehen" -> "cnc drehen"). #}
{% macro normalize_text(expr) %}
{{ return(adapter.dispatch('normalize_text')(expr)) }}
{% endmacro %}
{% macro default__normalize_text(expr) %}trim(regexp_replace(lower({{ expr }}), r'[^\p{L}\p{N}+#]+', ' ')){% endmacro %}
{% macro duckdb__normalize_text(expr) %}trim(regexp_replace(lower({{ expr }}), '[^\p{L}\p{N}+#]+', ' ', 'g')){% endmacro %}

{# One row per space-separated word of a normalised text, numbered from 0 on both targets, in FROM
   after a comma. Same shape as json_array_with_offset (#83): BigQuery unnest ... with offset; DuckDB a
   row per index, the word read with word_item. Callers read the word through word_item only. #}
{% macro word_rows(col, item, n) %}
{{ return(adapter.dispatch('word_rows')(col, item, n)) }}
{% endmacro %}
{% macro default__word_rows(col, item, n) %}unnest(split({{ col }}, ' ')) as {{ item }} with offset as {{ n }}{% endmacro %}
{% macro duckdb__word_rows(col, item, n) %}generate_series(0, cast(array_length(string_split({{ col }}, ' ')) as bigint) - 1) as {{ item }}_unnested({{ n }}){% endmacro %}

{% macro word_item(col, item, n) %}
{{ return(adapter.dispatch('word_item')(col, item, n)) }}
{% endmacro %}
{% macro default__word_item(col, item, n) %}{{ item }}{% endmacro %}
{% macro duckdb__word_item(col, item, n) %}(string_split({{ col }}, ' ')[{{ n }} + 1]){% endmacro %}

{# Number of words of a normalised text. #}
{% macro word_count(col) %}
{{ return(adapter.dispatch('word_count')(col)) }}
{% endmacro %}
{% macro default__word_count(col) %}array_length(split({{ col }}, ' ')){% endmacro %}
{% macro duckdb__word_count(col) %}cast(array_length(string_split({{ col }}, ' ')) as bigint){% endmacro %}

{# One row per element of a list of expressions, numbered from 0, in FROM after a comma; the element
   is read with list_item. job_skills explodes the phrases of 1..n words this way: a CASE over a
   cross-joined length table made BigQuery join without a hash key (48k CPU seconds, quota error),
   and a union of n selects scans the texts n times. #}
{% macro list_rows(exprs, item, n) %}
{{ return(adapter.dispatch('list_rows')(exprs, item, n)) }}
{% endmacro %}
{% macro default__list_rows(exprs, item, n) %}unnest([{{ exprs | join(', ') }}]) as {{ item }} with offset as {{ n }}{% endmacro %}
{% macro duckdb__list_rows(exprs, item, n) %}generate_series(0, {{ exprs | length - 1 }}) as {{ item }}_unnested({{ n }}){% endmacro %}

{% macro list_item(exprs, item, n) %}
{{ return(adapter.dispatch('list_item')(exprs, item, n)) }}
{% endmacro %}
{% macro default__list_item(exprs, item, n) %}{{ item }}{% endmacro %}
{% macro duckdb__list_item(exprs, item, n) %}(list_value({{ exprs | join(', ') }})[{{ n }} + 1]){% endmacro %}
