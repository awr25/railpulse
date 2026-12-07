select
    rid,
    sequence,
    count(*) as record_count

from {{ ref('int_hsp_station_calls') }}

group by
    rid,
    sequence

having count(*) > 1