with endpoint_counts as (

    select
        b.rid,
        b.corridor_code,

        count(*) filter (
            where upper(s.station_code) = c.origin_crs
        ) as origin_calls,

        count(*) filter (
            where upper(s.station_code) = c.destination_crs
        ) as destination_calls,

        min(s.sequence) filter (
            where upper(s.station_code) = c.origin_crs
        ) as origin_sequence,

        min(s.sequence) filter (
            where upper(s.station_code) = c.destination_crs
        ) as destination_sequence

    from {{ ref('bridge_service_corridors') }} b

    join {{ ref('dim_corridors') }} c
        on b.corridor_code = c.corridor_code

    left join {{ ref('fct_station_calls') }} s
        on b.rid = s.rid

    group by
        b.rid,
        b.corridor_code

)

select *
from endpoint_counts

where origin_calls <> 1
   or destination_calls <> 1
   or origin_sequence >= destination_sequence