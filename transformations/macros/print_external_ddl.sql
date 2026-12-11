{# Prints the DDL dbt_external_tables would run, without running it (for review and dry runs). #}
{% macro print_external_ddl() %}
  {% for node in graph.sources.values() if node.external %}
    {{ print('-- ' ~ node.name) }}
    {{ print(dbt_external_tables.create_external_table(node) ~ ';') }}
  {% endfor %}
{% endmacro %}
