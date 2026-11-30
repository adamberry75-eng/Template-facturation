#!/usr/bin/env python3
"""Journal automatique de fin de séance.

Déclenché par le crochet SessionEnd de Claude Code. Écrit une entrée factuelle
dans le journal automatique du chantier : quand, ce qui a été demandé, ce que la
séance a enregistré.

Ce script n'interprète rien et n'appelle aucun modèle. Il ne peut donc pas se
tromper sur le sens de la séance — il ne fait que dater et lister.

⚠️ Il ne rapporte que ce que la transcription borne des deux côtés. La fermeture
est un geste humain qui arrive parfois longtemps après la fin réelle du travail :
tout ce qui se lit dans l'état du dépôt à l'instant où le crochet tourne mélange
cette séance avec la suivante, et n'a donc rien à faire ici. Le critère à tenir :
fermer tout de suite ou trois heures plus tard doit donner la même entrée.

⚠️ IL NE CASSE JAMAIS UNE FIN DE SÉANCE, MAIS IL NE SE TAIT PLUS.
Il renonçait jusqu'ici sans laisser la moindre marque — journal hors d'atteinte,
repère d'insertion absent, erreur avalée. « Rien écrit » et « aucune séance »
étaient donc indiscernables, et le trou ne se découvrait qu'en cherchant autre
chose, des jours plus tard. Quand il renonce, il dépose désormais une ligne : la
date, l'heure, et le motif.

⚠️ ET IL NOMME CE QU'IL N'A PAS SU LIRE, DANS L'ENTRÉE ELLE-MÊME (2026-09-01).
Quatre silences avaient la forme d'un fonctionnement normal : une transcription
absente ou sans horodatage donnait une séance « sans demande » datée de l'heure
du crochet ; un git qui ne répondait pas donnait « aucun commit » ; une mémoire
des étapes illisible, ou une séance qu'elle ne connaissait pas, donnait « page
pas relevée » ; et le repli recevait des lignes sans dire pourquoi le journal
n'avait pas pu les prendre. Chacun s'écrit maintenant, avec son motif.

⚠️ IL N'A PLUS DE SEUIL DE LONGUEUR. Il renonçait sous deux demandes, au motif
que ce n'était pas une séance de travail : une séance avec une consigne, deux
réparations et un enregistrement était donc déclarée trop courte, et il a renoncé
sur elle. Le nombre de demandes ne dit rien de ce qui a été fait.

⚠️ ET IL DIT CE QU'IL NE PEUT PAS SAVOIR. Quand une séance n'a rien laissé dans
le dépôt, il écrit qu'une orientation tranchée là n'est nulle part — la règle 27
veut qu'elle se note plutôt qu'elle ne se tranche, et rien d'autre ne le
signalerait. Le trou devient visible sans coûter une interruption.

⚠️ IL ÉCRIT DANS LE FICHIER DU MOIS, ET IL LE CRÉE S'IL MANQUE.
Il écrivait dans une page unique, devenue la plus longue du vault : 539 lignes
pour 23 entrées, alors qu'on n'y cherche jamais que « qu'est-ce que j'ai touché
mardi dernier ». Un fichier par mois borne la lecture sans rien perdre.
Conséquence sur le renoncement, et elle n'est pas un détail : « le fichier n'est
pas là » ne veut plus dire « le vault n'est pas branché » — le premier jour d'un
mois, c'est normal. C'est donc le DOSSIER des séances qui décide désormais, et
lui seul.

⚠️ TOUTES LES DATES SONT EN HEURE LOCALE. Les horodatages de la transcription
sont en heure universelle : lus tels quels, ils datent chaque entrée deux heures
trop tôt l'été — et une séance qui tourne entre 22 h et minuit se range la veille.
"""

import datetime
import json
import os
import platform
import subprocess
import sys

MARQUEUR = "<!-- nouvelles entrées ici -->"

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import reglages

