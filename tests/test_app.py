from datetime import date
from html import unescape

import pytest

from facturation.app import creer_app
from tests.aides import client

J = date(2026, 11, 30)


@pytest.fixture
def app(tmp_path):
    app = creer_app(tmp_path / "app.db", aujourd_hui=lambda: J, dossier_pieces=tmp_path / "pieces")
    nas = tmp_path / "NAS"
    nas.mkdir()
    vault = tmp_path / "vault"
    vault.mkdir()
    cx = app.config["CX"]
    cx.execute("UPDATE association SET nom='Oumami Records', adresse='21 rue de la Santé', code_postal='94120', "
               "ville='Fontenay-sous-Bois', siret='91952345600011', rna='W942011604', iban='FR76 0000', bic='X', "
               "dossier_rangement=?, page_vault=?", (str(nas), str(vault / "factures.md")))
    app.config["TESTING"] = True
    return app


@pytest.fixture
def web(app):
    return app.test_client()


def _texte(r):
    return unescape(r.get_data(as_text=True))


def _brouillon(web, client_id, montant="81,30"):
    r = web.post("/nouvelle", data={"client_id": client_id, "sorte": "facture",
                                    "libelle": ["Redevance du 4e trimestre 2024"], "date_prestation": [""],
                                    "montant": [montant]})
    assert r.status_code == 302, _texte(r)
    return int(r.headers["Location"].split("/")[2])


def test_liste_vide(web):
    assert "Aucune facture pour l'instant" in _texte(web.get("/"))


def test_parcours_complet(app, web, tmp_path):
    cid = client(app.config["CX"])
    fid = _brouillon(web, cid)
    assert "Aperçu — numéro attribué à la validation" in _texte(web.get(f"/factures/{fid}/facture.html"))
    r = web.post(f"/factures/{fid}/valider", follow_redirects=True)
    assert "Facture 2026-001 validée et rangée" in _texte(r)
    assert list((tmp_path / "NAS" / "2026").glob("2026-001 — Facture — z0ne.pdf"))
    assert "2026-001" in (tmp_path / "vault" / "factures.md").read_text()
    page = _texte(web.get("/"))
    assert "Reste dû" in page and "81,30" in page
    assert web.get(f"/factures/{fid}/pdf").data[:4] == b"%PDF"


def test_montant_illisible(app, web):
    cid = client(app.config["CX"])
    r = web.post("/nouvelle", data={"client_id": cid, "sorte": "facture", "libelle": ["x"],
                                    "date_prestation": [""], "montant": ["abc"]})
    assert r.status_code == 200 and "Montant illisible" in _texte(r)


def test_filtre_en_retard(app, web):
    cx = app.config["CX"]
    cid = client(cx)
    web.post(f"/factures/{_brouillon(web, cid)}/valider")
    assert "2026-001" in _texte(web.get("/?etat=a_payer"))
    assert "Aucune facture ne correspond à ce filtre" in _texte(web.get("/?etat=en_retard"))


def test_payee_puis_annulee(app, web):
    cid = client(app.config["CX"])
    fid = _brouillon(web, cid)
    web.post(f"/factures/{fid}/valider")
    web.post(f"/factures/{fid}/payee", data={"paye_le": "2026-12-02"})
    assert "Payée le 02/12/2026" in _texte(web.get("/"))
    web.post(f"/factures/{fid}/non_payee")
    assert "Payée le" not in _texte(web.get("/"))


def test_reglages_champ_refuse(web):
    r = web.post("/reglages/champ", json={"champ": "statut", "valeur": "x"})
    assert r.get_json()["ok"] is False


def test_reglages_champ_enregistre(app, web):
    r = web.post("/reglages/champ", json={"champ": "telephone", "valeur": "06 00 00 00 00"})
    assert r.get_json() == {"ok": True, "mot": "Enregistré"}
    assert app.config["CX"].execute("SELECT telephone FROM association").fetchone()[0] == "06 00 00 00 00"


def test_reglages_premier_numero(app, web):
    r = web.post("/reglages/champ", json={"champ": "premier_numero", "valeur": "7"})
    assert r.get_json()["ok"] is True
    cid = client(app.config["CX"])
    r = web.post(f"/factures/{_brouillon(web, cid)}/valider", follow_redirects=True)
    assert "Facture 2026-007" in _texte(r)


def test_clients_champ(app, web):
    cid = client(app.config["CX"])
    assert web.post("/clients/champ", json={"id": cid, "champ": "siren", "valeur": "999999999"}).get_json()["ok"]
    assert web.post("/clients/champ", json={"id": cid, "champ": "id", "valeur": "3"}).get_json()["ok"] is False
    r = web.post("/clients", data={"nom": "SPPF"}, follow_redirects=True)
    assert "SPPF" in _texte(r)


