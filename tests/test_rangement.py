from datetime import date

import pytest

from facturation import regles
from facturation.rangement import ranger
from tests.aides import client, facture, rien

J = date(2026, 11, 30)


def test_ranger(cx, tmp_path):
    piece = tmp_path / "releve.pdf"
    piece.write_bytes(b"%PDF releve")
    fid = facture(cx, client(cx), lignes=(("T4 2024", 8130), ("T1 2025", 8159)))
    cx.execute("UPDATE factures SET piece_chemin=? WHERE id=?", (str(piece), fid))
    racine = tmp_path / "NAS"
    racine.mkdir()
    regles.valider(cx, fid, J, lambda i: ranger(cx, i, racine))
    pdf = racine / "2026" / "z0ne" / "2026-001 — z0ne — T4 2024, T1 2025.pdf"
    assert pdf.read_bytes()[:4] == b"%PDF"
    assert (racine / "2026" / "z0ne" / "2026-001 — pièce jointe.pdf").read_bytes() == b"%PDF releve"
    assert cx.execute("SELECT pdf_chemin FROM factures WHERE id=?", (fid,)).fetchone()[0] == str(pdf)


def test_ranger_nom_sur(cx, tmp_path):
    fid = facture(cx, client(cx, nom="A/B: Prod"), lignes=(("Cachet " + "x" * 80, 100),))
    regles.valider(cx, fid, J, lambda i: ranger(cx, i, tmp_path))
    (pdf,) = (tmp_path / "2026" / "A-B- Prod").glob("*.pdf")
    assert len(pdf.stem.split(" — ")[2]) <= 60


def test_ranger_nas_absent(cx, tmp_path):
    fid = facture(cx, client(cx))
    with pytest.raises(OSError):
        regles.valider(cx, fid, J, lambda i: ranger(cx, i, tmp_path / "absent"))
    assert cx.execute("SELECT statut FROM factures WHERE id=?", (fid,)).fetchone()[0] == "brouillon"
