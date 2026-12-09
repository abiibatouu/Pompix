"""Figures Plotly du système bento : fond transparent, encre #141414, aucun cadre, survols en français."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.colors import sample_colorscale

from . import fmt
from .style import (ALTERNATIFS, CREME, DOWN, ECHELLE_PRIX, FOSSILES, GRILLE, NOIR, SABLE, UP, couleur, rgba)
from .taxes import COULEURS_POSTES, POSTES, Decomposition, decomposer

CONFIG = {"displayModeBar": False, "responsive": True}
DEBUT_CONFLIT = pd.Timestamp("2026-02-28")   # déclenchement du conflit impliquant l'Iran
POLICE = "Plus Jakarta Sans, -apple-system, Segoe UI, sans-serif"


# ---------------------------------------------------------------- thème

def theme(fig: go.Figure, hauteur: int = 400) -> go.Figure:
    fig.update_layout(
        height=hauteur,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=POLICE, size=12.5, color=NOIR),
        separators=", ",
        margin=dict(l=0, r=8, t=8, b=0),
        showlegend=False,
        hoverlabel=dict(bgcolor=NOIR, bordercolor=NOIR, font=dict(family=POLICE, size=12.5, color=CREME)),
        xaxis=dict(showgrid=False, zeroline=False, showline=False, ticks="", color=NOIR),
        yaxis=dict(showgrid=True, gridcolor=GRILLE, gridwidth=1, zeroline=False, showline=False, ticks="", color=NOIR),
    )
    return fig


def axe_temps(fig: go.Figure, debut, fin, pas_mois: int = 1) -> None:
    debut, fin = pd.Timestamp(debut), pd.Timestamp(fin)
    if (fin - debut).days <= 75:
        ticks = pd.date_range(debut, fin, freq="7D")
        texte = [fmt.date_courte(d) for d in ticks]
    else:
        ticks = pd.date_range(debut.to_period("M").to_timestamp(), fin, freq=f"{pas_mois}MS")
        ticks = ticks[ticks >= debut] if len(ticks[ticks >= debut]) >= 2 else ticks
        texte = [fmt.mois_court(d) for d in ticks]
    fig.update_xaxes(tickvals=list(ticks), ticktext=texte, hoverformat="%d/%m/%Y")


def etiquettes_fin(fig: go.Figure, points: list[dict], ecart_min: float) -> None:
    """Étiquettes directes à droite des courbes, écartées pour ne pas se chevaucher."""
    pts = sorted(points, key=lambda p: p["y"])
    places: list[float] = []
    for p in pts:
        places.append(p["y"] if not places else max(p["y"], places[-1] + ecart_min))
    decalage = (sum(places) - sum(p["y"] for p in pts)) / max(len(pts), 1)
    for p, y in zip(pts, places):
        fig.add_annotation(x=p["x"], y=y - decalage / 2, xanchor="left", yanchor="middle", xshift=8,
                           showarrow=False, text=(f"<b>{p['texte']}</b>" if p.get("gras") else p["texte"]),
                           font=dict(size=12, color=p["couleur"], family=POLICE), align="left")


# ---------------------------------------------------------------- bento

def sparkline(serie: pd.DataFrame, semaines: int = 18, hauteur: int = 92) -> go.Figure:
    """Mini-histogramme : prix moyen par semaine, la dernière semaine en noir."""
    s = serie.set_index("jour")["prix_moyen"].resample("W-MON").mean().dropna().tail(semaines)
    base = float(s.min()) - (float(s.max()) - float(s.min())) * 0.35   # la semaine la plus basse reste visible
    couleurs = [rgba(NOIR, 0.22)] * (len(s) - 1) + [NOIR]
    fig = go.Figure(go.Bar(
        x=s.index, y=s - base, base=base, width=4.2 * 864e5,
        marker=dict(color=couleurs, line=dict(width=0), cornerradius=3),
        customdata=[f"{fmt.date_courte(d)} : {fmt.prix(v)}" for d, v in s.items()],
        hovertemplate="Semaine du %{customdata}<extra></extra>",
    ))
    theme(fig, hauteur)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False, range=[base, float(s.max())])
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), bargap=0.25)
    return fig


def evenements(serie: pd.DataFrame) -> list[dict]:
    """Moments forts repérés par calcul : pic de printemps, point bas qui suit, plus haut de l'automne."""
    s = serie.set_index("jour")["prix_moyen"]
    if len(s) < 60:
        return []
    lisse = s.rolling(7, center=True, min_periods=1).mean()
    annee = s.index.min().year
    out = []
    try:
        d_pic = lisse[f"{annee}-03-01":f"{annee}-05-31"].idxmax()
        out.append(dict(jour=d_pic, prix=s[d_pic], titre=f"Pic {fmt.de_mois(d_pic)}", haut=True))
        d_creux = lisse[d_pic:f"{annee}-07-31"].idxmin()
        out.append(dict(jour=d_creux, prix=s[d_creux], titre=f"Accalmie {fmt.de_mois(d_creux)}", haut=False))
        automne = lisse[f"{annee}-08-01":]
        if len(automne) > 14:
            d_rec = automne.idxmax()
            mot = "Record" if s[d_rec] >= s[d_pic] else "Rebond"
            out.append(dict(jour=d_rec, prix=s[d_rec], titre=f"{mot} {fmt.de_mois(d_rec)}", haut=True))
    except (KeyError, ValueError):
        pass
    return out


