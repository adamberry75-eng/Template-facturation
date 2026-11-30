"""Le rangement sur le NAS : AAAA/<Client>/<numéro> — <Client> — <objet>.pdf, la pièce jointe à côté."""
import shutil
import sqlite3
from pathlib import Path

from facturation.donnees import nom_sur, objet
from facturation.pdf import imprimer_pdf, rendre_html


def ranger(cx: sqlite3.Connection, facture_id: int, racine: Path) -> Path:
    racine = Path(racine)
    if not racine.is_dir():
        raise OSError(f"Dossier de rangement introuvable : {racine}")
    f = cx.execute("SELECT * FROM factures WHERE id = ?", (facture_id,)).fetchone()
    client = nom_sur(cx.execute("SELECT nom FROM clients WHERE id = ?", (f["client_id"],)).fetchone()[0])
    dossier = racine / f["date_facture"][:4] / client
    dossier.mkdir(parents=True, exist_ok=True)
    pdf = dossier / f"{f['numero']} — {client} — {nom_sur(objet(cx, facture_id))}.pdf"
    imprimer_pdf(rendre_html(cx, facture_id), pdf)
    if f["piece_chemin"]:
        piece = Path(f["piece_chemin"])
        shutil.copyfile(piece, dossier / f"{f['numero']} — pièce jointe{piece.suffix}")
    cx.execute("UPDATE factures SET pdf_chemin = ? WHERE id = ?", (str(pdf), facture_id))
    return pdf
