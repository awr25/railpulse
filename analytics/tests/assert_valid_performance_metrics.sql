with metrics as (

    select

        'performance' as mart_name,

        corridor_code,

        journey_count,

        valid_arrival_count,

        valid_departure_count,

        valid_duration_count,

        late_5min_count,

        late_10min_count,

        late_15min_count,

        late_30min_count,

        valid_arrival_coverage_pct,

        late_10min_pct

    from {{ ref('mart_corridor_performance') }}

    union all

    select

        'daily',

        corridor_code,

        journey_count,

        valid_arrival_count,

        valid_departure_count,

        valid_duration_count,

        late_5min_count,

        late_10min_count,

        late_15min_count,

        late_30min_count,

        valid_arrival_coverage_pct,

        late_10min_pct

    from {{ ref('mart_corridor_daily') }}

    union all

    select

        'hourly',

        corridor_code,

        journey_count,

        valid_arrival_count,

        valid_departure_count,

        valid_duration_count,

        late_5min_count,

        late_10min_count,

        late_15min_count,

        late_30min_count,

        valid_arrival_coverage_pct,

        late_10min_pct

    from {{ ref('mart_corridor_hourly') }}

)

select *

from metrics

where journey_count <= 0

    or valid_arrival_count > journey_count

    or valid_departure_count > journey_count

    or valid_duration_count > valid_arrival_count

    or valid_duration_count > valid_departure_count

    or late_5min_count > valid_arrival_count

    or late_10min_count > late_5min_count

    or late_15min_count > late_10min_count

    or late_30min_count > late_15min_count

    or late_30min_count < 0

    or valid_arrival_coverage_pct not between 0 and 100

    or late_10min_pct not between 0 and 100

    or (
        valid_arrival_count = 0
        and late_10min_pct is not null
    )

    or (
        valid_arrival_count > 0
        and late_10min_pct is null
    )