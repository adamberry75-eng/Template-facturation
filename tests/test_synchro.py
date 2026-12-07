"""La synchronisation par la copie du NAS : le tampon décide, jamais l'horloge."""
import sqlite3
from datetime import datetime

import pytest

from facturation import synchro
from facturation.base import migrer, ouvrir
from facturation.sauvegarde import DOSSIER, sauvegarder
from tests.aides import client, facture

T = datetime(2026, 12, 7, 10, 0)


@pytest.fixture
def nas(tmp_path):
    dossier = tmp_path / "NAS" / "Factures"
    dossier.mkdir(parents=True)
    return dossier


def mac(tmp_path, nom):
    return ouvrir(tmp_path / nom / "facturation.db")


def noms(cx):
    return [r[0] for r in cx.execute("SELECT nom FROM clients ORDER BY nom")]


def ligne(cx):
    return cx.execute("SELECT * FROM synchro WHERE id = 1").fetchone()


def copie_du_nas(nas):
    return sqlite3.connect(nas.parent / DOSSIER / "facturation.db")


def test_nas_sans_copie_recoit_la_base(cx, nas):
    client(cx, nom="z0ne")
    assert synchro.synchroniser(cx, nas, T) == "envoye"
    assert copie_du_nas(nas).execute("SELECT nom FROM clients").fetchall() == [("z0ne",)]


def test_meme_tampon_sans_changement(cx, nas):
    synchro.synchroniser(cx, nas, T)
    assert synchro.synchroniser(cx, nas, T) == "a_jour"


def test_meme_tampon_avec_changement_envoie(tmp_path, nas):
    a, b = mac(tmp_path, "imac"), mac(tmp_path, "macbook")
    synchro.synchroniser(a, nas, T)
    synchro.synchroniser(b, nas, T)
    client(a, nom="SPPF")
    synchro.marquer_change(a, "iMac", T)
    assert synchro.synchroniser(a, nas, T) == "envoye"
    assert ligne(a)["a_envoyer"] == 0
    assert synchro.synchroniser(b, nas, T) == "repris"
    assert noms(b) == ["SPPF"]


def test_base_neuve_reprend_le_nas(tmp_path, nas):
    a = mac(tmp_path, "imac")
    client(a, nom="z0ne")
    synchro.synchroniser(a, nas, T)
    b = mac(tmp_path, "macbook")
    assert synchro.synchroniser(b, nas, T) == "repris"
    assert noms(b) == ["z0ne"]
    assert synchro.synchroniser(b, nas, T) == "a_jour"


def test_les_deux_ont_change(tmp_path, nas):
    a, b = mac(tmp_path, "imac"), mac(tmp_path, "macbook")
    synchro.synchroniser(a, nas, T)
    synchro.synchroniser(b, nas, T)
    client(a, nom="SPPF")
    synchro.marquer_change(a, "iMac", T)
    synchro.synchroniser(a, nas, T)
    client(b, nom="Persona Grata")
    synchro.marquer_change(b, "MacBook", T)
    assert synchro.synchroniser(b, nas, T) == "conflit"
    assert noms(b) == ["Persona Grata"]
    assert noms(copie_du_nas(nas)) == ["SPPF"]


def test_nas_absent(cx, tmp_path):
    assert synchro.synchroniser(cx, tmp_path / "absent" / "Factures", T) == "sans_nas"


def test_copie_d_avant_la_migration(tmp_path, nas):
    """L'iMac a validé avant la synchronisation : sa base et l'ancienne copie du NAS sont la même."""
    chemin = tmp_path / "imac" / "facturation.db"
    a = ouvrir(chemin)
    cid = client(a)
    fid = facture(a, cid)
    a.execute("UPDATE factures SET statut = 'validee', numero = '2026-001' WHERE id = ?", (fid,))
    a.execute("DROP TABLE synchro")
    a.execute("DELETE FROM migrations WHERE version = '006_synchro'")
    sauvegarder(a, nas, T.date())
    migrer(a)
    assert synchro.synchroniser(a, nas, T) == "envoye"
    b = mac(tmp_path, "macbook")
    assert synchro.synchroniser(b, nas, T) == "repris"
    assert b.execute("SELECT numero FROM factures").fetchall()[0][0] == "2026-001"


