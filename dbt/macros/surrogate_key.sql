{% macro dbt_utils_free_surrogate_key(cols) -%}
    md5(concat_ws('|', {{ cols | join(', ') }}))
{%- endmacro %}