def courbe_bento(serie: pd.DataFrame, debut, fin, hauteur: int = 250) -> go.Figure:
    """Courbe noire fine sur la carte rose : point sur la valeur actuelle, repère vertical pointillé."""
    s = serie[(serie["jour"] >= pd.Timestamp(debut)) & (serie["jour"] <= pd.Timestamp(fin))]
    fig = go.Figure(go.Scatter(x=s["jour"], y=s["prix_moyen"], mode="lines", line=dict(color=NOIR, width=2),
                               hovertemplate="<b>%{y:.3f} €/L</b><extra></extra>"))
    if s.empty:
        return theme(fig, hauteur)
    x_fin, y_fin = s["jour"].iloc[-1], float(s["prix_moyen"].iloc[-1])
    lo, hi = float(s["prix_moyen"].min()), float(s["prix_moyen"].max())
    fig.add_shape(type="line", x0=x_fin, x1=x_fin, y0=lo - (hi - lo) * 0.12, y1=y_fin,
                  line=dict(color=NOIR, width=1, dash="dot"))
    fig.add_trace(go.Scatter(x=[x_fin], y=[y_fin], mode="markers", hoverinfo="skip",
                             marker=dict(size=10, color=NOIR, line=dict(color="#F4B8DA", width=2))))
    for e in evenements(serie):
        if not (pd.Timestamp(debut) <= e["jour"] <= pd.Timestamp(fin)):
            continue
        fig.add_trace(go.Scatter(x=[e["jour"]], y=[e["prix"]], mode="markers", hoverinfo="skip",
                                 marker=dict(size=6, color=NOIR)))
        fig.add_annotation(x=e["jour"], y=e["prix"], yshift=14 if e["haut"] else -14,
                           yanchor="bottom" if e["haut"] else "top", showarrow=False,
                           text=f"<b>{e['titre']}</b> {fmt.nombre(e['prix'], 2)} €", font=dict(size=11, color=NOIR))
    theme(fig, hauteur)
    fig.update_layout(hovermode="x unified", margin=dict(l=0, r=8, t=8, b=0))
    fig.update_yaxes(ticksuffix=" €", tickformat=".2f", nticks=4, range=[lo - (hi - lo) * 0.12, hi + (hi - lo) * 0.18],
                     gridcolor="rgba(20,20,20,0.10)")
    axe_temps(fig, s["jour"].min(), s["jour"].max(), pas_mois=2)
    return fig