def test_base_neuve_face_a_une_copie_d_avant_la_migration(tmp_path, nas):
    a = ouvrir(tmp_path / "imac" / "facturation.db")
    client(a, nom="z0ne")
    a.execute("DROP TABLE synchro")
    a.execute("DELETE FROM migrations WHERE version = '006_synchro'")
    sauvegarder(a, nas, T.date())
    b = mac(tmp_path, "macbook")
    assert synchro.synchroniser(b, nas, T) == "repris"
    assert noms(b) == ["z0ne"]


def test_envoi_rate_garde_la_marque(cx, nas, monkeypatch):
    synchro.synchroniser(cx, nas, T)
    avant = ligne(cx)["jeton"]
    synchro.marquer_change(cx, "iMac", T)
    monkeypatch.setattr(synchro, "sauvegarder", lambda *a: False)
    assert synchro.envoyer(cx, nas, T) is False
    assert ligne(cx)["a_envoyer"] == 1
    assert ligne(cx)["jeton"] == avant


def test_nas_plus_recent_que_l_app(tmp_path, nas):
    a = mac(tmp_path, "imac")
    client(a, nom="z0ne")
    a.execute("INSERT INTO migrations VALUES ('999_futur')")
    synchro.synchroniser(a, nas, T)
    b = mac(tmp_path, "macbook")
    assert synchro.synchroniser(b, nas, T) == "app_trop_vieille"
    assert noms(b) == []


def test_reprise_applique_les_migrations_manquantes(tmp_path, nas):
    a = ouvrir(tmp_path / "imac" / "facturation.db")
    client(a, nom="z0ne")
    a.execute("DROP TABLE synchro")
    a.execute("DELETE FROM migrations WHERE version = '006_synchro'")
    sauvegarder(a, nas, T.date())
    b = mac(tmp_path, "macbook")
    synchro.synchroniser(b, nas, T)
    assert ligne(b) is not None


def test_marquer_change_note_le_mac_et_l_heure(cx):
    synchro.marquer_change(cx, "MacBook", T)
    assert (ligne(cx)["a_envoyer"], ligne(cx)["par"], ligne(cx)["change_le"]) == (1, "MacBook", "2026-12-07T10:00")


def test_deuxieme_verrou_refuse(nas):
    with synchro.verrou_validation(nas, T):
        with pytest.raises(synchro.ValidationEnCours):
            with synchro.verrou_validation(nas, T):
                pass
    with synchro.verrou_validation(nas, T):
        pass


def test_verrou_abandonne_est_repris(nas):
    from datetime import timedelta
    verrou = synchro.verrou_validation(nas, T)
    verrou.__enter__()  # un Mac qui s'est éteint en pleine validation
    with synchro.verrou_validation(nas, T + timedelta(seconds=301)):
        pass


def test_verrou_sans_nas(tmp_path):
    with pytest.raises(synchro.NasAbsent):
        with synchro.verrou_validation(tmp_path / "absent" / "Factures", T):
            pass


def test_les_pieces_partent_avec_la_base(cx, nas, tmp_path):
    piece = tmp_path / "pieces" / "1-abc123.pdf"
    piece.parent.mkdir()
    piece.write_bytes(b"%PDF releve")
    fid = facture(cx, client(cx))
    cx.execute("UPDATE factures SET piece_chemin=? WHERE id=?", (str(piece), fid))
    synchro.synchroniser(cx, nas, T)
    assert (nas.parent / DOSSIER / "pieces" / "1-abc123.pdf").read_bytes() == b"%PDF releve"


