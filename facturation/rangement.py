"""Le rangement sur le NAS : <Client>/<AAAA-MM-JJ> — <numéro> — <Client> — <objet>.pdf, la pièce jointe à côté."""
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
    dossier = racine / client
    dossier.mkdir(parents=True, exist_ok=True)
    tete = f"{f['date_facture']} — {f['numero']}"
    pdf = dossier / f"{tete} — {client} — {nom_sur(objet(cx, facture_id))}.pdf"
    a_ecrire = [pdf]
    piece = Path(f["piece_chemin"]) if f["piece_chemin"] else None
    if piece:
        a_ecrire.append(dossier / f"{tete} — pièce jointe{piece.suffix}")
    # Tout s'écrit sous un nom provisoire et ne prend son nom définitif qu'à la fin :
    # en cas d'échec, rien de numéroté ne reste sur le NAS.
    provisoires = [c.with_name(f".{c.name}.en-cours") for c in a_ecrire]
    poses = []
    try:
        imprimer_pdf(rendre_html(cx, facture_id), provisoires[0])
        if piece:
            shutil.copyfile(piece, provisoires[1])
        for provisoire, final in zip(provisoires, a_ecrire):
            provisoire.replace(final)
            poses.append(final)
    except BaseException:
        for chemin in provisoires + poses:
            chemin.unlink(missing_ok=True)
        raise
    cx.execute("UPDATE factures SET pdf_chemin = ? WHERE id = ?", (str(pdf), facture_id))
    return pdf
