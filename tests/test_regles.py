from datetime import date

import pytest

from facturation import regles
from facturation.numeros import prochain_numero
from tests.aides import client, facture, rien

J = date(2026, 11, 30)


def test_mentions():
    assert regles.MENTIONS_TVA["franchise"] == "TVA non applicable, article 293 B du CGI"
    assert "trois fois le taux d'intérêt légal" in regles.MENTIONS_PAIEMENT
    assert "40 €" in regles.MENTIONS_PAIEMENT
    assert "Pas d'escompte" in regles.MENTIONS_PAIEMENT


def test_client_sans_siren_ni_rna(cx):
    fid = facture(cx, client(cx, siren=None))
    assert "SIREN ou RNA du client" in regles.champs_manquants(cx, fid)
    with pytest.raises(regles.FactureIncomplete):
        regles.valider(cx, fid, J, rien)
    assert prochain_numero(cx, 2026) == "2026-001"


def test_facture_sans_ligne(cx):
    fid = facture(cx, client(cx), lignes=())
    assert "au moins une ligne" in regles.champs_manquants(cx, fid)


def test_client_avec_rna_seul(cx):
    fid = facture(cx, client(cx, siren=None, rna="W751234567"))
    assert regles.valider(cx, fid, J, rien) == "2026-001"


def test_valider_pose_dates(cx):
    fid = facture(cx, client(cx))
    regles.valider(cx, fid, J, rien)
    f = cx.execute("SELECT * FROM factures WHERE id=?", (fid,)).fetchone()
    assert (f["date_facture"], f["echeance"], f["statut"]) == ("2026-11-30", "2026-12-30", "validee")


def test_echeance_choisie(cx):
    fid = facture(cx, client(cx), echeance_choisie="2026-12-07")
    regles.valider(cx, fid, J, rien)
    assert cx.execute("SELECT echeance FROM factures WHERE id=?", (fid,)).fetchone()[0] == "2026-12-07"


def test_echeance_au_dela_du_delai_refusee(cx):
    fid = facture(cx, client(cx), echeance_choisie="2027-01-15")
    assert "Échéance au-delà du délai de paiement" in regles.champs_manquants(cx, fid)


def test_valider_deux_fois_meme_jeton(cx):
    fid = facture(cx, client(cx))
    assert regles.valider(cx, fid, J, rien) == "2026-001"
    assert regles.valider(cx, fid, J, rien) == "2026-001"
    assert prochain_numero(cx, 2026) == "2026-002"


def test_apres_qui_echoue_ne_consomme_rien(cx):
    fid = facture(cx, client(cx))

    def nas_absent(_):
        raise OSError("NAS absent")

    with pytest.raises(OSError):
        regles.valider(cx, fid, J, nas_absent)
    f = cx.execute("SELECT statut, numero FROM factures WHERE id=?", (fid,)).fetchone()
    assert (f["statut"], f["numero"]) == ("brouillon", None)
    assert prochain_numero(cx, 2026) == "2026-001"


def test_facture_validee_immuable(cx):
    fid = facture(cx, client(cx))
    regles.valider(cx, fid, J, rien)
    with pytest.raises(Exception):
        cx.execute("UPDATE lignes SET montant_centimes=1 WHERE facture_id=?", (fid,))
    with pytest.raises(Exception):
        cx.execute("DELETE FROM factures WHERE id=?", (fid,))
    with pytest.raises(Exception):
        cx.execute("UPDATE factures SET client_id=client_id WHERE id=?", (fid,))
    cx.execute("UPDATE factures SET paye_le='2026-12-01' WHERE id=?", (fid,))  # le paiement reste notable


def _acompte(cx, cid, montant, rang):
    fid = facture(cx, cid, lignes=((f"Acompte n°{rang}", montant),), sorte="acompte",
                  rang_acompte=rang, prestation="Prestation Kashama du 12/10/2024")
    regles.valider(cx, fid, J, rien)
    return fid


def test_acomptes(cx):
    cid = client(cx, nom="À Facettes")
    a1, a2 = _acompte(cx, cid, 40600, 1), _acompte(cx, cid, 30000, 2)
    fin = facture(cx, cid, lignes=(("Prestation Kashama du 12/10/2024", 101200),))
    regles.deduire_acomptes(cx, fin, [a1, a2])
    t = regles.totaux(cx, fin)
    assert (t["total"], t["deduit"], t["a_payer"]) == (101200, 70600, 30600)
    assert [a["numero"] for a in t["acomptes"]] == ["2026-001", "2026-002"]
    autre = facture(cx, cid, lignes=(("x", 100),))
    with pytest.raises(ValueError):
        regles.deduire_acomptes(cx, autre, [a1])


