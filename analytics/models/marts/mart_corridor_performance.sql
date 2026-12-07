with journeys as (

    select *
    from {{ ref('fct_corridor_journeys') }}

)

select

    corridor_code,
    corridor_name,
    origin_crs,
    destination_crs,

    min(service_date) as first_service_date,

    max(service_date) as last_service_date,

    count(distinct service_date)
        as sampled_day_count,

    {{ journey_performance_metrics() }}

from journeys

group by
    corridor_code,
    corridor_name,
    origin_crs,
    destination_crs