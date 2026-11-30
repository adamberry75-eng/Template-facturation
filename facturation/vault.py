"""La page de suivi du vault : réécrite entière par l'app, jamais à la main."""
import sqlite3
from datetime import date
from pathlib import Path

from facturation import regles
from facturation.donnees import date_fr, facture_complete
from facturation.montants import afficher_montant


def _cellule(texte: str) -> str:
    return (texte or "").replace("|", "/").replace("\n", " ")


def ecrire_page_vault(cx: sqlite3.Connection, chemin: Path, aujourd_hui: date) -> bool:
    chemin = Path(chemin)
    if not chemin.parent.is_dir():
        return False
    lignes = ["---", "type: suivi", f"mis_a_jour: {aujourd_hui.isoformat()}", "---", "",
              "# Factures d'Oumami Records", "",
              "> Page écrite par l'app de facturation — ne pas modifier à la main.", "",
              f"**Reste dû : {afficher_montant(regles.total_du(cx, aujourd_hui))}**", "",
              "| Numéro | Date | Client | Objet | Montant | État | PDF |",
              "|---|---|---|---|---|---|---|"]
    for (fid,) in cx.execute("SELECT id FROM factures WHERE statut = 'validee' ORDER BY numero DESC").fetchall():
        d = facture_complete(cx, fid, aujourd_hui)
        f = d["f"]
        etat = d["etat_libelle"]
        if d["etat"] == "payee":
            etat = f"Payée le {date_fr(f['paye_le'])}"
        pdf = f"`{f['pdf_chemin']}`" if f["pdf_chemin"] else ""
        lignes.append(f"| {f['numero']} | {date_fr(f['date_facture'])} | {_cellule(d['client']['nom'])} | "
                      f"{_cellule(d['objet'])} | {afficher_montant(d['totaux']['a_payer'])} | {etat} | {pdf} |")
    temporaire = chemin.with_suffix(".tmp")
    temporaire.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    temporaire.replace(chemin)
    return True
