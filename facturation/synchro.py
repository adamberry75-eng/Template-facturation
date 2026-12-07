"""La synchronisation entre les deux Mac, par la copie de la base posée sur le NAS.

Chaque envoi tire un tampon au hasard, écrit dans la base envoyée et gardé par le Mac qui l'envoie.
Une marque dit si ce Mac a changé quelque chose depuis son dernier envoi. Les horloges ne tranchent jamais :

    tampon du NAS = le mien, rien changé ici   → à jour
    tampon du NAS = le mien, changé ici        → j'envoie
    tampon différent, rien changé ici          → je reprends la base du NAS
    tampon différent, changé ici               → conflit : la version du NAS gagne, Adam refait à la main
"""
import os
import shutil
import socket
import sqlite3
import subprocess
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from facturation import regles
from facturation.base import connues, migrer
from facturation.donnees import date_fr, objet
from facturation.sauvegarde import dossier_nas, sauvegarder

# Au-delà, un verrou de validation est tenu pour abandonné (un Mac éteint en pleine validation).
VERROU_ABANDONNE_S = 300

# Le tampon d'une copie faite avant la synchronisation (sans table synchro) : celle de l'iMac.
AVANT_SYNCHRO = "avant-synchro"


@dataclass
class CopieNas:
    jeton: str | None
    migrations: set[str]
    par: str | None
    change_le: str | None


class NasAbsent(Exception):
    pass


class ValidationEnCours(Exception):
    """L'autre Mac est en train de donner un numéro."""


def nom_du_mac() -> str:
    try:
        nom = subprocess.run(["scutil", "--get", "ComputerName"], capture_output=True, text=True, timeout=2).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        nom = ""
    return nom or socket.gethostname().split(".")[0]


def _minute(quand: datetime) -> str:
    return quand.isoformat(timespec="minutes")


def _ouvrir_en_lecture(chemin: Path) -> sqlite3.Connection:
    # Lecture seule et sans verrou : la copie du NAS ne change que par remplacement du fichier entier.
    cx = sqlite3.connect(f"{Path(chemin).as_uri()}?mode=ro&immutable=1", uri=True)
    cx.row_factory = sqlite3.Row
    return cx


def lire_nas(dossier_factures: Path) -> CopieNas | None:
    """La copie du NAS, None s'il n'y en a pas encore ; NasAbsent si le NAS ne répond pas."""
    if not Path(dossier_factures).parent.is_dir():
        raise NasAbsent
    chemin = dossier_nas(dossier_factures) / "facturation.db"
    try:
        if not chemin.exists():
            return None
        cx = _ouvrir_en_lecture(chemin)
        try:
            migrations = {r[0] for r in cx.execute("SELECT version FROM migrations")}
            if "006_synchro" not in migrations:
                return CopieNas(AVANT_SYNCHRO, migrations, None, None)
            r = cx.execute("SELECT jeton, par, change_le FROM synchro WHERE id = 1").fetchone()
            return CopieNas(r["jeton"], migrations, r["par"], r["change_le"])
        finally:
            cx.close()
    except (OSError, sqlite3.Error) as e:
        raise NasAbsent from e


def _ici(cx: sqlite3.Connection) -> sqlite3.Row:
    return cx.execute("SELECT * FROM synchro WHERE id = 1").fetchone()


def marquer_change(cx: sqlite3.Connection, machine: str, quand: datetime) -> None:
    cx.execute("UPDATE synchro SET a_envoyer = 1, par = ?, change_le = ? WHERE id = 1", (machine, _minute(quand)))


def _copier_annexes(cx: sqlite3.Connection, dossier_factures: Path) -> bool:
    """Les pièces jointes partent avant la base : un brouillon fait ici doit pouvoir se valider sur l'autre Mac."""
    dossier = dossier_nas(dossier_factures) / "pieces"
    try:
        for (chemin,) in cx.execute("SELECT piece_chemin FROM factures WHERE piece_chemin IS NOT NULL").fetchall():
            piece = Path(chemin)
            cible = dossier / piece.name
            if not piece.exists() or (cible.exists() and cible.stat().st_size == piece.stat().st_size):
                continue
            dossier.mkdir(parents=True, exist_ok=True)
            provisoire = cible.with_name(f".{cible.name}.en-cours")
            shutil.copyfile(piece, provisoire)
            provisoire.replace(cible)
    except OSError:
        return False
    return True


def envoyer(cx: sqlite3.Connection, dossier_factures: Path, quand: datetime) -> bool:
    avant = _ici(cx)
    cx.execute("UPDATE synchro SET jeton = ?, a_envoyer = 0 WHERE id = 1", (uuid.uuid4().hex,))
    if _copier_annexes(cx, dossier_factures) and sauvegarder(cx, dossier_factures, quand.date()):
        cx.execute("UPDATE synchro SET verifie_le = ? WHERE id = 1", (_minute(quand),))
        return True
    cx.execute("UPDATE synchro SET jeton = ?, a_envoyer = ? WHERE id = 1", (avant["jeton"], avant["a_envoyer"]))
    return False


