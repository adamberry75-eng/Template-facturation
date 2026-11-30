#!/usr/bin/env python3
"""Le verrou mort s'efface seul, et il dit qui l'a posé.

Avant d'écrire quoi que ce soit, git dépose un fichier de verrou : un fichier
dont la seule existence signifie « une écriture est en cours ici ». Il l'efface
aussitôt après. Si le programme qui l'a déposé meurt avant de l'effacer — tué,
planté, la machine qui s'endort — le fichier reste. C'est un VERROU MORT : plus
personne ne le tient, et il bloque toute écriture git jusqu'à ce qu'un humain
l'efface à la main.

Ce programme fait deux choses, et la seconde est la plus difficile :

  1. il efface les verrous morts, et JAMAIS un verrou vivant ;
  2. il relève QUI dépose des verrous sur ce dépôt — un nom par déposeur, la
     première fois qu'il apparaît. Personne ne l'a jamais observé.

⚠️ VIVANT ET MORT SONT LE MÊME FICHIER. Rien dedans ne les distingue. Effacer un
verrou vivant interrompt une écriture git en cours : c'est le seul dégât que ce
programme puisse causer, donc la mesure de la mort EST le programme, le reste
n'est que plomberie. Trois signaux, et jamais un seul ne suffit :
  · personne ne tient le fichier ouvert (git le garde ouvert tant qu'il écrit) ;
  · le fichier est assez vieux ;
  · c'est toujours le même fichier qu'à la détection — revérifié juste avant le
    geste, pour qu'un verrou tout neuf ne soit jamais pris pour le mort qu'il
    vient de remplacer.

⚠️ UN VERROU VIVANT NE DURE QUE QUELQUES MILLISECONDES, ET C'EST MESURÉ. Le
premier dessin de ce programme voulait attraper un verrou vivant pour demander
qui le tient : sur quarante enregistrements de suite, il n'en a attrapé AUCUN.
Le seul fait de lancer l'outil qui nomme les tenants coûte plus que la vie du
verrou. Un chemin de réaction, si court soit-il, arrive toujours après la mort.
L'attribution ne vient donc PAS d'ici : elle vient de deux petits programmes que
git appelle pendant qu'il écrit, et qui n'ont rien à courser puisqu'ils SONT le
processus qui tient le verrou.

⚠️ ET C'EST AUSSI EUX QUI DÉCLENCHENT LE MÉNAGE QUAND AUCUNE SÉANCE N'EST
OUVERTE. Le veilleur de fond ne peut pas tourner quand le dépôt vit dans un
dossier que macOS protège — le Bureau, les Documents : un programme lancé par la
machine s'y voit refuser jusqu'à la lecture de son propre code, sans rien
demander à personne. Ces deux programmes-là, enfants de qui lance git, héritent
de ses accès. GitHub Desktop récupère tout seul en tâche de fond : c'est ce
battement-là qui fait le ménage quand Adam est devant lui.

⚠️ IL N'EMPÊCHE JAMAIS RIEN DE TOURNER, MAIS IL NE SE TAIT PAS. Quatre sortes de
lignes, à l'heure locale : un effacement · un déposeur vu pour la première fois ·
un renoncement et son motif · et une ligne par jour quand il n'y a rien à dire.
La dernière est celle qui compte le plus : sans elle, « il n'a rien écrit » et
« il n'y avait rien à écrire » sont indiscernables, et un veilleur mort a
exactement la forme d'un veilleur qui veille.

⚠️ TOUTES LES DATES SONT EN HEURE LOCALE. Une heure venue d'une horloge
universelle décale la date elle-même en début et en fin de journée, et range le
travail d'une nuit sous la veille.

Modes :
  verifie     une passe, puis on sort — ce que fait l'ouverture d'une séance
  surveille   le veilleur résident, réveillé par le noyau — ce que lance la machine
  arme        pose le veilleur sur cette machine et le démarre
  desarme     le retire
  etat        dit à l'écran où en est le dispositif
"""

import datetime
import json
import os
import platform
import plistlib
import re
import select
import subprocess
import sys

DEPOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICI = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(0, ICI)
import reglages

# --- Ce que le dispositif considère comme un verrou -------------------------
# Tout ce qui porte le suffixe sous le dossier de git, plus les deux verrous
# historiques qui ne le portent pas. Rien d'autre n'est jamais candidat.
SUFFIXE = ".lock"
SANS_SUFFIXE = {"shallow_lock", "gc.pid"}

# --- Les deux attentes -----------------------------------------------------
# Aucune écriture git légitime ne laisse un verrou sans le tenir pendant une
# minute. La seconde vaut quand l'outil qui nomme les tenants manque : on efface
# alors sur l'âge seul, et LA LIGNE LE DIT — un dispositif qui refuserait d'agir
# rendrait sa promesse fausse en silence, ce qui est pire.
ATTENTE = 45
ATTENTE_AVEUGLE = 900

# Un verrou tenu depuis si longtemps n'est plus une opération ordinaire : ça se
# dit une fois, sans jamais y toucher.
TENU_TROP_LONGTEMPS = 600

REVEIL = 20  # secondes ; le filet sous les notifications du noyau

# --- Où les lignes se déposent ---------------------------------------------
MARQUEUR = "<!-- nouvelles entrées ici -->"
REPLI = os.path.join(ICI, "verrou-git-hors-vault.md")
MEMOIRE = os.path.join(ICI, "verrou-git-deposeurs.json")
RELEVE = os.path.join(ICI, "verrou-git-releve.tsv")
RELEVE_GARDE = 2000  # lignes conservées : de quoi remonter à un verrou vieux de plusieurs jours

LSOF = "/usr/sbin/lsof"
# L'étiquette porte le nom du dossier du dépôt : deux dépôts nés du même moule,
# sur le même Mac, sous une étiquette fixe se débrancheraient l'un l'autre —
# launchd n'admet qu'un veilleur par étiquette.
ETIQUETTE = f"verrou-git.{re.sub(r'[^A-Za-z0-9-]', '-', os.path.basename(DEPOT))}"
PLIST = os.path.expanduser(f"~/Library/LaunchAgents/{ETIQUETTE}.plist")

