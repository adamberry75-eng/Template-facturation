#!/usr/bin/env python3
"""Les trois lignes d'index qu'une séance de code laisse en se fermant.

Une séance de code laisse quatre traces, et trois d'entre elles dépendaient de
quelqu'un qui y pense. Mesuré le 2026-09-01 : la séance refermée à 15 h 28 avait
écrit sa page et réécrit la porte de reprise, et elle n'était citée par AUCUN des
quatre index — y compris par la page qu'elle venait elle-même de réécrire. Le
catalogue ignorait soixante-huit de ses cent dix-huit pages de séance.

Ce programme dépose la ligne, aux trois endroits, au moment où la page de séance
apparaît :

  le catalogue du chantier    une ligne au tableau de l'historique
  la porte de reprise         une ligne dans « Les séances récentes », et les
                              jours qui sortent de la fenêtre s'en vont avec
  le journal du chantier      l'entrée du jour, en tête

Le quatrième index — la trace automatique de fin de séance — s'écrit déjà tout
seul ; il lui manquait de nommer la page qu'il accompagne, et c'est le programme
de la trace qui s'en charge, pas celui-ci.

⚠️ IL DÉPOSE UNE LIGNE, IL NE RÉSUME RIEN. Un lien, une date, un titre recopié,
une nature lue au frontmatter. Un programme qui se mettrait à dire ce qu'une
séance a décidé referait exactement le défaut que la trace automatique existe
pour éviter : elle date et elle compte, elle n'interprète pas. Ce qui a été
décidé se lit dans la page de séance, et nulle part ailleurs.

⚠️ LE GESTE QUI ÉCRIT EST LE GESTE QUI RETIRE. « Les séances récentes » déclare
garder les deux derniers jours : la ligne qui entre fait sortir celles qui
tombent de la fenêtre, sinon on remplace un index vide par une pile. Rien n'est
perdu — le catalogue, lui, garde tout.

⚠️ IL DIT CE QU'IL A FAIT, MÊME QUAND IL N'A RIEN FAIT (règle commune 31). Son
compte part avec son motif : « 2 sur 3, le journal du chantier n'a pas trouvé où
s'accrocher » vaut mieux que « fait ». Un silence ne doit pas ressembler à un
succès — c'est le défaut qui a été payé quatre fois avec l'outil de rangement qui
annonçait « 0 page citait l'ancien chemin ».

⚠️ IL N'ÉCRIT JAMAIS DANS UN FICHIER QUI S'OUVRE ET NE REND RIEN. iCloud décharge
ce que personne n'ouvre depuis un moment : le fichier est là, son contenu n'est
pas descendu. Écrire dedans écraserait un texte qu'on n'a pas lu. Ce cas se dit,
il ne se répare pas ici — le geste est dans le Finder.

⚠️ IL NE CASSE JAMAIS UNE SÉANCE. Une exception se rattrape et devient un motif
de renoncement ; rien ne remonte.
"""

import datetime
import os
import platform
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
DEPOT = os.path.dirname(ICI)
sys.path.insert(0, ICI)
import reglages

WIKI = os.path.join(DEPOT, "docs", "wiki")
SESSIONS = os.path.join(WIKI, "sessions")
CATALOGUE = os.path.join(WIKI, "index.md")
REPRISE = os.path.join(WIKI, "etat-actuel.md")
JOURNAL = os.path.join(WIKI, "log.md")
ARCHIVE_PARIS = os.path.join(WIKI, "ce-qui-est-fige", "paris-tenus-archives.md")

# Là où ce programme dépose sa trace quand la valeur du chantier n'est pas
# réglée : à côté de lui, dans le dépôt — le seul endroit dont il est sûr.
REPLI = os.path.join(ICI, "lignes-d-index-renoncements.md")

# Le chemin sous lequel le vault se cite lui-même. Les liens du chantier partent
# tous de la racine du vault, jamais du dossier où l'on se trouve. None quand la
# valeur du chantier n'est pas réglée — aucune ligne d'index ne se dépose alors.
CHEMIN_VAULT = (f"{reglages.chemin_du_chantier()}/sessions"
                 if reglages.chemin_du_chantier() else None)

TITRE_HISTORIQUE = "## L'historique"
TITRE_RECENTES = "## Les séances récentes"

# Ce que « Les séances récentes » déclare garder d'elle-même, en toutes lettres :
# les deux derniers jours. Le nombre est ici parce que le geste qui retire doit
# l'appliquer, pas parce que ce programme en décide.
JOURS_GARDES = 2