@pytest.fixture
def deux_mac(tmp_path, nas):
    """L'iMac et le MacBook partent de la même base, envoyée sur le NAS."""
    a = mac(tmp_path, "imac")
    cid = client(a, nom="z0ne")
    client(a, nom="Diggers Factory")
    payee = facture(a, cid, lignes=(("Redevances T1 à T3 2026", 19406),))
    a.execute("UPDATE factures SET statut='validee', numero='2026-001', date_facture='2026-11-30', "
              "echeance='2026-12-30' WHERE id=?", (payee,))
    synchro.synchroniser(a, nas, T)
    b = mac(tmp_path, "macbook")
    synchro.synchroniser(b, nas, T)
    return a, b


def test_differences(deux_mac, nas):
    a, b = deux_mac
    # Sur l'iMac, avec le NAS : une facture validée, un client modifié.
    diggers = a.execute("SELECT id FROM clients WHERE nom='Diggers Factory'").fetchone()[0]
    f = facture(a, diggers, lignes=(("Redevances d'octobre 2026", 4500),))
    a.execute("UPDATE factures SET statut='validee', numero='2026-002' WHERE id=?", (f,))
    synchro.marquer_change(a, "iMac", T)
    synchro.synchroniser(a, nas, T)
    # Sur le MacBook, sans le NAS : un brouillon, un paiement, un réglage, un client modifié.
    sppf = client(b, nom="SPPF")
    facture(b, sppf, lignes=(("Redevances 2025", 12000),))
    b.execute("UPDATE factures SET paye_le='2026-12-02' WHERE numero='2026-001'")
    b.execute("UPDATE association SET telephone='06 00 00 00 00'")
    b.execute("UPDATE clients SET ville='Lyon' WHERE nom='z0ne'")
    synchro.marquer_change(b, "MacBook", T)
    assert synchro.synchroniser(b, nas, T) == "conflit"

    c = synchro.differences(b, nas)
    ici = {(d.titre, d.quoi, d.montant) for d in c.ici}
    assert ici == {
        ("SPPF — Redevances 2025", "Brouillon créé", 12000),
        ("2026-001 z0ne", "Paiement noté le 02/12/2026", 19406),
        ("SPPF", "Client ajouté", None),
        ("z0ne", "Client modifié", None),
        ("Réglages", "Téléphone changé", None),
    }
    assert {(d.titre, d.quoi, d.montant) for d in c.nas} == {
        ("2026-002 Diggers Factory — Redevances d'octobre 2026", "Facture validée", 4500)}
    assert (c.ici_par, c.nas_par) == ("MacBook", "iMac")


def test_ecarter_et_reprendre(deux_mac, nas):
    a, b = deux_mac
    client(a, nom="SPPF")
    synchro.marquer_change(a, "iMac", T)
    synchro.synchroniser(a, nas, T)
    client(b, nom="Persona Grata")
    synchro.marquer_change(b, "MacBook", T)
    ecartee = synchro.ecarter_et_reprendre(b, nas, T)
    assert ecartee.name == "facturation-ecartee-2026-12-07-1000.db"
    assert "Persona Grata" in [r[0] for r in sqlite3.connect(ecartee).execute("SELECT nom FROM clients")]
    assert "Persona Grata" not in noms(b) and "SPPF" in noms(b)
    assert synchro.synchroniser(b, nas, T) == "a_jour"


def test_verrou_vide_est_occupe_puis_tombe(nas):
    import os
    verrou = nas.parent / DOSSIER / ".validation-en-cours"
    verrou.parent.mkdir(parents=True, exist_ok=True)
    verrou.write_text("")
    with pytest.raises(synchro.ValidationEnCours):
        with synchro.verrou_validation(nas, T):
            pass
    vieux = verrou.stat().st_mtime - 301
    os.utime(verrou, (vieux, vieux))
    with synchro.verrou_validation(nas, T):
        pass