# Là où la trace se dépose quand le journal du chantier est hors d'atteinte :
# à côté du programme, dans le dépôt — le seul endroit dont il est sûr.
REPLI = os.path.join(ICI, "journal-de-seance-renoncements.md")

# Ce que les trois étapes de la séance ont noté à la dernière pause : « le dépôt
# a-t-il changé pendant cette séance ». C'est la seule source honnête ici — lire
# le dépôt maintenant mélangerait cette séance et la suivante.
MEMOIRE_ETAPES = os.path.join(ICI, "etapes-de-seance-etat.json")

# L'en-tête d'un fichier de mois neuf. Court par construction : le mot d'emploi
# complet vit dans la page de décision du chantier, et le recopier douze fois par
# an ferait douze sources d'une même chose — exactement ce que le vault interdit.
EN_TETE_MOIS = """---
type: session
chantier: {chantier}
date_creation: {jour}
date_maj: {jour}
tags: [session, journal, automatique, trace]
---

# Journal automatique des séances de code — {mois}

> ⚠️ **Écrit par une machine, jamais relu. Ce n'est pas un compte-rendu.**
>
> Une entrée est ajoutée toute seule à chaque fermeture d'une séance de code. Le
> programme ne comprend rien à ce qui s'est passé : il date, il compte, il
> recopie. **Il ne fait pas foi** — en cas de désaccord avec une page de
> décision, c'est la page de décision qui gagne.
>
> Ce qu'il sert à répondre : « qu'est-ce que j'ai touché mardi dernier, déjà ? »
> Ce qu'il ne remplace pas : les pages de décision et les comptes-rendus de
> séance. Voir [[{chemin}/index]].
>
> **Un fichier par mois.** Les mois précédents sont à côté, même nom, autre date.

Entrées les plus récentes en premier.

<!-- nouvelles entrées ici -->
"""


def en_local(horodatage):
    """Un horodatage de la transcription, ramené à l'heure de la machine.

    La transcription écrit en heure universelle. C'est la conversion qui décide
    de la DATE autant que de l'heure : sans elle, le travail d'une fin de soirée
    se range sous la veille.
    """
    try:
        brut = datetime.datetime.fromisoformat(horodatage.replace("Z", "+00:00"))
        return brut.astimezone()
    except Exception:
        return None


def maintenant():
    return datetime.datetime.now().astimezone()


def machine():
    """Le nom de l'ordinateur qui écrit l'entrée.

    Le dépôt vit sur deux machines. Sans ce nom, une entrée lue depuis l'autre
    ordinateur ne dit pas d'où elle vient, et deux traces qui se contredisent
    ressemblent à une seule qui se serait effacée.
    """
    return (platform.node() or "").split(".")[0] or "machine inconnue"


def dossier_sessions(cwd):
    return os.path.join(cwd, "docs", "wiki", "sessions")


def chemin_journal(cwd, quand):
    """Le fichier du mois de CETTE entrée — jamais du mois où le crochet tourne.

    Une séance ouverte le 31 à 23 h et fermée le 1er à 0 h 10 appartient au mois
    de son début : c'est l'horodatage de l'entrée qui décide, pas l'horloge.
    """
    return os.path.join(dossier_sessions(cwd), f"journal-automatique-{quand:%Y-%m}.md")


def assurer_journal(cwd, quand):
    """Le fichier du mois, créé s'il manque. None si le vault n'est pas branché.

    ⚠️ C'est le DOSSIER des séances qui décide, jamais le fichier. Depuis qu'il y
    a un fichier par mois, « le fichier n'est pas là » est l'état normal du
    premier jour d'un mois — le prendre pour un vault absent ferait renoncer le
    programme douze fois par an, proprement et sans raison.
    """
    dossier = dossier_sessions(cwd)
    if not os.path.isdir(dossier):
        return None

    journal = chemin_journal(cwd, quand)
    if not os.path.exists(journal):
        with open(journal, "w", encoding="utf-8") as f:
            f.write(EN_TETE_MOIS.format(jour=f"{quand:%Y-%m-%d}", mois=f"{quand:%Y-%m}",
                                         chantier=reglages.CHANTIER,
                                         chemin=reglages.chemin_du_chantier()))
    return journal


