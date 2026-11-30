#!/usr/bin/env python3
"""L'accord entre ce qu'une ligne du registre des décisions affirme et ce que le dépôt porte.

Le registre indexe les décisions du chantier. Chaque ligne porte une ANCRE — un
fichier et un texte à y chercher — et un ÉTAT : au code, absente, à regarder, en
attente de dessin. **L'état s'écrit au moment où la décision se prend, et rien
ne le retourne quand une séance de code l'exécute.** C'est la cause commune
trouvée par l'audit du 2026-09-01 : rien n'alimente un index quand la chose
qu'il indexe naît ou change.

⚠️ CE QUE ÇA A COÛTÉ, ET IL A ÉTÉ PAYÉ DEUX FOIS. Le 2026-08-28, 21 lignes
vérifiées à la main, 18 fausses. Le 2026-09-01, 13 vérifiées, 13 fausses — toutes
annonçaient une décision jamais écrite dans le code, toutes étaient construites.
Le registre n'a jamais dit *absent* à raison depuis sa naissance, sauf une fois.
Et le vrai prix n'est pas le faux rouge : un vrai manque se noierait au milieu de
treize faux, et personne ne le verrait.

TROIS ÉCARTS, ET LES DEUX SENS SONT DES DÉFAUTS :

  ① une ligne qui se dit AU CODE dont l'ancre ne se retrouve plus — la décision a
     peut-être été défaite sans que personne l'écrive, ou le code a bougé sous
     elle. Une ancre INVERSÉE (« trouvée = écart ») compte à l'envers, et elle
     sert aux décisions négatives : « cette teinte n'entre nulle part » ;
  ② une ligne qui se dit ABSENTE, À REGARDER ou EN ATTENTE dont l'ancre se
     retrouve maintenant — le cas qui s'est produit vingt-six fois en cinq jours ;
  ③ une ancre qui nomme un fichier qui n'existe plus.

⚠️ TROIS PIÈGES, ET LES TROIS ONT ÉTÉ PAYÉS AVANT D'ÊTRE ÉCRITS ICI :

  · L'ÉTIQUETTE D'ÉTAT SE LIT EN TÊTE DE LIGNE, JAMAIS DANS LA PHRASE. Une
    ligne peut contenir le mot ABSENT en pleine prose, dans une note qui
    raconte qu'elle a dit « absent » à tort. Une lecture naïve l'attrape et
    la range parmi ce qui attend quelqu'un.
  · UNE ANCRE INVERSÉE IGNORE LES COMMENTAIRES. Le mot « sauge » se trouve dans
    la feuille de styles, dans la phrase qui explique pourquoi on y a renoncé.
    Sans ça, documenter proprement une décision la ferait crier.
  · UNE ANCRE SE RÉSOUT PAR SON CHEMIN, ET UN HOMONYME NE CONCLUT JAMAIS. Le
    dépôt porte dix-huit fichiers appelés page.tsx : chercher par le nom seul
    ferait passer un texte trouvé dans le mauvais pour une ancre saine.

⚠️ ET L'INVERSE DU DEUXIÈME PIÈGE N'EN EST PAS UN : UNE ANCRE DE PRÉSENCE LIT
LES COMMENTAIRES. Une ancre de présence peut ne se retrouver que dans un
commentaire : sa décision vit dans une phrase du code qui l'explique, et
c'est légitime. Retirer les commentaires des deux côtés fabriquerait de
faux écarts dès le premier jour.

⚠️ IL DIT, IL NE CORRIGE PAS, ET IL NE BLOQUE JAMAIS. Aucune ligne du registre
n'est réécrite ici : une ligne se corrige à la main, après qu'un humain a tranché
dans quel sens l'écart se règle. Sa sortie porte les DEUX VERSIONS DU FAIT — ce
que la ligne affirme, ce que le dépôt en dit — parce qu'un écart est une question
à poser, jamais un fait, et que le code n'a pas forcément raison contre le
registre.

⚠️ ET IL ÉCRIT MÊME QUAND IL NE TROUVE RIEN (règle commune 31) — la date, le
compte, et le motif qui l'a produit. Sans ça, « aucun écart » et « il n'a pas
tourné » se ressemblent. De plus il NOMME LES LIGNES SUR LESQUELLES IL RENONCE
À CONCLURE : un homonyme, une ancre qu'il ne sait pas lire.

DEUX SORTIES, À DEUX MOMENTS, ET ELLES NE SE MÉLANGENT PAS :

  lignes_douverture()  ce qui ATTEND quelqu'un — à regarder, absente, en attente
                       de dessin. NOMMÉES, jamais comptées : un chiffre n'a
                       jamais fait ouvrir un fichier. Le registre déclare en
                       tête qu'il ne se relit jamais en bloc — c'est juste, et
                       c'est ce qui rend ces lignes-là invisibles.
  ligne_de_cloture()   les ÉCARTS, avec le dépôt dans son état final.

⚠️ CE CONTRÔLE NE SE FOND PAS DANS UN AUTRE. Un contrôle dont le nom ne dit
plus ce qu'il regarde est un contrôle qu'on cesse de lire.

En ligne de commande, les deux sorties se demandent :

    python3 scripts/controle-du-registre.py            # les deux
    python3 scripts/controle-du-registre.py ouverture
    python3 scripts/controle-du-registre.py cloture
"""

