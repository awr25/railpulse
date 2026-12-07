with upstream as (

    select count(*) as row_count
    from {{ ref('int_hsp_station_calls') }}

),

downstream as (

    select count(*) as row_count
    from {{ ref('fct_station_calls') }}

)

select
    upstream.row_count as upstream_count,
    downstream.row_count as downstream_count

from upstream
cross join downstream

where upstream.row_count <> downstream.row_count