def inserer(journal, bloc):
    """Pose un bloc sous le repère du journal. Vrai si c'est écrit."""
    with open(journal, encoding="utf-8") as f:
        contenu = f.read()
    if MARQUEUR not in contenu:
        return False
    with open(journal, "w", encoding="utf-8") as f:
        f.write(contenu.replace(MARQUEUR, MARQUEUR + "\n\n" + bloc, 1))
    return True


def renoncer(cwd, raison, quand=None):
    """Dire qu'on n'écrit rien, et pourquoi — en une ligne.

    Un dispositif qui tourne tout seul pour nous protéger doit écrire quelque
    chose MÊME QUAND IL DÉCIDE DE NE RIEN FAIRE. Sans ça son abandon a
    exactement la forme du fonctionnement normal, et personne ne le remarque :
    une règle qui suppose que quelqu'un remarque quelque chose n'est jamais
    appliquée.

    Deux tentatives, dans l'ordre : le fichier du mois dans le chantier, puis le
    repli à côté du programme. La seconde existe parce que le motif le plus
    fréquent de renoncement est justement que le journal n'est pas atteignable.
    """
    quand = quand or maintenant()
    ligne = (f"- **[{quand:%Y-%m-%d}] {quand:%H:%M}** · {machine()} "
             f"— rien écrit : {raison}")
    pourquoi_le_repli = None
    try:
        journal = assurer_journal(cwd, quand)
        if journal and inserer(journal, ligne):
            return
        pourquoi_le_repli = ("le journal du chantier est hors d'atteinte"
                             if not journal else "son repère d'insertion manque")
    except Exception as e:
        pourquoi_le_repli = f"{type(e).__name__} — {e}"
    # Le repli dit POURQUOI il est le repli : une ligne qui atterrit ici sans
    # motif oblige à deviner ce qui manquait dans le chantier.
    ligne += f" *(déposé dans le repli du dépôt : {pourquoi_le_repli})*"
    try:
        with open(REPLI, "a", encoding="utf-8") as f:
            f.write(ligne + "\n")
    except Exception as e:
        # Plus rien à tenter dans un fichier : casser une fin de séance serait
        # pire. Mais le silence total n'est pas une option non plus — la sortie
        # d'erreur reste le dernier endroit où le dire.
        print(f"journal de séance — rien écrit nulle part : {raison} ; "
              f"le repli a échoué aussi : {type(e).__name__} — {e}",
              file=sys.stderr)


def renoncer_valeur_absente():
    """Chantier non réglé : direct au repli du dépôt, sans toucher au vault.

    Contrairement à `renoncer`, aucune tentative n'est faite du côté du
    chantier — tant que `reglages.CHANTIER` est vide, ce programme n'a
    littéralement rien à y écrire.
    """
    quand = maintenant()
    ligne = (f"- **[{quand:%Y-%m-%d}] {quand:%H:%M}** · {machine()} "
             f"— rien écrit : {reglages.VALEUR_ABSENTE}")
    try:
        with open(REPLI, "a", encoding="utf-8") as f:
            f.write(ligne + "\n")
    except Exception as e:
        print(f"journal de séance — rien écrit nulle part : {reglages.VALEUR_ABSENTE} ; "
              f"le repli a échoué aussi : {type(e).__name__} — {e}",
              file=sys.stderr)


