select
    rid,
    corridor_code,

    scheduled_duration_min,
    actual_duration_min

from {{ ref('fct_corridor_journeys') }}

where scheduled_duration_min <= 0

   or actual_duration_min <= 0