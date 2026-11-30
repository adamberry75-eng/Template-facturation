"""Les défauts trouvés par la relecture finale : chacun reproduit avant d'être corrigé."""
from datetime import date
from html import unescape

import pytest

from facturation import regles
from facturation.numeros import prochain_numero
from facturation.rangement import ranger
from tests.aides import client, facture, rien
from tests.test_app import _brouillon, _texte, app, web  # noqa: F401  (fixtures)

J = date(2026, 11, 30)


def _acompte(cx, cid, montant=10000, prestation="Concert du 12/10"):
    a = facture(cx, cid, lignes=(("Acompte", montant),), sorte="acompte", prestation=prestation)
    regles.valider(cx, a, J, rien)
    return a


def _finale(cx, cid, acomptes, total=100000):
    f = facture(cx, cid, lignes=(("Concert", total),))
    regles.deduire_acomptes(cx, f, acomptes)
    regles.valider(cx, f, J, rien)
    return f


# C1
def test_supprimer_ne_touche_pas_une_facture_validee(app, web):
    cx = app.config["CX"]
    cid = client(cx)
    a = _acompte(cx, cid)
    f = _finale(cx, cid, [a])
    r = web.post(f"/factures/{f}/supprimer", follow_redirects=True)
    assert "Brouillon supprimé" not in _texte(r)
    assert regles.totaux(cx, f)["deduit"] == 10000
    with pytest.raises(Exception):
        cx.execute("DELETE FROM acomptes_deduits WHERE facture_id = ?", (f,))


# C2
def test_echec_du_rangement_ne_laisse_aucun_fichier(cx, tmp_path):
    cid = client(cx)
    fid = facture(cx, cid)
    cx.execute("UPDATE factures SET piece_chemin = ? WHERE id = ?", (str(tmp_path / "disparue.pdf"), fid))
    nas = tmp_path / "NAS"
    nas.mkdir()
    with pytest.raises(OSError):
        regles.valider(cx, fid, J, lambda i: ranger(cx, i, nas))
    assert [p for p in nas.rglob("*") if p.is_file()] == []
    assert prochain_numero(cx, 2026) == "2026-001"


# I1
def test_acompte_annule_non_deductible(cx):
    cid = client(cx)
    a = _acompte(cx, cid)
    regles.annuler_par_avoir(cx, a, J, rien)
    f = facture(cx, cid)
    with pytest.raises(ValueError):
        regles.deduire_acomptes(cx, f, [a])


# I2, premier sens
def test_finale_annulee_libere_ses_acomptes(cx):
    cid = client(cx)
    a = _acompte(cx, cid)
    f = _finale(cx, cid, [a])
    regles.annuler_par_avoir(cx, f, J, rien)
    juste = facture(cx, cid, lignes=(("Concert", 90000),))
    regles.deduire_acomptes(cx, juste, [a])
    assert regles.totaux(cx, juste)["a_payer"] == 80000
    assert regles.totaux(cx, f)["deduit"] == 10000  # l'historique de la facture annulée reste


# I2, second sens
def test_acompte_deja_deduit_ne_s_annule_pas(cx):
    cid = client(cx)
    a = _acompte(cx, cid)
    _finale(cx, cid, [a])
    with pytest.raises(ValueError, match="déjà déduit"):
        regles.annuler_par_avoir(cx, a, J, rien)


# I3
def test_premier_numero_refuse_apres_une_facture(app, web):
    cid = client(app.config["CX"])
    web.post(f"/factures/{_brouillon(web, cid)}/valider")
    r = web.post("/reglages/champ", json={"champ": "premier_numero", "valeur": "50"})
    assert r.get_json()["ok"] is False


# I4
def test_brouillon_refuse_ne_laisse_rien(app, web):
    cx = app.config["CX"]
    a_client, b_client = client(cx, nom="A"), client(cx, nom="B")
    acompte = _acompte(cx, a_client)
    avant = cx.execute("SELECT count(*) FROM factures").fetchone()[0]
    r = web.post("/nouvelle", data={"client_id": b_client, "sorte": "facture", "libelle": ["x"],
                                    "date_prestation": [""], "montant": ["10"], "acomptes": [str(acompte)]})
    assert "autre client" in _texte(r)
    assert cx.execute("SELECT count(*) FROM factures").fetchone()[0] == avant


# I5
def test_chrome_en_panne_message_clair(app, web, monkeypatch):
    from facturation import pdf

    def panne(*_a, **_k):
        raise pdf.PdfImpossible("Chrome a échoué")
    monkeypatch.setattr("facturation.rangement.imprimer_pdf", panne)
    cid = client(app.config["CX"])
    r = web.post(f"/factures/{_brouillon(web, cid)}/valider", follow_redirects=True)
    assert r.status_code == 200
    assert "Le PDF n'a pas pu être fabriqué : la facture n'est pas validée." in _texte(r)


def test_chrome_absent_leve_pdf_impossible(monkeypatch, tmp_path):
    from facturation import pdf
    monkeypatch.setattr(pdf, "CHROME", str(tmp_path / "pas-de-chrome"))
    with pytest.raises(pdf.PdfImpossible):
        pdf.imprimer_pdf("<p>x</p>", tmp_path / "f.pdf")


# I6
def test_rang_de_l_acompte_par_prestation(cx):
    cid = client(cx)
    b1 = facture(cx, cid, lignes=(("Acompte", 100),), sorte="acompte", prestation="Concert A")
    b2 = facture(cx, cid, lignes=(("Acompte", 100),), sorte="acompte", prestation="Concert A")
    b3 = facture(cx, cid, lignes=(("Acompte", 100),), sorte="acompte", prestation="Concert B")
    for b in (b1, b2, b3):
        regles.valider(cx, b, J, rien)
    rangs = [cx.execute("SELECT rang_acompte FROM factures WHERE id=?", (b,)).fetchone()[0] for b in (b1, b2, b3)]
    assert rangs == [1, 2, 1]


# I7
def test_facture_validee_montre_le_pdf_emis(app, web):
    cid = client(app.config["CX"])
    fid = _brouillon(web, cid)
    web.post(f"/factures/{fid}/valider")
    page = _texte(web.get(f"/factures/{fid}/apercu"))
    assert f'src="/factures/{fid}/pdf"' in page