import datetime
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
DEPOT = os.path.dirname(ICI)

REGISTRE = os.path.join(DEPOT, "docs", "wiki", "registre-des-decisions.md")

# ⚠️ UN REGISTRE ABSENT N'EST PAS UNE PANNE. Un chantier peut n'en avoir aucun,
# et un raccourci vers le chantier qui ne résout pas est déjà dit en tête de
# l'ouverture : ni l'un ni l'autre ne s'écrit avec ⚠️.
SANS_REGISTRE = "pas de registre des décisions dans ce chantier — rien à confronter"
SANS_CHANTIER = ("le raccourci vers le chantier ne résout pas, c'est dit en tête "
                 "— rien à confronter")

# Le gabarit de lecture, en tête du registre : une ligne d'exemple qui n'indexe
# aucune décision. Elle porte ce numéro-là et se retire par lui.
GABARIT = "D-00"

# Les neuf états déclarés, du plus long au plus court : la nuance
# PARTIELLEMENT DEFAITE PAR commence par le mot DEFAITE et serait avalée par lui.
ETATS = (
    "PARTIELLEMENT DEFAITE PAR",
    "DEFAITE PAR",
    "EN ATTENTE DE DESSIN",
    "TRANCHEE, SANS EMPLOI",
    "SANS OBJET",
    "A REGARDER",
    "A CONSTRUIRE",
    "AU CODE",
    "ABSENT",
    "RETIREE",
)

# ⚠️ CE QU'UNE ÉTIQUETTE AFFIRME DU CODE, ET SEULEMENT CE QU'ELLE AFFIRME. Le
# registre définit ses états lui-même, et tous ne disent pas quelque chose
# qu'une ancre puisse contredire :
#   AU CODE               « vérifié présent »            → doit se retrouver
#   A REGARDER            « PRÉSENT mais quelque chose cloche »
#                                                        → doit se retrouver
#   ABSENT                « jamais écrit dans le code »  → ne doit PAS se retrouver
#   EN ATTENTE DE DESSIN  « rien à coder »               → n'affirme rien
#   TRANCHEE, SANS EMPLOI « la décision tient, rien ne l'emploie »
#                                                        → n'affirme rien
#   A CONSTRUIRE           « tranchée, pas encore codée » → n'affirme rien
#   SANS OBJET · RETIREE · DEFAITE PAR                   → lignes closes
AFFIRME = {"AU CODE": True, "A REGARDER": True, "ABSENT": False}