ENTETE_JOURNAL = """---
type: session
chantier: {chantier}
date_creation: {date}
date_maj: {date}
tags: [session, journal, automatique, trace, git, verrou]
---

# Journal des verrous de git

> ⚠️ **Écrit par une machine, jamais relu. Ce n'est pas un compte-rendu.**
>
> Un programme du dépôt efface les verrous morts de git — ces fichiers qu'une
> écriture interrompue laisse en travers du chemin, et qu'Adam effaçait à la
> main. Il dépose ici une ligne à chaque fois qu'il agit, à chaque fois qu'il
> renonce, et une fois par jour quand il n'a rien à dire.
>
> **Ce que ce fichier sert à répondre :** « qui dépose ces verrous ? » — personne
> ne l'avait jamais observé. Chaque déposeur y est nommé **une fois**, la première
> fois qu'il apparaît : c'est un recensement, et un inconnu qui s'y ajoute se voit
> seul sur sa ligne.
>
> **La ligne quotidienne n'est pas du bruit** : sans elle, un veilleur mort a
> exactement la forme d'un veilleur qui veille.
>
> **Il ne conclut jamais.** Il relève.

{marqueur}
"""


# ---------------------------------------------------------------------------
# L'heure, et les lignes
# ---------------------------------------------------------------------------

def maintenant():
    return datetime.datetime.now().astimezone()


def machine():
    """Le nom de l'ordinateur qui écrit la trace.

    « Armé sur cette machine » et « refuse de démarrer sur cette machine » se
    lisent exactement pareil depuis l'autre ordinateur : c'est ce qui a fait
    chercher une matinée ce qui aurait effacé des accroches qui n'avaient
    jamais été posées là. Le nom est dans la ligne, il n'est plus à deviner.
    """
    return (platform.node() or "").split(".")[0] or "machine inconnue"


def horodate(quand):
    return f"- **[{quand:%Y-%m-%d}] {quand:%H:%M}** · {machine()}"


def chemin_journal():
    return os.path.join(DEPOT, "docs", "wiki", "sessions", "journal-des-verrous.md")


def inserer(bloc):
    """Pose un bloc sous le repère du journal du chantier. Vrai si c'est écrit.

    Crée le journal s'il manque — mais seulement si le dossier qui l'accueille
    existe. Un dossier absent veut dire que le raccourci vers le vault n'est pas
    branché sur cette machine, et fabriquer l'arborescence à sa place
    inventerait un vault de contrebande.
    """
    journal = chemin_journal()
    if not os.path.isdir(os.path.dirname(journal)):
        return False
    if not os.path.exists(journal):
        with open(journal, "w", encoding="utf-8") as f:
            f.write(ENTETE_JOURNAL.format(
                date=f"{maintenant():%Y-%m-%d}", marqueur=MARQUEUR,
                chantier=reglages.CHANTIER))
    with open(journal, encoding="utf-8") as f:
        contenu = f.read()
    if MARQUEUR not in contenu:
        return False
    with open(journal, "w", encoding="utf-8") as f:
        f.write(contenu.replace(MARQUEUR, MARQUEUR + "\n\n" + bloc, 1))
    return True


def ecrire(bloc):
    """Deux tentatives : le journal du chantier, puis le repli dans le dépôt.

    Le repli existe parce que le motif de renoncement le plus probable est
    justement que le journal est hors d'atteinte. Chantier non réglé (T5) :
    aucune tentative côté vault, direct au repli — il n'y a littéralement
    rien à y écrire.
    """
    if reglages.chemin_du_chantier() is not None:
        try:
            if inserer(bloc):
                return "chantier"
        except Exception:
            pass
    try:
        with open(REPLI, "a", encoding="utf-8") as f:
            f.write(bloc + "\n")
        return "repli"
    except Exception:
        return None  # plus rien à tenter : gêner la machine serait pire


def renoncer(raison, quand=None):
    """Dire qu'on n'écrit rien, et pourquoi — en une ligne.

    Un dispositif qui tourne tout seul pour nous protéger écrit quelque chose
    MÊME QUAND IL DÉCIDE DE NE RIEN FAIRE. Sans ça son abandon a exactement la
    forme du fonctionnement normal, et personne ne le remarque.
    """
    ecrire(f"{horodate(quand or maintenant())} — rien fait : {raison}")


# ---------------------------------------------------------------------------
# La mémoire des déposeurs, et la ligne quotidienne
# ---------------------------------------------------------------------------

def lire_memoire():
    try:
        with open(MEMOIRE, encoding="utf-8") as f:
            m = json.load(f)
    except Exception:
        m = {}
    m.setdefault("deposeurs", [])
    m.setdefault("jour", None)
    m.setdefault("passes", 0)
    m.setdefault("vivants_laisses", 0)
    m.setdefault("morts_effaces", 0)
    return m


def ranger_memoire(m):
    try:
        with open(MEMOIRE, "w", encoding="utf-8") as f:
            json.dump(m, f, ensure_ascii=False, indent=1)
    except Exception:
        pass  # la mémoire n'est qu'un confort : sans elle on redit un nom, c'est tout


def battement(m, quand):
    """La ligne du jour : il est vivant, et voilà ce qu'il a vu.

    Elle sort au premier réveil d'un jour nouveau, et elle solde le jour d'avant.
    Elle est émise par n'importe lequel des deux modes : si le veilleur est mort,
    l'ouverture de séance la pose quand même, et son absence se lit.
    """
    aujourdhui = f"{quand:%Y-%m-%d}"
    if m["jour"] == aujourdhui:
        return
    if m["jour"] is None:
        # Le premier réveil de tous. Sans cette ligne, un dispositif qui n'a rien
        # eu à faire son premier jour n'aurait laissé aucune trace du tout, et son
        # entrée en service serait indiscernable de son absence.
        ecrire(f"{horodate(quand)} — **entrée en service** sur cette machine, "
               f"sur le dépôt `{os.path.basename(DEPOT)}`.")
    else:
        ecrire(
            f"{horodate(quand)} — rien à signaler pour le {m['jour']} : "
            f"{m['passes']} vérifications, {m['vivants_laisses']} verrous vivants "
            f"laissés tranquilles, {m['morts_effaces']} mort"
            f"{'s' if m['morts_effaces'] != 1 else ''} effacé"
            f"{'s' if m['morts_effaces'] != 1 else ''}."
        )
    m.update(jour=aujourdhui, passes=0, vivants_laisses=0, morts_effaces=0)


# ---------------------------------------------------------------------------
# Qui tient le fichier
# ---------------------------------------------------------------------------

def lancer(args, delai=8):
    """(sortie, code) — ou (None, None) si l'outil n'a pas pu répondre."""
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=delai)
        return r.stdout.strip(), r.returncode
    except Exception:
        return None, None


