"""Étape 3 : exposer la couche bronze dans DuckDB (schéma `bronze`).

DuckDB lit directement les Parquet : on crée des vues `bronze.stations`, `bronze.prix`,
`bronze.ruptures` qui pointent sur data/bronze/<table>/**/*.parquet. Chaque nouvelle
extraction est donc visible sans recharger quoi que ce soit. dbt construira ensuite
les couches silver / gold par-dessus ces vues.

Usage :
    python -m pipeline.load            # (re)crée les vues
    python -m pipeline.load --summary  # affiche un résumé rapide des données
"""

from __future__ import annotations

import argparse
import logging

import duckdb

from .config import BRONZE_DIR, DUCKDB_PATH

log = logging.getLogger(__name__)

TABLES = ("stations", "prix", "ruptures")


def connect(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    DUCKDB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(DUCKDB_PATH), read_only=read_only)


def create_bronze_views(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("CREATE SCHEMA IF NOT EXISTS bronze")
    for table in TABLES:
        glob = (BRONZE_DIR / table / "**" / "*.parquet").as_posix()
        con.execute(
            f"CREATE OR REPLACE VIEW bronze.{table} AS "
            f"SELECT * FROM read_parquet('{glob}', union_by_name = true)"
        )
        log.info("Vue bronze.%s -> %s", table, glob)


def summary(con: duckdb.DuckDBPyConnection) -> None:
    print("\n== Extractions disponibles ==")
    print(
        con.sql(
            """
            SELECT feed, CAST(extraction_date AS DATE) AS extraction_date,
                   COUNT(*) AS nb_prix, COUNT(DISTINCT station_id) AS nb_stations
            FROM bronze.prix
            GROUP BY ALL ORDER BY extraction_date, feed
            """
        )
    )
    print("\n== Prix moyen par carburant (dernière extraction, dernier prix par station) ==")
    print(
        con.sql(
            """
            WITH last_extract AS (SELECT MAX(extraction_date) AS d FROM bronze.prix),
            dernier_prix AS (
                SELECT station_id, carburant, prix,
                       ROW_NUMBER() OVER (PARTITION BY station_id, carburant ORDER BY maj DESC) AS rn
                FROM bronze.prix, last_extract
                WHERE extraction_date = last_extract.d AND prix IS NOT NULL
            )
            SELECT carburant,
                   ROUND(AVG(prix), 3) AS prix_moyen,
                   ROUND(MIN(prix), 3) AS prix_min,
                   ROUND(MAX(prix), 3) AS prix_max,
                   COUNT(*) AS nb_stations
            FROM dernier_prix WHERE rn = 1
            GROUP BY carburant ORDER BY nb_stations DESC
            """
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--summary", action="store_true", help="afficher un résumé après création des vues")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with connect() as con:
        create_bronze_views(con)
        if args.summary:
            summary(con)


if __name__ == "__main__":
    main()
