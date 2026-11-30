from datetime import date

from facturation import regles
from facturation.vault import ecrire_page_vault
from tests.aides import client, facture, rien

J = date(2026, 11, 30)


def test_page_vault(cx, tmp_path):
    cid = client(cx)
    f1 = facture(cx, cid, lignes=(("T4 2024", 8130),))
    regles.valider(cx, f1, J, rien)
    f2 = facture(cx, cid, lignes=(("T1 2025", 8159),))
    regles.valider(cx, f2, J, rien)
    cx.execute("UPDATE factures SET paye_le='2026-12-02' WHERE id=?", (f2,))
    page = tmp_path / "factures.md"
    assert ecrire_page_vault(cx, page, date(2027, 1, 5)) is True
    texte = page.read_text()
    assert texte.startswith("---\ntype: suivi\nmis_a_jour: 2027-01-05\n---")
    assert "ne pas modifier à la main" in texte
    assert "Reste dû : 81,30" in texte
    lignes = [l for l in texte.splitlines() if l.startswith("| 2026-")]
    assert lignes[0].startswith("| 2026-002") and "Payée le 02/12/2026" in lignes[0]
    assert "En retard" in lignes[1]


def test_page_vault_dossier_absent(cx, tmp_path):
    assert ecrire_page_vault(cx, tmp_path / "absent" / "factures.md", J) is False