JOUR = re.compile(r"^\*\*(\d{4}-\d{2}-\d{2})\*\*\s*$")


# ---------------------------------------------------------------------------
# Ouvrir, plutôt que constater une présence
# ---------------------------------------------------------------------------

EN_PLACE, ABSENT, VIDE, ILLISIBLE = "en place", "absent", "vide", "illisible"

# Ce qu'un geste d'index rend : la ligne est entrée, elle y était déjà, ou rien
# n'a pu s'écrire. ⚠️ « DÉJÀ » N'EST PAS « ÉCRITE » — les confondre ferait
# compter trois lignes déposées un soir où le programme n'a rien fait, et un
# silence ressemblerait de nouveau à un succès.
ECRITE, DEJA, RATEE = "écrite", "déjà", "ratée"


def ouvrir(chemin):
    """(état, contenu) — on OUVRE le fichier, on ne constate pas sa présence.

    Les quatre états se soignent différemment, et les confondre a déjà coûté une
    matinée : un raccourci absent se repose, un contenu non descendu se rapatrie
    dans le Finder, un droit refusé n'est ni l'un ni l'autre.
    """
    try:
        with open(chemin, encoding="utf-8") as f:
            texte = f.read()
    except (FileNotFoundError, NotADirectoryError):
        return ABSENT, None
    except OSError as e:
        return ILLISIBLE, f"{type(e).__name__} — {e}"
    return (EN_PLACE if texte.strip() else VIDE), texte


def renvoi_de_la_page(page):
    """(nom, renvoi, empreinte, motif) — comment la page se nomme et se cite.

    ⚠️ L'EXTENSION SE COMPLÈTE AVANT DE CHERCHER, ET UN LIEN NE SE FABRIQUE
    JAMAIS SUR UN NOM COUPÉ. Payé le 2026-09-02 : appelé avec un nom sans
    « .md », le programme retirait trois signes au nom lui-même et déposait aux
    trois index un lien vers « …repart-de-z ». Le repli était juste — c'est le
    lien qui n'aurait pas dû le suivre.

    Ce qui ne s'ouvre sous aucune des deux formes n'a PAS de lien : la ligne
    s'écrit quand même, le nom en clair, et le motif le dit. Une ligne sans lien
    se répare en dix secondes ; un lien mort, personne ne le voit.

    ⚠️ C'EST L'EXISTENCE DU FICHIER QUI DONNE LE DROIT AU LIEN, PAS SA LECTURE.
    Une page qu'iCloud n'a pas encore fait descendre s'ouvre et ne rend rien —
    elle existe, et son lien est juste. Confondre les deux retirerait le lien
    d'une page parfaitement en place.
    """
    candidats = [page] + ([] if page.endswith(".md") else [page + ".md"])
    nom = next((c for c in candidats
                if ouvrir(os.path.join(SESSIONS, c))[0] != ABSENT), None)

    if nom is None:
        souche = souche_de(page)
        return page, souche, souche, (
            f"aucune page de séance ne s'ouvre sous « {page} », ni avec "
            f"l'extension ajoutée : les trois lignes s'écrivent SANS LIEN, le "
            f"nom en clair")

    motif = (None if nom == page else
             f"« {page} » arrivait sans son extension : complétée en « {nom} » "
             f"avant de chercher")
    souche = souche_de(nom)
    return nom, f"[[{CHEMIN_VAULT}/{souche}]]", f"{CHEMIN_VAULT}/{souche}]]", motif


def souche_de(nom):
    """Le nom sans son extension — et sans mordre dessus quand il n'en a pas."""
    return nom[:-3] if nom.endswith(".md") else nom


def pourquoi_pas_lisible(nom, etat, detail):
    if etat == ABSENT:
        return f"{nom} n'est pas atteignable — le raccourci vers le vault ne résout pas"
    if etat == VIDE:
        return (f"{nom} s'ouvre et ne rend rien — son contenu n'est pas descendu "
                f"sur cette machine, et écrire dedans l'écraserait")
    return f"{nom} n'est pas lisible : {detail}"


def machine():
    return (platform.node() or "").split(".")[0] or "machine inconnue"


def renoncer_valeur_absente():
    """Chantier non réglé : dépose une ligne dans le repli du dépôt, rien d'autre.

    Aucune tentative n'est faite du côté du vault — tant que
    `reglages.CHANTIER` est vide, ce programme n'a littéralement rien à y
    écrire.
    """
    quand = datetime.datetime.now()
    ligne = (f"- **[{quand:%Y-%m-%d}] {quand:%H:%M}** · {machine()} "
             f"— rien écrit : {reglages.VALEUR_ABSENTE}")
    try:
        with open(REPLI, "a", encoding="utf-8") as f:
            f.write(ligne + "\n")
    except OSError as e:
        print(f"lignes d'index — rien écrit nulle part : {reglages.VALEUR_ABSENTE} ; "
              f"le repli a échoué aussi : {type(e).__name__} — {e}", file=sys.stderr)


