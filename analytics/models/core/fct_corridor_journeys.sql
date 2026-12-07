with memberships as (

    select *
    from {{ ref('bridge_service_corridors') }}

),

corridors as (

    select *
    from {{ ref('dim_corridors') }}

),

services as (

    select *
    from {{ ref('fct_services') }}

),

station_calls as (

    select *
    from {{ ref('fct_station_calls') }}

),

endpoints as (

    select
        m.rid,
        m.corridor_code,

        c.corridor_name,
        c.origin_crs,
        c.destination_crs,

        s.service_date,
        s.toc,

        o.sequence as origin_sequence,
        d.sequence as destination_sequence,

        o.scheduled_departure,
        o.actual_departure,

        d.scheduled_arrival,
        d.actual_arrival,

        o.valid_departure_delay_min
            as departure_delay_min,

        d.valid_arrival_delay_min
            as arrival_delay_min,

        o.departure_observation_status,
        d.arrival_observation_status,

        o.is_valid_departure_delay,
        d.is_valid_arrival_delay,

        o.late_canc_reason
            as origin_reason_code,

        d.late_canc_reason
            as destination_reason_code

    from memberships m

    join corridors c
        on m.corridor_code = c.corridor_code

    join services s
        on m.rid = s.rid

    join station_calls o
        on m.rid = o.rid
        and upper(o.station_code) = c.origin_crs

    join station_calls d
        on m.rid = d.rid
        and upper(d.station_code) = c.destination_crs

),

calculated as (

    select
        *,

        {{ minutes_between(
            'scheduled_departure',
            'scheduled_arrival'
        ) }} as scheduled_duration_min,

        {{ minutes_between(
            'actual_departure',
            'actual_arrival'
        ) }} as calculated_actual_duration_min,

        actual_departure is not null
            as has_observed_departure,

        actual_arrival is not null
            as has_observed_arrival,

        (
            actual_departure is not null
            and actual_arrival is not null
        ) as has_complete_observation

    from endpoints

),

quality_flags as (

    select
        *,

        coalesce(
            scheduled_duration_min > 0,
            false
        ) as is_valid_scheduled_duration,

        (
            is_valid_departure_delay
            and is_valid_arrival_delay
            and coalesce(
                calculated_actual_duration_min > 0,
                false
            )
        ) as is_valid_actual_duration,

        case

            when has_observed_departure
                and has_observed_arrival
                then 'both_observed'

            when has_observed_departure
                then 'departure_only'

            when has_observed_arrival
                then 'arrival_only'

            else 'neither_observed'

        end as journey_observation_status

    from calculated

),

validated as (

    select
        *,

        case
            when is_valid_actual_duration
            then calculated_actual_duration_min
        end as actual_duration_min,

        case
            when is_valid_actual_duration
                and is_valid_scheduled_duration
            then
                calculated_actual_duration_min
                - scheduled_duration_min
        end as excess_duration_min,

        case
            when is_valid_departure_delay
                and is_valid_arrival_delay
            then
                arrival_delay_min
                - departure_delay_min
        end as delay_change_min

    from quality_flags

)

select *
from validated