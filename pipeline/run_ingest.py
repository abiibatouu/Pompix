"""Point d'entrée : exécute tout le pipeline d'ingestion (fetch -> parse -> load).

Usage :
    python -m pipeline.run_ingest --rattrapage     # flux du jour + jours manquants (mode Airflow / GitHub Actions)
    python -m pipeline.run_ingest                  # flux du jour
    python -m pipeline.run_ingest --feed annee     # backfill : historique de l'année en cours
    python -m pipeline.run_ingest --feed jour --date 20261101
"""

from __future__ import annotations

import argparse
import logging

from .config import FEEDS
from .fetch import fetch, rattraper
from .load import connect, create_bronze_views, summary
from .parse import parse_and_write


def run(feed: str = "jour", day: str | None = None, show_summary: bool = True) -> None:
    xml_path = fetch(feed, day)
    parse_and_write(xml_path)
    with connect() as con:
        create_bronze_views(con)
        if show_summary:
            summary(con)


def rattrapage() -> list:
    """Télécharge le flux du jour et tout ce qui manque (flux annuel si le trou dépasse 30 jours), puis parse."""
    return [p for xml in rattraper() for p in parse_and_write(xml)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--feed", default="jour", choices=list(FEEDS))
    parser.add_argument("--date", help="AAAAMMJJ, flux 'jour' uniquement")
    parser.add_argument("--no-summary", action="store_true")
    parser.add_argument("--rattrapage", action="store_true", help="flux du jour + jours manquants, sans résumé")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.rattrapage:
        rattrapage()
    else:
        run(args.feed, args.date, show_summary=not args.no_summary)


if __name__ == "__main__":
    main()
