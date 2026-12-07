with journeys as (

    select

        *,

        hour(scheduled_departure)
            as departure_hour

    from {{ ref('fct_corridor_journeys') }}

)

select

    corridor_code,

    departure_hour,

    count(distinct service_date)
        as sampled_day_count,

    {{ journey_performance_metrics() }}

from journeys

group by
    corridor_code,
    departure_hour