# ---------------------------------------------------------------- vue d'ensemble

def comparaison(df: pd.DataFrame, ref: str, debut, fin, hauteur: int = 400) -> go.Figure:
    """Tous les carburants du même ordre de prix, étiquettes directes au bout des courbes."""
    groupe = ALTERNATIFS if ref in ALTERNATIFS else FOSSILES
    d_all = df[df["carburant"].isin(groupe)]
    fig = go.Figure()
    fins = []
    for c in [x for x in groupe if x != ref] + [ref]:
        d = d_all[d_all["carburant"] == c]
        if d.empty:
            continue
        principal = c == ref
        fig.add_trace(go.Scatter(x=d["jour"], y=d["prix_moyen"], mode="lines", name=c,
                                 line=dict(color=couleur(c), width=2.4 if principal else 1.4),
                                 hovertemplate="%{y:.3f} €/L<extra>" + c + "</extra>"))
        fins.append(dict(x=d["jour"].iloc[-1], y=float(d["prix_moyen"].iloc[-1]),
                         texte=f"{c} {fmt.nombre(d['prix_moyen'].iloc[-1])}", couleur=couleur(c), gras=principal))
    if fins:
        lo, hi = float(d_all["prix_moyen"].min()), float(d_all["prix_moyen"].max())
        etiquettes_fin(fig, fins, ecart_min=(hi - lo) * 0.06)
    if pd.Timestamp(debut) <= DEBUT_CONFLIT <= pd.Timestamp(fin):
        fig.add_shape(type="line", x0=DEBUT_CONFLIT, x1=DEBUT_CONFLIT, y0=0, y1=1, yref="paper",
                      line=dict(color=NOIR, width=1, dash="dot"))
        fig.add_annotation(x=DEBUT_CONFLIT, y=1, yref="paper", yanchor="top", xanchor="left", xshift=6,
                           showarrow=False, text="Conflit au Moyen-Orient<br>28 févr.", align="left",
                           font=dict(size=11, color=NOIR))
    theme(fig, hauteur)
    fig.update_layout(hovermode="x unified", margin=dict(l=0, r=110, t=8, b=0))
    fig.update_yaxes(ticksuffix=" €", tickformat=".2f")
    axe_temps(fig, debut, fin)
    return fig


def dispersion(df: pd.DataFrame, carburant: str, hauteur: int = 330) -> go.Figure:
    """Boîtes précalculées (5e, 25e, 50e, 75e, 95e centiles)."""
    x = [f"{fmt.mois_court(m)} {pd.Timestamp(m).year % 100:02d}" if i == 0 or pd.Timestamp(m).month == 1
         else fmt.mois_court(m) for i, m in enumerate(df["mois"])]
    custom = np.stack([df["p05"], df["q1"], df["mediane"], df["q3"], df["p95"], df["nb_stations"]], axis=-1)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=df["mediane"], mode="markers", marker=dict(opacity=0), hoverinfo="skip",
                             error_y=dict(type="data", array=df["p95"] - df["mediane"],
                                          arrayminus=df["mediane"] - df["p05"], color=NOIR, thickness=1, width=0)))
    fig.add_trace(go.Bar(
        x=x, y=df["q3"] - df["q1"], base=df["q1"], width=0.55,
        marker=dict(color="#F3D36B", line=dict(width=0)), customdata=custom,
        hovertemplate=("<b>%{x}</b><br>Médiane : %{customdata[2]:.3f} €/L<br>"
                       "50 % des stations : %{customdata[1]:.3f} à %{customdata[3]:.3f} €<br>"
                       "90 % des stations : %{customdata[0]:.3f} à %{customdata[4]:.3f} €<br>"
                       "%{customdata[5]:,.0f} stations<extra></extra>"),
    ))
    fig.add_trace(go.Scatter(x=x, y=df["mediane"], mode="markers", hoverinfo="skip",
                             marker=dict(symbol="line-ew-open", size=24, color=NOIR, line=dict(color=NOIR, width=2.6))))
    theme(fig, hauteur)
    fig.update_layout(bargap=0.4, hovermode="closest")
    fig.update_yaxes(ticksuffix=" €", tickformat=".2f")
    fig.update_xaxes(type="category")
    return fig


