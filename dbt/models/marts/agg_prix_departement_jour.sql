-- Gold : agregat journalier par departement et carburant, lu directement par le dashboard.
select
    s.departement,
    f.carburant,
    f.jour,
    round(avg(f.prix), 3) as prix_moyen,
    round(min(f.prix), 3) as prix_min,
    round(max(f.prix), 3) as prix_max,
    round(median(f.prix), 3) as prix_median,
    count(*) as nb_stations
from {{ ref('fct_prix_jour') }} f
join {{ ref('dim_station') }} s using (station_id)
group by 1, 2, 3
