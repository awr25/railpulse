select
    rid,
    count(distinct service_date) as service_dates,
    count(distinct toc) as operators

from {{ ref('int_hsp_station_calls') }}

group by rid

having
    count(distinct service_date) <> 1
    or count(distinct toc) <> 1
    or count(toc) <> count(*)