def test_valider_sans_siren(app, web):
    cid = client(app.config["CX"], siren=None)
    r = web.post(f"/factures/{_brouillon(web, cid)}/valider", follow_redirects=True)
    assert "SIREN ou RNA du client" in _texte(r)
    assert app.config["CX"].execute("SELECT count(*) FROM factures WHERE numero IS NOT NULL").fetchone()[0] == 0


def test_valider_nas_absent(app, web, tmp_path):
    app.config["CX"].execute("UPDATE association SET dossier_rangement=?", (str(tmp_path / "absent"),))
    cid = client(app.config["CX"])
    r = web.post(f"/factures/{_brouillon(web, cid)}/valider", follow_redirects=True)
    assert "Le NAS ne répond pas : la facture n'est pas validée. Vérifie Tailscale, puis réessaie." in _texte(r)
    assert app.config["CX"].execute("SELECT count(*) FROM factures WHERE numero IS NOT NULL").fetchone()[0] == 0


def test_valider_vault_absent(app, web, tmp_path):
    app.config["CX"].execute("UPDATE association SET page_vault=?", (str(tmp_path / "absent" / "f.md"),))
    cid = client(app.config["CX"])
    r = web.post(f"/factures/{_brouillon(web, cid)}/valider", follow_redirects=True)
    assert "Facture validée. La page du vault n'a pas pu être mise à jour." in _texte(r)


def test_avoir(app, web):
    cid = client(app.config["CX"])
    fid = _brouillon(web, cid)
    web.post(f"/factures/{fid}/valider")
    assert "Ce n'est ni une pénalité ni un paiement" in _texte(web.get(f"/factures/{fid}/avoir"))
    r = web.post(f"/factures/{fid}/avoir", follow_redirects=True)
    assert "Avoir 2026-002 créé" in _texte(r)
    assert "Annulée" in _texte(web.get("/"))


def test_acompte_puis_finale(app, web):
    cid = client(app.config["CX"], nom="À Facettes")
    r = web.post("/nouvelle", data={"client_id": cid, "sorte": "acompte", "prestation": "Concert du 12/10",
                                    "libelle": ["Acompte à la signature"], "date_prestation": [""],
                                    "montant": ["406"]})
    aid = int(r.headers["Location"].split("/")[2])
    web.post(f"/factures/{aid}/valider")
    r = web.post("/nouvelle", data={"client_id": cid, "sorte": "facture", "libelle": ["Concert"],
                                    "date_prestation": ["2026-10-12"], "montant": ["1012"],
                                    "acomptes": [str(aid)]})
    fid = int(r.headers["Location"].split("/")[2])
    assert "606,00" in _texte(web.get(f"/factures/{fid}/facture.html"))


def test_requetes_simultanees(app):
    """Le serveur sert plusieurs requêtes à la fois : la connexion partagée ne doit pas se mélanger."""
    from concurrent.futures import ThreadPoolExecutor
    cx = app.config["CX"]
    web = app.test_client()
    cid = client(cx)
    for _ in range(6):
        web.post(f"/factures/{_brouillon(web, cid)}/valider")

    def charger(_):
        return _texte(app.test_client().get("/"))

    with ThreadPoolExecutor(8) as pool:
        pages = list(pool.map(charger, range(40)))
    assert all(p.count("<td>z0ne</td>") == 6 for p in pages)


def test_erreur_garde_les_lignes(app, web):
    cid = client(app.config["CX"])
    r = web.post("/nouvelle", data={"client_id": cid, "sorte": "facture",
                                    "libelle": ["T2 2026", "T3 2026"], "date_prestation": ["", ""],
                                    "montant": ["71,39", ""]})
    page = _texte(r)
    assert "Montant manquant (ligne « T3 2026 »)" in page
    assert 'value="T3 2026"' in page and 'value="71,39"' in page


def test_corriger_ouvre_un_brouillon_rempli(app, web):
    cid = client(app.config["CX"])
    fid = _brouillon(web, cid, montant="81,30")
    web.post(f"/factures/{fid}/valider")
    assert "Corriger" in _texte(web.get(f"/factures/{fid}/apercu"))
    page = _texte(web.get(f"/factures/{fid}/avoir"))
    assert "Corriger la facture" in page and "Annuler sans la refaire" in page
    r = web.post(f"/factures/{fid}/avoir", data={"corriger": "1"})
    neuf = int(r.headers["Location"].split("/")[2])
    assert r.headers["Location"].endswith(f"/factures/{neuf}/modifier")
    page = _texte(web.get(r.headers["Location"]))
    assert "81,30" in page and "Avoir 2026-002 créé" in page


def test_validation_sauvegarde_la_base(app, web, tmp_path):
    cid = client(app.config["CX"])
    web.post(f"/factures/{_brouillon(web, cid)}/valider")
    assert (tmp_path / "Sauvegarde de l'app de facturation" / "facturation.db").exists()


def test_police_installee_dans_l_app(app, web):
    assert "fonts.googleapis.com" not in _texte(web.get("/"))
    assert web.get("/static/polices/inter-latin.woff2").status_code == 200
