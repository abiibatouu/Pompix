"""Pompix · dashboard des prix des carburants en France.

Lancer :  streamlit run app.py
Données : data/app/ (couche de service produite par pipeline/export_app.py)
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import streamlit as st

from src import charts, components as ui, data, fmt
from src.style import CSS, DOWN, UP
from src.taxes import PART_DISTRIBUTION_DEFAUT, SIMULABLES, SOURCE_LIBELLE, SOURCE_URL, decomposer

st.set_page_config(page_title="Pompix · prix des carburants", page_icon=":material/local_gas_station:",
                   layout="wide", initial_sidebar_state="expanded")
st.markdown(CSS, unsafe_allow_html=True)

if not data.donnees_disponibles():
    st.error("Données absentes : lancer `python -m pipeline.export_app` pour produire data/app/.")
    st.stop()

meta = data.meta()
carburants = data.carburants()
d_min, d_max = data.bornes_dates()
noms = data.noms_departements()
departements = sorted(c for c in noms if len(c) == 2 and c not in ("2A", "2B"))
CFG = charts.CONFIG

VUES = {
    "Vue d'ensemble": ":material/space_dashboard:",
    "Carte & territoires": ":material/map:",
    "Taxes & pouvoir d'achat": ":material/payments:",
    "Stations & pipeline": ":material/local_gas_station:",
}
retard = (date.today() - d_max).days
statut = "À jour" if retard <= 2 else f"En retard de {retard} jours"


def signe(c: float) -> str:
    return f"{c:+.1f}".replace(".", ",").replace("-", "−")


# ================================================================== SIDEBAR
with st.sidebar:
    ui.sidebar_logo()
    ui.sidebar_label("Navigation")
    vue = st.radio("Navigation", list(VUES), format_func=lambda v: f"{VUES[v]}  {v}",
                   key="vue", label_visibility="collapsed")
    ui.sidebar_label("Filtres")
    carburant = st.pills("Carburant", carburants, default="Gazole", key="carburant") or "Gazole"
    debut, fin = st.slider("Période", min_value=d_min, max_value=d_max, value=(d_min, d_max),
                           format="DD/MM/YYYY", key="periode")
    dep = st.selectbox("Département", departements, index=departements.index("13"),
                       format_func=data.libelle_dep, key="departement")
    ui.sidebar_pied(meta, statut)

# ================================================================== EN-TÊTE
k = data.kpis(carburant)
c30 = (k["prix"] - k["prix"] / (1 + k["var_30"] / 100)) * 100
cjan = (k["prix"] - k["ref_janvier"]) * 100
sens = "baissé" if c30 < 0 else "augmenté"
ui.entete(f"Le {carburant} à {fmt.prix(k['prix'])}",
          f"Prix moyen national au {fmt.date_longue(k['jour'])}. En un mois, il a {sens} de "
          f"{fmt.nombre(abs(c30), 1)} centimes par litre ; Pompix suit {fmt.entier(k['stations'])} stations actives.",
          f"Données au {fmt.date_courte(d_max)}")

# ================================================================== BENTO
serie = data.serie_nationale(carburant)
nat = data.national(debut, fin)
serie_p = nat[nat["carburant"] == carburant]
deps = data.departements_periode(carburant, debut, fin)
moyenne_dep = float(np.average(deps["prix"], weights=deps["nb_stations"])) if not deps.empty else float("nan")
zones = data.ecart_autoroute(debut, fin)
pz = zones.pivot(index="carburant", columns="type_zone", values="prix")

ligne1 = st.columns([1, 1.6], gap="medium")
with ligne1[0], ui.bento("jaune", "prix"):
    ui.tete_carte(f"Prix moyen · {carburant}", "France")
    ui.stats([(fmt.nombre(k["prix"]), "€/L", "aujourd'hui"),
              (signe(c30), "c/L", "sur 30 jours"),
              (signe(cjan), "c/L", "depuis janvier")])
    st.plotly_chart(charts.sparkline(serie, hauteur=150), config=CFG, width="stretch")
    ui.note("Prix moyen par semaine, 18 dernières semaines.")

with ligne1[1], ui.bento("rose", "flambee"):
    ui.tete_carte("Flambée 2026", f"{carburant} · €/L")
    if not serie_p.empty:
        ui.stats([(fmt.nombre(serie_p["prix_moyen"].mean()), "€", "moyenne"),
                  (fmt.nombre(serie_p["prix_moyen"].min()), "€", "plus bas"),
                  (fmt.nombre(serie_p["prix_moyen"].max()), "€", "plus haut")])
        st.plotly_chart(charts.courbe_bento(serie, debut, fin, hauteur=230), config=CFG, width="stretch")

ligne2 = st.columns([1.6, 1], gap="medium")
with ligne2[0], ui.bento("vert", "territoires"):
    ui.tete_carte("Territoires", "sur la période")
    items = []
    if not deps.empty:
        items.append((fmt.nombre(deps["prix"].iloc[0]), "€/L", f"{deps['nom'].iloc[0]} · le moins cher"))
        corse = deps[deps["departement"] == "20"]
        if not corse.empty:
            items.append((signe((float(corse["prix"].iloc[0]) - moyenne_dep) * 100), "c/L", "Corse · TVA 13 %"))
    if {"route", "autoroute"} <= set(pz.columns) and carburant in pz.index:
        items.append((signe((pz.loc[carburant, "autoroute"] - pz.loc[carburant, "route"]) * 100), "c/L", "sur autoroute"))
    ui.stats(items)
    ui.note(f"Écarts mesurés par rapport à la moyenne nationale ({fmt.prix(moyenne_dep)}) et aux stations hors autoroute.")

with ligne2[1], ui.bento("bleu", "reseau"):
    ui.tete_carte("Réseau & fraîcheur", statut)
    ui.stats([(fmt.entier(meta.get("nb_stations_actives", 0)), "", "stations actives"),
              (fmt.nombre(meta.get("nb_releves", 0) / 1e6, 2), "M", "relevés en 2026")])
    ui.note(f"Mise à jour chaque jour à 6h00 · dernière journée complète le {fmt.date_longue(d_max)} · "
            f"{meta.get('tests_ok', '—')}/{meta.get('tests_total', '—')} tests dbt réussis.")

# ================================================================== DÉTAILS DE LA VUE ACTIVE
if vue == "Vue d'ensemble":
    if not serie_p.empty:
        v0, v1 = serie_p["prix_moyen"].iloc[0], serie_p["prix_moyen"].iloc[-1]
        ui.section(f"Le {carburant} a varié de {fmt.pct((v1 / v0 - 1) * 100)} sur la période",
                   "Prix moyen national par jour, comparé aux carburants du même ordre de prix. "
                   "E85 et GPLc, autour de 1 €/L, se comparent entre eux quand on en sélectionne un.")
        with ui.carte("comparaison"):
            st.plotly_chart(charts.comparaison(nat, carburant, debut, fin), config=CFG, width="stretch")

    g, d = st.columns([1.6, 1], gap="medium")
    with g, ui.carte("dispersion"):
        ui.titre_carte("Écart de prix entre stations", "Boîte : la moitié des stations · trait : 90 % · barre noire : médiane")
        st.plotly_chart(charts.dispersion(data.distribution(carburant, debut, fin), carburant), config=CFG, width="stretch")
    with d, ui.carte("reperes"):
        ui.titre_carte("Repères de la période")
        if not serie_p.empty:
            s = serie_p.set_index("jour")
            haut, bas, dernier = s["prix_moyen"].idxmax(), s["prix_moyen"].idxmin(), s.iloc[-1]
            ui.stats([(fmt.nombre(s.loc[haut, "prix_moyen"]), "€", f"plus haut · {fmt.date_courte(haut)}"),
                      (fmt.nombre(s.loc[bas, "prix_moyen"]), "€", f"plus bas · {fmt.date_courte(bas)}")])
            ui.stats([(fmt.nombre((dernier["p90"] - dernier["p10"]) * 100, 1), "c", "écart 10 % / 90 % des stations"),
                      (fmt.entier(dernier["nb_stations"]), "", "stations relevées")])
            dep_s = data.serie_departement(carburant, dep, debut, fin)
            if not dep_s.empty:
                e = (dep_s["prix_moyen"].iloc[-1] - dernier["prix_moyen"]) * 100
                ui.note(f"<b>{noms.get(dep, dep)}</b> : {fmt.prix(dep_s['prix_moyen'].iloc[-1])}, "
                        f"{fmt.nombre(abs(e), 1)} c {'au-dessus' if e > 0 else 'en dessous'} de la moyenne nationale.")

elif vue == "Carte & territoires":
    ui.section(f"{deps['nom'].iloc[0]} est le département le moins cher, {deps['nom'].iloc[-1]} le plus cher",
               f"Prix moyen du {carburant} sur la période, pondéré par le nombre de stations.")
    g, d = st.columns([1.35, 1], gap="medium")
    with g, ui.carte("france"):
        st.plotly_chart(charts.carte_departements(deps, data.geojson()), config=CFG, width="stretch")
    with d, ui.carte("classement"):
        ui.titre_carte("Écart à la moyenne nationale", "en centimes par litre · vert : moins cher · rose : plus cher")
        st.plotly_chart(charts.classement(deps), config=CFG, width="stretch")
    if {"route", "autoroute"} <= set(pz.columns) and carburant in pz.index:
        e = pz.loc[carburant, "autoroute"] - pz.loc[carburant, "route"]
        ui.section(f"Sur autoroute, le {carburant} coûte {fmt.nombre(e * 100, 1)} c de plus par litre",
                   f"Soit environ {fmt.euros(e * 50)} de plus pour un plein de 50 litres. Écart moyen sur la période.")
        with ui.carte("autoroute"):
            st.plotly_chart(charts.route_autoroute(zones, carburants), config=CFG, width="stretch")

elif vue == "Taxes & pouvoir d'achat":
    ui.section("Que payez-vous vraiment à la pompe ?",
               "TVA et accise sur les énergies sont calculées exactement. La part de la distribution est une "
               f"hypothèse sourcée ({SOURCE_LIBELLE}), réglable ; le reste correspond à la matière première et au raffinage.")
    g, d = st.columns([1, 1.75], gap="medium")
    with g, ui.carte("simulateur"):
        carb_t = st.selectbox("Carburant", SIMULABLES,
                              index=SIMULABLES.index(carburant) if carburant in SIMULABLES else 0, key="carb_taxes")
        source = st.radio("Prix de référence", ["Moyenne nationale", "Mon département", "Saisir un prix"], key="source_prix")
        prix_nat = float(data.serie_nationale(carb_t)["prix_moyen"].iloc[-1])
        corse = False
        if source == "Moyenne nationale":
            prix_ref = prix_nat
        elif source == "Mon département":
            dep_t = st.selectbox("Département", departements, index=departements.index(dep),
                                 format_func=data.libelle_dep, key="dep_taxes")
            s_dep = data.serie_departement(carb_t, dep_t, d_min, d_max)
            prix_ref = float(s_dep["prix_moyen"].iloc[-1]) if not s_dep.empty else prix_nat
            corse = dep_t == "20"
        else:
            prix_ref = st.number_input("Prix au litre (€)", min_value=1.0, max_value=3.5,
                                       value=round(prix_nat, 3), step=0.01, format="%.3f")
            corse = st.toggle("Station en Corse (TVA 13 %)", value=False)
        part = st.slider("Part de la distribution (hypothèse)", 10, 25, round(PART_DISTRIBUTION_DEFAUT * 100), 1,
                         format="%d %%", help="Transport, stockage, marge, certificats d'économie d'énergie : "
                                             "environ 17 % du prix selon l'UFIP (mars 2026).") / 100
        litres = st.number_input("Taille du plein (litres)", 20, 100, 50, 5)

    dec = decomposer(prix_ref, carb_t, corse=corse, part_distribution=part)
    with d, ui.carte("decomposition"):
        ui.tete_carte(f"{carb_t} · {source.lower()}", f"{fmt.pct(dec.part_taxes * 100, 0, False)} de taxes")
        ui.stats([(fmt.nombre(dec.prix), "€/L", "prix à la pompe"),
                  (fmt.euros(dec.taxes * litres), "", f"de taxes sur un plein de {litres} L")], grand=True)
        st.plotly_chart(charts.barre_decomposition(dec), config=CFG, width="stretch")
        ui.cartes_decomposition(dec)
        ui.note(f"Plein de {litres} L : {fmt.euros(dec.prix * litres)}{' · TVA corse à 13 %' if corse else ''} · "
                f"<a href='{SOURCE_URL}' target='_blank' style='color:#141414'>source de l'hypothèse</a>")

    serie_t = data.serie_nationale(carb_t)
    janvier = decomposer(float(serie_t["prix_moyen"].head(7).mean()), carb_t, part_distribution=part)
    ui.section(f"Les taxes pèsent {fmt.pct(decomposer(prix_nat, carb_t, part_distribution=part).part_taxes * 100, 0, False)} "
               f"du prix aujourd'hui, contre {fmt.pct(janvier.part_taxes * 100, 0, False)} en janvier",
               "L'accise est fixe en euros par litre : quand le brut flambe, la hausse passe par la matière première, "
               "la TVA suit mécaniquement, et la part des taxes dans le prix recule.")
    with ui.carte("composition"):
        st.plotly_chart(charts.composition_dans_le_temps(serie_t, carb_t, part), config=CFG, width="stretch")

else:  # Stations & pipeline
    ui.section("Les stations les moins chères près de chez vous",
               "Dernier prix relevé de chaque station active (10 derniers jours). Recherche par ville ou code postal.")
    with ui.carte("recherche"):
        e1, e2, e3 = st.columns([1, 1.5, 1.5], gap="medium")
        with e1:
            carb_e = st.selectbox("Carburant", carburants, index=carburants.index(carburant), key="carb_explo")
        with e2:
            options = [""] + departements
            dep_e = st.selectbox("Département", options, index=options.index(dep),
                                 format_func=lambda x: "Toute la France" if x == "" else data.libelle_dep(x),
                                 key="dep_explo")
        with e3:
            ville = st.text_input("Ville ou code postal", placeholder="ex. Marseille, 13013…", key="ville_explo")

    df_st = data.stations(carb_e, dep_e or None, ville or None)
    if df_st.empty:
        st.info("Aucune station ne correspond à cette recherche.")
    else:
        stats_z = data.stats_stations(carb_e, dep_e or None)
        g, d = st.columns([1.3, 1], gap="medium")
        with g, ui.carte("liste"):
            ui.titre_carte(f"{fmt.entier(stats_z['n'] if not ville else len(df_st))} stations, de la moins chère à la plus chère",
                           f"Médiane de la zone {fmt.prix(stats_z['med'])} · jusqu'à "
                           f"{fmt.euros((stats_z['hi'] - df_st['prix'].iloc[0]) * 50)} d'économie sur un plein de 50 L")
            ui.liste_stations(df_st, n=12)
            with st.expander(f"Voir les {min(len(df_st), 100)} premières"):
                st.dataframe(pd.DataFrame({
                    "Prix": df_st["prix"].map(fmt.prix), "Ville": df_st["ville"], "Adresse": df_st["adresse"],
                    "Zone": df_st["type_zone"].str.capitalize(), "Relevé": df_st["jour"].map(fmt.date_courte),
                }).head(100), hide_index=True, width="stretch", height=360)
        with d, ui.carte("carte-stations"):
            st.plotly_chart(charts.carte_stations(df_st.head(100), data.geojson(), dep_e or None), config=CFG, width="stretch")

    ui.section("Sous le capot", "Architecture médaillon de bout en bout, de l'open data brut à cette page.")
    with ui.bento("bleu", "pipeline"):
        ui.tete_carte("Le pipeline Pompix", statut)
        ui.flux_pipeline()
        ui.stats([(fmt.millions(meta.get("nb_releves", 0)), "", "prix journaliers en 2026"),
                  (fmt.entier(meta.get("nb_stations_actives", 0)), "", "stations actives"),
                  (f"{meta.get('tests_ok', '—')}/{meta.get('tests_total', '—')}", "", "tests dbt réussis"),
                  (fmt.date_courte(d_max), "", "dernière journée complète")])
        ui.note("Chaque matin à 6h00, Airflow télécharge le flux officiel (et rattrape les jours manqués), l'archive brut, "
                "le convertit en Parquet, puis dbt le nettoie et le modélise dans DuckDB. Les données ne sont publiées "
                "ici qu'après le passage des tests. Le tout tourne dans Docker, avec une CI GitHub Actions.")

ui.pied_de_page(meta)
