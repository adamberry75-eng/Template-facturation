"""Les règles d'une facture : mentions, validation, acomptes, avoirs, états."""
import sqlite3
import uuid
from datetime import date, timedelta
from typing import Callable

from facturation.numeros import reserver_numero

# BOFIP, BOI-TVA-DECLA-40-10-10 : https://bofip.impots.gouv.fr/bofip/1079-PGP
MENTIONS_TVA = {
    "franchise": "TVA non applicable, article 293 B du CGI",
    # Aucune formule n'est imposée à un organisme non assujetti : phrase de Claude, à confirmer par Adam.
    "non_assujettie": "TVA non applicable — association non assujettie à la TVA",
}

MENTIONS_PAIEMENT = (
    "En cas de retard de paiement, pénalités au taux de trois fois le taux d'intérêt légal "
    "et indemnité forfaitaire de 40 € pour frais de recouvrement (art. L441-10 du Code de commerce). "
    "Pas d'escompte pour paiement anticipé."
)

ETATS = ("brouillon", "a_payer", "en_retard", "payee", "annulee", "avoir")


class FactureIncomplete(ValueError):
    def __init__(self, manques: list[str]):
        super().__init__(", ".join(manques))
        self.manques = manques


def _facture(cx, fid) -> sqlite3.Row:
    f = cx.execute("SELECT * FROM factures WHERE id = ?", (fid,)).fetchone()
    if f is None:
        raise ValueError(f"Facture {fid} introuvable")
    return f


def _echeance(cx, f, jour: date) -> date:
    delai = cx.execute("SELECT delai_jours FROM association WHERE id = 1").fetchone()[0]
    return date.fromisoformat(f["echeance_choisie"]) if f["echeance_choisie"] else jour + timedelta(days=delai)


def champs_manquants(cx: sqlite3.Connection, facture_id: int, aujourd_hui: date | None = None) -> list[str]:
    jour = aujourd_hui or date.today()
    f = _facture(cx, facture_id)
    manques = []
    asso = cx.execute("SELECT * FROM association WHERE id = 1").fetchone()
    for champ, nom in (("nom", "nom de l'association"), ("adresse", "adresse de l'association"),
                       ("code_postal", "code postal de l'association"), ("ville", "ville de l'association"),
                       ("siret", "SIRET de l'association"), ("iban", "IBAN de l'association")):
        if not (asso[champ] or "").strip():
            manques.append(f"Réglages : {nom}")
    c = cx.execute("SELECT * FROM clients WHERE id = ?", (f["client_id"],)).fetchone()
    for champ, nom in (("adresse", "adresse du client"), ("code_postal", "code postal du client"),
                       ("ville", "ville du client")):
        if not (c[champ] or "").strip():
            manques.append(nom)
    if not ((c["siren"] or "").strip() or (c["rna"] or "").strip()):
        manques.append("SIREN ou RNA du client")
    lignes = cx.execute("SELECT * FROM lignes WHERE facture_id = ?", (facture_id,)).fetchall()
    if not lignes:
        manques.append("au moins une ligne")
    if any(not (l["libelle"] or "").strip() for l in lignes):
        manques.append("libellé d'une ligne")
    if f["sorte"] != "avoir" and any(l["montant_centimes"] <= 0 for l in lignes):
        manques.append("montant d'une ligne")
    if f["sorte"] == "acompte" and not (f["prestation"] or "").strip():
        manques.append("prestation concernée par l'acompte")
    if f["echeance_choisie"]:
        delai = cx.execute("SELECT delai_jours FROM association WHERE id = 1").fetchone()[0]
        choisie = date.fromisoformat(f["echeance_choisie"])
        if choisie > jour + timedelta(days=delai):
            manques.append("Échéance au-delà du délai de paiement")
        elif choisie < jour:
            manques.append("Échéance déjà passée")
    if f["sorte"] != "avoir" and totaux(cx, facture_id)["a_payer"] < 0:
        manques.append("acomptes supérieurs au total")
    return manques


