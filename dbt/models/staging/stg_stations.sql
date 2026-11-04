-- Silver : une ligne par station (derniere extraction), departement, statut actif.
with derniere_version as (
    select *,
        row_number() over (partition by station_id order by extraction_date desc) as rn
    from {{ source('bronze', 'stations') }}
),

activite as (
    select station_id, max(maj) as derniere_maj
    from {{ ref('stg_prix') }}
    group by 1
)

select
    s.station_id,
    s.code_postal,
    -- 97x = DOM (3 chiffres), 20 = Corse (2A / 2B indistinguables par le CP seul)
    case when s.code_postal like '97%' then left(s.code_postal, 3) else left(s.code_postal, 2) end as departement,
    case s.type_zone when 'A' then 'autoroute' when 'R' then 'route' else 'inconnu' end as type_zone,
    s.adresse,
    s.ville,
    s.latitude,
    s.longitude,
    s.automate_24h,
    s.services,
    a.derniere_maj,
    coalesce(a.derniere_maj >= current_date - interval 30 day, false) as active
from derniere_version s
left join activite a using (station_id)
where s.rn = 1
