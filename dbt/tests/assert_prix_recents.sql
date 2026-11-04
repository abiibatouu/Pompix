-- Echoue si aucun prix n'a ete releve dans les 3 derniers jours (pipeline en panne ?).
select 1
where (select max(jour) from {{ ref('fct_prix_jour') }}) < current_date - interval 3 day