# ---------------------------------------------------------------- territoires

def _anneaux(geom: dict):
    polygones = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    return [poly[0] for poly in polygones]


def _barre_couleur(lo: float, hi: float) -> go.Scatter:
    return go.Scatter(x=[None], y=[None], mode="markers", hoverinfo="skip", marker=dict(
        colorscale=ECHELLE_PRIX, cmin=lo, cmax=hi if hi > lo else lo + 0.01, color=[lo], showscale=True,
        colorbar=dict(title=dict(text="€/L", font=dict(color=NOIR, size=11)), thickness=10, len=0.5,
                      outlinewidth=0, tickformat=".2f", x=1.0, y=0.5, tickfont=dict(color=NOIR, size=11))))


def carte_departements(df: pd.DataFrame, geo: dict, hauteur: int = 560) -> go.Figure:
    """Choroplèthe en polygones Plotly : rendu SVG, aucune ressource externe. La Corse (« 20 ») colore 2A et 2B."""
    valeurs = dict(zip(df["departement"], df["prix"]))
    stations = dict(zip(df["departement"], df["nb_stations"]))
    lo, hi = float(df["prix"].quantile(0.03)), float(df["prix"].quantile(0.97))
    k = math.cos(math.radians(46.5))
    fig = go.Figure()
    for f in geo["features"]:
        code = f["properties"]["code"]
        cle = "20" if code in ("2A", "2B") else code
        v = valeurs.get(cle)
        xs, ys = [], []
        for anneau in _anneaux(f["geometry"]):
            xs += [x * k for x, _ in anneau] + [None]
            ys += [y for _, y in anneau] + [None]
        if v is None:
            remplissage, info = CREME, "pas de donnée"
        else:
            pos = min(max((v - lo) / (hi - lo), 0), 1) if hi > lo else 0.5
            remplissage = sample_colorscale(ECHELLE_PRIX, [pos])[0]
            info = f"{fmt.prix(v)}<br>{fmt.entier(stations.get(cle, 0))} stations"
        nom = "Corse" if cle == "20" else f["properties"]["nom"]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", fill="toself", fillcolor=remplissage,
                                 line=dict(color=SABLE, width=1), hoveron="fills", hoverinfo="text",
                                 text=f"<b>{nom}</b> ({cle})<br>{info}"))
    fig.add_trace(_barre_couleur(lo, hi))
    theme(fig, hauteur)
    fig.update_xaxes(visible=False, fixedrange=True)
    fig.update_yaxes(visible=False, fixedrange=True, scaleanchor="x", scaleratio=1)
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), hovermode="closest", dragmode=False)
    return fig


