select
    rid,
    corridor_code,
    count(*) as record_count

from {{ ref('fct_corridor_journeys') }}

group by
    rid,
    corridor_code

having count(*) > 1