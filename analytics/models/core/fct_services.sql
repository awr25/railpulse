with station_calls as (

    select *
    from {{ ref('int_hsp_station_calls') }}

),

services as (

    select
        rid,

        min(service_date) as service_date,
        min(toc) as toc,

        count(*) as station_call_count,

        min(scheduled_departure)
            as first_scheduled_departure,

        max(scheduled_arrival)
            as last_scheduled_arrival,

        min(actual_departure)
            as first_observed_departure,

        max(actual_arrival)
            as last_observed_arrival,

        count(actual_arrival)
            as observed_arrival_count,

        count(actual_departure)
            as observed_departure_count

    from station_calls

    group by rid

)

select *
from services