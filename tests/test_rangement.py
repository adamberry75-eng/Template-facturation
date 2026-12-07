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
    pdf = racine / "2026" / "2026-001 — Facture — z0ne.pdf"
    assert pdf.read_bytes()[:4] == b"%PDF"
    assert (racine / "2026" / "2026-001 — pièce jointe.pdf").read_bytes() == b"%PDF releve"
    assert cx.execute("SELECT pdf_chemin FROM factures WHERE id=?", (fid,)).fetchone()[0] == str(pdf)


def test_ranger_nom_sur(cx, tmp_path):
    fid = facture(cx, client(cx, nom="A/B: Prod"), lignes=(("Cachet " + "x" * 80, 100),))
    regles.valider(cx, fid, J, lambda i: ranger(cx, i, tmp_path))
    (pdf,) = (tmp_path / "2026").glob("*.pdf")
    assert pdf.name == "2026-001 — Facture — A-B- Prod.pdf"


def test_ranger_acompte_et_avoir(cx, tmp_path):
    cid = client(cx)
    a = facture(cx, cid, sorte="acompte", prestation="Concert")
    regles.valider(cx, a, J, lambda i: ranger(cx, i, tmp_path))
    regles.annuler_par_avoir(cx, a, J, lambda i: ranger(cx, i, tmp_path))
    noms = sorted(p.name for p in (tmp_path / "2026").glob("*.pdf"))
    assert noms == ["2026-001 — Facture d'acompte — z0ne.pdf", "2026-002 — Avoir — z0ne.pdf"]


def test_ranger_nas_absent(cx, tmp_path):
    fid = facture(cx, client(cx))
    with pytest.raises(OSError):
        regles.valider(cx, fid, J, lambda i: ranger(cx, i, tmp_path / "absent"))
    assert cx.execute("SELECT statut FROM factures WHERE id=?", (fid,)).fetchone()[0] == "brouillon"


def test_ranger_refuse_un_pdf_existant(cx, tmp_path):
    """Un PDF qui porte déjà ce numéro sur le NAS (posé par l'autre Mac) n'est jamais écrasé."""
    fid = facture(cx, client(cx))
    (tmp_path / "2026").mkdir()
    existant = tmp_path / "2026" / "2026-001 — Facture — z0ne.pdf"
    existant.write_bytes(b"%PDF de l'autre Mac")
    with pytest.raises(FileExistsError):
        regles.valider(cx, fid, J, lambda i: ranger(cx, i, tmp_path))
    assert existant.read_bytes() == b"%PDF de l'autre Mac"
    assert cx.execute("SELECT statut FROM factures WHERE id=?", (fid,)).fetchone()[0] == "brouillon"


def test_piece_prise_sur_le_nas(cx, tmp_path):
    """La pièce d'un brouillon fait sur l'autre Mac est prise dans la copie du NAS."""
    from facturation.sauvegarde import dossier_nas
    racine = tmp_path / "NAS" / "Factures"
    racine.mkdir(parents=True)
    sur_le_nas = dossier_nas(racine) / "pieces"
    sur_le_nas.mkdir(parents=True)
    (sur_le_nas / "7-abc123.pdf").write_bytes(b"%PDF releve")
    fid = facture(cx, client(cx))
    cx.execute("UPDATE factures SET piece_chemin=? WHERE id=?", ("/Users/autre/Library/pieces/7-abc123.pdf", fid))
    regles.valider(cx, fid, J, lambda i: ranger(cx, i, racine))
    assert (racine / "2026" / "2026-001 — pièce jointe.pdf").read_bytes() == b"%PDF releve"
