"""DAG quotidien Pompix : ingestion de l'open data -> dbt (silver / gold) -> tests.

dbt lit les Parquet bronze directement et écrit les tables gold en Parquet (data/gold/),
que le dashboard consomme sans ouvrir la base DuckDB : aucun verrou entre les deux.

Lancé chaque jour à 6h (heure de Paris), après la mise à jour du flux officiel (5h).
Chaque tâche est rejouable indépendamment depuis l'interface Airflow.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task

PROJET = "/opt/airflow/pompix"          # racine du repo montée dans le conteneur
DBT = f"cd {PROJET}/dbt && dbt {{}} --profiles-dir . --project-dir ."

default_args = {
    "owner": "abibatou",
    "retries": 2,                        # le site open data est parfois lent le matin
    "retry_delay": timedelta(minutes=10),
}


@dag(
    dag_id="pompix_daily",
    description="Prix des carburants : ingestion quotidienne, modélisation dbt, tests",
    schedule="0 6 * * *",
    start_date=pendulum.datetime(2026, 11, 1, tz="Europe/Paris"),
    catchup=False,                       # pas de rejeu Airflow : la tâche fetch rattrape elle-même les jours manqués
    default_args=default_args,
    tags=["pompix", "carburants"],
)
def pompix_daily():

    @task
    def fetch() -> list[str]:
        """Télécharge le flux du jour et rattrape les jours manqués (PC éteint, panne...)."""
        from pipeline.fetch import rattraper
        return [str(p) for p in rattraper()]

    @task
    def parse(xml_paths: list[str]) -> list[str]:
        """XML -> Parquet (bronze), pour chaque fichier téléchargé."""
        from pathlib import Path
        from pipeline.parse import parse_and_write
        return [str(p) for x in xml_paths for p in parse_and_write(Path(x))]

    dbt_seed = BashOperator(task_id="dbt_seed", bash_command=DBT.format("seed"))
    dbt_run = BashOperator(task_id="dbt_run", bash_command=DBT.format("run"))
    dbt_test = BashOperator(task_id="dbt_test", bash_command=DBT.format("test"))
    dbt_freshness = BashOperator(task_id="dbt_source_freshness", bash_command=DBT.format("source freshness"))

    @task
    def export_app() -> dict:
        """Couche de service du dashboard (data/app/). Après dbt test : on ne publie que des données testées."""
        from pipeline.export_app import export
        return export()

    parse(fetch()) >> dbt_seed >> dbt_run >> dbt_test >> [dbt_freshness, export_app()]


pompix_daily()
