select
    station_id, code_postal, departement, type_zone, adresse, ville,
    latitude, longitude, automate_24h, services, derniere_maj, active
from {{ ref('stg_stations') }}
