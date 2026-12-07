select
    corridor_code,
    corridor_name,
    origin_crs,
    destination_crs

from {{ ref('corridor_reference') }}