# Les lignes closes : ce qu'elles nommaient a le droit d'avoir disparu, et
# plusieurs le disent elles-mêmes sur leur ligne d'ancre.
CLOSES = ("SANS OBJET", "RETIREE", "DEFAITE PAR", "PARTIELLEMENT DEFAITE PAR")

# Ce qui attend quelqu'un, et dans cet ordre : les deux premiers veulent un
# regard maintenant, le troisième une construction déjà cadrée, le quatrième
# attend une séance vault.
ATTENDENT = ("A REGARDER", "ABSENT", "A CONSTRUIRE", "EN ATTENTE DE DESSIN")

# Une ancre qui déclare n'avoir rien à surveiller, suivie de son motif.
RIEN_A_SURVEILLER = re.compile(r"(?i)^(aucune|sans objet)\b")

# Le commentaire de fin d'une ancre inversée : « … :: sauge — trouvee = ecart ».
QUEUE_INVERSEE = re.compile(r"\s+—\s+trouv.*$")

# Ce qu'on ne traverse pas en cherchant un fichier par son nom : ni les
# dépendances, ni ce que la carte du code fabrique, ni le cimetière du vault —
# un fichier archivé n'est pas un fichier du dépôt.
HORS_CHAMP = {
    "node_modules", ".next", ".git", "graphify-out", "__pycache__",
    "obsolete", "_a_supprimer", "sessions", "comptes-rendus", "maquettes",
}


# ---------------------------------------------------------------------------
# Lire le registre
# ---------------------------------------------------------------------------

def lire_le_registre():
    """(lignes, panne) — une ligne par décision, le gabarit retiré.

    Une panne nommée plutôt qu'une liste vide : « le registre est hors
    d'atteinte » et « le registre ne porte aucune ligne » sont deux faits
    différents, et l'appelant a le droit de les distinguer.
    """
    try:
        with open(REGISTRE, encoding="utf-8") as f:
            texte = f.read()
    except FileNotFoundError:
        return None, (SANS_REGISTRE if os.path.isdir(os.path.dirname(REGISTRE))
                      else SANS_CHANTIER)
    except OSError as e:
        return None, f"{type(e).__name__} — {e}"

    if not texte.strip():
        # Le raccourci résout mais le vault n'a pas descendu le contenu sur
        # cette machine : un fichier vide n'est pas un registre sans décision.
        return None, "le registre s'ouvre et ne rend rien"

    lignes = []
    for bloc in re.split(r"^### ", texte, flags=re.M)[1:]:
        titre = bloc.split("\n", 1)[0].strip()
        numero = titre.split(" ", 1)[0]
        if numero == GABARIT:
            continue
        ancres, inversees, etat = [], [], None
        for l in bloc.split("\n"):
            if l.startswith("ancre-inversee"):
                inversees.append(l.split(":", 1)[1].strip())
            elif l.startswith("ancre"):
                ancres.append(l.split(":", 1)[1].strip())
            elif l.startswith("etat") and etat is None:
                etat = l.split(":", 1)[1].strip()
        lignes.append({
            "numero": numero,
            "titre": titre,
            # ⚠️ L'ÉTIQUETTE SE PREND EN TÊTE, ET SEULEMENT LÀ. Le reste de la
            # ligne d'état est de la prose, où le nom d'un autre état peut se
            # rencontrer — une note qui raconte avoir dit « absent » à tort.
            "etiquette": next((e for e in ETATS if (etat or "").startswith(e)), None),
            "etat": etat,
            "ancres": ancres,
            "inversees": inversees,
        })
    return lignes, None


# ---------------------------------------------------------------------------
# Retrouver une ancre dans le dépôt
# ---------------------------------------------------------------------------