def portrait(pid):
    """(parent, chemin du programme, ligne de commande entière) — ou None.

    ⚠️ Deux interrogations et non une, et c'est nécessaire : sur un Mac, le chemin
    d'un programme contient des espaces (`Application Support`, `Mon App.app`).
    Une seule interrogation mélangeant le parent, le chemin et les arguments ne
    se redécoupe pas — le nom du programme sortait faux, et le recensement
    comptait deux inconnus là où il y avait un habitué.

    ⚠️ Sans demander la pleine largeur, la ligne de commande est coupée à la
    largeur de la fenêtre. Un chemin coupé change de nom à chaque fenêtre.
    """
    sortie, code = lancer(["/bin/ps", "-ww", "-o", "ppid=,comm=", "-p", str(pid)])
    if code != 0 or not sortie:
        return None
    tete, _, programme = sortie.strip().partition(" ")
    try:
        parent = int(tete)
    except ValueError:
        return None
    programme = programme.strip()
    if not programme:
        return None
    ligne, _ = lancer(["/bin/ps", "-ww", "-o", "command=", "-p", str(pid)])
    return parent, programme, (ligne or programme).strip()


def chaine_du_processus(pid, niveaux=4):
    """« git fetch ← GitHub Desktop ← launchd » — le nom, et de qui il vient.

    C'est la chaîne des parents qui distingue une commande venue de
    l'application GitHub Desktop d'une commande venue d'une séance de code ou
    d'un lecteur venu de l'extérieur : le premier maillon dit `git` dans tous les
    cas, et c'est le deuxième ou le troisième qui nomme le coupable.
    """
    maillons, courant = [], pid
    for _ in range(niveaux):
        vu = portrait(courant)
        if not vu:
            break
        courant, programme, ligne = vu
        maillons.append((programme, ligne))
        if courant <= 1:
            break
    return maillons


def nom_court(programme):
    return os.path.basename(programme.rstrip("/")) or programme


def sous_commande(programme, ligne):
    """Le premier mot après le programme — `status`, `fetch`, `commit`.

    C'est lui qui sépare une récupération d'un enregistrement, et donc un
    déposeur qui reviendra tous les jours d'un déposeur qui ne se voit qu'une
    fois.
    """
    nom = nom_court(programme)
    mots = ligne.split()
    for rang, mot in enumerate(mots):
        if os.path.basename(mot) == nom:
            reste = mots[rang + 1:]
            return reste[0] if reste and not reste[0].startswith("-") else ""
    return ""


def signature(maillons):
    """Ce sur quoi le recensement compte deux fois le même déposeur.

    Le nom des programmes de la chaîne, plus la sous-commande du premier. Jamais
    un numéro de processus, jamais un chemin complet : les deux changent à chaque
    lancement et feraient passer un habitué pour un inconnu à chaque fois.
    """
    morceaux = []
    for rang, (programme, ligne) in enumerate(maillons):
        nom = nom_court(programme)
        if rang == 0:
            suite = sous_commande(programme, ligne)
            if suite:
                nom = f"{nom} {suite}"
        morceaux.append(nom)
    return " ← ".join(morceaux)


# ---------------------------------------------------------------------------
# Le relevé : qui lance git sur ce dépôt
# ---------------------------------------------------------------------------
#
# ⚠️ MESURÉ, ET C'EST CE QUI A CHANGÉ LA CONCEPTION. Attraper un verrou VIVANT
# pour demander qui le tient ne marche pas : sur quarante enregistrements de
# suite, le veilleur réveillé par le noyau n'en a attrapé AUCUN. Le verrou de
# l'index d'un petit enregistrement vit quelques millisecondes, et le seul fait
# de lancer l'outil qui nomme les tenants coûte davantage. Le chemin de réaction
# arrivera toujours après la mort.
#
# Ce qui marche à la place : DEMANDER À GIT DE SE DÉNONCER LUI-MÊME. Git appelle
# deux petits crochets pendant qu'il écrit — l'un quand il écrit l'index, l'autre
# quand il écrit une référence : exactement les deux moments où les verrous qui
# bloquent Adam existent. Le crochet n'a rien à courser : il EST le processus, il
# note sa propre ascendance et il sort. Aucune concurrence, aucune fenêtre à
# manquer.
#
# Le partage du travail : le crochet RELÈVE (une ligne brute, quelques
# millisecondes, aucune logique — il tourne à chaque écriture de git) et ce
# programme INTERPRÈTE (il dédoublonne, il écrit les lignes de la trace, il
# rogne le relevé). Mettre la logique dans le crochet ralentirait chaque commande
# git de l'application GitHub Desktop.

