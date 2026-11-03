"""Paramètres communs du pipeline (chemins, URLs, référentiels)."""

from pathlib import Path

# Racine du projet = dossier parent de pipeline/
ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"          # fichiers XML tels que téléchargés (jamais modifiés)
BRONZE_DIR = DATA_DIR / "bronze"    # Parquet brut, une partition par date d'extraction
DUCKDB_PATH = DATA_DIR / "carburants.duckdb"

# Open data officiel, licence Etalab 2.0 : https://www.prix-carburants.gouv.fr/rubrique/opendata/
BASE_URL = "https://donnees.roulez-eco.fr/opendata"
FEEDS = {
    # état instantané (toutes les stations, dernier prix connu), ~1 Mo
    "instantane": f"{BASE_URL}/instantane",
    # flux du jour (prix mis à jour dans la journée), ~1 Mo ; /jour/AAAAMMJJ pour les 30 derniers jours
    "jour": f"{BASE_URL}/jour",
    # stock de l'année en cours (historique complet depuis le 1er janvier), ~15 Mo, mis à jour à 5h
    "annee": f"{BASE_URL}/annee",
}

# Identifiants de carburants utilisés dans le XML officiel
CARBURANTS = {
    1: "Gazole",
    2: "SP95",
    3: "E85",
    4: "GPLc",
    5: "E10",
    6: "SP98",
}

# Les coordonnées du XML sont multipliées par 100 000
COORD_DIVISOR = 100_000
