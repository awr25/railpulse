with journeys as (

    select *
    from {{ ref('fct_corridor_journeys') }}

)

select

    corridor_code,

    service_date,

    isodow(service_date)
        as day_of_week,

    dayname(service_date)
        as day_name,

    {{ journey_performance_metrics() }}

from journeys

group by
    corridor_code,
    service_date