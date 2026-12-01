from datetime import date
from html import unescape

from facturation import regles
from facturation.pdf import imprimer_pdf, rendre_html
from tests.aides import client, facture, rien

J = date(2026, 11, 30)


def _z0ne(cx):
    fid = facture(cx, client(cx), lignes=(("Redevance du 4e trimestre 2024", 8130),
                                          ("Redevance du 1er trimestre 2025", 8159)))
    regles.valider(cx, fid, J, rien)
    return fid


def test_rendre_html(cx):
    html = unescape(rendre_html(cx, _z0ne(cx)))
    for attendu in ("2026-001", "162,89", "SIREN", "123 456 789", regles.MENTIONS_TVA["franchise"],
                    "trois fois le taux d'intérêt légal", "FR76 0000", "W942011604", "Prestation de services"):
        assert attendu in html, attendu
    assert "FR87" not in html


def test_rendre_html_mention_non_assujettie(cx):
    cx.execute("UPDATE association SET mention_tva='non_assujettie'")
    assert regles.MENTIONS_TVA["non_assujettie"] in rendre_html(cx, _z0ne(cx))


def test_rendre_html_acomptes(cx):
    cid = client(cx)
    a = facture(cx, cid, lignes=(("Acompte n°1", 40600),), sorte="acompte", rang_acompte=1, prestation="Concert")
    regles.valider(cx, a, J, rien)
    html_a = unescape(rendre_html(cx, a))
    assert "Facture d'acompte n° 1" in html_a and "Concert" in html_a
    fin = facture(cx, cid, lignes=(("Concert", 101200),))
    regles.deduire_acomptes(cx, fin, [a])
    html = unescape(rendre_html(cx, fin))
    assert "Acompte 2026-001" in html and "606,00" in html


def test_rendre_html_brouillon(cx):
    fid = facture(cx, client(cx))
    assert "Aperçu — numéro attribué à la validation" in rendre_html(cx, fid)


def test_imprimer_pdf(tmp_path, cx):
    sortie = tmp_path / "f.pdf"
    imprimer_pdf(rendre_html(cx, _z0ne(cx)), sortie)
    assert sortie.read_bytes()[:4] == b"%PDF"


def test_huit_lignes_tiennent_sur_une_page(tmp_path, cx):
    import re
    cx.execute("UPDATE association SET contact='thomas@oumamirecords.com', telephone='06 30 04 88 12'")
    # Le cas réel le plus long : Diggers Factory, huit mois de redevances (allure E, validée le 2026-11-30).
    mois = ("mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
    lignes = tuple((f"Redevance {m} 2025", 7000) for m in mois)
    fid = facture(cx, client(cx), lignes=lignes)
    regles.valider(cx, fid, J, rien)
    sortie = tmp_path / "f.pdf"
    imprimer_pdf(rendre_html(cx, fid), sortie)
    assert len(re.findall(rb"/Type\s*/Page[^s]", sortie.read_bytes())) == 1


def test_rendre_html_comme_la_planche(cx):
    html = unescape(rendre_html(cx, _z0ne(cx)))
    assert "SIRET 919 523 456 00011" in html
    assert "SIREN 123 456 789" in html
    assert ("En cas de retard de paiement, pénalités au taux de trois fois le taux d'intérêt légal "
            "et indemnité forfaitaire de 40\u00a0€ pour frais de recouvrement") in html


def test_police_installee_dans_la_facture(cx):
    html = rendre_html(cx, _z0ne(cx))
    assert "fonts.googleapis.com" not in html
    assert "@font-face" in html and "data:font/woff2;base64," in html
