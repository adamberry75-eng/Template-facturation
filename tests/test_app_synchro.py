"""Les écrans de la synchronisation : bandeau sans NAS, refus de valider, écran des deux Mac."""
import os
import sqlite3
from datetime import date, datetime
from html import unescape
from pathlib import Path

import pytest

from facturation.app import creer_app
from facturation.sauvegarde import DOSSIER
from tests.aides import client

J = date(2026, 12, 7)
T = datetime(2026, 12, 7, 10, 0)


def _app(tmp_path, nom, nas):
    app = creer_app(tmp_path / nom / "facturation.db", aujourd_hui=lambda: J, maintenant=lambda: T,
                    dossier_pieces=tmp_path / nom / "pieces", machine=nom, delai_synchro=0)
    app.config["CX"].execute(
        "UPDATE association SET nom='Oumami Records', adresse='21 rue de la Santé', code_postal='94120', "
        "ville='Fontenay-sous-Bois', siret='91952345600011', rna='W942011604', iban='FR76 0000', bic='X', "
        "dossier_rangement=?", (str(nas),))
    app.config["TESTING"] = True
    return app


@pytest.fixture
def nas(tmp_path):
    dossier = tmp_path / "NAS" / "Factures"
    dossier.mkdir(parents=True)
    return dossier


@pytest.fixture
def imac(tmp_path, nas):
    return _app(tmp_path, "iMac", nas)


@pytest.fixture
def macbook(tmp_path, nas):
    return _app(tmp_path, "MacBook", nas)


def _texte(r):
    return unescape(r.get_data(as_text=True))


def _brouillon(web, client_id):
    r = web.post("/nouvelle", data={"client_id": client_id, "sorte": "facture", "libelle": ["Redevances 2025"],
                                    "date_prestation": [""], "montant": ["120"]})
    assert r.status_code == 302, _texte(r)
    return int(r.headers["Location"].split("/")[2])


def _sans_nas(app, web, tmp_path, **donnees):
    """Un changement fait pendant que le NAS ne répond pas (Tailscale coupé)."""
    cx = app.config["CX"]
    vrai = cx.execute("SELECT dossier_rangement FROM association").fetchone()[0]
    cx.execute("UPDATE association SET dossier_rangement=?", (str(tmp_path / "coupe" / "Factures"),))
    web.post("/clients", data=donnees)
    cx.execute("UPDATE association SET dossier_rangement=?", (vrai,))


def _numeros(app):
    return [r[0] for r in app.config["CX"].execute("SELECT numero FROM factures WHERE numero IS NOT NULL")]


def test_bandeau_base_neuve_sans_nas(tmp_path):
    app = _app(tmp_path, "MacBook", tmp_path / "absent" / "Factures")
    page = _texte(app.test_client().get("/"))
    assert "Le NAS ne répond pas : ce Mac n'a encore jamais vu les factures. Connecte le NAS, puis réessaie." in page
    assert 'href="/?verifier=1"' in page


def test_bandeau_quand_le_nas_disparait(imac, tmp_path):
    web = imac.test_client()
    assert "Le NAS ne répond pas" not in _texte(web.get("/"))
    imac.config["CX"].execute("UPDATE association SET dossier_rangement=?", (str(tmp_path / "absent" / "F"),))
    page = _texte(web.get("/"))
    assert ("Le NAS ne répond pas : tu vois les factures telles qu'elles étaient le 7 décembre à 10 h 00. "
            "Tu peux faire des brouillons ; pour valider, connecte le NAS.") in page
    assert "Réessayer" in page


def test_un_brouillon_part_sur_le_nas(imac, nas):
    cid = client(imac.config["CX"])
    _brouillon(imac.test_client(), cid)
    copie = sqlite3.connect(nas.parent / DOSSIER / "facturation.db")
    assert copie.execute("SELECT count(*) FROM factures").fetchone()[0] == 1


def test_refus_quand_le_nas_a_avance(imac, macbook):
    a, b = imac.test_client(), macbook.test_client()
    cid = client(imac.config["CX"], nom="SPPF")
    fid = _brouillon(a, cid)
    b.get("/")  # le MacBook reprend la base, brouillon compris
    b.post("/clients", data={"nom": "Persona Grata"})  # le MacBook avance le NAS
    r = a.post(f"/factures/{fid}/valider", follow_redirects=True)
    assert ("L'autre Mac a changé les factures depuis tout à l'heure : l'app a repris sa version. "
            "Rien n'est validé — relis la facture, puis valide à nouveau.") in _texte(r)
    assert _numeros(imac) == []
    assert "Persona Grata" in _texte(a.get("/clients"))
    a.post(f"/factures/{fid}/valider")
    assert _numeros(imac) == ["2026-001"]


def test_jamais_deux_fois_le_meme_numero(imac, macbook):
    a, b = imac.test_client(), macbook.test_client()
    cid = client(imac.config["CX"], nom="SPPF")
    f1 = _brouillon(a, cid)
    f2 = _brouillon(a, cid)
    b.get("/")
    a.post(f"/factures/{f1}/valider")
    b.post(f"/factures/{f2}/valider")  # refusé : le NAS a avancé, le MacBook reprend
    b.post(f"/factures/{f2}/valider")
    assert _numeros(imac) == ["2026-001"]
    assert sorted(_numeros(macbook)) == ["2026-001", "2026-002"]


