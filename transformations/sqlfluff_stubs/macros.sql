{# Jinja stubs for sqlfluff linting (issue #69, templater = jinja, no dbt).
   Loaded via [sqlfluff:templater:jinja] load_macros_from_path. Every macro the
   models call returns plausible BigQuery-flavoured SQL so the parser succeeds.
   Keep in sync with transformations/macros/portable.sql and gcs_secret.sql. #}

{# var: returns a plausible number (dbt's values are ints; sqlfluff's builtin would
   render "item" and break `interval {{ var(...) }} day`, and the models also do
   arithmetic on it, so return() delivers a real int, not a string). Overrides the
   sqlfluff builtin. #}
{% macro var(name, default="") %}
{#- A list default is looped over by models that generate columns from it (fill_rate_columns,
    #124): an int there renders no columns and leaves the SQL unparsable, so hand back the list
    -- with one plausible entry per position. -#}
{#- job_skills (#184) generates its phrase columns from these: a 0 would render none. -#}
{%- if name == 'skill_match_max_words' -%}
{{ return(5) }}
{%- elif name == 'skill_wish_markers' -%}
{{ return(['vorteil']) }}
{%- elif default is sequence and default is not string -%}
{{ return(['fill_rate_column']) }}
{%- else -%}
{{ return(default if default else 0) }}
{%- endif -%}
{%- endmacro %}

{% macro json_str(col, path) %}json_value({{ col }}, '{{ path }}'){% endmacro %}
{% macro local_ts(expr, tz) %}timestamp(safe_cast({{ expr }} as datetime), '{{ tz }}'){% endmacro %}
{% macro ts(expr) %}timestamp({{ expr }}){% endmacro %}
{% macro count_if(cond) %}countif({{ cond }}){% endmacro %}
{% macro any_value(col) %}any_value({{ col }}){% endmacro %}
{% macro iff(cond, then, other) %}if({{ cond }}, {{ then }}, {{ other }}){% endmacro %}
{% macro date_range(start, end) %}unnest(generate_date_array({{ start }}, {{ end }}, interval 1 day)){% endmacro %}
{% macro json_array(col, path) %}unnest(json_query_array({{ col }}, '{{ path }}')){% endmacro %}
{% macro json_array_with_offset(col, path, item, n) %}unnest(json_query_array({{ col }}, '{{ path }}')) as {{ item }} with offset as {{ n }}{% endmacro %}
{% macro json_array_item(col, path, item, n) %}{{ item }}{% endmacro %}
{% macro today() %}current_timestamp(){% endmacro %}
{% macro date_sub_days(date, days) %}date_sub(cast('{{ date }}' as date), interval {{ days | int }} day){% endmacro %}
{% macro ts_sub_days(ts, days) %}timestamp_sub({{ ts }}, interval {{ days | int }} day){% endmacro %}
{% macro payload_columns(payload_col, model) %}json_value({{ payload_col }}, '$.titel') as title{% endmacro %}
{% macro payload_column_names(model, prefix='') %}{{ prefix }}title{% endmacro %}
{% macro json_fragment(col, path) %}json_query({{ col }}, '{{ path }}'){% endmacro %}

{# staging pre_hook: a no-op in the lint context (the real one is DuckDB-only SQL). #}
{% macro gcs_pre_hook() %}{% endmacro %}

{# A config mistake a model raises on: a no-op in the lint context, where there is no project. #}
{% macro raise_compiler_error(msg) %}{% endmacro %}

{# dbt env_var: not a sqlfluff builtin, only reached via real macros; kept for parity. #}
{% macro env_var(name, default="") %}'{{ name }}'{% endmacro %}
{% macro bool_or(cond) %}logical_or({{ cond }}){% endmacro %}

{# Array helpers from macros/array_macro.sql (#144). The list argument is a list of SQL
   expressions; the stubs render them as a BigQuery array / joined string. #}
{% macro array_of(x) %}array_construct({{ x | join(', ') }}){% endmacro %}
{% macro array_join(arr, sep) %}array_to_string({{ arr }}, '{{ sep }}'){% endmacro %}
{% macro tag_join(arr) %}array_to_string({{ arr }}, ','){% endmacro %}
{% macro pipe_split_rows(col, alias) %}unnest(split({{ col }}, '|')) as {{ alias }}{% endmacro %}
{% macro pipe_agg(col) %}string_agg({{ col }}, '|' order by {{ col }}){% endmacro %}

{# text.sql (#184) #}
{% macro normalize_text(expr) %}trim(regexp_replace(lower({{ expr }}), r'[^\p{L}\p{N}+#]+', ' ')){% endmacro %}
{% macro word_rows(col, item, n) %}unnest(split({{ col }}, ' ')) as {{ item }} with offset as {{ n }}{% endmacro %}
{% macro word_item(col, item, n) %}{{ item }}{% endmacro %}
{% macro word_count(col) %}array_length(split({{ col }}, ' ')){% endmacro %}
{% macro list_rows(exprs, item, n) %}unnest([{{ exprs | join(', ') }}]) as {{ item }} with offset as {{ n }}{% endmacro %}
{% macro list_item(exprs, item, n) %}{{ item }}{% endmacro %}

{# careers staging (#215), stand-ins for macros/careers.sql #}
{% macro careers_envelope() %}p.source_id as job_id, p.source_id, p.company as source_company, p.ats, p.native_id, p.run_id, p.fetched_at, p.dt as fetched_date, p.payload_hash, p._dlt_load_id as load_id{% endmacro %}
{% macro regex_group(expr, pattern) %}regexp_extract({{ expr }}, r'x')
{%- endmacro %}
{% macro html_to_text(expr) %}nullif(trim({{ expr }}), ''){% endmacro %}
{% macro careers_country_code(expr) %}upper(trim({{ expr }})){% endmacro %}
{% macro iso_date(expr) %}safe_cast(substr({{ expr }}, 1, 10) as date){% endmacro %}
{% macro month_day_year(expr) %}safe.parse_date('%b %d, %Y', {{ expr }}){% endmacro %}
{% macro day_month_year(expr) %}safe.parse_date('%d.%m.%Y', {{ expr }}){% endmacro %}
{% macro json_texts(col, paths) %}concat(json_value({{ col }}, '$.a'), ' ', json_value({{ col }}, '$.b')){% endmacro %}
{% macro json_first(col, paths) %}coalesce(json_value({{ col }}, '$.a'), json_value({{ col }}, '$.b')){% endmacro %}

{# Job card skills (#73), stand-ins for macros/job_card_skills.sql #}
{% macro job_card_skill_rules() %}{{ return([{'label': 'Deutsch', 'pattern': 'deutsch'}]) }}{% endmacro %}
{% macro job_card_rule_attr(n, attr, default) %}case {{ n }} when 0 then 'x' else {{ default }} end{% endmacro %}
{% macro job_text_section(line) %}case when {{ line }} = 'x' then 'task' end{% endmacro %}
{% macro job_text_ignored_line(line) %}({{ line }} = 'x'){% endmacro %}
{% macro job_text_is_plus(clause) %}({{ clause }} = 'x'){% endmacro %}
{% macro job_text_is_background(clause) %}({{ clause }} = 'x'){% endmacro %}
{% macro job_text_clause_breaks(line) %}{{ line }}{% endmacro %}
{% macro fold_text(expr) %}lower({{ expr }}){% endmacro %}
{% macro re_match(expr, p) %}regexp_contains({{ expr }}, r'x'){% endmacro %}
{% macro re_replace(expr, p, to) %}regexp_replace({{ expr }}, r'x', r'y'){% endmacro %}
{% macro line_rows(col, item, n) %}unnest(split({{ col }}, chr(10))) as {{ item }} with offset as {{ n }}{% endmacro %}
{% macro line_item(col, item, n) %}{{ item }}{% endmacro %}
{% macro newline() %}chr(10){% endmacro %}
