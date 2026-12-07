"""Le rangement sur le NAS : <AAAA>/<numéro> — Facture — <Client>.pdf, la pièce jointe à côté."""
import shutil
import sqlite3
from pathlib import Path

from facturation.donnees import nom_sur
from facturation.pdf import imprimer_pdf, rendre_html
from facturation.sauvegarde import dossier_nas

SORTES = {"facture": "Facture", "acompte": "Facture d'acompte", "avoir": "Avoir"}


def ranger(cx: sqlite3.Connection, facture_id: int, racine: Path) -> Path:
    racine = Path(racine)
    if not racine.is_dir():
        raise OSError(f"Dossier de rangement introuvable : {racine}")
    f = cx.execute("SELECT * FROM factures WHERE id = ?", (facture_id,)).fetchone()
    client = nom_sur(cx.execute("SELECT nom FROM clients WHERE id = ?", (f["client_id"],)).fetchone()[0])
    dossier = racine / f["date_facture"][:4]
    dossier.mkdir(parents=True, exist_ok=True)
    pdf = dossier / f"{f['numero']} — {SORTES[f['sorte']]} — {client}.pdf"
    if pdf.exists():
        # Posé par l'autre Mac sous le même numéro : on n'écrase jamais, la validation est refusée.
        raise FileExistsError(f"Un PDF porte déjà ce numéro sur le NAS : {pdf}")
    a_ecrire = [pdf]
    piece = Path(f["piece_chemin"]) if f["piece_chemin"] else None
    if piece and not piece.exists():
        # Brouillon fait sur l'autre Mac : sa pièce jointe est partie sur le NAS avec la base.
        piece = dossier_nas(racine) / "pieces" / piece.name
    if piece:
        a_ecrire.append(dossier / f"{f['numero']} — pièce jointe{piece.suffix}")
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
