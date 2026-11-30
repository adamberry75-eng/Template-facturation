"""Fabrique de données de test."""
import uuid


def client(cx, nom="z0ne", siren="123456789", rna=None):
    cur = cx.execute("INSERT INTO clients(nom, adresse, code_postal, ville, siren, rna) "
                     "VALUES (?, '69B boulevard de Courcelles', '75008', 'Paris', ?, ?)", (nom, siren, rna))
    return cur.lastrowid


def facture(cx, client_id, lignes=(("Redevance du 4e trimestre 2024", 8130),), sorte="facture",
            echeance_choisie=None, rang_acompte=None, prestation=None):
    cur = cx.execute("INSERT INTO factures(sorte, client_id, jeton, echeance_choisie, rang_acompte, prestation) "
                     "VALUES (?, ?, ?, ?, ?, ?)",
                     (sorte, client_id, uuid.uuid4().hex, echeance_choisie, rang_acompte, prestation))
    fid = cur.lastrowid
    for libelle, montant in lignes:
        cx.execute("INSERT INTO lignes(facture_id, libelle, montant_centimes) VALUES (?, ?, ?)",
                   (fid, libelle, montant))
    return fid


def rien(_facture_id):
    pass