def lire_transcription(chemin):
    """Renvoie (demandes, premier_horodatage, dernier_horodatage, motif).

    Le motif n'est rempli que si la transcription n'a pas pu être lue — et il
    s'écrit dans l'entrée : sans lui, « aucune demande » et « transcription
    absente » avaient la même tête, et l'entrée se datait de l'heure du crochet
    sans le dire.
    """
    demandes, premier, dernier = [], None, None
    if not chemin:
        return demandes, premier, dernier, "aucun chemin de transcription reçu"
    if not os.path.exists(chemin):
        return demandes, premier, dernier, f"transcription introuvable : {chemin}"

    with open(chemin, encoding="utf-8", errors="replace") as f:
        for ligne in f:
            try:
                e = json.loads(ligne)
            except ValueError:
                continue

            ts = e.get("timestamp")
            if ts:
                premier = premier or ts
                dernier = ts

            if e.get("type") != "user" or e.get("isMeta"):
                continue

            contenu = (e.get("message") or {}).get("content")
            if isinstance(contenu, str):
                texte = contenu
            elif isinstance(contenu, list):
                texte = " ".join(
                    b.get("text", "")
                    for b in contenu
                    if isinstance(b, dict) and b.get("type") == "text"
                )
            else:
                continue

            texte = " ".join(texte.split())
            # Les rappels système et les retours d'outil ne sont pas des demandes
            if not texte or texte.startswith("<"):
                continue
            demandes.append(texte[:200])

    if premier is None:
        return demandes, premier, dernier, "transcription sans aucun horodatage"
    return demandes, premier, dernier, None


def git(cwd, *args):
    """(sortie, panne) — la panne est nommée, jamais avalée.

    Un git qui ne répond pas rendait « », et « aucun commit » se lisait comme
    « git n'a pas répondu ». Les deux se distinguent maintenant dans l'entrée.
    """
    try:
        r = subprocess.run(
            ["git", "-C", cwd, *args],
            capture_output=True, text=True, timeout=15,
        )
        if r.returncode != 0:
            return "", (r.stderr.strip() or f"code de retour {r.returncode}")
        return r.stdout.strip(), None
    except Exception as e:
        return "", f"{type(e).__name__} — {e}"


def memoire_de(session_id):
    """Ce que les trois étapes ont noté de cette séance, ou un dictionnaire vide.

    ⚠️ RIEN NE SE RECALCULE ICI. « Le dépôt a-t-il changé » a été relevé à la
    dernière pause de la séance, quand le travail venait de finir ; repris
    maintenant, il vaudrait pour l'instant de la fermeture — un geste humain qui
    arrive parfois des heures plus tard, et qui mélangerait cette séance avec la
    suivante.
    """
    try:
        with open(MEMOIRE_ETAPES, encoding="utf-8") as f:
            tout = json.load(f)
    except (OSError, ValueError, AttributeError) as e:
        return {}, f"la mémoire des trois étapes n'est pas lisible : {type(e).__name__} — {e}"
    memoire = tout.get(session_id) if isinstance(tout, dict) else None
    if not memoire:
        return {}, "cette séance n'est pas dans la mémoire des trois étapes"
    return memoire, None


def dit_la_page(memoire):
    """La ligne qui nomme la page de séance que cette entrée accompagne.

    ⚠️ UNE TRACE QUI NE NOMME PAS SA PAGE OBLIGE À RECOUDRE À LA MAIN. Le journal
    disait l'heure, la durée et les enregistrements d'une séance, et il fallait
    deviner à quelle page de séance tout ça correspondait — alors que le lien
    existait déjà, à côté, dans la mémoire des trois étapes.

    Ce qui est écrit là est recopié, jamais interprété : le nom de la page, ou la
    raison connue de son absence.
    """
    page = memoire.get("page")
    if not page:
        dite = ("*pas écrite* — le dépôt n'a pas changé, la séance n'en devait pas"
                if memoire.get("change") is False
                else "*pas relevée* — les trois étapes n'ont rien noté ici")
    elif page.endswith(".md"):
        dite = f"[[{reglages.chemin_du_chantier()}/sessions/{page[:-3]}]]"
    else:
        dite = f"*aucune* — {page}"
    ligne = f"**Page de séance** — {dite}"
    index = memoire.get("index")
    return f"{ligne} · {index}" if index else ligne