CROCHET = r"""#!/bin/sh
# Relevé : qui lance git sur ce dépôt, et sous quel parent.
# marque-de-generation: chemin-derive-de-$0
#
# Posé par le programme des verrous du dépôt (mode « arme »). Il écrit UNE LIGNE
# BRUTE et il sort : aucune logique ici, c'est ce programme-là qui dédoublonne et
# qui écrit dans la trace du chantier.
#
# Pourquoi ce crochet existe : un verrou de git vit quelques millisecondes, donc
# aucun surveillant extérieur n'arrive à temps pour demander qui le tient. Ce
# crochet, lui, EST le processus qui tient le verrou. Mesuré : sur quarante
# enregistrements, un veilleur extérieur réveillé par le noyau n'en a attrapé
# aucun.
#
# ⚠️ IL DOIT RESTER QUASI GRATUIT — il tourne à chaque écriture de git, donc à
# chaque battement de l'application GitHub Desktop.
# ⚠️ MESURÉ, ET À L'INVERSE DE L'INTUITION : demander la table entière des
# processus une seule fois pour la remonter sur place coûte 3 à 4 fois PLUS que
# ces huit interrogations ciblées (30-40 ms contre 10 ms) — cette machine porte
# près de huit cents processus. Ne pas « optimiser » ce bloc sans le remesurer.
# ⚠️ IL NE FAIT JAMAIS ÉCHOUER UNE OPÉRATION GIT : il sort toujours en 0.

# Le crochet des références reçoit des lignes sur son entrée : on les vide, sinon
# git écrit dans un tuyau que personne ne lit. Jamais depuis un terminal, où
# « cat » attendrait indéfiniment.
[ -t 0 ] || cat > /dev/null 2>&1

[ "$1" = "committed" ] && exit 0   # le verrou n'existe plus à ce stade
[ "$1" = "aborted" ] && exit 0

# ⚠️ LE CHEMIN DU DÉPÔT SE DÉRIVE, IL NE S'ÉCRIT JAMAIS EN DUR. Ce crochet vit
# dans le dossier des crochets de git : la racine du dépôt est à deux dossiers
# au-dessus de lui, et il n'a besoin de rien d'autre pour se situer.
#
# Un chemin écrit en dur survit au déplacement du dépôt en désignant le vide, et
# ce crochet-ci écrit dans le vide SANS SE PLAINDRE — l'écriture est déjà muette
# par construction (elle ne doit jamais faire échouer une commande git). Constaté
# le 2026-08-17 : le dépôt avait changé de dossier, le relevé n'enregistrait plus
# rien depuis, et rien ne le disait.
#
# ⚠️ CE CROCHET NE PEUT PAS SE PLAINDRE LUI-MÊME, et c'est assumé : s'il n'arrive
# pas à se situer, il n'a par définition aucun endroit où déposer sa plainte.
# C'est donc le programme des verrous qui la porte à sa place, à l'ouverture
# d'une séance : il vérifie que les crochets posés savent se situer, et pas
# seulement qu'ils existent.
_CROCHETS=$(cd "$(dirname "$0")" 2>/dev/null && pwd) || exit 0
[ -n "$_CROCHETS" ] || exit 0
GITDIR=$(dirname "$_CROCHETS")     # .git/hooks → .git
DEPOT=$(dirname "$GITDIR")         # .git       → la racine du dépôt
RELEVE="$DEPOT/scripts/verrou-git-releve.tsv"
PROGRAMME="$DEPOT/scripts/verrou-git.py"

# Le chemin du programme est relevé À PART de ses arguments, et ce n'est pas un
# détail : sur un Mac il contient des espaces (« /Applications/GitHub
# Desktop.app/… »). Redécoupé depuis la ligne complète, le nom sort faux et la
# sous-commande est perdue — GitHub Desktop qui récupère et GitHub Desktop qui
# enregistre deviendraient le même déposeur.
programme=$(/bin/ps -o comm= -p "$PPID" 2>/dev/null)
commande=$(/bin/ps -ww -o command= -p "$PPID" 2>/dev/null | cut -c1-200)
parents=""
p=$PPID
for _ in 1 2 3 4; do
  p=$(/bin/ps -o ppid= -p "$p" 2>/dev/null | tr -d ' ')
  [ -z "$p" ] && break
  [ "$p" -le 1 ] && break
  n=$(/bin/ps -o comm= -p "$p" 2>/dev/null)
  [ -z "$n" ] && break
  parents="$parents${parents:+ ← }$(basename "$n")"
done

printf '%s\t%s\t%s\t%s\t%s\n' \
  "$(date '+%Y-%m-%d %H:%M:%S')" "$(basename "$0")" "$commande" "$parents" \
  "$programme" >> "$RELEVE" 2>/dev/null

# Un verrou qui traîne : on réveille le nettoyeur.
#
# ⚠️ C'EST LE SEUL CHEMIN QUI COUVRE ADAM SEUL DEVANT GITHUB DESKTOP sur une
# machine où le veilleur permanent ne peut pas tourner. Le protège-données de
# macOS refuse le Bureau à un programme de fond ; ce crochet-ci, lui, est un
# enfant de qui lance git, donc il hérite de ses accès. GitHub Desktop récupère
# tout seul en tâche de fond : c'est ce battement-là qui fait le ménage.
#
# Le test est un filtre bon marché, jamais une décision : le nettoyeur revérifie
# tout, et c'est lui seul qui décide qu'un verrou est mort. En tâche de fond,
# pour ne jamais retenir git.
for v in index.lock HEAD.lock config.lock packed-refs.lock; do
  [ -e "$GITDIR/$v" ] || continue
  if [ -n "$(/usr/bin/find "$GITDIR/$v" -mmin +1 2>/dev/null)" ]; then
    ( "@PYTHON@" "$PROGRAMME" verifie >/dev/null 2>&1 & ) &
    break
  fi
done

exit 0
"""

CROCHETS = ("post-index-change", "reference-transaction")

# Deux marques dans le texte d'un crochet posé, et elles répondent à deux
# questions différentes :
#   · est-il de nous ? — seule autorisation de le remplacer ou de le retirer ;
#   · sait-il se situer tout seul ? — sinon il est d'une génération périmée.
MARQUE_NOTRE = "Relevé : qui lance git sur ce dépôt"
MARQUE_DERIVE = "marque-de-generation: chemin-derive-de-$0"


def lire_releve():
    """[(quand, crochet, commande, parents, programme)] — le plus récent en dernier."""
    lignes = []
    try:
        with open(RELEVE, encoding="utf-8", errors="replace") as f:
            brut = f.read().splitlines()
    except Exception:
        return lignes
    for ligne in brut:
        pieces = ligne.split("\t")
        if len(pieces) < 4:
            continue
        try:
            quand = datetime.datetime.strptime(
                pieces[0], "%Y-%m-%d %H:%M:%S").astimezone()
        except ValueError:
            continue
        programme = pieces[4] if len(pieces) > 4 else ""
        lignes.append((quand, pieces[1], pieces[2], pieces[3], programme))
    return lignes


def signature_relevee(commande, parents, programme=""):
    """Le nom du déposeur, stable d'un lancement à l'autre.

    Le chemin du programme vient d'un champ à lui : un chemin qui contient un
    espace — le cas de toute application Mac — ne se redécoupe pas depuis la
    ligne de commande complète.
    """
    if programme:
        tete = f"{nom_court(programme)} {sous_commande(programme, commande)}".strip()
    else:
        mots = commande.split()
        nom = os.path.basename(mots[0]) if mots else commande.strip()
        suite = mots[1] if len(mots) > 1 and not mots[1].startswith("-") else ""
        tete = f"{nom} {suite}".strip()
    return " ← ".join([tete] + [p for p in parents.split(" ← ") if p.strip()])


def qui_tournait(quand, marge=120):
    """Ce que git écrivait autour de cet instant, d'après son propre relevé.

    C'est l'attribution d'un verrou MORT : plus personne à interroger, mais git a
    laissé une ligne datée à la seconde en entrant dans l'écriture. Le rapproché
    n'est pas une preuve — c'est le meilleur témoin qui reste, et il est nommé.
    """
    proches = [
        (abs((q - quand).total_seconds()), signature_relevee(c, p, g), q)
        for q, _, c, p, g in lire_releve()
        if abs((q - quand).total_seconds()) <= marge
    ]
    proches.sort()
    return " · ".join(f"`{sig}` à {q:%H:%M:%S}" for _, sig, q in proches[:3])


