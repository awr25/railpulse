with expected as (

    select
        rid,
        corridor_code

    from {{ ref('bridge_service_corridors') }}

),

actual as (

    select
        rid,
        corridor_code

    from {{ ref('fct_corridor_journeys') }}

)

select
    coalesce(e.rid, a.rid) as rid,

    coalesce(
        e.corridor_code,
        a.corridor_code
    ) as corridor_code,

    case
        when e.rid is null
            then 'unexpected_journey'

        when a.rid is null
            then 'missing_journey'
    end as error_type

from expected e

full outer join actual a
    on e.rid = a.rid
    and e.corridor_code = a.corridor_code

where e.rid is null
   or a.rid is null