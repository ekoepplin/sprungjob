{# DuckDB targets only: one view per jobsuche_raw, esco_raw and careers_raw source in schema sprungjob_raw, over the raw files
   (gs://, or a local raw_root for the fixture, #95). The sources then render as plain relations,
   which static analysis (strict) can resolve: the prerequisite for column-level lineage.
   Run before compile/build: `dbt run-operation create_raw_views`. No-op on BigQuery (external tables). #}
{% macro create_raw_views() %}
{% if target.type == 'duckdb' %}
    {% set root = var('raw_root', 'gs://' ~ var('raw_bucket')) ~ '/' ~ var('raw_prefix') %}
    {% set schema = var('raw_dataset', 'sprungjob_raw') %}
    {% if root.startswith('gs://') %}
        {% do run_query(set_gcs_secret()) %}
    {% endif %}
    {% do run_query('create schema if not exists ' ~ schema) %}
    {% for table in ['jobs', 'fetches', 'runs', 'cells', 'job_details', 'detail_progress'] %}
        {% do run_query("create or replace view " ~ schema ~ "." ~ table ~ " as select * from read_parquet('"
            ~ root ~ "/" ~ table ~ "/dt=*/*.parquet', hive_partitioning = true, union_by_name = true)") %}
    {% endfor %}
    {% do run_query("create or replace view " ~ schema ~ ".dlt_loads as select * from read_json_auto('"
        ~ root ~ "/_dlt_loads/*.jsonl')") %}
    {# ESCO (#184): its own folder next to jobsuche_raw; views prefixed esco_, as the BigQuery external tables. #}
    {% set esco_root = var('raw_root', 'gs://' ~ var('raw_bucket')) ~ '/esco_raw' %}
    {% for table in ['skills', 'labels', 'concepts', 'runs'] %}
        {% do run_query("create or replace view " ~ schema ~ ".esco_" ~ table ~ " as select * from read_parquet('"
            ~ esco_root ~ "/" ~ table ~ "/dt=*/*.parquet', hive_partitioning = true, union_by_name = true)") %}
    {% endfor %}
    {# Careers (#215): its own folder next to jobsuche_raw; views prefixed careers_, as the BigQuery external tables. #}
    {% set careers_root = var('raw_root', 'gs://' ~ var('raw_bucket')) ~ '/careers_raw' %}
    {% for table in ['postings', 'source_runs', 'runs'] %}
        {% do run_query("create or replace view " ~ schema ~ ".careers_" ~ table ~ " as select * from read_parquet('"
            ~ careers_root ~ "/" ~ table ~ "/dt=*/*.parquet', hive_partitioning = true, union_by_name = true)") %}
    {% endfor %}
{% endif %}
{% endmacro %}
