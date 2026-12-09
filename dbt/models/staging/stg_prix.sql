-- Silver : prix types, bornes de plausibilite, doublons entre extractions supprimes.
with bornes as (
    select * from {{ ref('bornes_carburant') }}
),

prix as (
    select
        station_id,
        cast(carburant_id as integer) as carburant_id,
        prix,
        maj,
        cast(maj as date) as jour,
        feed,
        extraction_date
    from {{ source('bronze', 'prix') }}
    where prix is not null and maj is not null and carburant_id is not null
      -- dates aberrantes : relevés jamais mis à jour (2009...) ou dans le futur
      and maj >= date '{{ var("date_debut") }}'
      and maj < extraction_date + interval 2 day
),

filtre as (
    select p.*, b.carburant
    from prix p
    join bornes b using (carburant_id)
    where p.prix between b.prix_min and b.prix_max
),

dedoublonne as (
    select *,
        row_number() over (
            partition by station_id, carburant_id, maj
            order by extraction_date desc
        ) as rn
    from filtre
)

select station_id, carburant_id, carburant, prix, maj, jour, feed, extraction_date
from dedoublonne
where rn = 1
