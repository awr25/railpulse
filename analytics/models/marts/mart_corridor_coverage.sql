with daily as (

    select *
    from {{ ref('mart_corridor_daily') }}

),

date_bounds as (

    select

        min(service_date) as first_date,

        max(service_date) as last_date

    from daily

),

calendar as (

    select

        cast(d.calendar_date as date)
            as service_date

    from date_bounds b

    cross join lateral generate_series(

        b.first_date,

        b.last_date,

        interval '1 day'

    ) as d(calendar_date)

),

corridor_calendar as (

    select

        c.corridor_code,

        c.corridor_name,

        cal.service_date

    from {{ ref('dim_corridors') }} c

    cross join calendar cal

)

select

    cc.corridor_code,

    cc.corridor_name,

    cc.service_date,

    isodow(cc.service_date)
        as day_of_week,

    dayname(cc.service_date)
        as day_name,

    d.journey_count is not null
        as has_historical_data,

    coalesce(d.journey_count, 0)
        as journey_count,

    coalesce(d.observed_departure_count, 0)
        as observed_departure_count,

    coalesce(d.observed_arrival_count, 0)
        as observed_arrival_count,

    coalesce(d.valid_arrival_count, 0)
        as valid_arrival_count,

    coalesce(d.valid_duration_count, 0)
        as valid_duration_count,

    coalesce(d.missing_arrival_count, 0)
        as missing_arrival_count,

    d.valid_arrival_coverage_pct,

    d.valid_departure_coverage_pct,

    d.valid_duration_coverage_pct

from corridor_calendar cc

left join daily d

    on cc.corridor_code = d.corridor_code

    and cc.service_date = d.service_date