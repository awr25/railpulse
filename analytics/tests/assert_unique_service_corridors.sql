select
    rid,
    corridor_code,
    count(*) as record_count

from {{ ref('bridge_service_corridors') }}

group by
    rid,
    corridor_code

having count(*) > 1