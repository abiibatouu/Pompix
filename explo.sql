-- 1. Évolution mensuelle du gazole (moyenne de tous les relevés du mois)
SELECT date_trunc('month', maj) AS mois, ROUND(AVG(prix), 3) AS gazole
FROM bronze.prix WHERE carburant = 'Gazole' AND prix BETWEEN 1.4 AND 2.8
GROUP BY 1 ORDER BY 1;

-- 2. Les 10 stations les moins chères en gazole dans les Bouches-du-Rhône aujourd'hui
SELECT s.ville, s.adresse, p.prix, p.maj
FROM bronze.prix p JOIN bronze.stations s USING (station_id)
WHERE p.carburant = 'Gazole' AND s.code_postal LIKE '13%' AND p.maj >= '2026-11-01'
QUALIFY ROW_NUMBER() OVER (PARTITION BY station_id ORDER BY maj DESC) = 1
ORDER BY p.prix LIMIT 10;

-- 3. Autoroute vs route
SELECT s.type_zone, ROUND(AVG(p.prix), 3) AS gazole_moyen, COUNT(DISTINCT station_id) AS stations
FROM bronze.prix p JOIN bronze.stations s USING (station_id)
WHERE p.carburant = 'Gazole' AND p.maj >= '2026-10-01' AND p.prix BETWEEN 1.4 AND 2.8
GROUP BY 1;
