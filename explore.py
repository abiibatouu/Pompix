"""Explorateur rapide des données bronze (brouillon du dashboard de la semaine 4).

Lancer :  streamlit run explore.py
"""

import duckdb
import streamlit as st

st.set_page_config(page_title="Pompix - exploration", layout="wide")
st.title("Pompix : exploration des prix des carburants")

con = duckdb.connect("data/carburants.duckdb", read_only=True)

# Bornes de plausibilité par carburant (pour écarter les erreurs de saisie)
BORNES = {
    "Gazole": (1.4, 2.8), "SP95": (1.4, 2.8), "SP98": (1.4, 2.9),
    "E10": (1.4, 2.8), "E85": (0.6, 1.5), "GPLc": (0.7, 1.6),
}

carburant = st.sidebar.selectbox("Carburant", list(BORNES))
lo, hi = BORNES[carburant]
dept = st.sidebar.text_input("Département (2 chiffres, vide = France)", "13")

# 1. Évolution mensuelle
st.subheader(f"Prix moyen mensuel du {carburant} en 2026")
mensuel = con.sql(f"""
    SELECT date_trunc('month', maj) AS mois, ROUND(AVG(prix), 3) AS prix_moyen
    FROM bronze.prix WHERE carburant = '{carburant}' AND prix BETWEEN {lo} AND {hi}
    GROUP BY 1 ORDER BY 1
""").df().set_index("mois")
st.line_chart(mensuel)

# 2. Comparaison par département (prix du dernier mois)
st.subheader("Prix moyen par département (30 derniers jours)")
par_dept = con.sql(f"""
    SELECT LEFT(s.code_postal, 2) AS departement, ROUND(AVG(p.prix), 3) AS prix_moyen,
           COUNT(DISTINCT p.station_id) AS stations
    FROM bronze.prix p JOIN bronze.stations s USING (station_id)
    WHERE p.carburant = '{carburant}' AND p.prix BETWEEN {lo} AND {hi}
      AND p.maj >= current_date - INTERVAL 30 DAY
    GROUP BY 1 ORDER BY 2
""").df()
col1, col2 = st.columns(2)
col1.markdown("**Les moins chers**")
col1.dataframe(par_dept.head(10), hide_index=True)
col2.markdown("**Les plus chers**")
col2.dataframe(par_dept.tail(10).iloc[::-1], hide_index=True)

# 3. Carte des stations les moins chères dans le département choisi
if dept:
    st.subheader(f"Stations les moins chères en {carburant}, département {dept}")
    stations = con.sql(f"""
        SELECT s.ville, s.adresse, s.latitude, s.longitude, p.prix, p.maj
        FROM bronze.prix p JOIN bronze.stations s USING (station_id)
        WHERE p.carburant = '{carburant}' AND s.code_postal LIKE '{dept}%'
          AND p.prix BETWEEN {lo} AND {hi} AND p.maj >= current_date - INTERVAL 7 DAY
          AND s.latitude IS NOT NULL
        QUALIFY ROW_NUMBER() OVER (PARTITION BY p.station_id ORDER BY p.maj DESC) = 1
        ORDER BY p.prix LIMIT 20
    """).df()
    if stations.empty:
        st.info("Aucun relevé récent pour ce département.")
    else:
        st.map(stations, latitude="latitude", longitude="longitude")
        st.dataframe(stations.drop(columns=["latitude", "longitude"]), hide_index=True)