def catalogue():
    """Les fichiers du dépôt, rangés par nom — pour résoudre une ancre écrite court."""
    par_nom = {}
    for racine, dossiers, fichiers in os.walk(DEPOT, followlinks=True):
        dossiers[:] = [d for d in dossiers if d not in HORS_CHAMP]
        for f in fichiers:
            par_nom.setdefault(f, []).append(os.path.join(racine, f))
    return par_nom


def resoudre(chemin, par_nom):
    """(fichier, renoncement) — le fichier que l'ancre désigne, ou pourquoi on renonce.

    Le chemin complet d'abord : c'est la forme sûre. Un nom court ne conclut que
    s'il ne désigne qu'un fichier — sinon on renonce, on ne devine pas. Le dépôt
    porte dix-huit page.tsx, et un texte trouvé dans le mauvais serait pire qu'un
    silence : il dirait que tout va bien.
    """
    complet = os.path.join(DEPOT, chemin)
    if os.path.isfile(complet):
        return complet, None
    candidats = par_nom.get(os.path.basename(chemin), [])
    if len(candidats) == 1:
        return candidats[0], None
    if not candidats:
        return None, "absent"
    return None, f"{len(candidats)} fichiers portent ce nom, aucun ne conclut"


def sans_commentaires(texte, extension):
    """Le fichier privé de ses commentaires — pour les ancres inversées seulement.

    Une ancre inversée cherche ce qui NE DOIT PAS être là. Un commentaire qui
    explique pourquoi on y a renoncé contient forcément le mot renoncé : le
    laisser lire ferait crier la documentation elle-même.
    """
    if extension in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".css"):
        texte = re.sub(r"/\*.*?\*/", " ", texte, flags=re.S)
        if extension != ".css":
            texte = re.sub(r"(?m)^\s*//.*$", " ", texte)
        return texte
    if extension in (".py", ".sh"):
        return re.sub(r"(?m)^\s*#.*$", " ", texte)
    # Une page de règles ou de doctrine n'a pas de commentaires : tout son texte
    # est son contenu. La rogner reviendrait à en effacer des morceaux au hasard.
    return texte


def porte_le_texte(fichier, cible, ignorer_les_commentaires):
    """(trouvé, renoncement) — le fichier porte-t-il ce texte ?"""
    try:
        with open(fichier, encoding="utf-8", errors="replace") as f:
            contenu = f.read()
    except OSError as e:
        return None, f"illisible : {type(e).__name__}"
    if ignorer_les_commentaires:
        contenu = sans_commentaires(contenu, os.path.splitext(fichier)[1])
    return cible in contenu, None