def test_ecran_des_deux_mac(imac, macbook, nas, tmp_path):
    a, b = imac.test_client(), macbook.test_client()
    a.get("/")
    b.get("/")
    _sans_nas(macbook, b, tmp_path, nom="Persona Grata")
    a.post("/clients", data={"nom": "SPPF"})
    r = b.get("/")
    assert r.status_code == 302 and r.headers["Location"].endswith("/deux-mac")
    page = _texte(b.get("/deux-mac"))
    for mot in ("Les deux Mac ont changé chacun de leur côté", "À refaire", "Gardé", "Persona Grata", "SPPF",
                "Reprendre la version du NAS", "Ce Mac (MacBook)", "venu de l'iMac"):
        assert mot in page, mot
    r = b.post("/deux-mac/reprendre")
    assert r.status_code == 302 and r.headers["Location"].endswith("/")
    clients = _texte(b.get("/clients"))
    assert "SPPF" in clients and "Persona Grata" not in clients
    assert list((nas.parent / DOSSIER).glob("facturation-ecartee-*.db"))


def test_validation_en_cours_sur_l_autre_mac(imac, nas):
    web = imac.test_client()
    fid = _brouillon(web, client(imac.config["CX"]))
    (nas.parent / DOSSIER / ".validation-en-cours").write_text(str(datetime.now().timestamp()))
    r = web.post(f"/factures/{fid}/valider", follow_redirects=True)
    assert "L'autre Mac est en train de valider une facture : réessaie dans une minute." in _texte(r)
    assert _numeros(imac) == []


def test_app_trop_vieille(imac, macbook):
    imac.config["CX"].execute("INSERT INTO migrations VALUES ('999_futur')")
    imac.test_client().post("/clients", data={"nom": "SPPF"})
    page = _texte(macbook.test_client().get("/"))
    assert ("La version du NAS vient d'une app plus récente : mets l'app à jour sur ce Mac (GitHub Desktop), "
            "puis rouvre-la.") in page


def test_page_du_vault_sur_un_autre_compte(imac, tmp_path, monkeypatch):
    maison = tmp_path / "maison"
    (maison / "vault").mkdir(parents=True)
    monkeypatch.setattr(Path, "home", lambda: maison)
    imac.config["CX"].execute("UPDATE association SET page_vault='/Users/quelquun/vault/factures.md'")
    web = imac.test_client()
    web.post(f"/factures/{_brouillon(web, client(imac.config['CX']))}/valider")
    assert (maison / "vault" / "factures.md").exists()


def test_deux_validations_en_meme_temps(imac, macbook):
    """Les deux Mac valident à la même seconde : un seul numéro sort, l'autre Mac attend ou reprend."""
    import threading
    a, b = imac.test_client(), macbook.test_client()
    cid = client(imac.config["CX"], nom="SPPF")
    f1, f2 = _brouillon(a, cid), _brouillon(a, cid)
    b.get("/")
    depart = threading.Barrier(2)
    reponses = {}

    def valider(nom, web, fid):
        depart.wait()
        reponses[nom] = _texte(web.post(f"/factures/{fid}/valider", follow_redirects=True))

    fils = [threading.Thread(target=valider, args=("a", a, f1)), threading.Thread(target=valider, args=("b", b, f2))]
    for f in fils:
        f.start()
    for f in fils:
        f.join()
    sortis = _numeros(imac) + _numeros(macbook)
    assert sortis.count("2026-001") == 1 and len(sortis) == 1
    perdant = reponses["b"] if _numeros(imac) else reponses["a"]
    assert OCCUPE_OU_REPRIS(perdant)


def OCCUPE_OU_REPRIS(texte):
    return ("L'autre Mac est en train de valider une facture" in texte
            or "L'autre Mac a changé les factures depuis tout à l'heure" in texte)


def test_changement_depuis_une_page_restee_ouverte(imac, macbook):
    """Le NAS a avancé pendant que la page était ouverte : l'app reprend d'abord, puis note le changement."""
    a, b = imac.test_client(), macbook.test_client()
    cid = client(imac.config["CX"], nom="SPPF")
    fid = _brouillon(a, cid)
    a.post(f"/factures/{fid}/valider")
    b.get("/")
    a.post("/clients", data={"nom": "Mazette"})
    r = b.post(f"/factures/{fid}/payee", data={"paye_le": "2026-12-07"})
    assert not r.headers["Location"].endswith("/deux-mac")
    assert b.get("/").status_code == 200
    assert "Mazette" in _texte(b.get("/clients"))
    assert "Payée le 07/12/2026" in _texte(a.get("/"))


def test_reglage_pendant_le_conflit(imac, macbook, tmp_path):
    a, b = imac.test_client(), macbook.test_client()
    a.get("/")
    b.get("/")
    _sans_nas(macbook, b, tmp_path, nom="Persona Grata")
    a.post("/clients", data={"nom": "SPPF"})
    r = b.post("/reglages/champ", json={"champ": "telephone", "valeur": "06"})
    assert r.get_json() == {"ok": False, "mot": "Les deux Mac ont changé : recharge la page"}
