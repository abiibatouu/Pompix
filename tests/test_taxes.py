import pytest

from src.taxes import decomposer


@pytest.mark.parametrize("carburant", ["Gazole", "SP95", "SP98", "E10"])
def test_somme_egale_au_prix(carburant):
    d = decomposer(2.236, carburant)
    assert sum(d.postes().values()) == pytest.approx(2.236)


def test_tva_corse_plus_faible():
    assert decomposer(2.2, "Gazole", corse=True).tva < decomposer(2.2, "Gazole").tva


def test_tva_20_pourcent_du_ht():
    d = decomposer(2.4, "Gazole")
    assert d.tva == pytest.approx((2.4 - d.tva) * 0.20)


def test_carburant_non_modelise():
    with pytest.raises(ValueError):
        decomposer(1.0, "E85")