def classement(df: pd.DataFrame, n: int = 5, hauteur: int = 420) -> go.Figure:
    """Écart au prix moyen national : les n moins chers et les n plus chers."""
    moyenne = np.average(df["prix"], weights=df["nb_stations"])
    sel = pd.concat([df.head(n), df.tail(n)]).drop_duplicates("departement").copy()
    sel["ecart"] = sel["prix"] - moyenne
    sel = sel.sort_values("ecart", ascending=False)
    sel["label"] = np.where(sel["departement"] == "20", "Corse (TVA 13 %)", sel["nom"])
    fig = go.Figure(go.Bar(
        x=sel["ecart"] * 100, y=sel["label"], orientation="h", width=0.66,
        marker=dict(color=["#EE9FC9" if e > 0 else "#9CAF74" for e in sel["ecart"]], line=dict(width=0),
                    cornerradius=8),
        text=[fmt.centimes(e) for e in sel["ecart"]], textposition="outside", cliponaxis=False,
        textfont=dict(color=NOIR, size=12),
        customdata=np.stack([sel["prix"], sel["departement"]], axis=-1),
        hovertemplate="<b>%{y}</b> (%{customdata[1]})<br>%{customdata[0]:.3f} €/L<br>%{x:+.1f} c vs moyenne<extra></extra>",
    ))
    theme(fig, hauteur)
    lim = float(np.abs(sel["ecart"]).max() * 100 * 1.4)
    fig.update_xaxes(range=[-lim, lim], visible=False, zeroline=True)
    fig.add_shape(type="line", x0=0, x1=0, y0=0, y1=1, yref="paper", line=dict(color=NOIR, width=1))
    fig.update_yaxes(showgrid=False, autorange="reversed", tickfont=dict(color=NOIR, size=12.5))
    fig.update_layout(margin=dict(l=0, r=24, t=26, b=0))
    fig.add_annotation(x=0, y=1, yref="paper", yanchor="bottom", showarrow=False,
                       text=f"moyenne nationale {fmt.prix(moyenne)}", font=dict(size=11, color=NOIR))
    return fig


def route_autoroute(df: pd.DataFrame, ordre: list[str], hauteur: int = 280) -> go.Figure:
    """Surcoût de l'autoroute par carburant, en centimes par litre."""
    p = df.pivot(index="carburant", columns="type_zone", values="prix").dropna()
    p = p.reindex([c for c in ordre if c in p.index])
    ecart = (p["autoroute"] - p["route"]) * 100
    fig = go.Figure(go.Bar(
        x=ecart, y=p.index, orientation="h", width=0.62,
        marker=dict(color=[couleur(c) for c in p.index], line=dict(width=0), cornerradius=8),
        text=[fmt.centimes(e / 100) for e in ecart], textposition="outside", cliponaxis=False,
        textfont=dict(color=NOIR, size=12.5),
        customdata=np.stack([p["route"], p["autoroute"]], axis=-1),
        hovertemplate=("<b>%{y}</b><br>Route : %{customdata[0]:.3f} €/L<br>"
                       "Autoroute : %{customdata[1]:.3f} €/L<br>Écart : %{x:+.1f} c<extra></extra>"),
    ))
    theme(fig, hauteur)
    fig.update_xaxes(visible=False, range=[0, float(ecart.max()) * 1.18])
    fig.update_yaxes(showgrid=False, autorange="reversed", tickfont=dict(color=NOIR, size=12.5))
    fig.update_layout(margin=dict(l=0, r=30, t=4, b=0))
    return fig


# ---------------------------------------------------------------- taxes

def barre_decomposition(dec: Decomposition, hauteur: int = 70) -> go.Figure:
    fig = go.Figure()
    for nom, val in dec.postes().items():
        part = val / dec.prix
        fig.add_trace(go.Bar(
            x=[val], y=["prix"], orientation="h", name=nom,
            marker=dict(color=COULEURS_POSTES[nom], line=dict(color=SABLE, width=3)),
            text=[f"{fmt.nombre(val, 2)} €" if part > 0.09 else ""], textposition="inside",
            insidetextanchor="middle", textfont=dict(color=NOIR, size=13.5, family=POLICE),
            hovertemplate=f"<b>{nom}</b><br>%{{x:.3f}} €/L · {fmt.pct(part * 100, signe=False)}<extra></extra>",
        ))
    theme(fig, hauteur)
    fig.update_layout(barmode="stack", margin=dict(l=0, r=0, t=0, b=0), bargap=0)
    fig.update_xaxes(visible=False, range=[0, dec.prix])
    fig.update_yaxes(visible=False)
    return fig


