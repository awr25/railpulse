with expected as (

    select
        corridor_code,
        count(*) as journey_count

    from {{ ref('fct_corridor_journeys') }}

    group by corridor_code

),

mart_counts as (

    select
        'performance' as mart_name,
        corridor_code,
        sum(journey_count) as journey_count

    from {{ ref('mart_corridor_performance') }}

    group by corridor_code

    union all

    select
        'daily',
        corridor_code,
        sum(journey_count)

    from {{ ref('mart_corridor_daily') }}

    group by corridor_code

    union all

    select
        'hourly',
        corridor_code,
        sum(journey_count)

    from {{ ref('mart_corridor_hourly') }}

    group by corridor_code

    union all

    select
        'coverage',
        corridor_code,
        sum(journey_count)

    from {{ ref('mart_corridor_coverage') }}

    group by corridor_code

),

mart_names as (

    select unnest([
        'performance',
        'daily',
        'hourly'
    ]) as mart_name

),

expected_coverage_counts as (

    select
        c.corridor_code,
        coalesce(e.journey_count, 0) as journey_count

    from {{ ref('dim_corridors') }} c

    left join expected e
        on c.corridor_code = e.corridor_code

    -- A coverage calendar only exists when there is
    -- at least one historical journey in the warehouse.
    where exists (
        select 1
        from expected
    )

),

expected_mart_counts as (

    select
        n.mart_name,
        e.corridor_code,
        e.journey_count

    from expected e

    cross join mart_names n

    union all

    select
        'coverage' as mart_name,
        corridor_code,
        journey_count

    from expected_coverage_counts

)

select
    coalesce(e.mart_name, m.mart_name)
        as mart_name,

    coalesce(e.corridor_code, m.corridor_code)
        as corridor_code,

    e.journey_count as expected_count,

    m.journey_count as actual_count

from expected_mart_counts e

full outer join mart_counts m
    on e.mart_name = m.mart_name
    and e.corridor_code = m.corridor_code

where e.journey_count is distinct from m.journey_count