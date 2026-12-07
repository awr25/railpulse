select
    rid,
    sequence,
    count(*) as record_count

from {{ ref('fct_station_calls') }}

group by
    rid,
    sequence

having count(*) > 1