"""Les petits défauts de la relecture, et le rangement décidé pour le NAS le 2026-11-30."""
from datetime import date

import pytest

from facturation import regles
from facturation.base import ouvrir
from facturation.rangement import ranger
from tests.aides import client, facture, rien
from tests.test_app import _brouillon, _texte, app, web  # noqa: F401

J = date(2026, 11, 30)


# rangement final du NAS (2026-11-30) : Factures/<Client>/, à plat, la date de la facture en tête
def test_rangement_client_puis_annee(cx, tmp_path):
    fid = facture(cx, client(cx), lignes=(("T4 2024", 8130),))
    regles.valider(cx, fid, J, lambda i: ranger(cx, i, tmp_path))
    assert (tmp_path / "2026" / "2026-001 — Facture — z0ne.pdf").exists()


def test_migration_du_reglage_de_rangement(tmp_path):
    from facturation.premier_lancement import pre_remplir
    cx = ouvrir(tmp_path / "f.db")
    pre_remplir(cx)
    assert cx.execute("SELECT dossier_rangement FROM association").fetchone()[0] == \
        "/Volumes/Oumami_Records/Comptabilité/Factures"
    assert cx.execute("SELECT count(*) FROM clients WHERE nom = 'À Facettes - ADCEP'").fetchone()[0] == 1


def test_migration_d_une_base_deja_remplie(tmp_path):
    import sqlite3
    from facturation import base
    chemin = tmp_path / "ancienne.db"
    cx = ouvrir(chemin)
    cx.execute("DELETE FROM migrations WHERE version IN ('004_rangement_envoyees', '005_rangement_par_client')")
    cx.execute("UPDATE association SET dossier_rangement = '/Volumes/Oumami_Records/Comptabilité/Factures'")
    cx.execute("UPDATE association SET dossier_rangement = '/Volumes/Oumami_Records/Comptabilité/Factures/Envoyées'")
    cx.execute("INSERT INTO clients(nom) VALUES ('Association À Facettes – ADCEP')")
    cx.close()
    cx = ouvrir(chemin)
    assert cx.execute("SELECT dossier_rangement FROM association").fetchone()[0] == "/Volumes/Oumami_Records/Comptabilité/Factures"
    assert cx.execute("SELECT nom FROM clients").fetchone()[0] == "À Facettes - ADCEP"


# m1
def test_code_postal_et_ville_exiges(cx):
    cid = client(cx)
    cx.execute("UPDATE clients SET ville = NULL WHERE id = ?", (cid,))
    cx.execute("UPDATE association SET code_postal = NULL")
    manques = regles.champs_manquants(cx, facture(cx, cid))
    assert "ville du client" in manques and "Réglages : code postal de l'association" in manques


# m2 + m3
def test_double_envoi_un_seul_brouillon(app, web):
    cid = client(app.config["CX"])
    donnees = {"client_id": cid, "sorte": "facture", "libelle": ["x"], "date_prestation": [""],
               "montant": ["10"], "jeton": "abc123"}
    r1 = web.post("/nouvelle", data=donnees)
    r2 = web.post("/nouvelle", data=donnees)
    assert r1.headers["Location"] == r2.headers["Location"]
    assert app.config["CX"].execute("SELECT count(*) FROM factures").fetchone()[0] == 1


# m4
def test_brouillon_d_avoir_orphelin_ne_bloque_pas(cx):
    fid = facture(cx, client(cx))
    regles.valider(cx, fid, J, rien)
    cx.execute("INSERT INTO factures(sorte, client_id, avoir_de, jeton) VALUES ('avoir', 1, ?, 'orphelin')", (fid,))
    assert regles.annuler_par_avoir(cx, fid, J, rien) == "2026-002"
    assert cx.execute("SELECT count(*) FROM factures WHERE avoir_de = ?", (fid,)).fetchone()[0] == 1


# m5
def test_paiement_controle(app, web):
    cx = app.config["CX"]
    fid = _brouillon(web, client(cx))
    web.post(f"/factures/{fid}/valider")
    web.post(f"/factures/{fid}/payee", data={"paye_le": "pas-une-date"})
    assert cx.execute("SELECT paye_le FROM factures WHERE id=?", (fid,)).fetchone()[0] is None
    web.post(f"/factures/{fid}/avoir")
    avoir = cx.execute("SELECT id FROM factures WHERE sorte='avoir'").fetchone()[0]
    web.post(f"/factures/{avoir}/payee", data={"paye_le": "2026-12-01"})
    web.post(f"/factures/{fid}/payee", data={"paye_le": "2026-12-01"})
    assert cx.execute("SELECT count(*) FROM factures WHERE paye_le IS NOT NULL").fetchone()[0] == 0
    assert web.get("/").status_code == 200


# m6
def test_echeance_illisible_et_facture_inconnue(app, web):
    cid = client(app.config["CX"])
    r = web.post("/nouvelle", data={"client_id": cid, "sorte": "facture", "libelle": ["x"],
                                    "date_prestation": [""], "montant": ["10"], "echeance_choisie": "demain"})
    assert "Échéance illisible" in _texte(r)
    assert web.get("/factures/999/apercu").status_code == 404
    assert web.get("/factures/999/avoir").status_code == 404


# m7
def test_reglage_client_inconnu(web):
    r = web.post("/clients/champ", json={"id": 999, "champ": "nom", "valeur": "X"})
    assert r.get_json()["ok"] is False


# m8
def test_formulaire_venu_d_un_autre_site(app, web):
    cid = client(app.config["CX"])
    fid = _brouillon(web, cid)
    r = web.post(f"/factures/{fid}/valider", headers={"Origin": "https://site-piege.example"})
    assert r.status_code == 403
    assert app.config["CX"].execute("SELECT statut FROM factures WHERE id=?", (fid,)).fetchone()[0] == "brouillon"


# m9
def test_avoir_sans_echeance_et_acompte_sans_numero_d_ordre_en_brouillon(cx):
    from html import unescape
    from facturation.pdf import rendre_html
    cid = client(cx)
    fid = facture(cx, cid)
    regles.valider(cx, fid, J, rien)
    regles.annuler_par_avoir(cx, fid, J, rien)
    avoir = cx.execute("SELECT id FROM factures WHERE sorte='avoir'").fetchone()[0]
    assert "Échéance" not in unescape(rendre_html(cx, avoir))
    a = facture(cx, cid, sorte="acompte", prestation="Concert")
    html = unescape(rendre_html(cx, a))
    assert "Facture d'acompte" in html and "n° 1" not in html
