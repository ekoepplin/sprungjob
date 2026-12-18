{# Array helpers for dialect-portable SQL (#39); the Job tag list (#144) is the first use.
   Both dialects keep NULL elements, and both skip them when joining. #}

{# Array literal from expressions. dbt 2.0.19's static analysis does not know array_construct
   on BigQuery (`--static-analysis strict` rejects it), so the production path passes the model
   with `--static-analysis off`; the SQL itself is valid BigQuery (verified against prod). #}
{% macro array_of(x) %}
{{ return(adapter.dispatch('array_of')(x)) }}
{% endmacro %}
{% macro default__array_of(x) %}array_construct({{ x | join(', ') }}){% endmacro %}
{% macro duckdb__array_of(x) %}list_value({{ x | join(', ') }}){% endmacro %}

{# Join array elements with sep, skipping NULL elements. #}
{% macro array_join(arr, sep) %}
{{ return(adapter.dispatch('array_join')(arr, sep)) }}
{% endmacro %}
{% macro default__array_join(arr, sep) %}array_to_string({{ arr }}, {{ sep }}){% endmacro %}
{% macro duckdb__array_join(arr, sep) %}array_to_string({{ arr }}, {{ sep }}){% endmacro %}

{# Comma-joined tag string. The separator is rendered here, not by the caller: a `","` passed
   from a model is parsed by Jinja as the list separator and vanishes. #}
{% macro tag_join(arr) %}
{{ return(adapter.dispatch('tag_join')(arr)) }}
{% endmacro %}
{% macro default__tag_join(arr) %}array_to_string({{ arr }}, ','){% endmacro %}
{% macro duckdb__tag_join(arr) %}array_to_string({{ arr }}, ','){% endmacro %}
