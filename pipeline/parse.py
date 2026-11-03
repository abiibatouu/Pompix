"""Étape 2 : transformer le XML officiel en tables Parquet (couche 'bronze').

Structure du XML (simplifiée) :
    <pdv_liste>
      <pdv id="13001001" latitude="4329612" longitude="536895" cp="13001" pop="R">
        <adresse>...</adresse>
        <ville>MARSEILLE</ville>
        <horaires automate-24-24="1">...</horaires>
        <services><service>...</service></services>
        <prix nom="Gazole" id="1" maj="2026-11-03T08:12:00" valeur="1.789"/>
        <rupture id="2" nom="SP95" debut="2026-11-01T10:00:00" fin="" type="temporaire"/>
      </pdv>
    </pdv_liste>

Trois tables en sortie : stations, prix, ruptures.
Chaque table est écrite dans data/bronze/<table>/extraction_date=<AAAA-MM-JJ>/<feed>.parquet
(partition par date d'extraction, lisible directement par DuckDB avec hive_partitioning).

Usage :
    python -m pipeline.parse data/raw/jour/2026-11-03.xml
"""

from __future__ import annotations

import argparse
import logging
import re
import xml.etree.ElementTree as ET
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from .config import BRONZE_DIR, CARBURANTS, COORD_DIVISOR

log = logging.getLogger(__name__)

_DATE_IN_NAME = re.compile(r"(\d{4}-\d{2}-\d{2})")


def _to_float(value: str | None) -> float | None:
    if value is None or value.strip() == "":
        return None
    try:
        return float(value.replace(",", "."))
    except ValueError:
        return None


def _to_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def parse_xml(xml_path: Path) -> dict[str, pd.DataFrame]:
    """Lit le XML en streaming (iterparse) et renvoie {"stations": df, "prix": df, "ruptures": df}."""
    stations: list[dict] = []
    prix: list[dict] = []
    ruptures: list[dict] = []

    # iterparse évite de charger tout le fichier en mémoire (le flux 'annee' dépasse 100 Mo décompressé)
    for _, pdv in ET.iterparse(xml_path, events=("end",)):
        if pdv.tag != "pdv":
            continue

        station_id = pdv.get("id")
        lat = _to_float(pdv.get("latitude"))
        lon = _to_float(pdv.get("longitude"))
        horaires = pdv.find("horaires")
        services = [s.text for s in pdv.findall("services/service") if s.text]

        stations.append(
            {
                "station_id": station_id,
                "code_postal": pdv.get("cp"),
                "type_zone": pdv.get("pop"),  # R = route, A = autoroute
                "adresse": (pdv.findtext("adresse") or "").strip() or None,
                "ville": (pdv.findtext("ville") or "").strip() or None,
                "latitude": lat / COORD_DIVISOR if lat is not None else None,
                "longitude": lon / COORD_DIVISOR if lon is not None else None,
                "automate_24h": (horaires is not None and horaires.get("automate-24-24") == "1"),
                "services": ";".join(services) if services else None,
            }
        )

        for p in pdv.findall("prix"):
            carburant_id = int(p.get("id")) if p.get("id") else None
            prix.append(
                {
                    "station_id": station_id,
                    "carburant_id": carburant_id,
                    "carburant": p.get("nom") or CARBURANTS.get(carburant_id),
                    "prix": _to_float(p.get("valeur")),
                    "maj": _to_datetime(p.get("maj")),
                }
            )

        for r in pdv.findall("rupture"):
            carburant_id = int(r.get("id")) if r.get("id") else None
            ruptures.append(
                {
                    "station_id": station_id,
                    "carburant_id": carburant_id,
                    "carburant": r.get("nom") or CARBURANTS.get(carburant_id),
                    "debut": _to_datetime(r.get("debut")),
                    "fin": _to_datetime(r.get("fin")),
                    "type": r.get("type"),
                }
            )

        pdv.clear()  # libère la mémoire de l'élément traité

    df_stations = pd.DataFrame(stations)
    df_prix = pd.DataFrame(prix)
    df_ruptures = pd.DataFrame(
        ruptures, columns=["station_id", "carburant_id", "carburant", "debut", "fin", "type"]
    )
    log.info(
        "Parsé %s : %d stations, %d prix, %d ruptures",
        xml_path.name, len(df_stations), len(df_prix), len(df_ruptures),
    )
    return {"stations": df_stations, "prix": df_prix, "ruptures": df_ruptures}


def infer_extraction_date(xml_path: Path) -> date:
    """Déduit la date d'extraction du nom du fichier (AAAA-MM-JJ.xml), sinon aujourd'hui."""
    m = _DATE_IN_NAME.search(xml_path.stem)
    return date.fromisoformat(m.group(1)) if m else date.today()


def write_bronze(tables: dict[str, pd.DataFrame], feed: str, extraction_date: date) -> list[Path]:
    """Écrit chaque table en Parquet, partitionnée par date d'extraction."""
    written = []
    for name, df in tables.items():
        df = df.copy()
        df["feed"] = feed
        df["extraction_date"] = pd.Timestamp(extraction_date)
        target_dir = BRONZE_DIR / name / f"extraction_date={extraction_date.isoformat()}"
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"{feed}.parquet"
        df.to_parquet(target, index=False)
        log.info("Parquet écrit : %s (%d lignes)", target, len(df))
        written.append(target)
    return written


def parse_and_write(xml_path: Path) -> list[Path]:
    """Enchaîne parsing et écriture. Le feed est déduit du dossier parent (data/raw/<feed>/)."""
    feed = xml_path.parent.name
    tables = parse_xml(xml_path)
    return write_bronze(tables, feed, infer_extraction_date(xml_path))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("xml", type=Path, help="chemin du XML dans data/raw/<feed>/")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    for p in parse_and_write(args.xml):
        print(p)


if __name__ == "__main__":
    main()
