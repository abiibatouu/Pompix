-- Gold : un prix par station, carburant et jour (le dernier releve de la journee).
-- Grain = (station_id, carburant_id, jour), garanti par un test d'unicite composite.
-- Pas de cle md5 : elle pesait 75 % du fichier pour rien.
with classe as (
    select *,
        row_number() over (partition by station_id, carburant_id, jour order by maj desc) as rn
    from {{ ref('stg_prix') }}
)

select
    station_id,
    carburant_id,
    carburant,
    jour,
    prix,
    maj as derniere_maj
from classe
where rn = 1
