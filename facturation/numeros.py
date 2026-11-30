"""Numérotation : une série par année, AAAA-NNN, sans trou ni doublon."""
import json
import sqlite3


def _dernier(cx: sqlite3.Connection, annee: int) -> int:
    row = cx.execute("SELECT dernier FROM compteurs WHERE annee = ?", (annee,)).fetchone()
    dernier = row[0] if row else 0
    for (numero,) in cx.execute("SELECT numero FROM factures WHERE numero LIKE ?", (f"{annee}-%",)):
        dernier = max(dernier, int(numero.split("-")[1]))
    premier = json.loads(cx.execute(
        "SELECT premier_numero_json FROM association WHERE id = 1").fetchone()[0]).get(str(annee))
    if premier:
        dernier = max(dernier, int(premier) - 1)
    return dernier


def prochain_numero(cx: sqlite3.Connection, annee: int) -> str:
    return f"{annee}-{_dernier(cx, annee) + 1:03d}"


def reserver_numero(cx: sqlite3.Connection, annee: int) -> str:
    """À appeler dans une transaction ouverte par BEGIN IMMEDIATE."""
    suivant = _dernier(cx, annee) + 1
    cx.execute("INSERT INTO compteurs(annee, dernier) VALUES (?, ?) "
               "ON CONFLICT(annee) DO UPDATE SET dernier = excluded.dernier", (annee, suivant))
    return f"{annee}-{suivant:03d}"
