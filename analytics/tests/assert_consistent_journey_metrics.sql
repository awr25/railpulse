select
    rid,
    corridor_code,

    departure_delay_min,
    arrival_delay_min,

    scheduled_duration_min,
    actual_duration_min,

    excess_duration_min,
    delay_change_min

from {{ ref('fct_corridor_journeys') }}

where excess_duration_min is not null

    and (
        delay_change_min is null

        or abs(
            excess_duration_min
            - delay_change_min
        ) > 0.000001
    )