def composition_dans_le_temps(serie: pd.DataFrame, carburant: str, part_distribution: float,
                              hauteur: int = 360) -> go.Figure:
    s = serie.set_index("jour")["prix_moyen"].resample("W-MON").mean().dropna()
    comp = pd.DataFrame([decomposer(p, carburant, part_distribution=part_distribution).postes() for p in s],
                        index=s.index)
    fig = go.Figure()
    cumul = 0.0
    for nom in POSTES:
        fig.add_trace(go.Scatter(
            x=comp.index, y=comp[nom], name=nom, stackgroup="prix", mode="lines",
            line=dict(width=1.2, color=SABLE), fillcolor=COULEURS_POSTES[nom],
            customdata=(comp[nom] / s * 100),
            hovertemplate="%{y:.3f} € · %{customdata:.0f} %<extra>" + nom + "</extra>",
        ))
        dernier = float(comp[nom].iloc[-1])
        fig.add_annotation(x=comp.index[-1], y=cumul + dernier / 2, xanchor="left", xshift=8, showarrow=False,
                           text=nom.replace(" & ", " &<br>") if len(nom) > 18 else nom, align="left",
                           font=dict(size=11.5, color=NOIR))
        cumul += dernier
    theme(fig, hauteur)
    fig.update_layout(hovermode="x unified", margin=dict(l=0, r=140, t=8, b=0))
    fig.update_yaxes(ticksuffix=" €", tickformat=".2f", rangemode="tozero")
    axe_temps(fig, s.index.min(), s.index.max())
    return fig


# ---------------------------------------------------------------- stations

def carte_stations(df: pd.DataFrame, geo: dict, dep: str | None = None, hauteur: int = 460) -> go.Figure:
    k = math.cos(math.radians(46.5))
    x, y = df["longitude"] * k, df["latitude"]
    pad = max(float(x.max() - x.min()), float(y.max() - y.min()), 0.08) * 0.12
    x0, x1, y0, y1 = x.min() - pad, x.max() + pad, y.min() - pad, y.max() + pad
    fig = go.Figure()
    for f in geo["features"]:
        code = f["properties"]["code"]
        actif = dep is not None and (code == dep or (dep == "20" and code in ("2A", "2B")))
        for anneau in _anneaux(f["geometry"]):
            xs = [a * k for a, _ in anneau]
            ys = [b for _, b in anneau]
            if max(xs) < x0 or min(xs) > x1 or max(ys) < y0 or min(ys) > y1:
                continue
            fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", fill="toself", hoverinfo="skip",
                                     fillcolor=CREME if actif else SABLE,
                                     line=dict(color=rgba(NOIR, 0.35) if actif else rgba(NOIR, 0.12), width=1)))
    lo, hi = float(df["prix"].quantile(0.05)), float(df["prix"].quantile(0.95))
    ordre = df.sort_values("prix", ascending=False)
    fig.add_trace(go.Scatter(
        x=ordre["longitude"] * k, y=ordre["latitude"], mode="markers",
        marker=dict(size=10, color=ordre["prix"], colorscale=ECHELLE_PRIX, cmin=lo, cmax=hi if hi > lo else lo + 0.01,
                    line=dict(color=NOIR, width=0.8),
                    colorbar=dict(thickness=10, len=0.5, outlinewidth=0, tickformat=".2f", x=1.0,
                                  title=dict(text="€/L", font=dict(color=NOIR, size=11)),
                                  tickfont=dict(color=NOIR, size=10))),
        customdata=np.stack([ordre["ville"], ordre["adresse"], ordre["jour"].dt.strftime("%d/%m")], axis=-1),
        hovertemplate="<b>%{marker.color:.3f} €/L</b><br>%{customdata[0]}<br>%{customdata[1]}<br>relevé du %{customdata[2]}<extra></extra>",
    ))
    theme(fig, hauteur)
    fig.update_xaxes(visible=False, range=[x0, x1])
    fig.update_yaxes(visible=False, range=[y0, y1], scaleanchor="x", scaleratio=1)
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), hovermode="closest")
    return fig