def confronter(lignes):
    """(écarts, renoncements, portantes) — ce que le dépôt dit des ancres du registre.

    Un écart porte les deux versions du fait : ce que la ligne affirme, ce que le
    dépôt en dit. Jamais un verdict — le code n'a pas forcément raison contre le
    registre.
    """
    par_nom = catalogue()
    ecarts, renoncements, portantes = [], [], 0

    for ligne in lignes:
        ancres = [(True, a) for a in ligne["ancres"] if " :: " in a]
        ancres += [(False, a) for a in ligne["inversees"]]
        if ancres:
            portantes += 1
        elif not any(RIEN_A_SURVEILLER.match(a) for a in ligne["ancres"]):
            renoncements.append(
                f"{ligne['numero']} — aucune ancre lisible, ni de présence ni de "
                f"renoncement : rien ne surveille cette ligne")
            continue

        if ligne["etiquette"] is None:
            renoncements.append(
                f"{ligne['numero']} — état « {ligne['etat'] or 'absent de la ligne'} », "
                f"qui ne commence par aucun des neuf états déclarés")
            continue

        # Une ligne close ne se confronte pas du tout : ce qu'elle nommait a le
        # droit d'avoir disparu du code, et plusieurs le disent en toutes lettres.
        if ligne["etiquette"] in CLOSES:
            continue

        # ⚠️ DEUX CONFRONTATIONS, ET ELLES NE COUVRENT PAS LE MÊME PÉRIMÈTRE.
        # Le fichier doit exister sous TOUTE ligne ouverte — une ancre qui nomme
        # un fichier disparu est un défaut de l'ancre, quel que soit l'état.
        # Le TEXTE, lui, ne se confronte que sous un état qui affirme quelque
        # chose du code : EN ATTENTE DE DESSIN déclare « rien à coder », il n'y
        # a rien à contredire.
        #
        # ⚠️ POURQUOI « À REGARDER » ET « EN ATTENTE » NE CRIENT PAS QUAND LEUR
        # ANCRE SE RETROUVE, alors qu'une lecture rapide du besoin les y rangeait.
        # À REGARDER veut dire « présent mais quelque chose cloche » — l'ancre
        # qui résout EST la définition de l'état, pas une contradiction. EN
        # ATTENTE DE DESSIN peut pointer vers une page de règles où la règle
        # est bel et bien écrite : ce qui manque est le dessin, pas le texte.
        # Les faire crier condamnerait ces lignes-là à hurler à chaque clôture
        # jusqu'à la fin — et ce sont précisément les lignes que la liste
        # d'ouverture existe pour montrer. Le bruit permanent où un vrai
        # manque se noie est le défaut que ce contrôle est né pour tuer.
        #
        # ABSENT reste le seul état qu'une ancre retrouvée contredit.
        attendu_present = AFFIRME.get(ligne["etiquette"])

        for de_presence, ancre in ancres:
            corps = ancre if de_presence else QUEUE_INVERSEE.sub("", ancre)
            chemin, cible = [x.strip() for x in corps.split(" :: ", 1)]

            fichier, pourquoi = resoudre(chemin, par_nom)
            if fichier is None:
                if pourquoi == "absent":
                    # ③ — et c'est un écart, pas un renoncement : un fichier
                    # nommé qui n'existe plus est un fait, pas une incertitude.
                    ecarts.append({
                        "numero": ligne["numero"], "titre": ligne["titre"],
                        "sorte": "③ le fichier n'existe plus",
                        "registre": f"{ligne['etiquette']}, ancre sur {chemin}",
                        "depot": f"aucun fichier {chemin} dans le dépôt",
                    })
                else:
                    renoncements.append(f"{ligne['numero']} — {chemin} : {pourquoi}")
                continue

            if attendu_present is None:
                continue  # « rien à coder » : aucune affirmation à contredire

            trouve, pourquoi = porte_le_texte(fichier, cible, not de_presence)
            if trouve is None:
                renoncements.append(f"{ligne['numero']} — {chemin} : {pourquoi}")
                continue

            ou = os.path.relpath(fichier, DEPOT)
            # Une ancre inversée dit l'inverse : trouvée = écart. Ce qu'on
            # attend d'elle est donc l'absence, quel que soit l'état de la ligne.
            if de_presence and trouve != attendu_present:
                ecarts.append({
                    "numero": ligne["numero"], "titre": ligne["titre"],
                    "sorte": "① dite au code, ancre introuvable" if attendu_present
                             else "② dite absente, ancre retrouvée",
                    "registre": ligne["etat"],
                    "depot": (f"« {cible} » introuvable dans {ou}" if attendu_present
                              else f"« {cible} » est bien dans {ou}"),
                })
            elif not de_presence and trouve:
                ecarts.append({
                    "numero": ligne["numero"], "titre": ligne["titre"],
                    "sorte": "① ancre inversée retrouvée",
                    "registre": f"{ligne['etat']} — cette ancre dit « trouvée = écart »",
                    "depot": f"« {cible} » est revenu dans {ou}, commentaires exclus",
                })

    return ecarts, renoncements, portantes