def depouiller_releve(m, quand):
    """Recense les déposeurs jamais vus, puis rogne le relevé.

    Un nom, une fois. Le relevé s'empile à chaque écriture de git — sans rognage
    il grossirait sans fin, et sans lui on ne pourrait plus rattacher un verrou
    vieux de deux jours à ce qui tournait.
    """
    a_dire = []
    lignes = lire_releve()
    if not lignes:
        return a_dire
    for q, crochet, commande, parents, programme in lignes:
        sig = signature_relevee(commande, parents, programme)
        if not sig or sig in m["deposeurs"]:
            continue
        m["deposeurs"].append(sig)
        ranger_memoire(m)
        ecrire(
            f"{horodate(quand)} — **déposeur vu pour la première fois** : "
            f"`{sig}`\n"
            f"  - relevé par git lui-même le {q:%Y-%m-%d} à {q:%H:%M:%S}, "
            f"crochet `{crochet}`\n"
            f"  - `{commande[:160]}`"
        )
        a_dire.append(f"nouveau déposeur de verrou recensé : {sig}")
    if len(lignes) > RELEVE_GARDE:
        try:
            with open(RELEVE, encoding="utf-8", errors="replace") as f:
                queue = f.read().splitlines()[-RELEVE_GARDE:]
            with open(RELEVE, "w", encoding="utf-8") as f:
                f.write("\n".join(queue) + "\n")
        except Exception:
            pass
    return a_dire


def etat_crochet(nom):
    """« absent » · « etranger » · « perime » · « bon ».

    ⚠️ EXISTER NE SUFFIT PAS, et l'avoir cru a coûté une panne parfaitement
    muette. Le contrôle d'avant ne regardait que la présence du fichier : après
    un déplacement du dépôt, les crochets de la génération précédente étaient
    toujours là — la vérification d'ouverture les déclarait branchés — et ils
    écrivaient depuis des jours dans un dossier qui n'existait plus. Un crochet
    dont le chemin est écrit en dur a exactement la forme d'un crochet qui marche.
    """
    chemin = os.path.join(dossier_git(), "hooks", nom)
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            contenu = f.read()
    except OSError:
        return "absent"
    if MARQUE_NOTRE not in contenu:
        return "etranger"   # le travail de quelqu'un d'autre : on n'y touche pas
    return "bon" if MARQUE_DERIVE in contenu else "perime"


def crochets_a_brancher():
    """[(nom, état)] — tout ce qui n'est pas un crochet à nous en état de marche."""
    return [(nom, e) for nom, e in ((n, etat_crochet(n)) for n in CROCHETS)
            if e != "bon"]


def dire_crochets(a_brancher):
    """Le mot juste selon le motif : rien ne se dit pareil selon qu'un crochet
    manque, qu'il est périmé, ou qu'il appartient à quelqu'un d'autre."""
    mots = {"absent": "pas posé", "perime": "périmé (chemin écrit en dur)",
            "etranger": "occupé par un autre crochet"}
    return ", ".join(f"{nom} — {mots[e]}" for nom, e in a_brancher)


def poser_crochets():
    """Renvoie (posés, rebranchés, refusés).

    ⚠️ UN CROCHET QUI N'EST PAS DE NOUS N'EST JAMAIS ÉCRASÉ. Ce dépôt en a déjà
    deux au même endroit, qui fabriquent la carte du code. Écraser le travail de
    quelqu'un d'autre pour s'installer serait exactement le genre de dégât
    silencieux que ce dispositif est censé empêcher.
    **Un crochet à nous d'une génération périmée, lui, se remplace** : le laisser
    intact au nom de la même prudence reviendrait à protéger un fichier qui
    n'écrit plus nulle part.
    """
    dossier = os.path.join(dossier_git(), "hooks")
    os.makedirs(dossier, exist_ok=True)
    poses, rebranches, refuses = [], [], []
    for nom in CROCHETS:
        etat_actuel = etat_crochet(nom)
        if etat_actuel == "etranger":
            refuses.append(nom)
            continue
        if etat_actuel == "bon":
            continue
        chemin = os.path.join(dossier, nom)
        with open(chemin, "w", encoding="utf-8") as f:
            # Remplacement et non gabarit : le relevé des parents est écrit en awk,
            # dont les accolades ne survivent pas à un gabarit à trous.
            # Seul l'interpréteur reste substitué — c'est une adresse de la
            # machine, pas du dépôt : elle ne bouge pas quand le dépôt déménage,
            # et le crochet ne peut pas la deviner.
            f.write(CROCHET.replace("@PYTHON@", sys.executable))
        os.chmod(chemin, 0o755)
        (rebranches if etat_actuel == "perime" else poses).append(nom)
    return poses, rebranches, refuses


def tenants(chemin):
    """(portraits, l'outil a pu répondre).

    Portraits vide + outil disponible = personne ne le tient, c'est le fait qui
    autorise l'effacement. Outil indisponible = on ne sait pas, et ne pas savoir
    n'est jamais un feu vert.
    """
    if not os.path.exists(LSOF):
        return [], False
    sortie, code = lancer([LSOF, "-w", "-t", "--", chemin])
    if code == 1 and not sortie:
        return [], True  # lsof sort en 1 quand il ne trouve personne
    if code != 0 or sortie is None:
        return [], False
    portraits = []
    for brut in sortie.split():
        try:
            portraits.append(chaine_du_processus(int(brut)))
        except ValueError:
            continue
    return [p for p in portraits if p], True


# ---------------------------------------------------------------------------
# Les verrous, et ce qu'on sait d'eux
# ---------------------------------------------------------------------------

def dossier_git():
    return os.path.join(DEPOT, ".git")


def est_fanout(nom):
    return len(nom) == 2 and all(c in "0123456789abcdef" for c in nom)


def verrous():
    """Tous les verrous présents sous le dossier de git.

    Les dossiers d'objets et de gros contenus sont sautés : aucun verrou n'y
    naît, et les parcourir coûterait à chaque réveil.
    """
    trouves = []
    for racine, dossiers, fichiers in os.walk(dossier_git()):
        dossiers[:] = [d for d in dossiers
                       if not est_fanout(d) and d not in ("lfs", "modules")]
        for nom in fichiers:
            if nom.endswith(SUFFIXE) or nom in SANS_SUFFIXE:
                trouves.append(os.path.join(racine, nom))
    return trouves


def identite(chemin):
    """De quoi reconnaître QUE C'EST LE MÊME FICHIER, pas seulement le même nom.

    Le garde-fou du geste : entre la détection et l'effacement, un verrou tout
    neuf peut avoir pris la place du mort. Il porterait le même nom et ne devrait
    jamais être touché.
    """
    st = os.stat(chemin)
    return st.st_ino, round(getattr(st, "st_birthtime", st.st_mtime), 3), st.st_size


