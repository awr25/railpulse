with observations as (

    select *
    from {{ ref('stg_hsp_observations') }}

),

deduplicated as (

    select distinct
        rid,
        service_date,
        toc,
        sequence,
        station_code,
        scheduled_arrival,
        scheduled_departure,
        actual_arrival,
        actual_departure,
        late_canc_reason,
        arrival_delay_min,
        departure_delay_min

    from observations

)

select *
from deduplicated