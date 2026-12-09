"""Formats français : virgule décimale, espace fine pour les milliers, mois en toutes lettres."""

from __future__ import annotations

from datetime import date

import pandas as pd

MOIS_COURT = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
MOIS_LONG = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
             "septembre", "octobre", "novembre", "décembre"]


def nombre(x: float, decimales: int = 3) -> str:
    s = f"{x:,.{decimales}f}"
    return s.replace(",", " ").replace(".", ",")


def prix(x: float, decimales: int = 3) -> str:
    return f"{nombre(x, decimales)} €/L"


def euros(x: float, decimales: int = 2) -> str:
    return f"{nombre(x, decimales)} €"


def entier(x: int) -> str:
    return f"{int(x):,}".replace(",", " ")


def pct(x: float, decimales: int = 1, signe: bool = True) -> str:
    s = f"{x:+.{decimales}f}" if signe else f"{x:.{decimales}f}"
    return s.replace(".", ",") + " %"


def centimes(x_euros: float, signe: bool = True) -> str:
    c = x_euros * 100
    s = f"{c:+.1f}" if signe else f"{c:.1f}"
    return s.replace(".", ",") + " c"


def date_longue(d) -> str:
    d = pd.Timestamp(d)
    jour = "1er" if d.day == 1 else str(d.day)
    return f"{jour} {MOIS_LONG[d.month - 1]} {d.year}"


def date_courte(d) -> str:
    d = pd.Timestamp(d)
    return f"{d.day} {MOIS_COURT[d.month - 1]}"


def de_mois(d) -> str:
    """« d'avril », « de juin » : élision devant voyelle."""
    m = MOIS_LONG[pd.Timestamp(d).month - 1]
    return f"d'{m}" if m[0] in "aeiouo" else f"de {m}"


def mois_court(d) -> str:
    return MOIS_COURT[pd.Timestamp(d).month - 1]


def as_date(x) -> date:
    return pd.Timestamp(x).date()


def millions(x: float, decimales: int = 2) -> str:
    return f"{nombre(x / 1e6, decimales)} M"