def valider(cx: sqlite3.Connection, facture_id: int, aujourd_hui: date,
            apres: Callable[[int], None]) -> str:
    f = _facture(cx, facture_id)
    if f["statut"] == "validee":
        return f["numero"]
    manques = champs_manquants(cx, facture_id, aujourd_hui)
    if manques:
        raise FactureIncomplete(manques)
    cx.execute("BEGIN IMMEDIATE")
    try:
        if f["sorte"] == "acompte":
            rang = cx.execute(
                "SELECT count(*) FROM factures WHERE sorte = 'acompte' AND statut = 'validee' AND client_id = ? "
                "AND lower(trim(COALESCE(prestation, ''))) = lower(trim(COALESCE(?, '')))",
                (f["client_id"], f["prestation"])).fetchone()[0] + 1
            cx.execute("UPDATE factures SET rang_acompte = ? WHERE id = ?", (rang, facture_id))
        numero = reserver_numero(cx, aujourd_hui.year)
        cx.execute("UPDATE factures SET numero = ?, date_facture = ?, echeance = ?, statut = 'validee' "
                   "WHERE id = ? AND statut = 'brouillon'",
                   (numero, aujourd_hui.isoformat(), _echeance(cx, f, aujourd_hui).isoformat(), facture_id))
        apres(facture_id)
        cx.execute("COMMIT")
    except BaseException:
        cx.execute("ROLLBACK")
        raise
    return numero


def annuler_par_avoir(cx: sqlite3.Connection, facture_id: int, aujourd_hui: date,
                      apres: Callable[[int], None]) -> str:
    f = _facture(cx, facture_id)
    if f["statut"] != "validee" or f["sorte"] == "avoir":
        raise ValueError("Seule une facture validée peut être annulée par un avoir")
    if cx.execute("SELECT 1 FROM factures WHERE avoir_de = ? AND statut = 'validee'", (facture_id,)).fetchone():
        raise ValueError(f"La facture {f['numero']} est déjà annulée")
    # Un brouillon d'avoir resté d'une coupure ne bloque pas : il est remplacé.
    for (orphelin,) in cx.execute("SELECT id FROM factures WHERE avoir_de = ? AND statut = 'brouillon'",
                                  (facture_id,)).fetchall():
        cx.execute("DELETE FROM lignes WHERE facture_id = ?", (orphelin,))
        cx.execute("DELETE FROM factures WHERE id = ?", (orphelin,))
    if f["sorte"] == "acompte":
        finale = cx.execute("SELECT g.numero FROM acomptes_deduits d JOIN factures g ON g.id = d.facture_id "
                            "WHERE d.acompte_id = ? AND d.libere = 0", (facture_id,)).fetchone()
        if finale:
            raise ValueError(f"Cet acompte est déjà déduit de la facture {finale[0] or '(brouillon)'} : "
                             "annule ou corrige d'abord cette facture")
    cur = cx.execute("INSERT INTO factures(sorte, client_id, avoir_de, echeance_choisie, jeton) "
                     "VALUES ('avoir', ?, ?, ?, ?)",
                     (f["client_id"], facture_id, aujourd_hui.isoformat(), uuid.uuid4().hex))
    avoir_id = cur.lastrowid
    for l in cx.execute("SELECT * FROM lignes WHERE facture_id = ?", (facture_id,)).fetchall():
        cx.execute("INSERT INTO lignes(facture_id, libelle, date_prestation, montant_centimes) VALUES (?, ?, ?, ?)",
                   (avoir_id, l["libelle"], l["date_prestation"], -l["montant_centimes"]))
    try:
        numero = valider(cx, avoir_id, aujourd_hui, apres)
    except BaseException:
        cx.execute("DELETE FROM lignes WHERE facture_id = ?", (avoir_id,))
        cx.execute("DELETE FROM factures WHERE id = ?", (avoir_id,))
        raise
    cx.execute("UPDATE acomptes_deduits SET libere = 1 WHERE facture_id = ? AND libere = 0", (facture_id,))
    return numero