def reprendre(cx: sqlite3.Connection, dossier_factures: Path, quand: datetime, jeton: str | None) -> None:
    """Remplace la base de ce Mac par la copie du NAS, dans la connexion ouverte."""
    source = _ouvrir_en_lecture(dossier_nas(dossier_factures) / "facturation.db")
    try:
        source.backup(cx)
    finally:
        source.close()
    migrer(cx)
    cx.execute("UPDATE synchro SET jeton = ?, a_envoyer = 0, verifie_le = ? WHERE id = 1", (jeton, _minute(quand)))


def synchroniser(cx: sqlite3.Connection, dossier_factures: Path, quand: datetime) -> str:
    """Rend « a_jour », « envoye », « repris », « conflit », « sans_nas » ou « app_trop_vieille »."""
    try:
        nas = lire_nas(dossier_factures)
    except NasAbsent:
        return "sans_nas"
    ici = _ici(cx)
    if nas is None:
        return "envoye" if envoyer(cx, dossier_factures, quand) else "sans_nas"
    if not nas.migrations <= connues():
        return "app_trop_vieille"
    if nas.jeton == ici["jeton"]:
        if ici["a_envoyer"]:
            return "envoye" if envoyer(cx, dossier_factures, quand) else "sans_nas"
        cx.execute("UPDATE synchro SET verifie_le = ? WHERE id = 1", (_minute(quand),))
        return "a_jour"
    if ici["a_envoyer"]:
        return "conflit"
    try:
        reprendre(cx, dossier_factures, quand, nas.jeton)
    except (OSError, sqlite3.Error):
        return "sans_nas"
    return "repris"


