"""Tests du parsing XML (lancer avec : pytest)."""

from pathlib import Path

import pytest

from pipeline import parse
from pipeline.fetch import build_url

FIXTURE = Path(__file__).parent / "fixtures" / "echantillon.xml"


@pytest.fixture(scope="module")
def tables():
    return parse.parse_xml(FIXTURE)


def test_nombre_de_lignes(tables):
    assert len(tables["stations"]) == 4
    assert len(tables["prix"]) == 9
    assert len(tables["ruptures"]) == 2


def test_coordonnees_converties(tables):
    marseille = tables["stations"].set_index("station_id").loc["13001001"]
    assert marseille["latitude"] == pytest.approx(43.29612)
    assert marseille["longitude"] == pytest.approx(5.36895)
    assert marseille["automate_24h"] is True or marseille["automate_24h"] == True  # noqa: E712
    assert "Station de gonflage" in marseille["services"]


def test_coordonnees_manquantes_donnent_null(tables):
    paris = tables["stations"].set_index("station_id").loc["75015004"]
    assert paris["latitude"] is None or paris["latitude"] != paris["latitude"]  # None ou NaN


def test_prix_vide_donne_null(tables):
    prix = tables["prix"]
    ligne = prix[(prix.station_id == "75015004") & (prix.carburant == "Gazole")].iloc[0]
    assert ligne["prix"] is None or ligne["prix"] != ligne["prix"]


def test_prix_et_date_parses(tables):
    prix = tables["prix"]
    ligne = prix[(prix.station_id == "69003003") & (prix.carburant == "GPLc")].iloc[0]
    assert ligne["prix"] == pytest.approx(1.049)
    assert ligne["maj"].year == 2026 and ligne["maj"].month == 10


def test_rupture_en_cours_sans_fin(tables):
    r = tables["ruptures"]
    en_cours = r[r.fin.isna()]
    assert len(en_cours) == 1
    assert en_cours.iloc[0]["carburant"] == "E85"


def test_build_url():
    assert build_url("jour") == "https://donnees.roulez-eco.fr/opendata/jour"
    assert build_url("jour", "20261101") == "https://donnees.roulez-eco.fr/opendata/jour/20261101"
    with pytest.raises(ValueError):
        build_url("annee", "20261101")
    with pytest.raises(ValueError):
        build_url("inconnu")