def corriger(cx: sqlite3.Connection, facture_id: int, aujourd_hui: date,
             apres: Callable[[int], None]) -> tuple[str, int]:
    """Annule la facture par un avoir et ouvre un brouillon neuf qui reprend ses lignes et ses acomptes."""
    f = _facture(cx, facture_id)
    deduits = [r[0] for r in cx.execute(
        "SELECT acompte_id FROM acomptes_deduits WHERE facture_id = ? AND libere = 0", (facture_id,))]
    numero_avoir = annuler_par_avoir(cx, facture_id, aujourd_hui, apres)
    cur = cx.execute("INSERT INTO factures(sorte, client_id, prestation, jeton) VALUES (?, ?, ?, ?)",
                     (f["sorte"], f["client_id"], f["prestation"], uuid.uuid4().hex))
    neuf = cur.lastrowid
    cx.execute("INSERT INTO lignes(facture_id, libelle, date_prestation, montant_centimes) "
               "SELECT ?, libelle, date_prestation, montant_centimes FROM lignes WHERE facture_id = ? ORDER BY id",
               (neuf, facture_id))
    if deduits:
        deduire_acomptes(cx, neuf, deduits)
    return numero_avoir, neuf


def deduire_acomptes(cx: sqlite3.Connection, facture_id: int, acompte_ids: list[int]) -> None:
    f = _facture(cx, facture_id)
    for aid in acompte_ids:
        a = _facture(cx, aid)
        if a["sorte"] != "acompte" or a["statut"] != "validee":
            raise ValueError("Seul un acompte validé peut être déduit")
        if cx.execute("SELECT 1 FROM factures WHERE avoir_de = ? AND statut = 'validee'", (aid,)).fetchone():
            raise ValueError(f"L'acompte {a['numero']} a été annulé par un avoir")
        if a["client_id"] != f["client_id"]:
            raise ValueError("Cet acompte appartient à un autre client")
        deja = cx.execute("SELECT facture_id FROM acomptes_deduits WHERE acompte_id = ? AND libere = 0", (aid,)).fetchone()
        if deja and deja[0] != facture_id:
            raise ValueError(f"L'acompte {a['numero']} est déjà déduit d'une autre facture")
    cx.execute("DELETE FROM acomptes_deduits WHERE facture_id = ?", (facture_id,))
    for aid in acompte_ids:
        cx.execute("INSERT INTO acomptes_deduits(facture_id, acompte_id) VALUES (?, ?)", (facture_id, aid))


def totaux(cx: sqlite3.Connection, facture_id: int) -> dict:
    total = cx.execute("SELECT COALESCE(SUM(montant_centimes), 0) FROM lignes WHERE facture_id = ?",
                       (facture_id,)).fetchone()[0]
    acomptes = []
    for a in cx.execute("SELECT f.id, f.numero, f.date_facture FROM acomptes_deduits d "
                        "JOIN factures f ON f.id = d.acompte_id WHERE d.facture_id = ? ORDER BY f.numero",
                        (facture_id,)).fetchall():
        montant = cx.execute("SELECT SUM(montant_centimes) FROM lignes WHERE facture_id = ?",
                             (a["id"],)).fetchone()[0]
        acomptes.append({"numero": a["numero"], "date": a["date_facture"], "montant": montant})
    deduit = sum(a["montant"] for a in acomptes)
    return {"total": total, "acomptes": acomptes, "deduit": deduit, "a_payer": total - deduit}


def etat(cx: sqlite3.Connection, facture_id: int, aujourd_hui: date) -> str:
    f = _facture(cx, facture_id)
    if f["statut"] == "brouillon":
        return "brouillon"
    if f["sorte"] == "avoir":
        return "avoir"
    if cx.execute("SELECT 1 FROM factures WHERE avoir_de = ? AND statut = 'validee'", (facture_id,)).fetchone():
        return "annulee"
    if f["paye_le"]:
        return "payee"
    return "en_retard" if date.fromisoformat(f["echeance"]) < aujourd_hui else "a_payer"


def total_du(cx: sqlite3.Connection, aujourd_hui: date) -> int:
    du = 0
    for (fid,) in cx.execute("SELECT id FROM factures WHERE statut = 'validee' AND sorte != 'avoir'").fetchall():
        if etat(cx, fid, aujourd_hui) in ("a_payer", "en_retard"):
            du += totaux(cx, fid)["a_payer"]
    return du
