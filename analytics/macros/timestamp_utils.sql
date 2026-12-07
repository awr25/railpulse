{% macro minutes_between(start_timestamp, end_timestamp) -%}

    (
        epoch(
            {{ end_timestamp }} - {{ start_timestamp }}
        ) / 60.0
    )

{%- endmacro %}


{% macro is_plausible_delay(delay_expression) -%}

    coalesce(
        (
            {{ delay_expression }}
            between
                {{ var('minimum_plausible_delay_min') }}
                and
                {{ var('maximum_plausible_delay_min') }}
        ),
        false
    )

{%- endmacro %}