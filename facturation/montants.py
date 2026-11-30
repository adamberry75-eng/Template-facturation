"""Montants en centimes : lecture de ce qu'Adam tape, affichage à la française."""
import re

_MONTANT = re.compile(r"^(\d+)(?:[.,](\d{1,2}))?$")


def lire_montant(texte: str) -> int:
    propre = re.sub(r"[\s  €]", "", texte or "")
    m = _MONTANT.match(propre)
    if not m:
        raise ValueError(f"Montant illisible : « {texte} »")
    centimes = int(m.group(1)) * 100 + int((m.group(2) or "0").ljust(2, "0"))
    if centimes <= 0:
        raise ValueError("Le montant doit être supérieur à zéro")
    return centimes


def afficher_montant(centimes: int) -> str:
    signe = "−" if centimes < 0 else ""
    euros, cts = divmod(abs(centimes), 100)
    groupes = f"{euros:,}".replace(",", " ")
    return f"{signe}{groupes},{cts:02d} €"
