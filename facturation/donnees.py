"""Ce qu'une facture montre : rassemblé une fois pour le PDF, la liste et le vault."""
import re
import sqlite3
from datetime import date

from facturation import regles

LIBELLES_ETAT = {"brouillon": "Brouillon", "a_payer": "À payer", "en_retard": "En retard",
                 "payee": "Payée", "annulee": "Annulée", "avoir": "Avoir"}


def date_fr(iso: str | None) -> str:
    return date.fromisoformat(iso).strftime("%d/%m/%Y") if iso else ""


def objet(cx: sqlite3.Connection, facture_id: int) -> str:
    libelles = [l[0].strip() for l in cx.execute(
        "SELECT libelle FROM lignes WHERE facture_id = ? ORDER BY id", (facture_id,))]
    texte = ", ".join(libelles)
    return texte if len(texte) <= 60 else texte[:59].rstrip() + "…"


def nom_sur(texte: str) -> str:
    """Un nom utilisable comme dossier ou fichier sur le NAS."""
    return re.sub(r"[/\\:*?\"<>|]", "-", texte).strip(" .") or "sans nom"


def titre(f: sqlite3.Row) -> str:
    if f["sorte"] == "acompte":
        return f"Facture d'acompte n°\u00a0{f['rang_acompte']}" if f["rang_acompte"] else "Facture d'acompte"
    return "Avoir" if f["sorte"] == "avoir" else "Facture"


def facture_complete(cx: sqlite3.Connection, facture_id: int, aujourd_hui: date | None = None) -> dict:
    jour = aujourd_hui or date.today()
    f = cx.execute("SELECT * FROM factures WHERE id = ?", (facture_id,)).fetchone()
    asso = cx.execute("SELECT * FROM association WHERE id = 1").fetchone()
    client = cx.execute("SELECT * FROM clients WHERE id = ?", (f["client_id"],)).fetchone()
    lignes = cx.execute("SELECT * FROM lignes WHERE facture_id = ? ORDER BY id", (facture_id,)).fetchall()
    origine = None
    if f["avoir_de"]:
        origine = cx.execute("SELECT numero, date_facture FROM factures WHERE id = ?", (f["avoir_de"],)).fetchone()
    etat = regles.etat(cx, facture_id, jour)
    return {
        "f": f, "asso": asso, "client": client, "lignes": lignes, "origine": origine,
        "titre": titre(f), "totaux": regles.totaux(cx, facture_id), "objet": objet(cx, facture_id),
        "etat": etat, "etat_libelle": LIBELLES_ETAT[etat],
        "mention_tva": regles.MENTIONS_TVA[asso["mention_tva"]], "mentions_paiement": regles.MENTIONS_PAIEMENT,
    }