def main():
    if reglages.chemin_du_chantier() is None:
        renoncer_valeur_absente()
        return

    donnees = json.loads(sys.stdin.read())
    cwd = donnees.get("cwd") or os.getcwd()
    motif = donnees.get("reason", "inconnu")

    demandes, premier, dernier, transcription_muette = lire_transcription(
        donnees.get("transcript_path"))
    debut = en_local(premier) if premier else None

    quand = debut or maintenant()

    journal = assurer_journal(cwd, quand)
    if journal is None:
        renoncer(cwd, "dossier des séances introuvable — le raccourci vers le vault "
                      "n'est pas branché", debut)
        return

    # Les deux bornes viennent de la transcription, jamais de l'heure qu'il est :
    # le crochet se déclenche à la fermeture, parfois des heures après la fin
    # réelle du travail. Sans borne de fin, la séance s'attribue les commits de
    # la séance d'à côté faits pendant ce retard.
    #
    # Elles partent ici EN HEURE UNIVERSELLE, telles que la transcription les
    # écrit : git lit le décalage horaire d'une date ISO et fait la conversion
    # lui-même. C'est l'AFFICHAGE qui doit être local, pas la sélection.
    commits, git_muet = (
        git(cwd, "log", "--oneline", "--since", premier, "--until", dernier)
        if premier and dernier
        else ("", "bornes de la séance inconnues — les commits n'ont pas été cherchés")
    )

    memoire, memoire_muette = memoire_de(donnees.get("session_id"))
    demandes_dites = f"{len(demandes)} demande" + ("s" if len(demandes) > 1 else "")
    lignes = [
        f"## [{quand:%Y-%m-%d}] {quand:%H:%M} · {machine()} · fin : {motif}",
        "",
        dit_la_page(memoire),
        "",
        f"**{demandes_dites}.**",
        "",
    ]
    lignes += [f"{i}. {d}" for i, d in enumerate(demandes, 1)] or ["*aucune*"]
    lignes += ["", "**Commits de la séance**", ""]
    lignes += [f"- `{c}`" for c in commits.splitlines()] or ["- *aucun*"]

    # CE QU'IL N'A PAS SU LIRE SE DIT DANS L'ENTRÉE (règle commune 31). Chacun
    # de ces silences avait la forme d'un fonctionnement normal : une séance
    # sans demande, sans commit, sans page — alors que c'était la transcription,
    # git ou la mémoire des étapes qui manquaient.
    silences = [s for s in (transcription_muette, git_muet, memoire_muette) if s]
    if silences:
        lignes += [""] + [f"⚠️ **Non lu** — {s}." for s in silences]

    # Une séance qui n'a rien laissé dans le dépôt ne doit pas sa page — mais si
    # elle a tranché quelque chose, ce quelque chose n'existe nulle part. C'est
    # le seul endroit d'où ça peut se dire, et ça ne coûte pas une interruption.
    change = memoire.get("change")
    if change is False:
        lignes += ["", "⚠️ **Aucune écriture dans le dépôt** — si une orientation "
                   "y a été tranchée, elle n'est nulle part (règle 27 : une "
                   "orientation se note, elle ne se tranche pas ici)."]
    elif change is None and not commits.strip():
        lignes += ["", "⚠️ **Aucun enregistrement, et l'état du dépôt en fin de "
                   "travail n'a pas été relevé** — s'il reste des modifications "
                   "en attente ou une orientation tranchée, rien ne le dit."]

    lignes += ["", "---", ""]

    if not inserer(journal, "\n".join(lignes)):
        renoncer(cwd, "repère d'insertion introuvable dans le journal", debut)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        # L'erreur elle-même se dit, au lieu d'être avalée. Elle ne remonte pas
        # pour autant : une fin de séance ne se casse pas.
        try:
            renoncer(os.getcwd(), f"erreur : {type(e).__name__} — {e}")
        except Exception as e2:
            print(f"journal de séance — erreur non consignée : {type(e).__name__} "
                  f"— {e} ; puis {type(e2).__name__} — {e2}", file=sys.stderr)
