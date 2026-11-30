"""Premier lancement : l'association et les clients des anciennes factures, à vérifier par Adam.

L'IBAN, le BIC, l'e-mail et le téléphone restent vides : Adam les saisit dans les Réglages.
"""
import sqlite3
from pathlib import Path

VAULT = Path.home() / "Library/Mobile Documents/com~apple~CloudDocs/Oumami Vault"

ASSOCIATION = {
    "nom": "Oumami Records", "adresse": "21 rue de la Santé", "code_postal": "94120",
    "ville": "Fontenay-sous-Bois", "siret": "91952345600011", "siren": "919523456", "naf": "9001Z",
    "rna": "W942011604", "mention_tva": "franchise",
    "dossier_rangement": "/Volumes/Oumami_Records/Comptabilité/Factures",
    "page_vault": str(VAULT / "01-label/finances/factures.md"),
}

# SIREN relevés le 2026-11-30 dans l'annuaire public (recherche-entreprises.api.gouv.fr).
CLIENTS = [
    ("z0ne", "69B boulevard de Courcelles", "75008", "Paris", "913461000"),
    ("Diggers Factory", "10 boulevard Arago", "75013", "Paris", "813648714"),
    ("SPPF", "63 boulevard Haussmann", "75008", "Paris", None),
    ("Purple Jungle Production", "81 rue David d'Angers", "49130", "Les Ponts-de-Cé", "885003673"),
    ("Association À Facettes – ADCEP", "21 rue de La Villette", "75019", "Paris", "331552034"),
    ("Persona Grata", "15 rue des Halles", "75001", "Paris", "898048129"),
]


def pre_remplir(cx: sqlite3.Connection) -> None:
    if cx.execute("SELECT nom FROM association WHERE id = 1").fetchone()[0]:
        return
    champs = ", ".join(f"{k} = ?" for k in ASSOCIATION)
    cx.execute(f"UPDATE association SET {champs} WHERE id = 1", tuple(ASSOCIATION.values()))
    if not cx.execute("SELECT count(*) FROM clients").fetchone()[0]:
        cx.executemany("INSERT INTO clients(nom, adresse, code_postal, ville, siren) VALUES (?, ?, ?, ?, ?)", CLIENTS)
