"""Dashboard Pompix : lit les tables gold (Parquet produits par dbt dans data/gold/).

Lancer :  streamlit run explore.py
Aucune connexion au fichier DuckDB : on interroge les Parquet en mémoire, donc le
dashboard peut tourner pendant que le pipeline écrit.
"""

from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

GOLD = Path(__file__).parent / "data" / "gold"

st.set_page_config(page_title="Pompix", page_icon=":fuelpump:", layout="wide")
st.title("Pompix : les prix des carburants en France")

if not (GOLD / "agg_prix_departement_jour.parquet").exists():
    st.error("Tables gold absentes : lancer `dbt run` dans dbt/ (ou le DAG Airflow).")
    st.stop()


@st.cache_data(ttl=600)
def query(sql: str, params: list | None = None) -> pd.DataFrame:
    con = duckdb.connect()  # base en mémoire, les Parquet sont lus à la volée
    for name in ("agg_prix_departement_jour", "fct_prix_jour", "dim_station", "dim_carburant"):
        con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet('{(GOLD / name).as_posix()}.parquet')")
    return con.execute(sql, params or []).df()


carburants = query("SELECT carburant FROM dim_carburant ORDER BY carburant_id")["carburant"].tolist()
carburant = st.sidebar.selectbox("Carburant", carburants, index=carburants.index("Gazole"))
dept = st.sidebar.text_input("Département", "13", max_chars=3)
derniere_date = query("SELECT MAX(jour) AS d FROM fct_prix_jour")["d"][0]
st.sidebar.caption(f"Dernières données : {derniere_date:%d/%m/%Y}")

# Indicateurs du jour
kpi = query(
    """
    SELECT ROUND(AVG(prix), 3) AS prix_moyen, COUNT(*) AS stations
    FROM fct_prix_jour WHERE carburant = ? AND jour = ?
    """, [carburant, derniere_date],
)
kpi_dept = query(
    """
    SELECT prix_moyen, prix_min, nb_stations FROM agg_prix_departement_jour
    WHERE carburant = ? AND departement = ? ORDER BY jour DESC LIMIT 1
    """, [carburant, dept],
)
c1, c2, c3 = st.columns(3)
c1.metric(f"{carburant}, moyenne France", f"{kpi['prix_moyen'][0]:.3f} €/L", help=f"{kpi['stations'][0]} stations")
if not kpi_dept.empty:
    c2.metric(f"Moyenne département {dept}", f"{kpi_dept['prix_moyen'][0]:.3f} €/L",
              delta=f"{kpi_dept['prix_moyen'][0] - kpi['prix_moyen'][0]:+.3f} vs France", delta_color="inverse")
    c3.metric(f"Minimum département {dept}", f"{kpi_dept['prix_min'][0]:.3f} €/L")

# Évolution France vs département
st.subheader(f"Évolution du prix moyen du {carburant} en 2026")
evol = query(
    """
    WITH france AS (
        SELECT jour, ROUND(AVG(prix), 3) AS prix FROM fct_prix_jour WHERE carburant = ? GROUP BY 1
    ), dep AS (
        SELECT jour, prix_moyen AS prix FROM agg_prix_departement_jour WHERE carburant = ? AND departement = ?
    )
    SELECT f.jour, f.prix AS "France", d.prix AS "Département"
    FROM france f LEFT JOIN dep d USING (jour) ORDER BY 1
    """, [carburant, carburant, dept],
).set_index("jour")
st.line_chart(evol, y_label="€/L")

# Classement des départements
st.subheader("Prix moyen par département (7 derniers jours)")
par_dept = query(
    """
    SELECT departement, ROUND(AVG(prix_moyen), 3) AS prix_moyen, MAX(nb_stations) AS stations
    FROM agg_prix_departement_jour
    WHERE carburant = ? AND jour >= ? - INTERVAL 7 DAY
    GROUP BY 1 ORDER BY 2
    """, [carburant, derniere_date],
)
col1, col2 = st.columns(2)
col1.markdown("**Les moins chers**")
col1.dataframe(par_dept.head(10), hide_index=True, use_container_width=True)
col2.markdown("**Les plus chers**")
col2.dataframe(par_dept.tail(10).iloc[::-1], hide_index=True, use_container_width=True)

# Stations les moins chères du département
st.subheader(f"Stations les moins chères en {carburant}, département {dept}")
stations = query(
    """
    SELECT s.ville, s.adresse, s.type_zone, f.prix, f.jour, s.latitude, s.longitude
    FROM fct_prix_jour f JOIN dim_station s USING (station_id)
    WHERE f.carburant = ? AND s.departement = ? AND s.active
      AND f.jour >= ? - INTERVAL 7 DAY AND s.latitude IS NOT NULL
    QUALIFY ROW_NUMBER() OVER (PARTITION BY f.station_id ORDER BY f.jour DESC) = 1
    ORDER BY f.prix LIMIT 20
    """, [carburant, dept, derniere_date],
)
if stations.empty:
    st.info("Aucun relevé récent pour ce département.")
else:
    st.map(stations, latitude="latitude", longitude="longitude")
    st.dataframe(stations.drop(columns=["latitude", "longitude"]), hide_index=True, use_container_width=True)
