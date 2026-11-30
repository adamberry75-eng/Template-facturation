from facturation.premier_lancement import pre_remplir


def test_pre_remplir_une_seule_fois(tmp_path):
    from facturation.base import ouvrir
    cx = ouvrir(tmp_path / "f.db")
    pre_remplir(cx)
    pre_remplir(cx)
    assert cx.execute("SELECT count(*) FROM clients").fetchone()[0] == 6
    a = cx.execute("SELECT * FROM association").fetchone()
    assert (a["nom"], a["siret"], a["rna"], a["mention_tva"]) == ("Oumami Records", "91952345600011", "W942011604", "franchise")
    assert a["iban"] is None
    assert a["dossier_rangement"] == "/Volumes/Oumami_Records/Comptabilité/Factures/Envoyées"
    assert a["page_vault"].endswith("Oumami Vault/01-label/finances/factures.md")
    sppf = cx.execute("SELECT siren FROM clients WHERE nom='SPPF'").fetchone()[0]
    assert sppf is None


def test_pre_remplir_ne_touche_pas_une_association_remplie(cx):
    cx.execute("UPDATE association SET nom='Autre nom'")
    pre_remplir(cx)
    assert cx.execute("SELECT nom FROM association").fetchone()[0] == "Autre nom"
    assert cx.execute("SELECT count(*) FROM clients").fetchone()[0] == 0
