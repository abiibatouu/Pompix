"""Couche de service pour le dashboard : exports allégés de la couche gold.

Le dashboard en ligne (Streamlit Community Cloud, 1 Go de RAM) ne lit jamais les 4,3 millions
de lignes de fct_prix_jour. Ce script précalcule ce dont il a besoin, en quelques Mo :

    data/app/national_jour.parquet      moyenne / médiane / déciles par carburant et par jour
    data/app/departement_jour.parquet   agrégats départementaux (métropole et Corse)
    data/app/zone_jour.parquet          route vs autoroute, par carburant et par jour
    data/app/distribution_mois.parquet  dispersion des prix entre stations, par mois
    data/app/stations.parquet           dernier prix de chaque station active (10 derniers jours)
    data/app/meta.json                  fraîcheur, volumes, résultat des tests dbt

Lancé en fin de DAG Airflow, après dbt test : on ne publie que des données qui ont passé les tests.

Usage :
    python -m pipeline.export_app
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

import duckdb

from .config import DATA_DIR, ROOT

log = logging.getLogger(__name__)

GOLD_DIR = DATA_DIR / "gold"
APP_DIR = DATA_DIR / "app"

# Un jour n'est publié que s'il compte au moins cette part des relevés d'un jour habituel
# (le dernier jour est souvent partiel : le flux est téléchargé tôt le matin).
SEUIL_JOUR_COMPLET = 0.5
# Fenêtre pour « le dernier prix connu » d'une station dans l'explorateur
FENETRE_STATIONS_JOURS = 10

METROPOLE = "length(s.departement) = 2"   # exclut les DOM (971 à 976), aux prix réglementés


def _connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    for table in ("fct_prix_jour", "dim_station", "dim_carburant", "agg_prix_departement_jour"):
        path = (GOLD_DIR / f"{table}.parquet").as_posix()
        con.execute(f"CREATE VIEW {table} AS SELECT * FROM read_parquet('{path}')")
    return con


def _write(con: duckdb.DuckDBPyConnection, sql: str, name: str) -> int:
    target = (APP_DIR / f"{name}.parquet").as_posix()
    con.execute(f"COPY ({sql}) TO '{target}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    n = con.execute(f"SELECT COUNT(*) FROM read_parquet('{target}')").fetchone()[0]
    log.info("%-22s %8d lignes", name, n)
    return n


def export() -> dict:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    con = _connect()

    # Jours complets uniquement (par carburant)
    con.execute(f"""
        CREATE TEMP TABLE jours_complets AS
        WITH n AS (
            SELECT f.carburant, f.jour, COUNT(*) AS n
            FROM fct_prix_jour f JOIN dim_station s USING (station_id)
            WHERE {METROPOLE}
            GROUP BY 1, 2
        )
        SELECT carburant, jour FROM n
        WHERE n >= {SEUIL_JOUR_COMPLET} * (SELECT median(n2.n) FROM n n2 WHERE n2.carburant = n.carburant)
    """)

    _write(con, f"""
        SELECT f.carburant, f.jour,
               avg(f.prix)                  AS prix_moyen,
               median(f.prix)               AS prix_median,
               quantile_cont(f.prix, 0.10)  AS p10,
               quantile_cont(f.prix, 0.90)  AS p90,
               COUNT(*)                     AS nb_stations
        FROM fct_prix_jour f
        JOIN dim_station s USING (station_id)
        JOIN jours_complets j USING (carburant, jour)
        WHERE {METROPOLE}
        GROUP BY 1, 2 ORDER BY 1, 2
    """, "national_jour")

    _write(con, """
        SELECT a.departement, a.carburant, a.jour, a.prix_moyen, a.prix_min, a.prix_max,
               a.prix_median, a.nb_stations
        FROM agg_prix_departement_jour a
        JOIN jours_complets j USING (carburant, jour)
        WHERE length(a.departement) = 2
        ORDER BY 1, 2, 3
    """, "departement_jour")

    _write(con, f"""
        SELECT f.carburant, f.jour, s.type_zone,
               avg(f.prix) AS prix_moyen, COUNT(*) AS nb_stations
        FROM fct_prix_jour f
        JOIN dim_station s USING (station_id)
        JOIN jours_complets j USING (carburant, jour)
        WHERE {METROPOLE} AND s.type_zone IN ('route', 'autoroute')
        GROUP BY 1, 2, 3 ORDER BY 1, 2, 3
    """, "zone_jour")

    # Dispersion ENTRE stations : moyenne mensuelle de chaque station, puis quantiles
    _write(con, f"""
        WITH station_mois AS (
            SELECT f.carburant, date_trunc('month', f.jour)::DATE AS mois, f.station_id,
                   avg(f.prix) AS prix
            FROM fct_prix_jour f JOIN dim_station s USING (station_id)
            WHERE {METROPOLE}
            GROUP BY 1, 2, 3
        )
        SELECT carburant, mois,
               quantile_cont(prix, 0.05) AS p05,
               quantile_cont(prix, 0.25) AS q1,
               median(prix)              AS mediane,
               quantile_cont(prix, 0.75) AS q3,
               quantile_cont(prix, 0.95) AS p95,
               avg(prix)                 AS moyenne,
               COUNT(*)                  AS nb_stations
        FROM station_mois
        GROUP BY 1, 2 ORDER BY 1, 2
    """, "distribution_mois")

    _write(con, f"""
        WITH derniere AS (SELECT max(jour) AS d FROM fct_prix_jour),
        recents AS (
            SELECT f.*, row_number() OVER (PARTITION BY f.station_id, f.carburant ORDER BY f.jour DESC) AS rn
            FROM fct_prix_jour f, derniere
            WHERE f.jour > derniere.d - INTERVAL {FENETRE_STATIONS_JOURS} DAY
        )
        SELECT r.station_id, r.carburant, r.prix, r.jour,
               s.departement, s.code_postal, s.ville, s.adresse, s.type_zone,
               s.latitude, s.longitude, s.automate_24h
        FROM recents r JOIN dim_station s USING (station_id)
        WHERE r.rn = 1 AND s.active AND {METROPOLE} AND s.latitude IS NOT NULL
        ORDER BY r.carburant, r.prix
    """, "stations")

    tests = _resultats_tests()
    meta = {
        "genere_le": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "date_min": str(con.execute("SELECT min(jour) FROM read_parquet(?)", [(APP_DIR / "national_jour.parquet").as_posix()]).fetchone()[0]),
        "date_max": str(con.execute("SELECT max(jour) FROM read_parquet(?)", [(APP_DIR / "national_jour.parquet").as_posix()]).fetchone()[0]),
        "nb_releves": con.execute("SELECT COUNT(*) FROM fct_prix_jour").fetchone()[0],
        "nb_stations": con.execute("SELECT COUNT(*) FROM dim_station").fetchone()[0],
        "nb_stations_actives": con.execute("SELECT COUNT(*) FROM dim_station WHERE active").fetchone()[0],
        **tests,
    }
    (APP_DIR / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("meta.json : %s", meta)
    return meta


def _resultats_tests() -> dict:
    """Résultat du dernier `dbt test` (dbt/target/run_results.json), s'il existe."""
    chemin = ROOT / "dbt" / "target" / "run_results.json"
    if not chemin.exists():
        return {"tests_total": None, "tests_ok": None}
    res = json.loads(chemin.read_text(encoding="utf-8"))
    tests = [r for r in res.get("results", []) if r.get("unique_id", "").startswith("test.")]
    if not tests:
        return {"tests_total": None, "tests_ok": None}
    return {"tests_total": len(tests), "tests_ok": sum(r.get("status") == "pass" for r in tests)}


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    export()


if __name__ == "__main__":
    main()