def test_acompte_d_un_autre_client(cx):
    a = _acompte(cx, client(cx, nom="A"), 1000, 1)
    fin = facture(cx, client(cx, nom="B"))
    with pytest.raises(ValueError):
        regles.deduire_acomptes(cx, fin, [a])


def test_acompte_non_valide_refuse(cx):
    cid = client(cx)
    a = facture(cx, cid, sorte="acompte", rang_acompte=1)
    fin = facture(cx, cid)
    with pytest.raises(ValueError):
        regles.deduire_acomptes(cx, fin, [a])


def test_etats(cx):
    cid = client(cx)
    fid = facture(cx, cid)
    assert regles.etat(cx, fid, J) == "brouillon"
    regles.valider(cx, fid, J, rien)
    assert regles.etat(cx, fid, J) == "a_payer"
    assert regles.etat(cx, fid, date(2026, 12, 31)) == "en_retard"
    cx.execute("UPDATE factures SET paye_le='2026-12-01' WHERE id=?", (fid,))
    assert regles.etat(cx, fid, date(2026, 12, 31)) == "payee"


def test_avoir(cx):
    cid = client(cx)
    fid = facture(cx, cid, lignes=(("a", 8130), ("b", 8159)))
    regles.valider(cx, fid, J, rien)
    assert regles.total_du(cx, J) == 16289
    numero = regles.annuler_par_avoir(cx, fid, J, rien)
    assert numero == "2026-002"
    assert regles.etat(cx, fid, J) == "annulee"
    avoir = cx.execute("SELECT id FROM factures WHERE numero='2026-002'").fetchone()[0]
    assert regles.totaux(cx, avoir)["total"] == -16289
    assert regles.total_du(cx, J) == 0
    with pytest.raises(ValueError):
        regles.annuler_par_avoir(cx, fid, J, rien)


def test_avoir_d_un_brouillon_refuse(cx):
    fid = facture(cx, client(cx))
    with pytest.raises(ValueError):
        regles.annuler_par_avoir(cx, fid, J, rien)


def test_reglages_incomplets(cx):
    cx.execute("UPDATE association SET siret=NULL WHERE id=1")
    fid = facture(cx, client(cx))
    assert "Réglages : SIRET de l'association" in regles.champs_manquants(cx, fid)


def test_corriger_cree_l_avoir_et_un_brouillon_rempli(cx):
    cid = client(cx)
    fid = facture(cx, cid, lignes=(("Redevance T1 2026", 2299), ("Redevance T2 2026", 7139)))
    cx.execute("UPDATE lignes SET date_prestation='2026-03-31' WHERE facture_id=? AND libelle='Redevance T1 2026'", (fid,))
    regles.valider(cx, fid, J, rien)
    numero_avoir, neuf = regles.corriger(cx, fid, J, rien)
    assert numero_avoir == "2026-002"
    assert regles.etat(cx, fid, J) == "annulee"
    f = cx.execute("SELECT * FROM factures WHERE id=?", (neuf,)).fetchone()
    assert (f["statut"], f["sorte"], f["client_id"], f["numero"]) == ("brouillon", "facture", cid, None)
    lignes = [tuple(l) for l in cx.execute(
        "SELECT libelle, date_prestation, montant_centimes FROM lignes WHERE facture_id=? ORDER BY id", (neuf,))]
    assert lignes == [("Redevance T1 2026", "2026-03-31", 2299), ("Redevance T2 2026", None, 7139)]


def test_corriger_reprend_les_acomptes_deduits(cx):
    cid = client(cx)
    a = facture(cx, cid, lignes=(("Acompte", 40600),), sorte="acompte", prestation="Concert")
    regles.valider(cx, a, J, rien)
    fin = facture(cx, cid, lignes=(("Concert", 101200),))
    regles.deduire_acomptes(cx, fin, [a])
    regles.valider(cx, fin, J, rien)
    _, neuf = regles.corriger(cx, fin, J, rien)
    assert regles.totaux(cx, neuf)["a_payer"] == 101200 - 40600
