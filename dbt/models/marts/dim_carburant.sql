select carburant_id, carburant, prix_min, prix_max
from {{ ref('bornes_carburant') }}