def couverture_nulle(lignes):
    """(absorbées, ouvertes qui affirment, ouvertes qui n'affirment pas).

    ⚠️ CE QUE `RIEN_A_SURVEILLER` FAIT DISPARAÎTRE DE `confronter()`, ET QUE
    CETTE FONCTION-CI EST LA SEULE À COMPTER. Une ligne dont l'ancre commence
    par « aucune » ou « sans objet » sort du compte des ancres portantes ET
    du renoncement dans `confronter()` : si son état n'est en plus pas
    fermé (`CLOSES`), elle ne va nulle part — ni écart, ni renoncement. Mesuré
    le 2026-09-10 : 76 lignes déclarent n'avoir rien à surveiller, 45 d'entre
    elles restent ouvertes, et 44 étaient invisibles PARTOUT avant cette
    fonction. **Ce n'est pas la même chose qu'une ligne fermée qui dit « je
    n'ai rien à surveiller » et qui a raison de le dire** — celles-là restent
    silencieuses à raison. Le danger est l'ouverte : un état qui AFFIRME
    quelque chose du code (`AFFIRME`) pendant que son ancre dit encore
    « ancre à poser » — un travail différé, pas une absence de surveillance.

    Rend trois listes, jamais un compte tu : ce qui affirme sans preuve, et
    ce qui reste ouvert sans rien affirmer — nommé, pour ne pas redisparaître
    derrière l'agrégat.
    """
    absorbees = [l for l in lignes
                 if not any(" :: " in a for a in l["ancres"])
                 and not l["inversees"]
                 and any(RIEN_A_SURVEILLER.match(a) for a in l["ancres"])]
    ouvertes = [l for l in absorbees if l["etiquette"] not in CLOSES]
    affirment = [l for l in ouvertes if AFFIRME.get(l["etiquette"]) is not None]
    silencieuses = [l for l in ouvertes if l not in affirment]
    return absorbees, affirment, silencieuses


# ---------------------------------------------------------------------------
# Les deux sorties
# ---------------------------------------------------------------------------

def lignes_douverture():
    """Ce qui attend quelqu'un, nommé. Sort toujours, même quand rien n'attend."""
    jour = datetime.date.today().isoformat()
    lignes, panne = lire_le_registre()

    if panne in (SANS_REGISTRE, SANS_CHANTIER):
        return f"  · {panne}"
    if lignes is None:
        return (f"  · ⚠️ les lignes en attente ne se lisent pas le {jour} : "
                f"le registre des décisions est hors d'atteinte — {panne}")
    if not lignes:
        # Un zéro veut dire « pas trouvé par ce motif », jamais « il n'y en a
        # pas » (règle commune 31) : le dire plutôt que d'annoncer le calme.
        return (f"  · ⚠️ aucune ligne lue dans le registre le {jour} : le motif de "
                f"lecture (« ### D-xx ») n'attrape plus rien. Ce n'est pas un "
                f"registre vide, c'est une lecture qui a cessé de marcher")

    attendent = [l for l in lignes if l["etiquette"] in ATTENDENT]
    if not attendent:
        return (f"  · aucune ligne du registre n'attend quelqu'un le {jour} : "
                f"{len(lignes)} lignes lues, aucune à regarder, absente ou en "
                f"attente de dessin")

    attendent.sort(key=lambda l: ATTENDENT.index(l["etiquette"]))
    dehors = [f"  · {len(attendent)} ligne{'s' if len(attendent) > 1 else ''} du "
              f"registre attendent quelqu'un — nommées, parce qu'un chiffre n'a "
              f"jamais fait ouvrir un fichier :"]
    for l in attendent:
        dehors.append(f"      {l['titre']}")
        dehors.append(f"        {l['etat']}")
    dehors.append(f"      (sur {len(lignes)} lignes du registre des décisions, "
                  f"relevé le {jour})")
    return "\n".join(dehors)


