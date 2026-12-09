"""Composants HTML : sidebar, en-tête, cartes bento, liste de stations en pilules, encarts."""

from __future__ import annotations

from html import escape

import pandas as pd
import streamlit as st

from . import fmt
from .style import NOIR
from .taxes import COULEURS_POSTES, Decomposition

GITHUB = "https://github.com/abiibatouu/pompix"

ICONE = (f'<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="{NOIR}" stroke-width="2" '
         'stroke-linecap="round" stroke-linejoin="round"><path d="M4 21V5a2 2 0 0 1 2-2h7a2 2 0 0 1 2 2v16"/>'
         '<path d="M3 21h13"/><path d="M7 8h5"/><path d="M15 10h1.5a1.5 1.5 0 0 1 1.5 1.5V16a1.5 1.5 0 0 0 3 0V8.5L18 6"/></svg>')


def html(s: str) -> None:
    st.markdown(s, unsafe_allow_html=True)


def bento(couleur: str, nom: str):
    """Carte bento pleine (jaune, rose, vert, bleu). La clé, unique, devient la classe CSS st-key-bento-<couleur>-<nom>."""
    return st.container(key=f"bento-{couleur}-{nom}")


def carte(nom: str):
    """Carte neutre sable, pour les détails sous la grille."""
    return st.container(key=f"carte-{nom}")


# ---------------------------------------------------------------- sidebar

def sidebar_logo() -> None:
    html(f'<div class="sb-logo"><div class="sb-mark">{ICONE}</div><div class="sb-name">Pompix</div></div>')


def sidebar_label(texte: str) -> None:
    html(f'<div class="sb-label">{texte}</div>')


def sidebar_pied(meta: dict, statut: str) -> None:
    html(f"""<div class="sb-foot"><span class="sb-dot"></span><b>{statut}</b><br>
    Données au {fmt.date_longue(meta['date_max'])}<br>
    Pipeline quotidien à 6h00 · {meta.get('tests_ok', '—')}/{meta.get('tests_total', '—')} tests dbt<br>
    <a href="{GITHUB}" target="_blank" style="color:#F6F3EC">Code source →</a></div>""")


# ---------------------------------------------------------------- page

def entete(titre: str, sous_titre: str, pastille: str) -> None:
    html(f'<div class="hd"><div><div class="hd-title">{titre}</div><div class="hd-sub">{sous_titre}</div></div>'
         f'<div class="hd-pill">{pastille}</div></div>')


def tete_carte(titre: str, tag: str = "") -> None:
    t = f'<span class="b-tag">{tag}</span>' if tag else ""
    html(f'<div class="b-head"><div class="b-title">{titre}</div>{t}</div>')


def stats(items: list[tuple[str, str, str]], grand: bool = False) -> None:
    """items : (valeur, unité, libellé)."""
    cls = "b-val xl" if grand else "b-val"
    blocs = "".join(
        f'<div class="b-stat"><div class="{cls}">{v}<span class="b-unit">{u}</span></div><div class="b-lab">{l}</div></div>'
        for v, u, l in items)
    html(f'<div class="b-stats">{blocs}</div>')


def note(texte: str) -> None:
    html(f'<div class="b-note">{texte}</div>')


def section(titre: str, texte: str = "") -> None:
    html(f'<div class="sec-title">{titre}</div>' + (f'<div class="sec-text">{texte}</div>' if texte else ""))


def titre_carte(titre: str, sous_titre: str = "") -> None:
    html(f'<div class="c-title">{titre}</div>' + (f'<div class="c-sub">{sous_titre}</div>' if sous_titre else ""))


def liste_stations(df: pd.DataFrame, n: int = 12) -> None:
    lignes = []
    for i, r in enumerate(df.head(n).itertuples(), start=1):
        meilleur = " best" if i == 1 else ""
        lignes.append(
            f'<div class="row"><div class="row-rank">{i}</div>'
            f'<div style="min-width:0"><div class="row-name">{escape(r.ville)}</div>'
            f'<div class="row-addr">{escape(r.adresse)}</div></div>'
            f'<span class="row-tag">{escape(str(r.type_zone).capitalize())} · {fmt.date_courte(r.jour)}</span>'
            f'<span class="row-price{meilleur}">{fmt.prix(r.prix)}</span></div>')
    html("".join(lignes))


def cartes_decomposition(dec: Decomposition) -> None:
    blocs = "".join(
        f'<div class="split" style="background:{COULEURS_POSTES[nom]}"><div class="split-name">{escape(nom)}</div>'
        f'<div class="split-val">{fmt.nombre(val, 3)} €</div>'
        f'<div class="split-pct">{fmt.pct(val / dec.prix * 100, signe=False)} du prix</div></div>'
        for nom, val in dec.postes().items())
    html(f'<div class="split-grid">{blocs}</div>')


def flux_pipeline() -> None:
    etapes = [("Open data", "XML officiel"), ("Raw", "archive"), ("Bronze", "Parquet"),
              ("Silver", "dbt"), ("Gold", "étoile"), ("App", "service")]
    html('<div class="flow">' + '<span class="flow-arrow">→</span>'.join(
        f'<span class="flow-step"><b>{a}</b> · {b}</span>' for a, b in etapes) + "</div>")


def pied_de_page(meta: dict) -> None:
    html(f"""<div class="ft"><span>Source : <a href="https://www.prix-carburants.gouv.fr/rubrique/opendata/" target="_blank">prix-carburants.gouv.fr</a>
    · Licence Ouverte Etalab 2.0 · métropole et Corse</span><span>Pompix · Abibatou Ndiaye · export du {meta.get('genere_le', '')[:10]}</span></div>""")