def naissance(chemin):
    st = os.stat(chemin)
    return datetime.datetime.fromtimestamp(
        getattr(st, "st_birthtime", st.st_mtime)).astimezone()


TEMOINS = ("HEAD", "ORIG_HEAD", "FETCH_HEAD", "MERGE_HEAD", "CHERRY_PICK_HEAD",
           "COMMIT_EDITMSG", "index", "packed-refs", "rebase-merge", "rebase-apply")


def operation_en_cours(quand):
    """Ce qui était en train de s'écrire à la naissance du verrou.

    Pour un verrou déjà mort quand on le trouve, il n'y a plus personne à
    nommer : c'est tout ce qui reste, et c'est beaucoup. `FETCH_HEAD` touché à la
    seconde près dit une récupération, `COMMIT_EDITMSG` un enregistrement,
    `ORIG_HEAD` un déplacement. L'opération et l'heure, ensemble, suffisent
    presque toujours à désigner le coupable.
    """
    reference, proches = quand.timestamp(), []
    for nom in TEMOINS:
        chemin = os.path.join(dossier_git(), nom)
        try:
            ecart = os.stat(chemin).st_mtime - reference
        except OSError:
            continue
        if abs(ecart) <= 120:
            proches.append((abs(ecart), nom, ecart))
    proches.sort()
    return " · ".join(
        f"`{nom}` {abs(ecart):.0f} s {'après' if ecart >= 0 else 'avant'}"
        for _, nom, ecart in proches[:4]
    )


def duree(secondes):
    secondes = int(secondes)
    if secondes < 90:
        return f"{secondes} s"
    if secondes < 5400:
        return f"{secondes // 60} min"
    if secondes < 172800:
        return f"{secondes // 3600} h"
    return f"{secondes // 86400} j"


# ---------------------------------------------------------------------------
# La passe
# ---------------------------------------------------------------------------

SUIVIS = {}  # chemin -> ce qu'on sait de lui depuis qu'on l'a vu


def passe(m):
    """Une vérification complète. Renvoie ce qu'il y a à dire à l'écran."""
    a_dire = []
    git = dossier_git()
    if not os.path.isdir(git):
        renoncer("le dossier de git est introuvable ou illisible — "
                 f"rien vérifié dans {os.path.basename(DEPOT)}")
        return ["le dossier de git est introuvable : rien n'a été vérifié"]

    m["passes"] += 1
    quand = maintenant()
    battement(m, quand)

    try:
        presents = verrous()
    except Exception as e:
        renoncer(f"le dossier de git n'a pas pu être parcouru : {type(e).__name__} — {e}")
        return ["le dossier de git n'a pas pu être parcouru"]

    a_dire += depouiller_releve(m, quand)

    for parti in set(SUIVIS) - set(presents):
        SUIVIS.pop(parti, None)  # effacé par celui qui l'avait posé : la normale

    for chemin in presents:
        try:
            a_dire += examiner(chemin, m, quand)
        except FileNotFoundError:
            SUIVIS.pop(chemin, None)  # disparu pendant qu'on le regardait : parfait
        except Exception as e:
            renoncer(f"`{os.path.relpath(chemin, git)}` n'a pas pu être examiné : "
                     f"{type(e).__name__} — {e}", quand)
    return a_dire


def examiner(chemin, m, quand):
    a_dire = []
    court = os.path.relpath(chemin, dossier_git())
    empreinte = identite(chemin)
    ne_le = naissance(chemin)
    age = (quand - ne_le).total_seconds()

    connu = SUIVIS.get(chemin)
    if connu is None or connu["empreinte"] != empreinte:
        connu = SUIVIS[chemin] = {"empreinte": empreinte, "vu": quand, "dit": False}

    qui, outil = tenants(chemin)

    # --- Le recensement : un nom, une fois -------------------------------
    for maillons in qui:
        sig = signature(maillons)
        if sig not in m["deposeurs"]:
            m["deposeurs"].append(sig)
            ranger_memoire(m)
            ecrire(
                f"{horodate(quand)} — **déposeur vu pour la première fois** : "
                f"`{sig}`\n"
                f"  - sur `{court}`\n"
                f"  - " + "\n  - ".join(f"`{ligne[:160]}`" for _, ligne in maillons)
            )
            a_dire.append(f"nouveau déposeur de verrou recensé : {sig}")

    # --- Vivant : on n'y touche pas --------------------------------------
    if qui:
        m["vivants_laisses"] += 1
        if age >= TENU_TROP_LONGTEMPS and not connu["dit"]:
            connu["dit"] = True
            renoncer(f"`{court}` est tenu depuis {duree(age)} par "
                     f"`{signature(qui[0])}` — vivant, laissé en place", quand)
            a_dire.append(f"{court} est tenu depuis {duree(age)} — laissé en place")
        return a_dire

    # --- Personne ne le tient : reste l'âge ------------------------------
    attente = ATTENTE if outil else ATTENTE_AVEUGLE
    if age < attente:
        m["vivants_laisses"] += 1
        return a_dire  # trop jeune pour être déclaré mort : c'est peut-être une naissance

    preuve = ("personne ne le tenait" if outil else
              f"⚠️ décidé sur l'âge seul : l'outil qui nomme les tenants "
              f"(`{LSOF}`) n'a pas pu répondre sur cette machine")
    en_cours = operation_en_cours(ne_le)
    coupable = qui_tournait(ne_le)

    # --- Le geste, et sa revérification ---------------------------------
    try:
        if identite(chemin) != empreinte:
            SUIVIS.pop(chemin, None)
            renoncer(f"`{court}` a changé entre la détection et le geste — "
                     "un verrou neuf a pris la place, rien effacé", quand)
            return a_dire + [f"{court} a changé juste avant le geste : rien effacé"]
        os.unlink(chemin)
    except FileNotFoundError:
        SUIVIS.pop(chemin, None)
        return a_dire
    except Exception as e:
        renoncer(f"`{court}` est mort mais n'a pas pu être effacé : "
                 f"{type(e).__name__} — {e}", quand)
        return a_dire + [f"{court} est un verrou mort et l'effacement a échoué"]

    SUIVIS.pop(chemin, None)
    m["morts_effaces"] += 1
    ranger_memoire(m)
    ecrire(
        f"{horodate(quand)} — **verrou mort effacé** : `{court}`\n"
        f"  - né à {ne_le:%H:%M:%S}, âgé de {duree(age)}, "
        f"{empreinte[2]} octet{'s' if empreinte[2] != 1 else ''}\n"
        f"  - {preuve}\n"
        f"  - git écrivait alors : {en_cours or '*aucune trace*'}\n"
        f"  - **qui tournait à cette seconde** : {coupable or '*rien au relevé*'}"
    )
    a_dire.append(
        f"verrou mort effacé : {court}, né à {ne_le:%H:%M:%S} "
        f"(il y a {duree(age)}) — qui tournait alors : "
        f"{coupable or 'rien au relevé'}"
    )
    return a_dire