# ---------------------------------------------------------------------------
# Ce que la page de séance dit d'elle-même
# ---------------------------------------------------------------------------

def carte_de_la_page(nom):
    """(jour, titre, nature, motif) — tout est recopié, rien n'est deviné.

    Le jour vient du nom du fichier, qui le porte par convention ; le titre du
    premier titre de la page ; la nature du frontmatter. Ce qui manque se
    remplace par un repli, et le repli SE DIT — il n'a pas à se découvrir en
    relisant l'index six semaines plus tard.

    Le nom arrive DÉJÀ RÉSOLU par renvoi_de_la_page : c'est là que l'extension
    se complète, et nulle part ailleurs.
    """
    souche = souche_de(nom)
    jour = souche[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", souche) else None
    titre, nature, motif = None, "séance de code", None

    etat, contenu = ouvrir(os.path.join(SESSIONS, nom))
    if etat == EN_PLACE:
        for ligne in contenu.splitlines():
            if titre is None and ligne.startswith("# "):
                titre = ligne[2:].strip()
            dit = re.match(r"^nature:\s*(\S+)", ligne)
            if dit:
                nature = {"code": "séance de code",
                          "vault": "séance vault"}.get(dit.group(1), nature)
        if titre is None:
            motif = "la page ne porte pas de titre : le nom du fichier en tient lieu"
    else:
        motif = (f"la page de séance ne s'est pas laissée relire "
                 f"({etat}) : le nom du fichier tient lieu de titre")

    if titre is None:
        titre = (souche[11:] if jour else souche).replace("-", " ")
    return jour, titre, nature, motif


# ---------------------------------------------------------------------------
# Écrire, et seulement si on a pu relire
# ---------------------------------------------------------------------------

def deposer(chemin, ancien, neuf):
    """Réécrit le fichier. Vrai si c'est écrit, sinon le motif de l'échec.

    ⚠️ ON NE RÉÉCRIT QUE CE QU'ON VIENT DE RELIRE. Entre la lecture et
    l'écriture, iCloud peut avoir rendu le fichier à sa version distante : écrire
    par-dessus écraserait un texte que personne n'a lu.
    """
    etat, actuel = ouvrir(chemin)
    if etat != EN_PLACE or actuel != ancien:
        return "le fichier a changé entre la lecture et l'écriture — rien n'a été écrit"
    try:
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(neuf)
    except OSError as e:
        return f"l'écriture a échoué : {type(e).__name__} — {e}"
    return None


def deja_citee(contenu, empreinte):
    """L'empreinte est le lien quand il y en a un, le nom en clair sinon."""
    return empreinte in contenu


# ---------------------------------------------------------------------------
# ① Le catalogue du chantier
# ---------------------------------------------------------------------------

def au_catalogue(renvoi, empreinte, titre, nature):
    """Une ligne au tableau de l'historique, à la suite des autres."""
    etat, contenu = ouvrir(CATALOGUE)
    if etat != EN_PLACE:
        return RATEE, pourquoi_pas_lisible("le catalogue", etat, contenu)
    if deja_citee(contenu, empreinte):
        return DEJA, "la séance y était déjà citée"

    lignes = contenu.splitlines()
    try:
        debut = lignes.index(TITRE_HISTORIQUE)
    except ValueError:
        return RATEE, (f"la section « {TITRE_HISTORIQUE.lstrip('# ')} » est "
                       f"introuvable — le catalogue a changé de forme")

    fin = len(lignes)
    for i in range(debut + 1, len(lignes)):
        if lignes[i].startswith("## "):
            fin = i
            break

    dernier = None
    for i in range(debut + 1, fin):
        if lignes[i].startswith("|"):
            dernier = i
    if dernier is None:
        return RATEE, "aucun tableau sous la section de l'historique"

    ligne = f"| {renvoi} | **{nature}** — {titre} |"
    lignes.insert(dernier + 1, ligne)
    rate = deposer(CATALOGUE, contenu, "\n".join(lignes) + "\n")
    return (RATEE, rate) if rate else (ECRITE, None)


# ---------------------------------------------------------------------------
# ② La porte de reprise
# ---------------------------------------------------------------------------

def bornes_des_recentes(lignes):
    """(début, fin) de la section des séances récentes, ou None.

    Elle s'arrête au titre suivant ou au premier trait de séparation : après lui
    vivent les renvois et le pense-bête, qui ne sont pas des séances.
    """
    try:
        debut = lignes.index(TITRE_RECENTES)
    except ValueError:
        return None
    for i in range(debut + 1, len(lignes)):
        if lignes[i].startswith("## ") or lignes[i].strip() == "---":
            return debut, i
    return debut, len(lignes)


def a_la_reprise(renvoi, empreinte, jour, nature):
    """Une ligne dans « Les séances récentes », et la fenêtre tenue.

    Le geste qui écrit est le geste qui retire : les jours qui sortent de la
    fenêtre des deux derniers partent avec la ligne qui entre.
    """
    etat, contenu = ouvrir(REPRISE)
    if etat != EN_PLACE:
        return RATEE, pourquoi_pas_lisible("la porte de reprise", etat, contenu)

    lignes = contenu.splitlines()
    bornes = bornes_des_recentes(lignes)
    if not bornes:
        return RATEE, (f"la section « {TITRE_RECENTES.lstrip('# ')} » est "
                       f"introuvable — la porte de reprise a changé de forme")
    debut, fin = bornes

    # ⚠️ ON NE CHERCHE QUE DANS LA SECTION, ET C'EST TOUT LE CORRECTIF DU
    # 2026-09-10. Cherchée dans la page entière, l'empreinte se trouvait dans
    # une ligne de reprise ou dans un titre, et la section restait sans ligne
    # en annonçant « déjà citée ». Arrivé deux fois de suite le 2026-09-03.
    if deja_citee("\n".join(lignes[debut:fin]), empreinte):
        return DEJA, "la séance y était déjà citée"

    ligne = f"- {renvoi} — *{nature}.*"

    # Les jours déjà là, dans l'ordre où ils sont écrits.
    entetes = [(i, JOUR.match(lignes[i]).group(1))
               for i in range(debut + 1, fin) if JOUR.match(lignes[i])]

    if any(j == jour for _, j in entetes):
        ou = next(i for i, j in entetes if j == jour)
        # Le blanc qui suit le titre du jour fait partie du titre : la ligne
        # entre après lui, sinon la première d'un jour se colle et les autres
        # non — deux formes pour la même chose dans la même section.
        while ou + 1 < fin and not lignes[ou + 1].strip():
            ou += 1
        lignes.insert(ou + 1, ligne)
    else:
        # Un jour neuf entre en tête de section, avant les jours plus anciens.
        ou = entetes[0][0] if entetes else fin
        lignes[ou:ou] = [f"**{jour}**", "", ligne, ""]

    # La fenêtre, tenue un jour à la fois.
    #
    # ⚠️ LES BORNES SE REPRENNENT À CHAQUE TOUR, et ce n'est pas une précaution :
    # un bloc retiré décale tout ce qui le suit. Repérer les jours une fois puis
    # les retirer les uns après les autres marchait tant qu'il n'y en avait qu'un
    # — au deuxième, la fin de section était déjà fausse, et la coupe mordait sur
    # ce qui vient après elle.
    sortis = 0
    while True:
        debut, fin = bornes_des_recentes(lignes)
        entetes = [(i, JOUR.match(lignes[i]).group(1))
                   for i in range(debut + 1, fin) if JOUR.match(lignes[i])]
        gardes = sorted({j for _, j in entetes}, reverse=True)[:JOURS_GARDES]
        trop = [i for i, j in entetes if j not in gardes]
        if not trop:
            break
        i = trop[0]
        bout = next((k for k in range(i + 1, fin) if JOUR.match(lignes[k])), fin)
        sortis += sum(1 for k in range(i, bout) if lignes[k].startswith("- "))
        del lignes[i:bout]

    rate = deposer(REPRISE, contenu, "\n".join(lignes) + "\n")
    if rate:
        return RATEE, rate
    return ECRITE, (f"{sortis} ligne{'s' if sortis > 1 else ''} sortie"
                  f"{'s' if sortis > 1 else ''} de la fenêtre" if sortis else None)


# ---------------------------------------------------------------------------
# ②bis Le repli des piles — Mes déductions et Paris tenus vers leur archive
# ---------------------------------------------------------------------------

TITRE_DEDUCTIONS = "## Mes déductions"
TITRE_PARIS = "## Paris tenus"

# Trois sous-sections de déductions restent dans la porte ; au-delà, les plus
# anciennes descendent entières, dans leur ordre (pièce 10 du cadrage).
DEDUCTIONS_GARDEES = 3
# Au-delà de huit paris ET tant qu'il reste plus d'une journée, la plus
# ancienne descend entière. La dernière journée ne descend jamais, même seule
# au-dessus du seuil.
SEUIL_PARIS = 8

PARI = re.compile(r"^⚠️ PARI TENU \((\d{4}-\d{2}-\d{2})")


def _bornes_de_section(lignes, titre):
    """(début, fin) de la section qui commence par `titre`, jusqu'au `## `
    suivant — ou None si `titre` ne s'y trouve pas."""
    debut = next((i for i, l in enumerate(lignes) if l.startswith(titre)), None)
    if debut is None:
        return None
    fin = next((i for i in range(debut + 1, len(lignes)) if lignes[i].startswith("## ")),
               len(lignes))
    return debut, fin


def _fin_de_bloc(lignes, depart, plafond):
    """Où s'arrête un bloc commencé à `depart` : au `### ` suivant, ou au `## `
    suivant — jamais au-delà de `plafond`.

    ⚠️ UN `---` EN PLEIN TEXTE N'ARRÊTE PLUS RIEN (correctif du 2026-09-21,
    tour de correction 1). Arrêter le bloc à la première ligne `---` rencontrée
    tronquait une sous-section qui en portait une dans son propre texte : sa
    queue restait dans la porte, collée à la sous-section précédente, sans
    jamais descendre. Seule la queue structurelle de la section — traitée à
    part par `_queue_structurelle` — a le droit de rester en place.
    """
    for i in range(depart + 1, plafond):
        l = lignes[i]
        if l.startswith("### ") or l.startswith("## "):
            return i
    return plafond


def _queue_structurelle(lignes, fin):
    """Le début de la queue qui ferme une section, juste avant `fin` : un
    `---` seul, suivi uniquement de lignes vides jusqu'à `fin`. Elle reste
    dans la porte — la dernière sous-section ne la descend jamais. Rend `fin`
    quand la section ne se termine pas ainsi : rien alors à excepter."""
    i = fin - 1
    while i >= 0 and not lignes[i].strip():
        i -= 1
    return i if i >= 0 and lignes[i].strip() == "---" else fin


def _sous_sections(lignes, debut, fin):
    """[(début, fin), ...] pour chaque `### ` de la section, dans l'ordre où la
    porte les écrit — la plus récente en tête. Une sous-section va jusqu'à la
    suivante, ou jusqu'à la queue structurelle de la section pour la dernière
    — jamais jusqu'à un `---` rencontré en plein texte."""
    entetes = [i for i in range(debut + 1, fin) if lignes[i].startswith("### ")]
    if not entetes:
        return []
    queue = _queue_structurelle(lignes, fin)
    return [(e, _fin_de_bloc(lignes, e, entetes[idx + 1] if idx + 1 < len(entetes) else queue))
            for idx, e in enumerate(entetes)]


def _blocs_de_paris(lignes, debut, fin):
    """[(début, fin, date), ...] — un bloc va du `⚠️ PARI TENU (…` à la ligne
    vide qui le sépare du suivant ; ses lignes `⚠️ AMENDE`, `cout si faux :`,
    `dementi par :` et `phrase :` en font partie."""
    blocs = []
    i = debut
    while i < fin:
        m = PARI.match(lignes[i])
        if not m:
            i += 1
            continue
        j = i + 1
        while j < fin and lignes[j].strip() and not PARI.match(lignes[j]):
            j += 1
        blocs.append((i, j, m.group(1)))
        i = j
    return blocs


def _retirer_la_plus_ancienne_journee(lignes, debut, fin):
    """Retire, dans la section, tous les paris de sa journée la plus ancienne.

    Rend (lignes, texte, date, nombre), ou None s'il ne reste qu'une seule
    journée — elle, on n'y touche jamais.
    """
    blocs = _blocs_de_paris(lignes, debut + 1, fin)
    dates = {d for _, _, d in blocs}
    if len(dates) <= 1:
        return None
    plus_ancienne = min(dates)
    groupe = [(s, e) for s, e, d in blocs if d == plus_ancienne]

    # Chaque bloc avale la ligne vide qui le sépare du suivant, pour ne pas
    # laisser un trou à la place d'un pari retiré.
    etendus = [(s, e + 1 if e < fin and not lignes[e].strip() else e) for s, e in groupe]

    texte = []
    for s, e in etendus:
        texte.extend(lignes[s:e])

    nouvelles = list(lignes)
    for s, e in sorted(etendus, reverse=True):
        del nouvelles[s:e]
    return nouvelles, texte, plus_ancienne, len(groupe)


def _apres_len_tete(lignes):
    """L'index juste après le premier séparateur `---` qui suit l'en-tête de
    l'archive — le frontmatter d'abord, s'il y en a un, puis le chapeau."""
    depart = 0
    if lignes and lignes[0].strip() == "---":
        fin_fm = next((i for i in range(1, len(lignes)) if lignes[i].strip() == "---"),
                       None)
        depart = (fin_fm + 1) if fin_fm is not None else 0
    return next((i for i in range(depart, len(lignes)) if lignes[i].strip() == "---"),
                None)


def _accord(n, singulier, pluriel):
    """`n` avec le mot qui va bien — pluriel seulement au-delà de un : « 0
    pari », jamais « 0 paris »."""
    return f"{n} {singulier if n <= 1 else pluriel}"


def replier_les_piles(porte, archive, aujourd_hui, ecrire=True):
    """Fait descendre les déductions et les paris en trop vers l'archive.

    Rend une phrase de compte, toujours non vide (règle commune 31). Section ou
    archive introuvable → rien n'est écrit, la phrase dit ce qui manque.
    `ecrire=False` calcule et rend la phrase sans rien écrire.

    ⚠️ L'ARCHIVE S'ÉCRIT D'ABORD, LA PORTE ENSUITE. Si la seconde écriture rate,
    l'archive porte déjà ce qui a été descendu — jamais l'inverse, jamais une
    porte qui a perdu un bloc que l'archive n'a pas reçu.
    """
    etat_p, contenu_p = ouvrir(porte)
    if etat_p != EN_PLACE:
        return "repli : renoncé — " + pourquoi_pas_lisible("la porte de reprise", etat_p, contenu_p)
    lignes = contenu_p.splitlines()

    bornes_d = _bornes_de_section(lignes, TITRE_DEDUCTIONS)
    if bornes_d is None:
        return "repli : renoncé — section « Mes déductions » introuvable"
    bornes_pa = _bornes_de_section(lignes, TITRE_PARIS)
    if bornes_pa is None:
        return "repli : renoncé — section « Paris tenus » introuvable"

    # Déductions : lues AVANT toute retouche, pendant que ces bornes tiennent
    # encore. Les trois premières sous-sections restent, le reste descend
    # entier et dans l'ordre.
    debut_d, fin_d = bornes_d
    blocs_d = _sous_sections(lignes, debut_d, fin_d)
    a_descendre_d = blocs_d[DEDUCTIONS_GARDEES:]
    texte_deductions = []
    if a_descendre_d:
        texte_deductions = lignes[a_descendre_d[0][0]:a_descendre_d[-1][1]]
    n_deductions = len(a_descendre_d)

    # Paris : la section est SOUS celle des déductions, donc la boucle qui la
    # retouche ne décale jamais les bornes de « Mes déductions » repérées
    # ci-dessus — c'est ce qui permet de les appliquer telles quelles plus bas.
    travail = list(lignes)
    textes_paris = []
    n_paris = 0
    while True:
        bp = _bornes_de_section(travail, TITRE_PARIS)
        if bp is None:
            break
        debut_p, fin_p = bp
        blocs_p = _blocs_de_paris(travail, debut_p + 1, fin_p)
        dates = {d for _, _, d in blocs_p}
        if len(blocs_p) <= SEUIL_PARIS or len(dates) <= 1:
            break
        resultat = _retirer_la_plus_ancienne_journee(travail, debut_p, fin_p)
        if resultat is None:
            break
        travail, texte, _date, nb = resultat
        textes_paris.extend(texte)
        n_paris += nb

    if not n_deductions and not n_paris:
        n_deductions_en_place = len(blocs_d)
        n_paris_en_place = len(_blocs_de_paris(lignes, bornes_pa[0] + 1, bornes_pa[1]))
        return (f"repli : rien à descendre ("
                f"{_accord(n_deductions_en_place, 'séance de déductions', 'séances de déductions')}, "
                f"{_accord(n_paris_en_place, 'pari', 'paris')})")

    phrase = (f"repli : "
              f"{_accord(n_deductions, 'séance de déductions descendue', 'séances de déductions descendues')}, "
              f"{_accord(n_paris, 'pari', 'paris')}")

    if not ecrire:
        return phrase

    etat_a, contenu_a = ouvrir(archive)
    if etat_a != EN_PLACE:
        return "repli : renoncé — " + pourquoi_pas_lisible("l'archive des paris", etat_a, contenu_a)
    lignes_a = contenu_a.splitlines()
    sep = _apres_len_tete(lignes_a)
    if sep is None:
        return "repli : renoncé — aucun séparateur « --- » après l'en-tête de l'archive"

    point = sep + 1
    if point < len(lignes_a) and not lignes_a[point].strip():
        point += 1
    ligne_datee = (f"> **Descendus le {aujourd_hui}, par le repli de la clôture** — "
                   f"{_accord(n_deductions, 'séance de déductions', 'séances de déductions')}, "
                   f"{_accord(n_paris, 'pari', 'paris')}.")
    lignes_a[point:point] = [ligne_datee, ""] + texte_deductions + textes_paris

    rate = deposer(archive, contenu_a, "\n".join(lignes_a) + "\n")
    if rate:
        return f"repli : renoncé — l'archive n'a pas pu être écrite : {rate}"

    # Le retrait s'applique dans l'ordre qui ne décale rien : les paris
    # (section du bas) sont déjà retirés dans `travail` ; les déductions
    # (section du haut) s'y retirent maintenant, sur les indices lus tout à
    # l'heure — encore justes, puisque rien au-dessus de « Paris tenus » n'a
    # bougé pendant la boucle des paris.
    lignes_finales = travail if n_paris else lignes
    if n_deductions:
        s, e = a_descendre_d[0][0], a_descendre_d[-1][1]
        lignes_finales = lignes_finales[:s] + lignes_finales[e:]

    rate = deposer(porte, contenu_p, "\n".join(lignes_finales) + "\n")
    if rate:
        return (f"repli : renoncé — l'archive porte déjà ce qui devait descendre, "
                f"mais la porte n'a pas pu être réécrite : {rate}")

    return phrase


# ---------------------------------------------------------------------------
# ③ Le journal du chantier
# ---------------------------------------------------------------------------

def au_journal(renvoi, empreinte, jour, titre, nature):
    """L'entrée du jour, en tête du journal — les plus récentes y sont."""
    etat, contenu = ouvrir(JOURNAL)
    if etat != EN_PLACE:
        return RATEE, pourquoi_pas_lisible("le journal du chantier", etat, contenu)
    if deja_citee(contenu, empreinte):
        return DEJA, "la séance y était déjà citée"

    lignes = contenu.splitlines()
    ou = next((i for i, l in enumerate(lignes) if l.startswith("## ")), None)
    if ou is None:
        return RATEE, ("aucune entrée où s'accrocher — le journal du chantier a "
                       "changé de forme")

    entree = [
        f"## [{jour}] session | {titre}",
        "",
        f"**Ligne déposée toute seule quand la page de séance est apparue, "
        f"sur {machine()}.** "
        f"Elle date et elle nomme, elle ne résume pas : ce qui a été décidé, "
        f"tranché ou déduit se lit dans la page. *{nature.capitalize()}.*",
        f"Séance : {renvoi}.",
        "",
    ]
    lignes[ou:ou] = entree
    rate = deposer(JOURNAL, contenu, "\n".join(lignes) + "\n")
    return (RATEE, rate) if rate else (ECRITE, None)


# ---------------------------------------------------------------------------
# Le geste entier, et son compte
# ---------------------------------------------------------------------------

def deposer_les_lignes(page, essai=False):
    """Écrit les trois lignes d'index de cette page de séance, et rend son compte.

    Renvoie (résumé, motifs, manques). Le résumé se dit à la clôture et s'écrit
    dans la trace de fin de séance ; les motifs disent tout ce qui s'est passé,
    index par index ; les manques ne portent QUE ce qui a raté.

    ⚠️ LES DEUX LISTES NE SE CONFONDENT PAS. « la séance y était déjà citée » et
    « la section est introuvable » se lisent pareil dans un fourre-tout, et l'un
    des deux appelle un geste. Sans la séparation, un renoncement se déposerait à
    chaque fermeture normale — et une trace qui crie tous les soirs ne se lit
    plus, ce qui revient à ne rien écrire.

    Rien ne remonte en exception : une clôture ne se casse pas pour un index.
    """
    if CHEMIN_VAULT is None:
        if not essai:
            renoncer_valeur_absente()
        return (f"aucune ligne d'index : {reglages.VALEUR_ABSENTE}", [],
                [reglages.VALEUR_ABSENTE])

    if not page:
        return ("aucune ligne d'index : la page de séance n'est pas connue", [],
                ["la page de séance n'est pas connue"])

    nom, renvoi, empreinte, motif_renvoi = renvoi_de_la_page(page)
    jour, titre, nature, motif_page = carte_de_la_page(nom)
    if not jour:
        dit = (f"« {page} » ne commence pas par une date, et une ligne d'index "
               f"ne se range pas sans jour")
        return f"aucune ligne d'index : {dit}", [], [dit]

    if essai:
        return (f"essai — la ligne serait « {nature} · {jour} · {titre} », "
                f"aux trois index"), [m for m in (motif_renvoi, motif_page) if m], []

    faits, deja, manques = [], [], []
    motifs = [m for m in (motif_renvoi, motif_page) if m]
    for index, geste in (
            ("le catalogue", lambda: au_catalogue(renvoi, empreinte, titre, nature)),
            ("la porte de reprise", lambda: a_la_reprise(renvoi, empreinte, jour, nature)),
            ("le journal du chantier",
             lambda: au_journal(renvoi, empreinte, jour, titre, nature))):
        try:
            issue, dit = geste()
        except Exception as e:
            issue, dit = RATEE, f"{type(e).__name__} — {e}"
        if issue == ECRITE:
            faits.append(index)
        elif issue == DEJA:
            deja.append(index)
        else:
            manques.append(f"{index} : {dit}")
        if dit:
            motifs.append(f"{index} : {dit}")

    if not faits and len(deja) == 3:
        return ("aucune ligne d'index à écrire : les trois citaient déjà la séance",
                motifs, manques)
    resume = (f"{len(faits)} ligne d'index écrite sur 3" if len(faits) <= 1
              else f"{len(faits)} lignes d'index écrites sur 3")
    if deja:
        resume += f" ({len(deja)} y était déjà)" if len(deja) == 1 \
            else f" ({len(deja)} y étaient déjà)"
    elif len(faits) == 3:
        resume += " — catalogue, porte de reprise, journal du chantier"
    return resume, motifs, manques


def points_d_accroche():
    """(nom, ce qui cloche) pour chacun des trois index ; None quand tout va bien.

    Un point d'accroche qui disparaît ne se voit pas : le programme continue de
    tourner, il renonce proprement, et l'index cesse de grandir sans que rien ne
    change à l'écran. L'ouverture d'une séance est le seul endroit d'où ça peut
    se dire AVANT que six semaines de séances manquent.
    """
    for nom, chemin, accroche in (
            ("le catalogue", CATALOGUE, TITRE_HISTORIQUE),
            ("la porte de reprise", REPRISE, TITRE_RECENTES),
            ("le journal du chantier", JOURNAL, "## ")):
        etat, contenu = ouvrir(chemin)
        if etat != EN_PLACE:
            yield nom, pourquoi_pas_lisible(nom, etat, contenu)
            continue
        lignes = contenu.splitlines()
        pose = (any(l.startswith("## ") for l in lignes) if accroche == "## "
                else accroche in lignes)
        yield nom, (None if pose else
                    f"son point d'accroche a disparu — la ligne d'une séance ne "
                    f"pourra plus s'y déposer, et l'index cessera de grandir en "
                    f"silence")


def ligne_douverture():
    """Une ligne pour l'ouverture d'une séance — elle écrit même quand tout va bien."""
    mal = [(nom, dit) for nom, dit in points_d_accroche() if dit]
    if not mal:
        return "  · les trois index reçoivent leur ligne à la fermeture d'une séance"
    return "\n".join(f"  · ⚠️ {nom} : {dit}" for nom, dit in mal)


# ---------------------------------------------------------------------------

def etat():
    """Ce que le dispositif voit, sans rien écrire."""
    print(f"chantier             : {WIKI}")
    for nom, dit in points_d_accroche():
        print(f"{nom:<24} : {dit or 'en place'}")
    return 0


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "etat"
    try:
        if mode == "etat":
            sys.exit(etat())
        if mode in ("essai", "depose"):
            if len(sys.argv) < 3:
                print("il manque le nom de la page de séance")
                sys.exit(1)
            resume, motifs, _ = deposer_les_lignes(sys.argv[2], essai=(mode == "essai"))
            print(resume)
            for m in motifs:
                print(f"  · {m}")
            sys.exit(0)
        print(f"mode inconnu : {mode} — « etat », « essai <page> » ou « depose <page> »")
        sys.exit(1)
    except Exception as e:
        # Ce programme ne casse rien, jamais : il se tait moins qu'il ne gêne.
        print(f"⚠️ {type(e).__name__} — {e}")
        sys.exit(0)
