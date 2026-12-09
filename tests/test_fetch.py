"""Tests de la détection des jours manquants (sans réseau)."""

from datetime import date

from pipeline import fetch


def _raw(tmp_path, monkeypatch, jours=(), annee=()):
    for d in jours:
        (tmp_path / "jour").mkdir(exist_ok=True)
        (tmp_path / "jour" / f"{d}.xml").write_text("x")
    for d in annee:
        (tmp_path / "annee").mkdir(exist_ok=True)
        (tmp_path / "annee" / f"{d}.xml").write_text("x")
    monkeypatch.setattr(fetch, "RAW_DIR", tmp_path)


def test_aucun_manquant(tmp_path, monkeypatch):
    _raw(tmp_path, monkeypatch, jours=["2026-12-07", "2026-12-08"], annee=["2026-12-07"])
    assert fetch.jours_manquants(date(2026, 12, 9)) == []


def test_trou_de_deux_jours(tmp_path, monkeypatch):
    _raw(tmp_path, monkeypatch, jours=["2026-12-05"], annee=["2026-12-05"])
    assert fetch.jours_manquants(date(2026, 12, 9)) == [
        date(2026, 12, 6), date(2026, 12, 7), date(2026, 12, 8)]


def test_annee_couvre_le_passe(tmp_path, monkeypatch):
    _raw(tmp_path, monkeypatch, annee=["2026-12-08"])
    assert fetch.jours_manquants(date(2026, 12, 9)) == [date(2026, 12, 8)]
