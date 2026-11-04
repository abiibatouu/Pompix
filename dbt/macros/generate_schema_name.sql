{# Par defaut dbt prefixe le schema par celui du profil (main_silver). On veut juste silver / gold. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name if custom_schema_name is not none else target.schema }}
{%- endmacro %}
