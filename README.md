# Pompix : prix des carburants en France, pipeline ELT et tableau de bord

[![CI](https://github.com/abiibatouu/Pompix/actions/workflows/ci.yml/badge.svg)](https://github.com/abiibatouu/Pompix/actions/workflows/ci.yml)
[![Pipeline quotidien](https://github.com/abiibatouu/Pompix/actions/workflows/daily.yml/badge.svg)](https://github.com/abiibatouu/Pompix/actions/workflows/daily.yml)

**Démo en ligne : [pompix26.streamlit.app](https://pompix26.streamlit.app/)**, mise à jour automatiquement chaque matin.

Pipeline de données quotidien sur l'open data officiel des prix des carburants
(prix-carburants.gouv.fr, ~10 000 stations actives, licence Etalab 2.0) : ingestion en Parquet,
modélisation en étoile avec dbt sur DuckDB, tests de qualité, orchestration Airflow, et un
tableau de bord Streamlit publié en ligne.

Contexte : depuis la flambée des prix de mars 2026, le sujet est au cœur du débat public
(fiscalité, aides ciblées, plafonnements des distributeurs). Pompix permet de suivre
l'évolution réelle des prix, les écarts entre territoires et la part des taxes dans le prix à la pompe.

![Tableau de bord Pompix](docs/images/dashboard_accueil.png)

## Architecture

```
open data (zip XML, ~15 Mo)
      │  pipeline/fetch.py        téléchargement + rattrapage des jours manquants, archivage brut
      ▼
raw      data/raw/<flux>/AAAA-MM-JJ.xml
      │  pipeline/parse.py        XML -> Parquet (stations, prix, ruptures), lecture en streaming
      ▼
bronze   data/bronze/<table>/extraction_date=.../*.parquet
      │  dbt (DuckDB)             nettoyage, bornes de plausibilité, dédoublonnage
      ▼
silver   vues stg_prix, stg_stations
      │  dbt                      modèle en étoile + 27 tests de qualité + fraîcheur des sources
      ▼
gold     dim_station, dim_carburant, fct_prix_jour, agg_prix_departement_jour (Parquet)
      │  pipeline/export_app.py   couche de service : agrégats précalculés, ~2 Mo
      ▼
app      data/app/*.parquet  ->  Streamlit (app.py)
```

Orchestration :
- **en local** : DAG Airflow `pompix_daily` (fetch -> parse -> dbt seed / run / test -> export), le tout dans Docker Compose ;
- **en ligne** : workflow GitHub Actions `daily.yml`, chaque matin. Il rejoue tout le pipeline,
  et ne publie `data/app/` que si les tests dbt passent ; Streamlit Community Cloud redéploie sur ce commit ;
- **CI** : tests pytest à chaque push.

Choix principaux :
- **raw jamais modifié** : tout le reste se reconstruit à partir de lui ;
- **Parquet + DuckDB** : stockage en colonnes et moteur analytique embarqué, sans serveur ;
- **gold en Parquet** : le pipeline écrit, le dashboard lit, sans verrou sur la base ;
- **couche de service** : le dashboard en ligne (1 Go de RAM) ne charge jamais les 4,3 M de lignes.

## Résultats (année 2026, du 1er janvier au 8 décembre)

**Flambée du gazole** : de 1,64 €/L en janvier à un pic de 2,31 €/L en avril après le déclenchement du
conflit au Moyen-Orient, une accalmie en juin (1,90 €/L), puis un record à 2,39 €/L en septembre.

**Territoires** : sur l'année, la Loire-Atlantique et la Bretagne sont les moins chères (environ 3 c/L
sous la moyenne nationale), la Savoie, Paris et la Creuse les plus chères (jusqu'à +6 c/L).
Malgré une TVA réduite à 13 %, la Corse reste au-dessus de la moyenne sur l'année.

**Autoroute** : environ 13 c/L de plus qu'en dehors des autoroutes pour le gazole, soit 6,50 € par plein de 50 litres.

![Disparités régionales](docs/images/dashboard_territoires.png)

**Taxes** : l'accise étant fixe en euros par litre, la part des taxes dans le prix du gazole recule
quand le brut flambe, de 54 % en janvier à 47 % en décembre.

![Décomposition du prix](docs/images/dashboard_taxes.png)

**Lignage dbt** (`dbt docs serve`) :

![Graphe de lignage dbt](docs/images/lignage_dbt.png)

## Démarrage rapide

```bash
python -m venv .venv
# Windows : .venv\Scripts\activate   |   Linux/Mac : source .venv/bin/activate
pip install -r requirements.txt dbt-duckdb

pytest -q                                   # tests (sans réseau)
python -m pipeline.run_ingest --rattrapage  # flux du jour + historique manquant
cd dbt && dbt seed && dbt run && dbt test && cd ..
python -m pipeline.export_app               # couche de service data/app/
streamlit run app.py                        # dashboard
```

Ou tout d'un coup avec Docker : `docker compose up --build` (Airflow sur http://localhost:8080,
dashboard sur http://localhost:8501).

## Structure

```
pipeline/     ingestion (fetch, parse), export de la couche de service
dbt/          modèles silver / gold, seed des bornes, tests
airflow/      DAG quotidien et image Docker
src/          dashboard : requêtes, graphiques Plotly, composants, calcul des taxes
app.py        point d'entrée Streamlit
tests/        tests pytest (parsing, rattrapage, taxes)
.github/      CI et pipeline quotidien
```

## Source de données

- Page officielle : https://www.prix-carburants.gouv.fr/rubrique/opendata/
- Flux : `instantane` (état actuel), `jour` (mises à jour du jour, 30 jours d'historique),
  `annee` (stock complet de l'année en cours, et archives 2007 à 2025 via `annee/AAAA`).
- Format : zip contenant un XML `pdv_liste` (une balise `pdv` par station, balises `prix`
  et `rupture`). Les coordonnées sont à diviser par 100 000.
- Décomposition du prix : accise et TVA exactes (barème 2026) ; part de la distribution en hypothèse,
  d'après [Connaissance des Énergies / UFIP](https://www.connaissancedesenergies.org/fiche-pedagogique/structuration-des-prix-de-l-essence-et-du-gazole-france).

## Feuille de route

- [x] Étape 1 : ingestion raw -> bronze, tests unitaires, CI
- [x] Étape 2 : modèles dbt (silver, gold en étoile), 27 tests, fraîcheur des sources, documentation et lignage
- [x] Étape 3 : DAG Airflow quotidien, Docker Compose, rattrapage automatique des jours manquants
- [x] Étape 4 : dashboard Streamlit (flambée 2026, carte des départements, décomposition des taxes, explorateur de stations), couche de service `data/app/`
- [x] Étape 5 : mise en ligne sur Streamlit Community Cloud, pipeline quotidien dans GitHub Actions
- [ ] Pistes : comparaison au cours du Brent, enseignes des stations (jeu complémentaire data.gouv), ruptures de stock

## Auteure

Abibatou Ndiaye, M2 Sciences et Ingénierie des Données, Aix-Marseille Université ·
[portfolio](https://abiibatouu.github.io) · [GitHub](https://github.com/abiibatouu)
