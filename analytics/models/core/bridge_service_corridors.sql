select distinct
    rid,
    corridor_code

from {{ ref('stg_hsp_observations') }}