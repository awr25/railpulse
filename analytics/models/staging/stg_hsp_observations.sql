with source_data as (

    select *
    from {{ source('hsp', 'observations') }}

),

standardised as (

    select
        cast(rid as varchar) as rid,
        cast(date as date) as service_date,
        cast(toc as varchar) as toc,
        cast(sequence as integer) as sequence,
        cast(location as varchar) as station_code,

        scheduled_arrival,
        scheduled_departure,
        actual_arrival,
        actual_departure,

        cast(late_canc_reason as varchar)
            as late_canc_reason,

        cast(arrival_delay_min as double)
            as arrival_delay_min,

        cast(departure_delay_min as double)
            as departure_delay_min,

        regexp_extract(
            filename,
            '([a-z]{3}_[a-z]{3})_',
            1
        ) as corridor_code,

        filename as source_file

    from source_data

)

select *
from standardised