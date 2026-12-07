with station_calls as (

    select *
    from {{ ref('int_hsp_station_calls') }}

),

calculated as (

    select
        *,

        {{ minutes_between(
            'scheduled_arrival',
            'actual_arrival'
        ) }} as calculated_arrival_delay_min,

        {{ minutes_between(
            'scheduled_departure',
            'actual_departure'
        ) }} as calculated_departure_delay_min

    from station_calls

),

quality_flags as (

    select
        *,

        scheduled_arrival is not null
            as has_scheduled_arrival,

        scheduled_departure is not null
            as has_scheduled_departure,

        actual_arrival is not null
            as has_actual_arrival,

        actual_departure is not null
            as has_actual_departure,

        {{ is_plausible_delay(
            'calculated_arrival_delay_min'
        ) }} as is_valid_arrival_delay,

        {{ is_plausible_delay(
            'calculated_departure_delay_min'
        ) }} as is_valid_departure_delay,

        (
            calculated_arrival_delay_min is not null
            and not {{ is_plausible_delay(
                'calculated_arrival_delay_min'
            ) }}
        ) as is_arrival_delay_suspect,

        (
            calculated_departure_delay_min is not null
            and not {{ is_plausible_delay(
                'calculated_departure_delay_min'
            ) }}
        ) as is_departure_delay_suspect

    from calculated

),

validated as (

    select
        *,

        case
            when is_valid_arrival_delay
            then calculated_arrival_delay_min
        end as valid_arrival_delay_min,

        case
            when is_valid_departure_delay
            then calculated_departure_delay_min
        end as valid_departure_delay_min,

        case
            when not has_scheduled_arrival
                then 'not_scheduled'

            when not has_actual_arrival
                then 'missing_observation'

            when is_arrival_delay_suspect
                then 'suspect_timestamp'

            else 'observed'
        end as arrival_observation_status,

        case
            when not has_scheduled_departure
                then 'not_scheduled'

            when not has_actual_departure
                then 'missing_observation'

            when is_departure_delay_suspect
                then 'suspect_timestamp'

            else 'observed'
        end as departure_observation_status

    from quality_flags

)

select *
from validated