# ---------------------------------------------------------------------------
# Le veilleur
# ---------------------------------------------------------------------------

def veilleur():
    """(inscrit, tourne, dernier code de sortie).

    ⚠️ INSCRIT N'EST PAS TOURNE, et l'avoir confondu a coûté une fausse promesse :
    le dispositif s'est déclaré armé alors que le veilleur mourait toutes les
    trente secondes sans pouvoir lire une seule ligne. Un dispositif qui annonce
    un succès qu'il n'a pas vérifié est pire qu'un dispositif muet.
    """
    sortie, code = lancer(["/bin/launchctl", "list", ETIQUETTE], delai=5)
    if code != 0 or not sortie:
        return False, False, None
    pid = sortie_ou_none(sortie, '"PID"')
    return True, pid is not None, sortie_ou_none(sortie, '"LastExitStatus"')


def sortie_ou_none(texte, clef):
    for ligne in texte.splitlines():
        if clef in ligne:
            brut = ligne.split("=")[-1].strip().rstrip(";").strip()
            try:
                return int(brut)
            except ValueError:
                return None
    return None


def est_arme():
    return veilleur()[1]


def surveille():
    """Résident. Réveillé par le noyau, avec une passe périodique en filet.

    Le noyau prévient à l'instant où une entrée apparaît dans un dossier
    surveillé : c'est ce qui permet d'attraper un verrou VIVANT et de nommer qui
    le tient, ce qu'aucune vérification à intervalle ne peut faire. Le réveil
    périodique reste, pour deux choses que les notifications ne donnent pas : les
    dossiers apparus après le démarrage, et l'échéance d'attente d'un verrou déjà
    repéré.
    """
    m = lire_memoire()
    passe(m)
    ranger_memoire(m)

    git = dossier_git()
    a_surveiller = [git] + [
        os.path.join(git, s) for s in
        ("refs/heads", "refs/remotes", "objects/info", "logs/refs/heads")
        if os.path.isdir(os.path.join(git, s))
    ]

    kq, evenements, ouverts = None, [], []
    try:
        kq = select.kqueue()
        for dossier in a_surveiller:
            fd = os.open(dossier, os.O_RDONLY)
            ouverts.append(fd)
            evenements.append(select.kevent(
                fd, filter=select.KQ_FILTER_VNODE,
                flags=select.KQ_EV_ADD | select.KQ_EV_CLEAR,
                fflags=(select.KQ_NOTE_WRITE | select.KQ_NOTE_EXTEND
                        | select.KQ_NOTE_DELETE | select.KQ_NOTE_RENAME),
            ))
        kq.control(evenements, 0, 0)
    except Exception as e:
        # Sans les notifications, il reste la vérification périodique : le
        # dispositif tient sa promesse d'effacement et perd le recensement des
        # verrous vivants. C'est une dégradation, elle se dit.
        renoncer(f"le veilleur n'a pas pu se brancher sur les notifications du "
                 f"noyau ({type(e).__name__} — {e}) : il retombe sur une "
                 f"vérification toutes les {REVEIL} s, et ne verra plus les "
                 f"verrous vivants")
        kq = None

    dernier_rangement = maintenant()
    while True:
        try:
            if kq is not None:
                kq.control(None, 4, REVEIL)
            else:
                import time
                time.sleep(REVEIL)
            passe(m)
            if (maintenant() - dernier_rangement).total_seconds() > 60:
                ranger_memoire(m)
                dernier_rangement = maintenant()
        except KeyboardInterrupt:
            ranger_memoire(m)
            return 0
        except Exception as e:
            renoncer(f"le veilleur s'est arrêté sur une erreur : "
                     f"{type(e).__name__} — {e} ; la machine va le relancer")
            ranger_memoire(m)
            for fd in ouverts:
                try:
                    os.close(fd)
                except Exception:
                    pass
            return 0  # sortie propre : le relanceur de la machine s'en occupe


