"""Accès aux données du dashboard.

Une base DuckDB en mémoire avec une vue par fichier de data/app/ (la couche de service
produite par pipeline/export_app.py). Aucune lecture de la couche gold complète : tout
tient en quelques Mo, et chaque requête est mise en cache par Streamlit.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

from . import fmt
from .style import ORDRE

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "data" / "app"
GEOJSON = ROOT / "assets" / "departements.geojson"
TABLES = ("national_jour", "departement_jour", "zone_jour", "distribution_mois", "stations")
TTL = 3600  # les données changent une fois par jour


# ---------------------------------------------------------------- connexion

@st.cache_resource(show_spinner=False)
def _connexion() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(database=":memory:")
    for t in TABLES:
        con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{(APP_DIR / f'{t}.parquet').as_posix()}')")
    return con


def _q(sql: str, params: list | None = None) -> pd.DataFrame:
    # un curseur par requête : la connexion est partagée entre les sessions
    return _connexion().cursor().execute(sql, params or []).df()


def donnees_disponibles() -> bool:
    return all((APP_DIR / f"{t}.parquet").exists() for t in TABLES)


# ---------------------------------------------------------------- référentiels

@st.cache_data(ttl=TTL, show_spinner=False)
def meta() -> dict:
    p = APP_DIR / "meta.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


@st.cache_data(ttl=TTL, show_spinner=False)
def carburants() -> list[str]:
    presents = set(_q("SELECT DISTINCT carburant FROM national_jour")["carburant"])
    return [c for c in ORDRE if c in presents]


@st.cache_data(ttl=TTL, show_spinner=False)
def bornes_dates() -> tuple[date, date]:
    d = _q("SELECT min(jour) AS lo, max(jour) AS hi FROM national_jour")
    return fmt.as_date(d["lo"][0]), fmt.as_date(d["hi"][0])


@st.cache_resource(show_spinner=False)
def geojson() -> dict:
    return json.loads(GEOJSON.read_text(encoding="utf-8"))


@st.cache_data(ttl=TTL, show_spinner=False)
def noms_departements() -> dict[str, str]:
    """Code -> nom. La Corse est codée « 20 » dans les données (le code postal ne distingue pas 2A / 2B)."""
    noms = {f["properties"]["code"]: f["properties"]["nom"] for f in geojson()["features"]}
    noms["20"] = "Corse"
    return noms


def libelle_dep(code: str) -> str:
    return f"{code} · {noms_departements().get(code, code)}"


# ---------------------------------------------------------------- séries nationales

@st.cache_data(ttl=TTL, show_spinner=False)
def national(debut: date, fin: date) -> pd.DataFrame:
    df = _q("""
        SELECT carburant, jour, prix_moyen, prix_median, p10, p90, nb_stations
        FROM national_jour WHERE jour BETWEEN ? AND ? ORDER BY carburant, jour
    """, [debut, fin])
    df["jour"] = pd.to_datetime(df["jour"])
    return df


@st.cache_data(ttl=TTL, show_spinner=False)
def serie_nationale(carburant: str) -> pd.DataFrame:
    df = _q("SELECT jour, prix_moyen, nb_stations FROM national_jour WHERE carburant = ? ORDER BY jour", [carburant])
    df["jour"] = pd.to_datetime(df["jour"])
    return df


@st.cache_data(ttl=TTL, show_spinner=False)
def kpis(carburant: str) -> dict:
    s = serie_nationale(carburant).set_index("jour")["prix_moyen"]
    dernier_jour = s.index.max()
    actuel = float(s.iloc[-1])
    il_y_a_30 = s[: dernier_jour - pd.Timedelta(days=30)]
    ref_30 = float(il_y_a_30.iloc[-1]) if len(il_y_a_30) else float("nan")
    janvier = s[s.index.month == s.index.min().month]
    ref_janvier = float(janvier.head(7).mean())

    dep = _q("""
        SELECT departement, sum(prix_moyen * nb_stations) / sum(nb_stations) AS prix, max(nb_stations) AS n
        FROM departement_jour
        WHERE carburant = ? AND jour > ? - INTERVAL 7 DAY
        GROUP BY 1 HAVING max(nb_stations) >= 10
        ORDER BY 2 LIMIT 1
    """, [carburant, dernier_jour.date()])
    stations = _q("SELECT COUNT(*) AS n FROM stations WHERE carburant = ?", [carburant])["n"][0]
    return {
        "jour": dernier_jour,
        "prix": actuel,
        "var_30": (actuel / ref_30 - 1) * 100,
        "var_janvier": (actuel / ref_janvier - 1) * 100,
        "ref_janvier": ref_janvier,
        "dep_code": dep["departement"][0],
        "dep_prix": float(dep["prix"][0]),
        "stations": int(stations),
    }


# ---------------------------------------------------------------- dispersion

@st.cache_data(ttl=TTL, show_spinner=False)
def distribution(carburant: str, debut: date, fin: date) -> pd.DataFrame:
    df = _q("""
        SELECT * FROM distribution_mois
        WHERE carburant = ? AND mois BETWEEN date_trunc('month', ?::DATE) AND ?
        ORDER BY mois
    """, [carburant, debut, fin])
    df["mois"] = pd.to_datetime(df["mois"])
    return df


# ---------------------------------------------------------------- territoires

@st.cache_data(ttl=TTL, show_spinner=False)
def departements_periode(carburant: str, debut: date, fin: date) -> pd.DataFrame:
    """Prix moyen pondéré par le nombre de stations, sur la période, par département."""
    df = _q("""
        SELECT departement,
               sum(prix_moyen * nb_stations) / sum(nb_stations) AS prix,
               round(avg(nb_stations)) AS nb_stations
        FROM departement_jour
        WHERE carburant = ? AND jour BETWEEN ? AND ?
        GROUP BY 1
    """, [carburant, debut, fin])
    noms = noms_departements()
    df["nom"] = df["departement"].map(noms).fillna(df["departement"])
    return df.sort_values("prix").reset_index(drop=True)


@st.cache_data(ttl=TTL, show_spinner=False)
def serie_departement(carburant: str, dep: str, debut: date, fin: date) -> pd.DataFrame:
    df = _q("""
        SELECT jour, prix_moyen, nb_stations FROM departement_jour
        WHERE carburant = ? AND departement = ? AND jour BETWEEN ? AND ? ORDER BY jour
    """, [carburant, dep, debut, fin])
    df["jour"] = pd.to_datetime(df["jour"])
    return df


@st.cache_data(ttl=TTL, show_spinner=False)
def ecart_autoroute(debut: date, fin: date) -> pd.DataFrame:
    """Prix moyen route vs autoroute par carburant sur la période (pondéré par les stations)."""
    return _q("""
        SELECT carburant, type_zone,
               sum(prix_moyen * nb_stations) / sum(nb_stations) AS prix,
               round(avg(nb_stations)) AS nb_stations
        FROM zone_jour WHERE jour BETWEEN ? AND ?
        GROUP BY 1, 2
    """, [debut, fin])


# ---------------------------------------------------------------- stations

@st.cache_data(ttl=TTL, show_spinner=False)
def stations(carburant: str, dep: str | None, ville: str | None, limite: int = 200) -> pd.DataFrame:
    sql = "SELECT * FROM stations WHERE carburant = ?"
    params: list = [carburant]
    if dep:
        sql += " AND departement = ?"
        params.append(dep)
    if ville:
        sql += " AND (ville ILIKE ? OR code_postal LIKE ?)"
        params += [f"%{ville.strip()}%", f"{ville.strip()}%"]
    sql += " ORDER BY prix LIMIT ?"
    params.append(limite)
    df = _q(sql, params)
    df["ville"] = df["ville"].fillna("").str.title()
    df["adresse"] = df["adresse"].fillna("").str.title()
    df["jour"] = pd.to_datetime(df["jour"])
    return df


@st.cache_data(ttl=TTL, show_spinner=False)
def stats_stations(carburant: str, dep: str | None) -> dict:
    sql = "SELECT COUNT(*) AS n, median(prix) AS med, min(prix) AS lo, max(prix) AS hi FROM stations WHERE carburant = ?"
    params: list = [carburant]
    if dep:
        sql += " AND departement = ?"
        params.append(dep)
    r = _q(sql, params).iloc[0]
    return {"n": int(r["n"]), "med": r["med"], "lo": r["lo"], "hi": r["hi"]}