@contextmanager
def verrou_validation(dossier_factures: Path, quand: datetime):
    """Un seul Mac à la fois donne un numéro : un petit fichier sur le NAS le signale."""
    if not Path(dossier_factures).parent.is_dir():
        raise NasAbsent
    dossier = dossier_nas(dossier_factures)
    verrou = dossier / ".validation-en-cours"
    try:
        dossier.mkdir(exist_ok=True)
        for essai in range(2):
            try:
                fd = os.open(verrou, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                break
            except FileExistsError:
                try:
                    age = quand.timestamp() - float(verrou.read_text())
                except (OSError, ValueError):
                    # Vide ou illisible : l'autre Mac vient de le poser sans avoir encore écrit son heure.
                    # Son heure de création en tient lieu, pour qu'un verrou abîmé finisse quand même par tomber.
                    try:
                        age = time.time() - verrou.stat().st_mtime
                    except OSError:
                        age = 0
                if essai or age <= VERROU_ABANDONNE_S:
                    raise ValidationEnCours
                verrou.unlink(missing_ok=True)
        with os.fdopen(fd, "w") as f:
            f.write(str(quand.timestamp()))
    except (ValidationEnCours, NasAbsent):
        raise
    except OSError as e:
        raise NasAbsent from e
    try:
        yield
    finally:
        verrou.unlink(missing_ok=True)


# ---- L'écran « Les deux Mac ont changé » ---------------------------------------------------------

REGLAGES = {"nom": "Nom", "contact": "E-mail de contact", "adresse": "Adresse", "telephone": "Téléphone",
            "code_postal": "Code postal", "ville": "Ville", "siret": "SIRET", "rna": "RNA", "siren": "SIREN",
            "naf": "Code NAF", "iban": "IBAN", "bic": "BIC", "delai_jours": "Délai de paiement",
            "mention_tva": "Mention de TVA", "premier_numero_json": "Premier numéro",
            "dossier_rangement": "Dossier des factures sur le NAS", "page_vault": "Page de suivi dans le vault"}
VALIDEE = {"facture": "Facture validée", "acompte": "Facture d'acompte validée", "avoir": "Avoir validé"}


@dataclass
class Difference:
    titre: str
    quoi: str
    montant: int | None = None


@dataclass
class Comparaison:
    ici: list[Difference]   # « À refaire » : ce que ce Mac a fait sans le NAS
    nas: list[Difference]   # « Gardé » : ce que l'autre Mac a fait
    ici_par: str | None
    ici_le: str | None
    nas_par: str | None
    nas_le: str | None


def _factures(cx: sqlite3.Connection) -> dict[str, dict]:
    tout = {}
    for f in cx.execute("SELECT f.*, c.nom AS client FROM factures f JOIN clients c ON c.id = f.client_id").fetchall():
        lignes = tuple(tuple(l) for l in cx.execute(
            "SELECT libelle, date_prestation, montant_centimes FROM lignes WHERE facture_id = ? ORDER BY id", (f["id"],)))
        tout[f["jeton"]] = {**dict(f), "lignes": lignes, "objet": objet(cx, f["id"]),
                            "montant": regles.totaux(cx, f["id"])["a_payer"]}
    return tout


def _titre(f: dict) -> str:
    if f["statut"] == "validee":
        return f"{f['numero']} {f['client']} — {f['objet']}"
    return f"{f['client']} — {f['objet']}"


def _comparer_factures(ici: dict, nas: dict) -> tuple[list[Difference], list[Difference]]:
    a_refaire, garde = [], []
    for jeton in sorted(ici.keys() | nas.keys()):
        i, n = ici.get(jeton), nas.get(jeton)
        if n is None or i is None:
            f, cote = (i, a_refaire) if n is None else (n, garde)
            quoi = VALIDEE[f["sorte"]] if f["statut"] == "validee" else "Brouillon créé"
            cote.append(Difference(_titre(f), quoi, f["montant"]))
            continue
        if i["statut"] != n["statut"]:
            f, cote = (i, a_refaire) if i["statut"] == "validee" else (n, garde)
            cote.append(Difference(_titre(f), VALIDEE[f["sorte"]], f["montant"]))
            continue
        if i["statut"] == "brouillon":
            champs = ("client_id", "sorte", "prestation", "echeance_choisie", "lignes", "piece_chemin")
            if any(i[c] != n[c] for c in champs):
                a_refaire.append(Difference(_titre(i), "Brouillon modifié", i["montant"]))
            continue
        if i["paye_le"] != n["paye_le"]:
            f, cote = (n, garde) if i["paye_le"] is None else (i, a_refaire)
            titre = f"{f['numero']} {f['client']}"
            if f["paye_le"]:
                cote.append(Difference(titre, f"Paiement noté le {date_fr(f['paye_le'])}", f["montant"]))
            else:
                cote.append(Difference(titre, "Paiement annulé", f["montant"]))
    return a_refaire, garde


def differences(cx: sqlite3.Connection, dossier_factures: Path) -> Comparaison:
    nas = _ouvrir_en_lecture(dossier_nas(dossier_factures) / "facturation.db")
    try:
        a_refaire, garde = _comparer_factures(_factures(cx), _factures(nas))
        clients_ici = {r["id"]: tuple(r) for r in cx.execute("SELECT * FROM clients")}
        clients_nas = {r["id"]: tuple(r) for r in nas.execute("SELECT * FROM clients")}
        for cid in sorted(clients_ici.keys() | clients_nas.keys()):
            i, n = clients_ici.get(cid), clients_nas.get(cid)
            if n is None:
                a_refaire.append(Difference(i[1], "Client ajouté"))
            elif i is None:
                garde.append(Difference(n[1], "Client ajouté"))
            elif i[1] != n[1]:
                # Même numéro intérieur, autre nom : chaque Mac a ajouté son client de son côté.
                a_refaire.append(Difference(i[1], "Client ajouté"))
                garde.append(Difference(n[1], "Client ajouté"))
            elif i != n:
                a_refaire.append(Difference(i[1], "Client modifié"))
        asso_ici = cx.execute("SELECT * FROM association WHERE id = 1").fetchone()
        asso_nas = nas.execute("SELECT * FROM association WHERE id = 1").fetchone()
        changes = [libelle for champ, libelle in REGLAGES.items() if asso_ici[champ] != asso_nas[champ]]
        if changes:
            a_refaire.append(Difference("Réglages", ", ".join(changes) + (" changé" if len(changes) == 1 else " changés")))
        nas_sync = nas.execute("SELECT par, change_le FROM synchro WHERE id = 1").fetchone()
    finally:
        nas.close()
    ici = _ici(cx)
    return Comparaison(a_refaire, garde, ici["par"], ici["change_le"],
                       nas_sync["par"] if nas_sync else None, nas_sync["change_le"] if nas_sync else None)


def ecarter_et_reprendre(cx: sqlite3.Connection, dossier_factures: Path, quand: datetime) -> Path:
    """La version du NAS gagne ; celle de ce Mac est d'abord copiée à côté, au cas où."""
    copie_nas = lire_nas(dossier_factures)
    ecartee = dossier_nas(dossier_factures) / f"facturation-ecartee-{quand:%Y-%m-%d-%H%M}.db"
    provisoire = ecartee.with_name(f".{ecartee.name}.en-cours")
    cible = sqlite3.connect(provisoire)
    try:
        cx.backup(cible)
    finally:
        cible.close()
    provisoire.replace(ecartee)
    reprendre(cx, dossier_factures, quand, copie_nas.jeton)
    return ecartee