def arme():
    """Pose le veilleur sur cette machine, et le démarre.

    ⚠️ C'est la seule pièce du dispositif qui ne voyage pas avec le dépôt — la
    huitième de la liste des choses à refaire par machine. Elle est aussi la
    première de cette liste à se dénoncer quand elle manque : la vérification
    d'ouverture de séance le dit.
    """
    poses, rebranches, refuses = poser_crochets()
    if poses:
        print(f"relevé branché sur git : {', '.join(poses)}")
        ecrire(f"{horodate(maintenant())} — **relevé branché** sur git "
               f"({', '.join(poses)}) : à partir de maintenant, git dit lui-même "
               f"qui lance une écriture sur ce dépôt.")
    if rebranches:
        print(f"relevé rebranché (crochet périmé remplacé) : {', '.join(rebranches)}")
        ecrire(f"{horodate(maintenant())} — **relevé rebranché** sur git "
               f"({', '.join(rebranches)}) : le crochet posé désignait un chemin "
               f"écrit en dur, devenu faux quand le dépôt a changé de dossier — il "
               f"écrivait donc dans le vide, et rien ne le disait. Le nouveau "
               f"dérive le chemin du dépôt de l'endroit où il est posé.")
    if refuses:
        print(f"⚠️ déjà occupés, laissés intacts : {', '.join(refuses)}")
        renoncer(f"le relevé n'a pas été branché sur {', '.join(refuses)} — "
                 f"un crochet y est déjà posé et n'a pas été écrasé ; "
                 f"l'attribution sera muette pour cette famille de verrous")

    os.makedirs(os.path.dirname(PLIST), exist_ok=True)
    reglages_du_plist = {
        "Label": ETIQUETTE,
        "ProgramArguments": [sys.executable, os.path.abspath(__file__), "surveille"],
        "RunAtLoad": True,
        "KeepAlive": True,
        "ThrottleInterval": 30,
        "ProcessType": "Background",
        "WorkingDirectory": DEPOT,
        "StandardErrorPath": os.path.join(ICI, "verrou-git-veilleur.err"),
    }
    with open(PLIST, "wb") as f:
        plistlib.dump(reglages_du_plist, f)

    # Vidé avant de démarrer : sinon le motif rapporté mélange cette tentative
    # avec les précédentes, et on croit lire deux pannes là où il n'y en a qu'une.
    try:
        open(reglages_du_plist["StandardErrorPath"], "w").close()
    except OSError:
        pass

    cible = f"gui/{os.getuid()}"
    lancer(["/bin/launchctl", "bootout", f"{cible}/{ETIQUETTE}"])
    _, code = lancer(["/bin/launchctl", "bootstrap", cible, PLIST])
    if code != 0:
        _, code = lancer(["/bin/launchctl", "load", "-w", PLIST])

    # On lui laisse le temps de vivre, puis ON VÉRIFIE QU'IL VIT. Sans cette
    # attente et ce contrôle, un veilleur qui meurt à chaque démarrage se déclare
    # armé — et la machine le relance en boucle, pour rien, indéfiniment.
    import time
    time.sleep(2.5)
    inscrit, tourne, sortie = veilleur()

    if not tourne:
        pourquoi = ""
        try:
            with open(reglages_du_plist["StandardErrorPath"], encoding="utf-8",
                      errors="replace") as f:
                pourquoi = " ".join(f.read().split())[-300:]
        except OSError:
            pass
        # On ne laisse JAMAIS derrière soi un dispositif qui échoue en boucle :
        # il consomme, il n'agit pas, et sa présence dans la liste de la machine
        # ressemble à s'y méprendre à un dispositif qui marche.
        lancer(["/bin/launchctl", "bootout", f"{cible}/{ETIQUETTE}"])
        lancer(["/bin/launchctl", "unload", "-w", PLIST])
        if os.path.exists(PLIST):
            os.unlink(PLIST)
        print("⚠️ le veilleur permanent n'a PAS pu démarrer, et il a été retiré "
              "plutôt que laissé en échec.")
        if pourquoi:
            print(f"   la machine dit : {pourquoi}")
        print("   le relevé, lui, est en place et fonctionne : il est lancé par "
              "git, donc il hérite des accès de qui lance git.")
        renoncer(
            f"le veilleur permanent n'a pas pu démarrer sur cette machine et a "
            f"été retiré (code {sortie}) — {pourquoi or 'motif inconnu'}. "
            f"L'effacement reste assuré à l'ouverture d'une séance et par le "
            f"relevé de git, jamais par un veilleur de fond."
        )
        return 1

    print(f"veilleur armé sur cette machine ({ETIQUETTE}).")
    ecrire(f"{horodate(maintenant())} — **veilleur armé** sur cette machine.")
    return 0


def desarme():
    lancer(["/bin/launchctl", "bootout", f"gui/{os.getuid()}/{ETIQUETTE}"])
    lancer(["/bin/launchctl", "unload", "-w", PLIST])
    if os.path.exists(PLIST):
        os.unlink(PLIST)
    # Un crochet ne se retire que s'il est de nous : la carte du code en a deux
    # au même endroit, et ils ne nous appartiennent pas.
    for nom in CROCHETS:
        chemin = os.path.join(dossier_git(), "hooks", nom)
        try:
            with open(chemin, encoding="utf-8", errors="replace") as f:
                a_nous = MARQUE_NOTRE in f.read()
        except OSError:
            continue
        if a_nous:
            os.unlink(chemin)
    print("veilleur et relevé retirés de cette machine.")
    ecrire(f"{horodate(maintenant())} — **veilleur et relevé retirés** "
           f"de cette machine.")
    return 0


def etat():
    m = lire_memoire()
    a_brancher = crochets_a_brancher()
    inscrit, tourne, code = veilleur()
    print(f"dépôt surveillé      : {DEPOT}")
    print(f"veilleur permanent   : "
          f"{'tourne' if tourne else ('INSCRIT MAIS MORT (code ' + str(code) + ')' if inscrit else 'pas posé')}")
    print(f"relevé sur git       : "
          f"{'branché' if not a_brancher else 'PAS branché — ' + dire_crochets(a_brancher)}")
    print(f"lignes au relevé     : {len(lire_releve())}")
    print(f"journal du chantier  : "
          f"{'atteignable' if os.path.isdir(os.path.dirname(chemin_journal())) else 'hors d’atteinte (repli dans le dépôt)'}")
    print(f"outil qui nomme      : {'présent' if os.path.exists(LSOF) else 'ABSENT — effacement sur l’âge seul'}")
    print(f"verrous en ce moment : {len(verrous()) if os.path.isdir(dossier_git()) else '?'}")
    print(f"déposeurs recensés   : {len(m['deposeurs'])}")
    for sig in m["deposeurs"]:
        print(f"  · {sig}")
    return 0


def verifie():
    """Une passe, et on sort. Ce que fait l'ouverture d'une séance de code.

    Elle ne dit à l'écran que ce qui mérite d'interrompre : un effacement, un
    déposeur inconnu, un veilleur absent. Le reste est dans le journal — une
    vérification qui parle à chaque fois n'est plus lue.
    """
    m = lire_memoire()
    a_dire = passe(m)
    ranger_memoire(m)
    # Le relevé est la pièce qui compte : sans lui, plus rien ne nomme les
    # déposeurs ET plus rien ne déclenche le ménage quand aucune séance n'est
    # ouverte. Le veilleur permanent, lui, est un confort — il ne peut pas
    # tourner tant que le dépôt vit dans un dossier que macOS protège.
    a_brancher = crochets_a_brancher()
    if a_brancher:
        a_dire.append(
            f"le relevé n'est pas branché sur git sur cette machine "
            f"({dire_crochets(a_brancher)}) — et rien d'autre ne le "
            "signalerait. Sans lui, personne ne nomme les déposeurs de verrous, "
            "et un verrou mort n'est effacé qu'à l'ouverture d'une séance. Une "
            f"commande suffit : python3 {os.path.abspath(__file__)} arme"
        )
    for ligne in a_dire:
        print(f"verrous git — {ligne}")
    return 0


MODES = {"verifie": verifie, "surveille": surveille, "arme": arme,
         "desarme": desarme, "etat": etat}

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "verifie"
    try:
        sys.exit(MODES.get(mode, verifie)())
    except Exception as e:
        # L'erreur se dit au lieu d'être avalée. Elle ne remonte pas pour
        # autant : ce dispositif ne gêne jamais ce qui tourne autour de lui.
        try:
            renoncer(f"erreur en mode « {mode} » : {type(e).__name__} — {e}")
        except Exception:
            pass
        sys.exit(0)
