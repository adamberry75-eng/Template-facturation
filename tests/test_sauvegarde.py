import sqlite3
from datetime import date

from facturation.sauvegarde import DOSSIER, sauvegarder
from tests.aides import client


def test_sauvegarder_copie_la_base_a_cote_des_factures(cx, tmp_path):
    client(cx, nom="z0ne")
    factures = tmp_path / "Factures"
    factures.mkdir()
    assert sauvegarder(cx, factures, date(2026, 12, 1))
    for nom in ("facturation.db", "facturation-2026-12.db"):
        copie = sqlite3.connect(tmp_path / DOSSIER / nom)
        assert copie.execute("SELECT nom FROM clients").fetchall() == [("z0ne",)]
    assert not list((tmp_path / DOSSIER).glob(".*"))


def test_sauvegarder_garde_une_copie_par_mois(cx, tmp_path):
    factures = tmp_path / "Factures"
    factures.mkdir()
    sauvegarder(cx, factures, date(2026, 12, 1))
    sauvegarder(cx, factures, date(2027, 1, 3))
    noms = sorted(p.name for p in (tmp_path / DOSSIER).iterdir())
    assert noms == ["facturation-2026-12.db", "facturation-2027-01.db", "facturation.db"]


def test_sauvegarder_nas_absent(cx, tmp_path):
    assert sauvegarder(cx, tmp_path / "absent" / "Factures", date(2026, 12, 1)) is False
