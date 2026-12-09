# Image Airflow avec les dependances du pipeline (pandas, duckdb, dbt...)
FROM apache/airflow:3.0.6-python3.12

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt dbt-duckdb>=1.9
