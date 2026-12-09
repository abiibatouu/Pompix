"""Étape 1 : télécharger le flux open data (zip contenant un XML) et l'archiver tel quel.

Usage :
    python -m pipeline.fetch --feed jour
    python -m pipeline.fetch --feed jour --date 20261101
    python -m pipeline.fetch --feed annee      # historique de l'année en cours (backfill)
"""

from __future__ import annotations

import argparse
import io
import logging
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

import requests

from .config import FEEDS, RAW_DIR

log = logging.getLogger(__name__)


def build_url(feed: str, day: str | None = None) -> str:
    """Construit l'URL du flux. `day` au format AAAAMMJJ (uniquement pour le flux 'jour')."""
    if feed not in FEEDS:
        raise ValueError(f"Flux inconnu : {feed} (attendu : {', '.join(FEEDS)})")
    url = FEEDS[feed]
    if day:
        if feed != "jour":
            raise ValueError("Le paramètre --date n'est valable que pour le flux 'jour'")
        datetime.strptime(day, "%Y%m%d")  # valide le format
        url = f"{url}/{day}"
    return url


def download_zip(url: str, timeout: int = 120) -> bytes:
    """Télécharge le zip et renvoie son contenu en mémoire."""
    log.info("Téléchargement de %s", url)
    headers = {"User-Agent": "pompix/0.1 (projet etudiant)"}
    resp = requests.get(url, headers=headers, timeout=timeout)
    resp.raise_for_status()
    return resp.content


def extract_xml(zip_bytes: bytes) -> tuple[str, bytes]:
    """Extrait le premier fichier .xml du zip. Renvoie (nom_du_fichier, contenu)."""
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        xml_names = [n for n in zf.namelist() if n.lower().endswith(".xml")]
        if not xml_names:
            raise RuntimeError(f"Aucun XML dans l'archive (contenu : {zf.namelist()})")
        name = xml_names[0]
        return name, zf.read(name)


def save_raw(feed: str, xml_bytes: bytes, extraction_date: date | None = None) -> Path:
    """Archive le XML dans data/raw/<feed>/<AAAA-MM-JJ>.xml (couche 'raw', jamais modifiée)."""
    extraction_date = extraction_date or date.today()
    target_dir = RAW_DIR / feed
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{extraction_date.isoformat()}.xml"
    target.write_bytes(xml_bytes)
    log.info("XML archivé : %s (%.1f Mo)", target, len(xml_bytes) / 1e6)
    return target


def fetch(feed: str = "jour", day: str | None = None) -> Path:
    """Enchaîne téléchargement, extraction et archivage. Renvoie le chemin du XML."""
    url = build_url(feed, day)
    zip_bytes = download_zip(url)
    _, xml_bytes = extract_xml(zip_bytes)
    extraction_date = datetime.strptime(day, "%Y%m%d").date() if day else None
    return save_raw(feed, xml_bytes, extraction_date)


def jours_manquants(aujourd_hui: date | None = None, fenetre: int = 30) -> list[date]:
    """Jours absents de data/raw/ sur la fenêtre du flux 'jour' (30 jours), hier inclus.

    Un jour est couvert s'il a son fichier data/raw/jour/<date>.xml, ou s'il est
    antérieur à la dernière extraction du flux 'annee' (qui contient toute l'année).
    """
    aujourd_hui = aujourd_hui or date.today()
    deja = {date.fromisoformat(f.stem) for f in (RAW_DIR / "jour").glob("*.xml")}
    annees = [date.fromisoformat(f.stem) for f in (RAW_DIR / "annee").glob("*.xml")]
    couvert_jusqua = max(annees) if annees else date.min
    debut = aujourd_hui - timedelta(days=fenetre - 1)
    return [
        debut + timedelta(days=i)
        for i in range(fenetre - 1)                      # jusqu'à hier : aujourd'hui = flux sans date
        if (debut + timedelta(days=i)) not in deja and (debut + timedelta(days=i)) >= couvert_jusqua
    ]


def rattraper(aujourd_hui: date | None = None, fenetre: int = 30) -> list[Path]:
    """Télécharge le flux du jour et rattrape les jours manquants.

    - trou plus ancien que la fenêtre de 30 jours : on recharge le flux 'annee' (tout l'historique) ;
    - sinon : un téléchargement /jour/AAAAMMJJ par jour manquant.
    Renvoie les XML téléchargés, à passer au parsing.
    """
    aujourd_hui = aujourd_hui or date.today()
    manquants = jours_manquants(aujourd_hui, fenetre)
    chemins: list[Path] = []
    trou_trop_ancien = manquants and manquants[0] <= aujourd_hui - timedelta(days=fenetre - 1)
    if trou_trop_ancien and len(manquants) > 3:
        log.warning("%d jours manquants, dont certains hors fenêtre : rechargement du flux annuel", len(manquants))
        chemins.append(fetch("annee"))
    else:
        for jour in manquants:
            log.info("Rattrapage du %s", jour)
            chemins.append(fetch("jour", jour.strftime("%Y%m%d")))
    chemins.append(fetch("jour"))
    return chemins


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--feed", default="jour", choices=list(FEEDS))
    parser.add_argument("--date", help="AAAAMMJJ, flux 'jour' uniquement (30 derniers jours)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    path = fetch(args.feed, args.date)
    print(path)


if __name__ == "__main__":
    main()
