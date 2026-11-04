-- Gold : un prix par station, carburant et jour (le dernier releve de la journee).
with classe as (
    select *,
        row_number() over (partition by station_id, carburant_id, jour order by maj desc) as rn
    from {{ ref('stg_prix') }}
)

select
    {{ dbt_utils_free_surrogate_key(['station_id', 'carburant_id', 'jour']) }} as prix_jour_id,
    station_id,
    carburant_id,
    carburant,
    jour,
    prix,
    maj as derniere_maj
from classe
where rn = 1
