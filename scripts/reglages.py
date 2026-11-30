"""La seule valeur à régler dans un dépôt né du moule.

Le nom du chantier dans le vault, sans le préfixe « 02-chantiers/ ». Tous les
programmes de séance la lisent ici, et nulle part ailleurs : c'est d'elle que
se déduisent le chemin des liens du vault et l'en-tête des pages créées.
Vide, aucun programme n'écrit dans le vault — chacun se replie dans le dépôt.
"""

CHANTIER = ""

VALEUR_ABSENTE = ("la valeur du chantier n'est pas réglée — elle se pose "
                  "dans scripts/reglages.py")


def chemin_du_chantier():
    return f"02-chantiers/{CHANTIER}" if CHANTIER.strip() else None