def ligne_de_cloture():
    """L'écart entre le registre et le dépôt. Sort toujours, même sans écart."""
    jour = datetime.date.today().isoformat()
    lignes, panne = lire_le_registre()

    if panne in (SANS_REGISTRE, SANS_CHANTIER):
        return f"  · {panne}"
    if lignes is None:
        return (f"  · ⚠️ le contrôle du registre n'a pas pu tourner le {jour} : "
                f"le registre des décisions est hors d'atteinte — {panne}")
    if not lignes:
        return (f"  · ⚠️ le contrôle du registre n'a rien relevé le {jour} : le "
                f"motif de lecture (« ### D-xx ») n'attrape plus aucune ligne. "
                f"Ce n'est pas un registre d'aplomb, c'est une lecture en panne")

    ecarts, renoncements, portantes = confronter(lignes)
    motif = (f"(sur {len(lignes)} lignes, dont {portantes} portent une ancre, "
             f"relevé le {jour})")

    dehors = []
    if not ecarts:
        dehors.append(f"  · le contrôle du registre n'a trouvé aucun écart le "
                      f"{jour} : chaque ancre dit ce que le dépôt dit {motif}")
    else:
        dehors.append(f"  · ⚠️ le contrôle du registre a trouvé {len(ecarts)} "
                      f"écart{'s' if len(ecarts) > 1 else ''} le {jour} — une "
                      f"question à poser, jamais un fait :")
        for e in ecarts:
            dehors.append(f"      {e['titre']}")
            dehors.append(f"        {e['sorte']}")
            dehors.append(f"        le registre : {e['registre']}")
            dehors.append(f"        le dépôt : {e['depot']}")
        dehors.append(f"      {motif}")

    # Nommés, jamais tus : une ligne sur laquelle il renonce est une ligne que
    # personne ne surveille, et son silence ressemblerait à un accord.
    if renoncements:
        dehors.append(f"      il renonce à conclure sur "
                      f"{len(renoncements)} ligne{'s' if len(renoncements) > 1 else ''} :")
        for r in renoncements:
            dehors.append(f"        {r}")

    # ⚠️ LA LIGNE DE COUVERTURE. Sans elle, « aucun écart » sonnait comme
    # « chaque ancre dit ce que le dépôt dit » — faux pour les lignes que
    # `RIEN_A_SURVEILLER` retire du compte avant même le renoncement. Un
    # chiffre et son motif, jamais les lignes une par une : les en nommer
    # toutes serait la trentaine de puces que ce lot existe pour retirer.
    absorbees, affirment, silencieuses = couverture_nulle(lignes)
    dehors.append(
        f"      {len(absorbees)} ligne{'s' if len(absorbees) > 1 else ''} du "
        f"registre déclare{'nt' if len(absorbees) > 1 else ''} n'avoir rien à "
        f"surveiller (ancre « aucune » ou « sans objet ») — dont "
        f"{len(affirment)} dans un état qui affirme quelque chose sur le code "
        f"(au code, à regarder ou absent) alors que leur ancre dit encore "
        f"qu'elle reste à poser : un travail différé, pas une déclaration "
        f"honnête de n'avoir rien à surveiller")
    if silencieuses:
        noms = ", ".join(f"{l['numero']} ({(l['etiquette'] or 'état inconnu').lower()})"
                          for l in silencieuses)
        dehors.append(
            f"      {len(silencieuses)} ligne{'s' if len(silencieuses) > 1 else ''} "
            f"de plus reste{'nt' if len(silencieuses) > 1 else ''} ouverte{'s' if len(silencieuses) > 1 else ''} "
            f"sans rien affirmer sur le code — nommée{'s' if len(silencieuses) > 1 else ''} ici pour ne pas "
            f"redisparaître derrière l'agrégat : {noms}")

    return "\n".join(dehors)


if __name__ == "__main__":
    quoi = sys.argv[1] if len(sys.argv) > 1 else "tout"
    if quoi in ("tout", "ouverture"):
        print(lignes_douverture().strip())
    if quoi in ("tout", "cloture"):
        print(ligne_de_cloture().strip())
