"""La sauvegarde de la base sur le NAS, à côté du dossier des factures.

Une copie toujours à jour (facturation.db) et une copie par mois (facturation-AAAA-MM.db),
pour pouvoir revenir en arrière. Si le Mac est perdu, il suffit de recopier facturation.db
dans ~/Library/Application Support/Oumami Facturation/.
"""
import sqlite3
from datetime import date
from pathlib import Path

DOSSIER = "Sauvegarde de l'app de facturation"


def sauvegarder(cx: sqlite3.Connection, dossier_factures: Path, jour: date) -> bool:
    racine = Path(dossier_factures).parent
    if not racine.is_dir():
        return False
    dossier = racine / DOSSIER
    try:
        dossier.mkdir(exist_ok=True)
        for nom in ("facturation.db", f"facturation-{jour:%Y-%m}.db"):
            provisoire = dossier / f".{nom}.en-cours"
            copie = sqlite3.connect(provisoire)
            try:
                cx.backup(copie)
            finally:
                copie.close()
            provisoire.replace(dossier / nom)
    except OSError:
        return False
    return True
