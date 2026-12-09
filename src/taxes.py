"""Décomposition du prix à la pompe : matière première, distribution, accise, TVA.

Ce qui est exact :
  - TVA : 20 % (13 % en Corse), appliquée sur le prix hors TVA ;
  - accise sur les énergies (ex-TICPE), barème 2026 en €/L.
Ce qui est une hypothèse, affichée comme telle :
  - la part de la distribution (transport, stockage, marge, CEE), environ 17 % du prix
    à la pompe selon l'UFIP Énergies & Mobilités (relevé du 6 mars 2026).
Le reste du prix hors taxes est attribué à la matière première et au raffinage.
"""

from __future__ import annotations

from dataclasses import dataclass

SOURCE_URL = "https://www.connaissancedesenergies.org/fiche-pedagogique/structuration-des-prix-de-l-essence-et-du-gazole-france"
SOURCE_LIBELLE = "Connaissance des Énergies / UFIP Énergies & Mobilités, 2026"

# Accise 2026 en €/L (bulletin pétrolier de la Commission européenne, août 2026, et barème UFIP).
# E85 et GPLc ont des taux réduits spécifiques : non modélisés ici.
ACCISE_EUR_L = {
    "Gazole": 0.607,
    "SP95": 0.690,
    "SP98": 0.690,
    "E10": 0.670,
}
SIMULABLES = list(ACCISE_EUR_L)

TVA = 0.20
TVA_CORSE = 0.13
PART_DISTRIBUTION_DEFAUT = 0.17

POSTES = ["Matière première & raffinage", "Distribution & marge", "Accise (ex-TICPE)", "TVA"]
COULEURS_POSTES = {
    # palette bento : hors taxes en bleu et vert, taxes en jaune et rose
    "Matière première & raffinage": "#A8C0EB",
    "Distribution & marge": "#9CAF74",
    "Accise (ex-TICPE)": "#F3D36B",
    "TVA": "#F4B8DA",
}


@dataclass(frozen=True)
class Decomposition:
    prix: float
    matiere: float
    distribution: float
    accise: float
    tva: float

    @property
    def taxes(self) -> float:
        return self.accise + self.tva

    @property
    def part_taxes(self) -> float:
        return self.taxes / self.prix if self.prix else 0.0

    def postes(self) -> dict[str, float]:
        return {
            "Matière première & raffinage": self.matiere,
            "Distribution & marge": self.distribution,
            "Accise (ex-TICPE)": self.accise,
            "TVA": self.tva,
        }


def decomposer(prix: float, carburant: str, corse: bool = False,
               part_distribution: float = PART_DISTRIBUTION_DEFAUT) -> Decomposition:
    """Décompose un prix TTC au litre. La somme des quatre postes vaut exactement `prix`."""
    if carburant not in ACCISE_EUR_L:
        raise ValueError(f"Carburant non modélisé : {carburant}")
    taux = TVA_CORSE if corse else TVA
    tva = prix * taux / (1 + taux)
    accise = ACCISE_EUR_L[carburant]
    distribution = prix * part_distribution
    matiere = max(prix - tva - accise - distribution, 0.0)
    # Si le prix est trop bas pour l'hypothèse, la distribution absorbe l'écart
    distribution = prix - tva - accise - matiere
    return Decomposition(prix=prix, matiere=matiere, distribution=distribution, accise=accise, tva=tva)
