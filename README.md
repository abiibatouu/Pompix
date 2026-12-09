# Pompix : prix des carburants en France, pipeline ELT et tableau de bord

Pipeline de données quotidien qui ingère l'open data officiel des prix des carburants
(prix-carburants.gouv.fr, ~10 000 stations, licence Etalab 2.0), le stocke en Parquet,
le modélise avec dbt dans DuckDB et l'expose dans un tableau de bord Streamlit.

Contexte : depuis la flambée des prix de mars 2026, le sujet est au cœur du débat public
(fiscalité, aides ciblées, plafonnements des distributeurs). Ce projet permet de suivre
l'évolution réelle des prix, les écarts entre enseignes et entre territoires, et la part
des taxes dans le prix à la pompe.

## Architecture

```
open data (zip XML)
      │  pipeline/fetch.py         ── téléchargement, archivage brut
      ▼
data/raw/<feed>/AAAA-MM-JJ.xml
      │  pipeline/parse.py         ── XML -> Parquet (stations, prix, ruptures)
      ▼
data/bronze/<table>/extraction_date=.../*.parquet
      │  pipeline/load.py          ── vues DuckDB `bronze.*`
      ▼
DuckDB (data/carburants.duckdb)
      │  dbt (étape 2)           ── silver (nettoyage) -> gold (modèle en étoile) + tests
      ▼
Streamlit (étape 4)             ── dashboard
Airflow (étape 3)               ── orchestration quotidienne, Docker Compose
GitHub Actions                     ── tests à chaque push
```

Couches :
- **raw** : le XML tel que publié, jamais modifié (rejouable).
- **bronze** : mêmes données en Parquet, typées, une partition par date d'extraction.
- **silver / gold** (dbt) : dédoublonnage, dernier prix par station et par jour,
  dimensions (station, carburant, département, enseigne), table de faits des prix.

## Démarrage rapide

```bash
python -m venv .venv
# Windows : .venv\Scripts\activate   |   Linux/Mac : source .venv/bin/activate
pip install -r requirements.txt

# Lancer les tests (sans réseau, sur un échantillon)
pytest -q

# Ingestion du flux du jour (télécharge ~1 Mo)
python -m pipeline.run_ingest

# Backfill : tout l'historique 2026 (télécharge ~15 Mo, mis à jour chaque matin à 5h)
python -m pipeline.run_ingest --feed annee

# Un jour précis parmi les 30 derniers
python -m pipeline.run_ingest --feed jour --date 20261101
```

Puis pour explorer :

```bash
python -c "import duckdb; con = duckdb.connect('data/carburants.duckdb'); print(con.sql('SELECT carburant, ROUND(AVG(prix),3) FROM bronze.prix GROUP BY 1'))"
```

ou avec l'interface DuckDB : `duckdb data/carburants.duckdb` puis `SELECT * FROM bronze.prix LIMIT 10;`

Dashboard : `streamlit run app.py` (lit la couche de service `data/app/`, régénérée par `python -m pipeline.export_app`).

## Premiers résultats (3 novembre 2026, données 2026 complètes)

4,6 millions de relevés de prix sur 14 878 stations, exploités pour analyser les tendances nationales et territoriales.

**Évolution du gazole en 2026** : +58 centimes entre février et avril avec la crise au
Moyen-Orient, une accalmie en juin, puis une remontée jusqu'à 2,34 €/L en octobre.

![Évolution mensuelle du prix du gazole en 2026](docs/images/evolution_gazole_2026.png)

**Écarts entre départements** (gazole, 30 derniers jours) : la Corse est la moins chère
(TVA réduite à 13 % sur les carburants), suivie de l'Île-de-France et de l'Ouest, denses en
grande distribution. L'Alsace, la Savoie et la Creuse sont en haut du classement.

![Prix moyen du gazole par département](docs/images/prix_par_departement.png)

**Stations les moins chères dans un département** : carte et classement des 20 stations
les moins chères, ici les Bouches-du-Rhône.

![Carte des stations les moins chères en gazole dans les Bouches-du-Rhône](docs/images/carte_stations_13.png)

Autre constat : l'autoroute coûte en moyenne 9 centimes de plus au litre que la route.

**Lignage dbt** (`dbt docs serve`) :

![Graphe de lignage dbt](docs/images/lignage_dbt.png)

## Source de données

- Page officielle : https://www.prix-carburants.gouv.fr/rubrique/opendata/
- Flux : `instantane` (état actuel), `jour` (mises à jour du jour, 30 jours d'historique),
  `annee` (stock complet de l'année en cours, et archives 2007 à 2025 via `annee/AAAA`).
- Format : zip contenant un XML `pdv_liste` (une balise `pdv` par station, balises `prix`
  et `rupture`). Les coordonnées sont à diviser par 100 000.

## Feuille de route

- [x] Étape 1 : ingestion raw -> bronze -> DuckDB, tests unitaires, CI
- [x] Étape 2 : modèles dbt (silver : staging, gold : dimensions, faits, agrégats), 27 tests, fraîcheur des sources, documentation et lignage
- [x] Étape 3 : DAG Airflow quotidien, Docker Compose, rattrapage automatique des jours manquants
- [x] Étape 4 : dashboard Streamlit (4 onglets : flambée 2026, carte des départements, décomposition des taxes, explorateur de stations), couche de service `data/app/`
- [ ] Étape 5 : mise en ligne sur Streamlit Community Cloud, mise à jour quotidienne automatique

## Pistes d'analyse

- Évolution des prix depuis mars 2026, comparée au cours du Brent
- Décomposition du prix : accise, TVA, part hors taxes
- Écart entre enseignes (grande distribution vs pétroliers, prix plafonnés)
- Écarts territoriaux : départements ruraux vs urbains, autoroute vs route, Corse
- Ruptures de stock par carburant et par zone
