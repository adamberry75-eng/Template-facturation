#!/usr/bin/env python3
"""Les trois étapes d'une séance de code : ouverture, clarification, clôture.

Un rituel écrit dans une page lue au démarrage est lu, puis suivi ou non. Il ne
l'a pas été deux fois en trois jours. Parmi tout ce qu'un dépôt peut faire —
page de règles, compétence, commande à taper — un seul mécanisme part tout seul :
le crochet. Ce programme est donc le rituel, à la place du texte qui le décrivait.

  comportements
              les 16 comportements validés par Adam, lus dans la page du vault
              et dits à part, à chaque démarrage et après chaque résumé. Une
              sortie à elle seule : au-delà de 10 000 signes, Claude Code remplace
              le texte d'un crochet par un aperçu de 2 000.
  ouverture   ce que l'outil de code voit en arrivant : le contrôle de la règle
              30, l'état de chaque dispositif du dépôt, les deux écarts entre le
              dépôt et la base, ce que le registre des décisions attend de
              quelqu'un, et la réclamation de l'étape de clarification. Le texte
              entre dans la séance tout seul.
  palier      inscrit dans le cadrage d'un sujet le palier qu'il vient
              d'atteindre. Geste délibéré, comme brief-execute : deux paliers
              sur cinq — la planche validée, la revue rendue — ne se déduisent
              d'aucun fichier, et cette commande est leur unique source.
  cloture     à chaque pause, et elle NE BLOQUE JAMAIS (comportement 16, validé
              par Adam le 2026-11-19). La page de séance s'écrit quand Adam
              accepte une pause ou la demande, en suivant docs/fermeture.md.
              Quand elle paraît, les lignes d'index se déposent et le registre
              des décisions se confronte au dépôt.
  avant-message
              à chaque message d'Adam : dit à Claude, une fois, que le contexte
              devient gros (comportement 15) ; se réarme quand il redescend.
  brief-execute
              inscrit dans le brief du jour qu'il vient d'être exécuté. Geste
              délibéré : la séance seule sait si elle l'a exécuté. Il s'accroche
              à la page de séance que la clôture a vue apparaître — jamais à une
              autre —, refuse à voix haute s'il n'en connaît aucune, et relit les
              lignes du registre que le brief promettait de faire changer d'état :
              il dit lesquelles ont bougé et lesquelles non, sans bloquer.
  etat        dit à l'écran où en est le dispositif

⚠️ UNE BRIQUE PASSE PAR CINQ ÉTATS, qu'une séance enchaîne tant qu'elle peut :
la seule coupe est six tâches par séance d'exécution (dite, jamais imposée). Le remplissage n'est qu'un signal, jamais une coupe.

⚠️ « LE DÉPÔT A CHANGÉ » EST LA CONDITION, PAS « UN ENREGISTREMENT ». Une séance
qui a travaillé sans enregistrer est une séance qui a travaillé. Et la mesure est
DIFFÉRENTIELLE : l'ouverture note l'empreinte du dépôt en arrivant, la clôture la
compare. Sans ça, un dossier laissé sale par la veille ferait bloquer une séance
où l'on a seulement posé une question.

⚠️ UNE SÉANCE QUI N'A RIEN TOUCHÉ NE DOIT PAS SA PAGE, et le cas qui reste — avoir
décidé quelque chose sans rien toucher — ne se ferme pas ici : il se nomme. La
règle 27 le couvre déjà (une orientation se note, elle ne se tranche pas en
séance de code) et la trace de fin de séance écrit qu'elle ne peut pas savoir.

⚠️ IL NE PEUT PAS SE TAIRE, ET IL NE BLOQUE JAMAIS. Jusqu'au 2026-11-19, la
clôture refusait de rendre le clavier tant que la page manquait, à la première
pause après un changement — donc en plein travail. Elle ne réclame plus rien :
une séance qui finit sans page le laisse dans la trace des renoncements.

⚠️ TOUTES LES DATES SONT EN HEURE LOCALE. Une heure venue d'une horloge
universelle décale la date elle-même en début et en fin de journée, et range le
travail d'une nuit sous la veille.
"""

import datetime
import hashlib
import json
import os
import platform
import re
import signal
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
DEPOT = os.path.dirname(ICI)

sys.path.insert(0, ICI)
import reglages

# La mémoire d'une séance : son empreinte d'arrivée, et ce que la clôture a déjà
# fait. Une seule ligne par séance, les plus vieilles s'oublient.
MEMOIRE = os.path.join(ICI, "etapes-de-seance-etat.json")
SEANCES_GARDEES = 30

# Là où les renoncements se déposent quand le chantier est hors d'atteinte :
# à côté du programme, dans le dépôt — le seul endroit dont il est sûr.
REPLI = os.path.join(ICI, "etapes-de-seance-renoncements.md")

MARQUEUR = "<!-- nouvelles entrées ici -->"


class TropLong(Exception):
    pass


def _trop_long(_signum, _cadre):
    raise TropLong()


DELAI_MAX = 90  # secondes — au-delà, le programme rend la main en le disant

# Le secours de la minuterie principale : le temps qu'on laisse à `renoncer()`
# pour écrire dans le vault UNE FOIS que DELAI_MAX a déjà sonné. Court, parce
# qu'une écriture qui n'est pas bloquée tient en quelques centièmes de seconde
# (mesuré : ~0.16 s pour tout le mode `etat`) — et parce que c'est justement le
# délai qu'on refuse de laisser filer une seconde fois sans garde-fou.
DELAI_SECOURS = 10

WIKI = os.path.join(DEPOT, "docs", "wiki")
SESSIONS = os.path.join(WIKI, "sessions")
ETAT_ACTUEL = os.path.join(WIKI, "etat-actuel.md")
REGLES_COMMUNES = os.path.join(DEPOT, "docs", "facons-de-penser.md")
BRIEF = os.path.join(DEPOT, "docs", "brief.md")
PLANS = os.path.join(DEPOT, "docs", "superpowers", "plans")



# ---------------------------------------------------------------------------
# L'heure, les lignes, la mémoire
# ---------------------------------------------------------------------------

def maintenant():
    return datetime.datetime.now().astimezone()


# La journée de travail ne change pas à minuit, elle change à 4 h.
BASCULE_DE_JOURNEE = 4


def jour_de_travail(quand=None):
    """Le jour que porte une séance, à l'instant donné.

    ⚠️ UNE SÉANCE PORTE LE JOUR OÙ ELLE A COMMENCÉ, JAMAIS CELUI OÙ ELLE S'EST
    FERMÉE. Une soirée qui court de 23 h 59 à 0 h 01 est une seule séance,
    celle de la veille : à minuit, le calendrier change et le travail non. Ce
    programme cherchait la page de séance du jour CALENDAIRE — une séance
    ouverte à 23 h et fermée à 0 h 50 se réclamait donc du lendemain, et la
    page correctement nommée passait pour absente.

    Sans un dispositif qui l'applique, cette règle supposerait que quelqu'un
    remarque — donc elle n'existerait pas.
    """
    quand = quand or maintenant()
    return quand - datetime.timedelta(hours=BASCULE_DE_JOURNEE)


def machine():
    """Le nom de l'ordinateur qui écrit la trace.

    Sans lui, « armé sur cette machine » et « refuse de démarrer sur cette
    machine » se lisent exactement pareil depuis l'autre ordinateur — c'est ce
    qui a fait chercher une matinée ce qui aurait effacé des accroches qui
    n'avaient jamais été posées là.
    """
    return (platform.node() or "").split(".")[0] or "machine inconnue"


def journal_du_mois(quand):
    """Le fichier de mois où la trace de fin de séance écrit, créé s'il manque.

    On le demande au programme qui le tient plutôt que de recopier sa
    connaissance ici : une copie dériverait, et rien ne dirait laquelle fait foi.
    Ce nom a déjà changé une fois — le journal est passé à un fichier par mois,
    et ce programme-ci a continué d'écrire dans l'ancien, donc à côté. Ses
    renoncements tombaient au repli, où personne ne regarde : le dispositif qui
    dit qu'il renonce renonçait en silence.

    ⚠️ VALEUR DU CHANTIER VIDE → None, et le renoncement tombe au repli du
    dépôt. Le dossier des séances peut résoudre avant que la valeur soit
    réglée : sans cette garde, un journal naîtrait dans le vault sans chantier.
    """
    if reglages.chemin_du_chantier() is None:
        return None
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "journal_de_seance", os.path.join(ICI, "journal-de-seance.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.assurer_journal(DEPOT, quand)
    except Exception:
        return None


def _ligne_de_renoncement(raison, quand=None):
    """Le texte d'une ligne de renoncement, sans l'écrire nulle part.

    Partagé entre `renoncer()` et le secours de la minuterie (point d'entrée) :
    les deux écrivent la même forme de ligne, à des endroits différents.
    """
    quand = quand or maintenant()
    return (f"- **[{quand:%Y-%m-%d}] {quand:%H:%M}** · {machine()} "
            f"— étapes de séance : {raison}")


def renoncer(raison, quand=None):
    """Dire qu'on n'a rien tenu, et pourquoi — en une ligne.

    Un dispositif qui tourne tout seul pour nous protéger écrit quelque chose
    même quand il décide de ne rien faire : sans ça son abandon a exactement la
    forme du fonctionnement normal, et personne ne le remarque.
    """
    ligne = _ligne_de_renoncement(raison, quand)
    try:
        journal = journal_du_mois(quand)
        if journal:
            with open(journal, encoding="utf-8") as f:
                contenu = f.read()
            if MARQUEUR in contenu:
                with open(journal, "w", encoding="utf-8") as f:
                    f.write(contenu.replace(MARQUEUR, MARQUEUR + "\n\n" + ligne, 1))
                return
    except OSError:
        pass
    try:
        with open(REPLI, "a", encoding="utf-8") as f:
            f.write(ligne + "\n")
    except OSError:
        pass  # plus rien à tenter : gêner une séance serait pire


def lire_memoire():
    try:
        with open(MEMOIRE, encoding="utf-8") as f:
            m = json.load(f)
        return m if isinstance(m, dict) else {}
    except (OSError, ValueError):
        return {}


def ranger_memoire(m):
    """N'en garde que les dernières séances : ce fichier ne grossit jamais."""
    if len(m) > SEANCES_GARDEES:
        vieilles = sorted(m, key=lambda s: m[s].get("ouvert_a", 0))
        for s in vieilles[: len(m) - SEANCES_GARDEES]:
            del m[s]
    try:
        with open(MEMOIRE, "w", encoding="utf-8") as f:
            json.dump(m, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Ce que la machine sait du dépôt
# ---------------------------------------------------------------------------

def git(*args):
    try:
        r = subprocess.run(["git", "-C", DEPOT, *args],
                           capture_output=True, text=True, timeout=15)
        return r.stdout.strip(), r.returncode
    except Exception:
        return "", 1


def empreinte():
    """Ce qui distingue deux états du dépôt : la tête, et ce qui n'est pas rangé.

    C'est cette empreinte, prise à l'ouverture puis à la clôture, qui répond à
    « le dépôt a-t-il changé PENDANT CETTE SÉANCE » — jamais « est-il sale ».

    ⚠️ ELLE DESCEND JUSQU'AU CONTENU, et c'est indispensable : la liste des
    fichiers en attente ne bouge pas quand on continue de modifier un fichier
    déjà modifié. Une séance ouverte sur un dossier sale — le cas ordinaire quand
    on reprend un travail — aurait alors pu le remuer toute la soirée sans que
    rien ne s'en aperçoive.
    """
    tete, _ = git("rev-parse", "HEAD")
    sale, _ = git("status", "--porcelain")
    suivi, _ = git("diff", "HEAD")  # le contenu de ce qui est modifié

    h = hashlib.sha1()
    h.update(sale.encode("utf-8"))
    h.update(suivi.encode("utf-8"))
    # Ce que git ne suit pas encore n'a pas de diff : on prend sa taille et sa
    # date. Un dossier entier compte pour son propre horodatage, qui bouge dès
    # qu'un fichier y apparaît.
    for ligne in sale.splitlines():
        if not ligne.startswith("??"):
            continue
        try:
            s = os.stat(os.path.join(DEPOT, ligne[3:].strip().strip('"')))
            h.update(f"{ligne}{s.st_size}{int(s.st_mtime)}".encode("utf-8"))
        except OSError:
            continue
    return tete, h.hexdigest()[:12]


def age_du_distant():
    """Depuis quand la copie locale du distant n'a pas été rafraîchie.

    ⚠️ La ligne de commande n'a aucune identité GitHub sur cette machine : elle
    ne peut RIEN demander à GitHub. Tout ce qu'elle lit du distant est une copie
    locale, rafraîchie par GitHub Desktop. Son âge fait donc partie du fait.
    """
    for chemin in (os.path.join(DEPOT, ".git", "FETCH_HEAD"),
                   os.path.join(DEPOT, ".git", "refs", "remotes", "origin", "main")):
        try:
            return maintenant().timestamp() - os.path.getmtime(chemin)
        except OSError:
            continue
    return None


def dire_duree(secondes):
    if secondes is None:
        return "jamais"
    minutes = int(secondes // 60)
    if minutes < 60:
        return f"il y a {minutes} min"
    heures = minutes // 60
    if heures < 24:
        return f"il y a {heures} h"
    return f"il y a {heures // 24} j"


def controle_douverture():
    """Les quatre points de la règle 30, dans leur forme vérifiable ici."""
    lignes = []

    sale, _ = git("status", "--porcelain")
    combien = len(sale.splitlines())
    lignes.append("· rien en attente d'enregistrement" if not sale else
                  f"· ⚠️ {combien} fichier{'s' if combien > 1 else ''} en attente d'enregistrement")

    branche, _ = git("branch", "--show-current")
    lignes.append(f"· sur {branche}" if branche == "main" else
                  f"· ⚠️ sur {branche or 'aucune branche'}, pas sur main")

    compte, code = git("rev-list", "--left-right", "--count", "main...origin/main")
    connu = dire_duree(age_du_distant())
    if code == 0 and "\t" in compte:
        avance, retard = (int(n) for n in compte.split("\t"))
        if avance:
            lignes.append(f"· ⚠️ {avance} enregistrement{'s' if avance > 1 else ''} "
                          f"pas encore parti{'s' if avance > 1 else ''} chez GitHub")
        elif retard:
            lignes.append(f"· ⚠️ {retard} enregistrement{'s' if retard > 1 else ''} "
                          f"à récupérer : le dépôt a été enrichi ailleurs")
        else:
            lignes.append("· rien à envoyer ni à récupérer")
        lignes.append(f"  (d'après la copie locale du distant, rafraîchie {connu} par "
                      f"GitHub Desktop — la ligne de commande n'a pas d'identité "
                      f"GitHub ici, elle ne peut pas demander à GitHub lui-même)")
    else:
        lignes.append("· ⚠️ l'état de l'envoi n'a pas pu se lire, même localement")

    copies = [l for l in git("worktree", "list")[0].splitlines() if l.strip()]
    lignes.append("· aucune copie de travail en trop" if len(copies) <= 1 else
                  f"· ⚠️ {len(copies)} copies de travail ouvertes")

    return lignes


# ---------------------------------------------------------------------------
# L'état de chaque dispositif du dépôt
# ---------------------------------------------------------------------------
# Un dispositif absent ne casse rien : c'est sa loi commune, et c'est pourquoi
# personne ne s'aperçoit qu'il manque. L'ouverture est le seul endroit d'où ça
# peut se dire.

def commandes_des_crochets():
    """Ce que le fichier de réglages du dépôt déclenche, tout à plat."""
    commandes = []
    try:
        with open(os.path.join(DEPOT, ".claude", "settings.json"), encoding="utf-8") as f:
            reglages = json.load(f)
        for accroches in (reglages.get("hooks") or {}).values():
            for accroche in accroches:
                for crochet in accroche.get("hooks", []):
                    commandes.append(crochet.get("command", ""))
    except (OSError, ValueError, AttributeError):
        pass
    return " ".join(commandes)


def etat_des_verrous():
    """Ce que seul le programme des verrous sait : son relevé et son veilleur.

    On le lui demande plutôt que de recopier sa connaissance ici — une copie
    dériverait, et rien ne dirait laquelle fait foi.
    """
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "verrou_git", os.path.join(ICI, "verrou-git.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _, tourne, _ = module.veilleur()
        return not module.crochets_a_brancher(), tourne, None
    except Exception as e:
        return None, None, f"{type(e).__name__} — {e}"


def dispositif_des_index():
    """Le programme qui dépose les trois lignes d'index, ou None s'il manque.

    On le charge plutôt que de refaire son travail ici — même raison que pour les
    verrous et les deux contrôles d'écart : une copie dériverait, et rien ne
    dirait laquelle fait foi.
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "lignes_d_index", os.path.join(ICI, "lignes-d-index.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def etat_des_index():
    """Ce qui cloche aux trois index, en une phrase ; None quand tout va bien."""
    try:
        mal = [f"{nom} — {dit}" for nom, dit
               in dispositif_des_index().points_d_accroche() if dit]
    except Exception as e:
        return f"pas interrogeable : {type(e).__name__} — {e}"
    return " · ".join(mal) or None


def lignes_dindex(page):
    """(résumé, motifs, manques) — les trois lignes déposées pour cette page.

    ⚠️ RIEN NE REMONTE D'ICI. Une clôture ne se casse pas parce qu'un index n'a
    pas trouvé sa section : elle le DIT, ce qui est tout l'objet du dispositif.
    """
    try:
        return dispositif_des_index().deposer_les_lignes(page)
    except Exception as e:
        dit = (f"le dispositif des lignes d'index n'est pas interrogeable : "
               f"{type(e).__name__} — {e}")
        return f"aucune ligne d'index — {dit}", [dit], [dit]


def repli_des_piles():
    """La phrase du repli des déductions et des paris de la porte de reprise.

    ⚠️ RIEN NE REMONTE D'ICI, MÊME RAISON QUE `lignes_dindex` : une clôture ne
    se casse pas parce que la porte ou l'archive n'a pas pu être relue.

    ⚠️ VALEUR DU CHANTIER VIDE → rien n'est écrit au vault, même si le
    raccourci vers le chantier résout.
    """
    if reglages.chemin_du_chantier() is None:
        return f"repli : renoncé — {reglages.VALEUR_ABSENTE}"
    try:
        module = dispositif_des_index()
        return module.replier_les_piles(
            module.REPRISE, module.ARCHIVE_PARIS, f"{jour_de_travail():%Y-%m-%d}")
    except Exception as e:
        return f"repli : renoncé — {type(e).__name__} — {e}"


def _controle_du_registre():
    """Le troisième contrôle, chargé plutôt que recopié — même raison que les autres."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "controle_du_registre", os.path.join(ICI, "controle-du-registre.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def lignes_du_registre_en_attente():
    """Ce que le registre des décisions attend de quelqu'un, nommé, à l'ouverture.

    ⚠️ CE N'EST PAS UN CONTRÔLE D'ÉCART, ET ÇA NE SE RANGE PAS AVEC EUX. Rien
    n'est confronté ici : ces lignes-là ne sont ni fausses ni en retard, elles
    attendent un regard ou un dessin. Le registre déclare en tête qu'il ne se
    relit jamais en bloc — c'est juste, et c'est précisément ce qui rend ces
    lignes structurellement invisibles. Deux des quatre du 2026-09-01 sont ce
    qu'Adam a cru oublié en ouvrant l'application.

    ⚠️ NOMMÉES, JAMAIS COMPTÉES : un chiffre n'a jamais fait ouvrir un fichier.
    """
    try:
        return _controle_du_registre().lignes_douverture()
    except Exception as e:
        return ("  · ⚠️ les lignes en attente du registre ne sont pas "
                f"interrogeables : {type(e).__name__} — {e}")


def controle_du_registre():
    """La ligne du contrôle de l'écart entre le registre des décisions et le dépôt.

    ⚠️ CE CONTRÔLE NE SE FOND PAS DANS UN AUTRE. Il regarde l'accord entre ce
    qu'une ligne du registre affirme et ce que le dépôt porte — rien d'autre.
    Un contrôle dont le nom ne dit plus ce qu'il regarde est un contrôle qu'on
    cesse de lire.

    ⚠️ IL TOURNE À LA CLÔTURE, PAS À L'OUVERTURE. Le dépôt est alors dans son
    état final : ce que la séance vient de construire est déjà là, et la
    séance est encore vivante pour réparer. À l'ouverture, il aurait jugé le
    travail de la veille.

    ⚠️ IL NE BLOQUE JAMAIS LA CLÔTURE, et il ne se tait jamais non plus.
    """
    try:
        return _controle_du_registre().ligne_de_cloture()
    except Exception as e:
        return ("  · ⚠️ le contrôle du registre n'est pas interrogeable : "
                f"{type(e).__name__} — {e}")


# ---------------------------------------------------------------------------
# Ouvrir, plutôt que constater une présence
# ---------------------------------------------------------------------------
# ⚠️ « ABSENT » ET « VIDE » NE SE SOIGNENT PAS PAREIL, et un test de présence
# confond les deux. Le 2026-08-31, soixante pages du vault s'affichaient avec
# leur nom, leur taille et leur date, et leur contenu n'était plus sur la
# machine : iCloud décharge ce que personne n'ouvre depuis un moment. Trois des
# cinq pages de règles du socle étaient dans cet état, et RIEN NE L'A DIT — un
# brief entier et la séance de code qui l'exécutait en ont conclu que deux
# règles communes n'existaient plus. Elles y étaient, dans une page qui ne
# s'ouvrait pas. L'outil a répondu « il n'y en a pas » au lieu de « je n'ai pas
# su lire ».
#
# Un raccourci qui manque se repose. Un contenu qui n'est pas descendu se
# rapatrie dans le Finder. Le dispositif dit lequel des deux, et il s'arrête là
# (règle commune 31) : il ne répare pas, ne télécharge pas, ne retente pas.

EN_PLACE, ABSENT, VIDE, ILLISIBLE = "en place", "absent", "vide", "illisible"


def ouvrir(chemin):
    """(état, contenu) — on OUVRE le fichier, on ne constate pas sa présence.

    Un dossier rend la liste de ce qu'il contient à la place d'un texte : c'est
    le seul sens qu'« ouvrir » ait pour lui, et un dossier qui ne liste rien est
    aussi vide qu'un fichier qui ne rend rien.

    ⚠️ « ILLISIBLE » N'EST PAS UNE QUATRIÈME COQUETTERIE. Un droit refusé, un
    disque qui répond mal : ce n'est ni un raccourci absent ni un contenu
    déchargé, et le dire « absent » enverrait reposer un raccourci qui est là.
    """
    if os.path.isdir(chemin):
        try:
            entrees = [n for n in os.listdir(chemin) if not n.startswith(".")]
        except OSError as e:
            return ILLISIBLE, f"{type(e).__name__} — {e}"
        return (EN_PLACE if entrees else VIDE), entrees
    try:
        with open(chemin, encoding="utf-8") as f:
            texte = f.read()
    except (FileNotFoundError, NotADirectoryError):
        return ABSENT, None
    except OSError as e:
        return ILLISIBLE, f"{type(e).__name__} — {e}"
    return (EN_PLACE if texte.strip() else VIDE), texte


def remede(etat, detail, dossier=False):
    """Ce qui cloche, dit avec le geste qui le répare ; None quand tout va bien."""
    if etat == EN_PLACE:
        return None
    if etat == ABSENT:
        return "ABSENT — jamais posé : LISEZ-MOI.md, geste 2"
    if etat == VIDE:
        rend = "ne liste rien" if dossier else "s'ouvre et ne rend rien"
        return (f"VIDE — il {rend}. Le contenu n'est pas descendu sur cette "
                "machine : le geste est dans le Finder (ouvrir dans le vault "
                "pour le rapatrier), PAS un raccourci à reposer. Lu tel quel, "
                "il se lit comme « ce qui était écrit là n'existe plus »")
    return f"pas lisible, et ce n'est ni absent ni vide : {detail}"


def controle_du_poids(sid=None):
    """Le poids de la page d'état du chantier, et de combien il a bougé.

    ⚠️ IL MESURE, IL NE SEUILLE PLUS — brief du 2026-08-31. Un plafond dit « c'est
    trop » ou ne dit rien ; une page qui grossit de moitié en trois jours mérite
    un regard bien en dessous de son plafond. Le mouvement OUVRE la question, le
    seuil la tranchait. Et les plafonds du vault sont tombés le même jour : ce
    programme avertissait depuis pour une absence devenue normale, donc il criait
    tout le temps, donc plus personne ne l'aurait écouté.

    ⚠️ LE PREMIER SURVEILLANT MACHINE DU VAULT, ET IL N'Y EN AVAIT AUCUN. Le
    2026-08-28, la page d'état de ce chantier pesait 74 062 signes en se
    déclarant courte, et quatre sections qui n'avaient qu'un geste d'entrée en
    faisaient 56 %. Elle a été coupée le jour même, et un geste de sortie a été
    écrit dans la doctrine — **mais ce geste dépend d'une main.** Adam l'a dit
    avant moi : « ça arrête l'hémorragie mais ça ne sauve pas le problème, ça va
    revenir ».

    ⚠️ LE VAULT N'A NI CROCHET NI GESTE QU'UN PROGRAMME VOIT PASSER. Le dépôt en
    a, et il voit le vault par son raccourci : c'est le seul surveillant
    disponible dans tout le système.

    ⚠️ SA LIMITE EST ÉCRITE D'AVANCE ET ELLE N'EST PAS NÉGOCIÉE : il ne se
    déclenche que sur une SÉANCE DE CODE. Une semaine de séances vault seules
    passerait à travers. C'est un filet partiel, et le dire fait partie du
    dispositif — un garde-fou dont on croit qu'il couvre tout est pire qu'un
    garde-fou absent.

    Il MESURE et il DIT. Il ne corrige rien, ne coupe rien, ne bloque rien.

    ⚠️ ET IL ÉCRIT MÊME QUAND TOUT VA BIEN (règle commune 31) : sans ça, « il
    n'a rien trouvé » et « il n'a pas tourné » seraient indiscernables.

    ⚠️ LA MÉMOIRE EST CELLE DES SÉANCES, ET ELLE NE SUIT PAS LES MACHINES. Le
    fichier d'état est ignoré par git, et il ne garde que les trente dernières
    séances : sur une machine neuve, le premier relevé n'a rien à quoi se
    comparer, et il le DIT plutôt que d'annoncer un mouvement de zéro.

    ⚠️ ON COMPTE DES SIGNES, PAS DES OCTETS, et ce n'est pas un détail : la page
    est en français, donc chaque accent pèse deux octets pour un seul signe. Les
    deux compteurs s'écartent d'environ 4 %.
    """
    etat, contenu = ouvrir(ETAT_ACTUEL)
    if etat == ABSENT:
        return ("  · ⚠️ la page d'état du chantier n'est pas atteignable — son "
                "raccourci vers le vault ne résout pas. Son poids n'a pas été "
                "mesuré.")
    if etat == VIDE:
        return ("  · 🔴 la page d'état du chantier s'ouvre et NE REND RIEN. Son "
                "contenu n'est pas descendu sur cette machine — ce n'est pas une "
                "page qu'on aurait vidée, et son poids ne veut rien dire "
                "aujourd'hui. Le geste est dans le Finder.")
    if etat == ILLISIBLE:
        return (f"  · ⚠️ la page d'état du chantier n'est pas lisible : {contenu}. "
                "Son poids n'a pas été mesuré.")

    poids = len(contenu)

    m = lire_memoire()
    avant = None
    for autre, entree in m.items():
        if autre == sid or not isinstance(entree, dict):
            continue
        if not isinstance(entree.get("poids_etat"), int):
            continue
        if avant is None or entree.get("ouvert_a", 0) > avant.get("ouvert_a", 0):
            avant = entree
    if sid:
        m.setdefault(sid, {})["poids_etat"] = poids
        ranger_memoire(m)

    if avant is None:
        return (f"  · la page d'état pèse {poids} signes. Premier relevé sur "
                "cette machine : rien à quoi le comparer — le mouvement se dira "
                "à la prochaine ouverture.")

    ecart = poids - avant["poids_etat"]
    quand = datetime.datetime.fromtimestamp(
        avant.get("ouvert_a", 0)).astimezone().strftime("%Y-%m-%d à %Hh%M")
    if ecart == 0:
        return (f"  · la page d'état pèse {poids} signes — inchangée depuis "
                f"l'ouverture précédente ({quand}).")
    part = round(100 * ecart / avant["poids_etat"])
    sens = "de plus" if ecart > 0 else "de moins"
    return (f"  · la page d'état pèse {poids} signes — {abs(ecart)} {sens} qu'à "
            f"l'ouverture précédente ({quand}), soit {part:+d} %.")


PLAFOND = re.compile(r"(?m)^plafond_signes\s*:\s*(\d+)\s*$")
APPROCHE = 0.90


def controle_des_plafonds():
    """Le poids en SIGNES de chaque page de règles, son plafond, sa marge.

    🔴 IL COMPTE EN PYTHON, EN UTF-8, ET JAMAIS PAR UN OUTIL DU TERMINAL. Sur
    cette machine, la langue du shell n'est pas en UTF-8 : `wc -m` rend
    exactement le même nombre que `wc -c`, donc des OCTETS. Trois fausses
    alertes ont tenu quatre jours pour ce seul motif, et l'une d'elles portait
    une conséquence dure — « aucune règle générale ne peut plus s'écrire ».
    Un accent pèse deux octets, une pastille trois.

    ⚠️ UNE PAGE DE RÈGLES SE RECONNAÎT À SA CLÉ, PAS À UNE LISTE ÉCRITE ICI. Il
    regarde tout `.md` de la racine et tout `.md` d'un dossier de premier
    niveau qui n'est ni caché, ni `node_modules`, ni `docs` ; un fichier dont
    le texte ne porte pas `plafond_signes` n'est pas une page de règles pour
    ce contrôle, et ne se nomme donc plus nulle part.

    ⚠️ IL NE BLOQUE RIEN, NE COUPE RIEN, NE RÉÉCRIT AUCUNE PAGE — et il écrit
    même quand il ne trouve rien (règle commune 31).
    """
    candidats = []
    try:
        racine = sorted(n for n in os.listdir(DEPOT)
                         if n.endswith(".md") and not n.startswith("."))
    except OSError:
        racine = []
    candidats += [os.path.join(DEPOT, n) for n in racine]

    try:
        premiers = sorted(n for n in os.listdir(DEPOT)
                           if not n.startswith(".") and n not in ("node_modules", "docs")
                           and os.path.isdir(os.path.join(DEPOT, n)))
    except OSError:
        premiers = []
    for d in premiers:
        chemin_d = os.path.join(DEPOT, d)
        try:
            fichiers = sorted(n for n in os.listdir(chemin_d)
                               if n.endswith(".md") and not n.startswith("."))
        except OSError:
            continue
        candidats += [os.path.join(chemin_d, n) for n in fichiers]

    dits, renonces, pages = [], [], []
    for chemin in candidats:
        nom = os.path.relpath(chemin, DEPOT)
        e, texte = ouvrir(chemin)
        if e != EN_PLACE:
            renonces.append(f"{nom} est {e}")
            continue
        m = PLAFOND.search(texte)
        if not m:
            continue
        pages.append((nom, len(texte), int(m.group(1))))

    if not pages:
        lignes = ["  · aucune page ne déclare de plafond"]
        if renonces:
            lignes.append("    (aucune conclusion sur : " + " · ".join(renonces) + ")")
        return "\n".join(lignes)

    for nom, signes, plafond in pages:
        if signes >= plafond:
            dits.append(f"  · 🔴 {nom} DÉPASSE : {signes} signes pour un plafond "
                        f"de {plafond}. Un bloc de plus descend derrière une "
                        f"ligne, par objet — jamais une règle coupée en deux")
        elif signes >= plafond * APPROCHE:
            dits.append(f"  · ⚠️ {nom} approche : {signes} signes sur {plafond}, "
                        f"{plafond - signes} de marge")

    # ⚠️ LA COUVERTURE SE DIT DANS LES DEUX BRANCHES, PAS SEULEMENT QUAND IL
    # N'A RIEN À DIRE. Six avertissements et aucun total ne se distinguent pas
    # de six pages sur sept ou de six pages sur dix-sept — trouvé le
    # 2026-09-10, à la relecture large du lot.
    couverture = (f"  · couverture : {len(pages)} page(s) déclarant un plafond, "
                  f"{len(dits)} qui approche(nt) ou dépasse(nt) le sien")

    lignes = list(dits)
    lignes.append(couverture)
    if renonces:
        lignes.append("    (aucune conclusion sur : " + " · ".join(renonces) + ")")
    return "\n".join(lignes)


# ---------------------------------------------------------------------------
# La porte de reprise
# ---------------------------------------------------------------------------

# ⚠️ LES TROIS SECTIONS SE NOMMENT ICI ET DANS CET ORDRE. Le vault les a
# rassemblées le 2026-09-04 sous un même plafond de quinze lignes, précisément
# parce qu'elles répondent toutes les trois à « qu'est-ce qui m'attend ? ». Les
# lire séparément ferait retomber dans le travers que le plafond corrige.
#
# ⚠️ CHAQUE SECTION PORTE LE NOM QU'ELLE DIT, PUIS LES ANCIENS NOMS QU'ELLE
# ACCEPTE ENCORE. Le programme change avant la page : renommer la page d'abord
# ferait disparaître le contenu de la section à l'ouverture suivante, sans rien
# dire d'autre qu'un renoncement. L'ouverture annonce toujours le nom dit — le
# titre porté par la page ne se montre nulle part, et un ancien nom qui sert ne
# se signale pas.
SECTIONS_DE_REPRISE = (
    ("À la reprise, en priorité", ()),
    ("Ce qui attend une décision de l'équipe", ("Ce qui attend une décision d'Adam",)),
    ("Ce qui attend un geste humain", ()),
)

PUCES_A_LA_REPRISE = 15

EMPHASE = re.compile(r"\*{1,2}")


def _sans_ornement(titre):
    """Le texte d'un titre, sans ses dièses ni sa pastille — pour comparer.

    ⚠️ ON NE COMPARE PAS LA CHAÎNE BRUTE. Le 🔴 en tête d'« À la reprise » est
    une marque d'urgence : elle part le jour où plus rien n'y est urgent, et un
    programme qui perdrait la section ce jour-là annoncerait « la porte a changé
    de forme » pour une pastille retirée.
    """
    t = titre.lstrip("#").strip()
    while t and not t[:1].isalpha():
        t = t[1:].lstrip()
    return t.casefold()


def _sections_de_la_porte(contenu):
    """{titre nu: [lignes du corps]} — les titres de niveau 2 de la page."""
    sections, courant = {}, None
    for ligne in contenu.splitlines():
        if ligne.startswith("## "):
            courant = _sans_ornement(ligne)
            sections.setdefault(courant, [])
        elif courant is not None:
            sections[courant].append(ligne)
    return sections


def _corps_lisible(lignes):
    """Ce qui se dit d'une section : ses puces et les phrases qui les cadrent.

    Trois choses sortent, et aucune n'est du contenu : les lignes de citation,
    qui portent les consignes d'écriture de la page et pas ce qui attend
    quelqu'un ; les filets horizontaux ; les lignes vides. Les intertitres en
    gras restent — un intertitre est ce qui rend lisibles les puces qui le
    suivent.

    ⚠️ L'EMPHASE PART, PAS UN MOT. Les astérisques du markdown sont du bruit
    dans un terminal ; les renvois entre crochets restent, parce qu'ils sont
    l'adresse du détail et qu'une adresse retirée est une page qu'on ne
    retrouve plus.
    """
    corps = []
    for l in lignes:
        nu = l.strip()
        if not nu or nu.startswith(">") or set(nu) <= set("-—_ ") and len(nu) > 2:
            continue
        corps.append(EMPHASE.sub("", nu))
    return corps


def porte_de_reprise():
    """La porte de reprise : la première section dite mot pour mot, les deux
    autres comptées.

    ⚠️ ELLE NE RÉSUME PAS, ET C'EST LE POINT. Un programme qui résumerait
    choisirait ce qu'Adam voit ; le plafond de quinze lignes existe justement
    pour que tout dire coûte peu. La discipline est à l'écriture de la page,
    pas à sa lecture.

    ⚠️ DEPUIS LE 2026-09-10, SEULE LA PREMIÈRE SECTION SE RÉCITE — « à la
    reprise, en priorité ». Les deux autres ne disent plus que LEUR COMPTE,
    avec l'adresse où lire le détail : la page d'état du chantier. Ce n'est
    pas un résumé — un résumé choisirait ce qu'Adam voit, un compte ne choisit
    rien, il dit combien et où. Ce que ça change pour lui : l'ouverture tient
    à l'écran sans défiler.

    ⚠️ ELLE COMPTE ET NE COUPE JAMAIS. Au-delà du plafond elle imprime tout et
    le dit. Couper une section dont le seul rôle est « n'oublie pas ça » ferait
    disparaître en silence exactement ce qu'elle sert à montrer.

    ⚠️ MÊME DOCTRINE QUE LES TROIS CONTRÔLES D'ÉCART : elle dit, elle ne
    corrige rien, elle ne bloque jamais, elle écrit même quand elle ne trouve
    rien (règle commune 31), et elle nomme à voix haute les sections sur
    lesquelles elle renonce — sans empêcher les autres de sortir.

    Elle existe parce que la règle posée au vault le 2026-09-04 n'avait pas
    d'instrument : la porte n'était lue par aucune séance de code, et le soir
    même, à l'ouverture suivante, le programme a annoncé un écart de colonne et
    deux lignes de registre en taisant les quatre priorités et les dix points
    qui attendaient un mot d'Adam. Adam l'a vu, pas le programme.
    """
    etat, contenu = ouvrir(ETAT_ACTUEL)
    if etat == ABSENT:
        return ("  · ⚠️ la porte de reprise n'est pas atteignable — le raccourci "
                "vers la page d'état du chantier ne résout pas. Ce qui t'attend "
                "n'a pas été lu.")
    if etat == VIDE:
        return ("  · 🔴 la porte de reprise s'ouvre et NE REND RIEN. Son contenu "
                "n'est pas descendu sur cette machine — ce n'est pas une page "
                "qu'on aurait vidée. Le geste est dans le Finder.")
    if etat == ILLISIBLE:
        return (f"  · ⚠️ la porte de reprise n'est pas lisible : {contenu}. Ce "
                "qui t'attend n'a pas été lu.")

    sections = _sections_de_la_porte(contenu)
    lignes, puces, renonces, vides = [], 0, [], 0

    for rang, (titre, anciens) in enumerate(SECTIONS_DE_REPRISE):
        # ⚠️ C'EST LE PREMIER NOM QUI PORTE QUELQUE CHOSE QUI L'EMPORTE, PAS LE
        # PREMIER QUI EXISTE. Une page où le nouveau titre aurait été posé vide
        # au-dessus de l'ancien resté plein perdrait tout son contenu en
        # silence, et la section serait comptée vide — la seule façon connue de
        # faire disparaître ce que cette porte existe pour montrer.
        trouves = [c for c in (sections.get(_sans_ornement(n))
                               for n in (titre, *anciens)) if c is not None]
        if not trouves:
            renonces.append(f"« {titre} » — introuvable, la porte a changé de forme")
            continue
        dites = next((d for d in map(_corps_lisible, trouves) if d), [])
        if not dites:
            vides += 1
            continue

        # ⚠️ SEULE LA PREMIÈRE SE RÉCITE, DEPUIS LE 2026-09-10. Les deux autres
        # ne disent plus que LEUR COMPTE. Ce n'est pas un résumé — un résumé
        # choisirait ce qu'Adam voit : c'est un chiffre et l'adresse où le lire.
        # Ce que ça change pour lui : l'ouverture tient à l'écran sans défiler.
        if rang == 0:
            lignes.append(f"  ▸ {titre}")
            for d in dites:
                puces += 1 if d.startswith(("- ", "* ")) else 0
                lignes.append("    " + (d[2:] if d.startswith(("- ", "* ")) else d))
        else:
            combien = sum(1 for d in dites if d.startswith(("- ", "* ")))
            puces += combien
            lignes.append(f"  ▸ {titre} — {combien} point(s), dans la page "
                          f"d'état du chantier")

    if not lignes and not renonces:
        return (f"  · les {len(SECTIONS_DE_REPRISE)} sections de la porte de "
                "reprise sont vides : rien n'attend à la reprise.")
    if vides:
        lignes.append(f"    ({vides} des {len(SECTIONS_DE_REPRISE)} sections "
                      "sont vides)")
    if puces > PUCES_A_LA_REPRISE:
        lignes.append(f"  · ⚠️ {puces} puces pour un plafond de "
                      f"{PUCES_A_LA_REPRISE} : la porte déborde, et ce qui "
                      "déborde se replie dans les sujets garés ou une page de "
                      "séance. Rien n'a été coupé ici.")
    if renonces:
        lignes.append("    (aucune conclusion sur : " + " · ".join(renonces) + ")")
    return "\n".join(lignes)


def pieces_a_poser():
    """(nom, ce qui cloche ou None) pour les quatre pièces qui ne signalent
    jamais leur absence : les trois raccourcis à poser dans un dépôt né du
    moule, et la valeur du chantier à régler dans `reglages.py`. Un dépôt qui
    en manque une tourne quand même, replié et silencieux — c'est justement
    ce qui les rend dangereuses : rien d'autre ne les réclame.

    ⚠️ UN RACCOURCI QUI POINTE DANS LE VIDE N'EST PAS UN RACCOURCI ABSENT. La
    cible a pu être renommée dans le vault : le lien est là, `ouvrir()` le
    dirait pourtant « absent » comme s'il n'existait pas du tout. Le distinguer
    d'abord évite d'envoyer reposer un raccourci qui est déjà posé.
    """
    pieces = []
    for nom, chemin in (("le raccourci vers le brief", BRIEF),
                        ("le raccourci vers les règles communes", REGLES_COMMUNES),
                        ("le raccourci vers le chantier", WIKI)):
        # ⚠️ La page visée peut simplement ne pas exister encore (un chantier
        # sans brief) : le remède dit les deux gestes possibles.
        if os.path.islink(chemin) and not os.path.exists(chemin):
            pieces.append((nom, "ABSENT — il pointe vers une page qui n'existe "
                           "pas : la créer dans le vault, ou reposer le lien "
                           "vers la bonne page"))
            continue
        etat, detail = ouvrir(chemin)
        mal = remede(etat, detail, os.path.isdir(chemin))
        # ⚠️ UN RACCOURCI QUI RÉSOUT PEUT VISER UN AUTRE CHANTIER que la
        # valeur réglée : les lignes d'index citeraient un chantier et
        # s'écriraient dans un autre.
        attendu = reglages.chemin_du_chantier()
        if mal is None and chemin == WIKI and attendu:
            reel = os.path.realpath(chemin)
            if not reel.rstrip(os.sep).endswith(os.sep + attendu):
                mal = (f"il pointe vers un autre chantier que la valeur réglée "
                       f"({reel}, attendu …/{attendu}) — reposer l'un ou "
                       f"l'autre")
        pieces.append((nom, mal))

    pieces.append(("la valeur du chantier", None if reglages.chemin_du_chantier()
                   else reglages.VALEUR_ABSENTE))
    return pieces


def dispositifs():
    """Un couple (nom, ce qui cloche) par dispositif ; None quand tout va bien.

    Les trois raccourcis et la valeur du chantier n'y sont plus : ce sont les
    pièces de `pieces_a_poser()`, dites en tête de l'ouverture — les dire ici
    aussi les dirait deux fois.
    """
    etats = []

    branche, veille, panne = etat_des_verrous()
    if panne:
        etats.append(("le relevé des verrous", f"pas interrogeable : {panne}"))
    else:
        etats.append(("le relevé des verrous", None if branche else
                      "pas branché sur git — plus personne ne nomme les déposeurs "
                      "de verrous. Une commande suffit : "
                      f"python3 {os.path.relpath(os.path.join(ICI, 'verrou-git.py'), DEPOT)} arme"))
        etats.append(("le veilleur des verrous", None if veille else
                      "pas en marche sur cette machine — le ménage retombe sur "
                      "l'ouverture d'une séance et sur les écritures de git"))

    commandes = commandes_des_crochets()
    etats.append(("la trace de fin de séance", None if "journal-de-seance" in commandes else
                  "plus déclenchée par le dépôt — une séance se fermera sans laisser de trace"))
    etats.append(("les trois étapes", None if "etapes-de-seance" in commandes else
                  "à moitié débranchées dans le fichier de réglages"))
    etats.append(("les lignes d'index", etat_des_index()))

    return etats


# ---------------------------------------------------------------------------
# Le brief
# ---------------------------------------------------------------------------
# Le brief est un raccourci permanent : il y en a TOUJOURS un, et sa présence
# n'apprend donc rien. Son âge non plus — le lire revenait à demander à Adam de
# juger, chaque matin, si le brief affiché était le sien ou celui de la veille.
# Toute règle qui suppose que quelqu'un remarque quelque chose n'est jamais
# appliquée. Seule une ligne écrite DANS le brief tranche sans rien interpréter.

# ⚠️ PLUSIEURS FORMULATIONS POUR LA MÊME LIGNE, et c'est la leçon du
# 2026-08-18 : le vault écrivait « pas encore exécuté » là où ce dispositif
# n'acceptait que « jamais exécuté ». Un mot d'écart, et un brief tout neuf se
# lisait « aucune ligne d'exécution » — donc ni frais ni fait, et la commande
# qui le marque à la clôture refusait de le faire.
#
# Le dispositif ne renonce pas pour une nuance de rédaction : il reconnaît ce
# que le vault a écrit dans les deux formes, et se contente d'en trouver une.
# La liste s'allonge si une troisième apparaît — c'est moins cher qu'une
# clôture bloquée un vendredi soir.
BRIEF_A_FAIRE = ("⬜ jamais exécuté", "⬜ pas encore exécuté",
                 "⏳ En attente d'exécution", "EXÉCUTÉ LE ……")

# ⚠️ ET LA RECONNAISSANCE NE S'ARRÊTE PAS À LA PONCTUATION, leçon du soir du
# même jour : le brief suivant écrivait « **Pas encore exécuté.** » — sans la
# case, avec une majuscule. Le dispositif renonçait donc une seconde fois sur
# un détail de rédaction, et la clôture repartait bloquée.
#
# Ce qui est reconnu est la PHRASE ; la case et la casse ne comptent pas. Ce
# qui est remplacé est exactement ce qui a été trouvé, jamais la forme qu'on
# aurait préférée lire — le gras et la ponctuation autour restent en place.
#
# ⚠️ TROISIÈME FORMULATION, LE 2026-08-24 : « en attente d'exécution ». Le brief
# du jour l'écrivait, le dispositif n'y voyait aucune ligne, et l'ouverture
# annonçait qu'elle ne savait pas dire si le brief était frais — sur un brief
# qui n'avait jamais été touché. C'est la troisième fois que la même chose
# arrive, et la leçon n'est plus « rallonger la liste » : ce qui est reconnu
# est UNE ATTENTE, quelle que soit la façon de la dire.
#
# ⚠️ QUATRIÈME FORMULATION, LE 2026-08-25 : « BRIEF FRAIS ». Et celle-ci ne dit
# plus l'attente par le mot « exécution » du tout — elle la dit par la
# FRAÎCHEUR, ce qui est la même chose vue de l'autre bout : le brief lui-même
# écrit « sans cette ligne, il attend ». Le motif l'accepte donc, et il accepte
# aussi la coche verte et le gras qui la précèdent, sans quoi la ligne marquée
# porterait deux coches.
#
# La leçon est celle qui était déjà écrite, et elle se confirme une fois de
# plus : ce qui est reconnu est UNE ATTENTE, quelle que soit la façon de la
# dire. Ce dispositif reconnaît maintenant quatre façons ; il en reconnaîtra
# une cinquième le jour où le vault en inventera une, et c'est moins cher que
# de demander au vault de se souvenir d'une formule.
# ⚠️ CINQUIÈME FORMULATION, LE 2026-08-26 : LA MÊME PHRASE SANS SES ACCENTS.
# Le brief du jour écrivait « ⏳ *en attente d'execution* » — la formulation que
# ce dispositif reconnaissait déjà, mais dépouillée de ses accents et enveloppée
# d'italiques. Il a renoncé une quatrième fois, et la clôture est repartie
# bloquée.
#
# La leçon écrite trois fois au-dessus était la bonne et n'avait jamais été
# APPLIQUÉE : on rallongeait la liste des phrases au lieu de cesser de lire la
# lettre. Ce dispositif ne compare donc plus des chaînes : il APLATIT le texte —
# accents retirés, casse ignorée — et cherche l'attente là-dedans. Un accent
# tombé, un italique, une majuscule ne peuvent plus le faire renoncer.
#
# ⚠️ L'APLATISSEMENT GARDE LA LONGUEUR, ET C'EST CE QUI LE REND SÛR. Chaque
# lettre accentuée est remplacée par une lettre, jamais par deux : les positions
# du texte aplati sont donc exactement celles du texte d'origine, et ce qu'on
# remplace est bien la formulation trouvée telle qu'elle est écrite — jamais
# celle qu'on aurait préféré lire.
# ⚠️ ET L'APOSTROPHE COMPTE COMME UN ACCENT. Le clavier du Mac produit « ’ »
# là où ce motif attendait « ' » : « en attente d’exécution » — la formulation
# reconnue depuis le 2026-08-24 — échouait donc sur un caractère invisible à
# l'œil. Trouvé en éprouvant le motif le 2026-08-28, avant qu'il ne renonce.
# L'apostroph e courbe se rabat sur la droite, une lettre pour une lettre : la
# longueur est gardée, donc les positions aussi.
_SANS_ACCENT = str.maketrans(
    "àâäéèêëîïôöùûüçÀÂÄÉÈÊËÎÏÔÖÙÛÜÇ’ʼ‘",
    "aaaeeeeiioouuucAAAEEEEIIOOUUUC'''",
)


def aplatir(texte):
    """Le même texte, sans ses accents et de même longueur."""
    return texte.translate(_SANS_ACCENT)


# ⚠️ LE MARQUEUR D'ATTENTE EST AVALÉ AVEC LA PHRASE, pas laissé devant elle. Une
# ligne marquée qui garderait son sablier porterait deux états contradictoires,
# et c'est exactement le défaut que la coche verte avait déjà causé.
# ⚠️ SIXIÈME FORMULATION, LE 2026-08-26 AU SOIR : « CE BRIEF EST FRAIS ». Trois
# mots de la formule reconnue, dans l'ordre, séparés par un seul verbe — et le
# dispositif a renoncé une cinquième fois, sur un brief qu'il venait lui-même de
# déclarer sans ligne d'exécution à l'ouverture de la séance.
#
# La leçon écrite quatre fois au-dessus était encore lue à moitié : on avait
# cessé de comparer des chaînes, on continuait d'exiger des mots ACCOLÉS. Ce qui
# est reconnu est maintenant l'ATTENTE et non sa ponctuation NI son ordre exact :
# les deux mots qui la portent peuvent être séparés par ce que la rédaction du
# jour y met. Deux mots au plus, pour ne pas avaler un paragraphe entier.
#
# ⚠️ ET CE RENONCEMENT-LÀ NE SE VOYAIT QU'À LA CLÔTURE. À l'ouverture il se
# disait « impossible de dire s'il est frais ou déjà fait », ce qui se lit comme
# un défaut du VAULT — le brief aurait oublié sa ligne. C'était le dispositif.
# ⚠️ SEPTIÈME FORMULATION, LE 2026-08-28, ET ELLE N'EST PLUS UNE PHRASE DU TOUT.
# Le brief du jour n'écrivait aucune attente : il écrivait un GABARIT À REMPLIR —
# « EXÉCUTÉ LE …… — lots faits : …… ». Le dispositif a renoncé une sixième fois,
# et son renoncement s'est vu deux fois : à l'ouverture, sous la forme « le brief
# ne porte aucune ligne d'exécution », et à la clôture, en refusant de le marquer.
#
# La leçon qui manquait, et elle est nouvelle : UNE LIGNE D'EXÉCUTION DONT LES
# BLANCS NE SONT PAS REMPLIS EST UNE ATTENTE. Elle le dit par ses trous, pas par
# ses mots — et c'est même la façon la plus claire de le dire, puisque le blanc
# est exactement ce que la séance viendra remplacer.
#
# ⚠️ CE QUI REND CETTE RECONNAISSANCE SÛRE : le blanc est EXIGÉ. « exécuté le
# 2026-08-28 » ne ressemble à rien de tout ça — une ligne remplie ne peut donc
# pas se relire comme une attente, et un brief fait ne peut pas se resservir.
# ⚠️ HUITIÈME FORMULATION, LE 2026-08-28 AU SOIR : « NON EXÉCUTÉ ». La plus
# simple de toutes, et la seule que ce motif n'acceptait pas — il exigeait
# « jamais » ou « pas encore » là où le brief du jour écrivait « non ». Septième
# renoncement, et il se serait vu ce soir même en refusant de marquer le brief.
#
# La leçon reste celle qui est écrite six fois au-dessus, et elle vaut aussi
# pour la NÉGATION : ce qui est reconnu est une attente, quel que soit le mot
# qui la nie.
# ⚠️ DIXIÈME RENONCEMENT, LE 2026-09-10, À LA RELECTURE LARGE DU LOT : « ce
# brief attend » — le champ d'exécution du brief du jour lui-même. La leçon
# n'est TOUJOURS PAS une onzième formulation à ajouter à la liste : c'est le
# verbe ATTENDRE, tout seul, qui n'était reconnu que soudé à « en attente d'
# exécution ». Ce que ce dispositif reconnaît est une attente, quelle que soit
# la façon de la dire — et « il attend » EST cette façon-là, aussi bien que
# « en attente ».
BRIEF_A_FAIRE_MOTIF = re.compile(
    r"(?:[⬜✅⏳]\s*\**\s*)?"
    r"(?:(?:jamais|pas encore|non)\W+(?:\w+\W+){0,2}?execute"
    r"|en attente d[e']\s*execution"
    r"|executes?\W+le\s*(?:…+|\.{3,}|_{2,}|-{3,})"
    r"|briefs?\W+(?:\w+\W+){0,2}?frais"
    r"|\battend(?:s|ez|ent)?\b)"
    r"\.?\**",
    re.IGNORECASE,
)
BRIEF_FAIT = "✅ exécuté"             # ce que la séance qui l'exécute met à la place


# ⚠️ NEUVIÈME RENONCEMENT, LE 2026-08-31, ET IL VA DANS L'AUTRE SENS. Les huit
# précédents disaient tous « je n'ai pas reconnu l'attente ». Celui-ci a reconnu
# une attente là où il n'y en avait pas : le brief du matin, déjà exécuté depuis
# la veille, s'est annoncé frais à l'ouverture parce qu'un point AJOUTÉ APRÈS
# COUP par le vault contenait les mots « frais ou déjà exécuté ». Le motif les a
# attrapés, et il n'a jamais regardé la ligne d'exécution, pourtant en tête et
# remplie.
#
# ⚠️ CE SENS-LÀ COÛTE PLUS CHER QUE LES HUIT AUTRES : un brief fait est resservi,
# donc le travail se referait. Les renoncements précédents bloquaient une
# clôture — bruyant, et réparé le soir même.
#
# LA LEÇON EST NOUVELLE, ET ELLE NE PORTE PLUS SUR LE MOTIF. Huit élargissements
# ont fini par rendre la reconnaissance juste, et elle le reste telle quelle. Ce
# qui change, c'est L'ENDROIT OÙ ON CHERCHE : la ligne d'exécution est le seul
# endroit du document dont la forme est imposée ; tout le reste est de la prose
# libre, où n'importe quelle phrase peut ressembler à n'importe quoi. Chercher un
# sens dans la prose avant de lire un champ dédié, c'est faire dépendre un
# contrôle de ce qu'un rédacteur aura eu la bonne idée de ne pas écrire.
#
# ⚠️ ET LE MÊME DÉFAUT VIVAIT DANS L'ÉCRITURE, sans avoir jamais été vu : le
# marquage remplaçait la PREMIÈRE occurrence trouvée dans tout le document.
# Lire le champ sans corriger l'écriture aurait estampé « exécuté le … » au
# milieu d'un paragraphe. Les deux se corrigent ensemble, par la position.
ENTETE_LIGNE_D_EXECUTION = re.compile(r"LIGNE D'EXECUTION", re.IGNORECASE)

# Le champ tient en quelques lignes sous son en-tête et s'arrête au premier
# blanc, au premier trait, au premier titre : au-delà, c'est de la prose.
ZONE_LIGNES_MAX = 4


def zone_d_execution(contenu):
    """(début, fin) du champ d'exécution dans le texte, ou None s'il manque.

    Le champ, c'est ce qui SUIT l'en-tête « LIGNE D'EXÉCUTION » — jamais
    l'en-tête lui-même, qui porte une consigne de rédaction (« à remplir par la
    séance de code qui l'exécute ») et reste en place une fois le brief fait.
    """
    plat = aplatir(contenu)
    entete = ENTETE_LIGNE_D_EXECUTION.search(plat)
    if not entete:
        return None
    saut = contenu.find("\n", entete.end())
    if saut < 0:
        return None
    debut = fin = saut + 1
    for _ in range(ZONE_LIGNES_MAX):
        prochain = contenu.find("\n", fin)
        ligne = contenu[fin:] if prochain < 0 else contenu[fin:prochain]
        nu = ligne.lstrip("> ").strip()
        if not nu or nu.startswith("---") or nu.startswith("#"):
            break
        fin = len(contenu) if prochain < 0 else prochain + 1
        if prochain < 0:
            break
    return (debut, fin) if fin > debut else None


def lire_un_morceau(contenu, debut, fin):
    """(état, détail, position) pour la tranche donnée, ou None si elle ne dit rien.

    ⚠️ LA LIGNE REMPLIE SE CHERCHE EN PREMIER, et c'est tout l'objet du
    2026-08-31 : un document qui parle de lui-même porte les deux formulations,
    et celle qui décrit l'état du jour est celle qui est écrite au propre.
    """
    morceau = contenu[debut:fin]
    # La recherche se fait sur le texte aplati, la découpe sur l'original : les
    # deux ont la même longueur, donc les positions sont les mêmes.
    plat = aplatir(morceau)
    ou = plat.find(aplatir(BRIEF_FAIT))
    if ou >= 0:
        bout = morceau.find("\n", ou)
        ligne = morceau[ou:] if bout < 0 else morceau[ou:bout]
        return "fait", ligne.rstrip("` ").strip(), None
    trouve = BRIEF_A_FAIRE_MOTIF.search(plat)
    if trouve:
        return ("a-faire", morceau[trouve.start():trouve.end()],
                debut + trouve.start())
    return None


def lire_le_brief():
    """(état, détail, position) — « a-faire », « fait », « sans-ligne », « absent »…

    Pour « a-faire », le détail est la formulation effectivement trouvée et la
    position dit où : c'est elle, et à cet endroit-là, que le marquage
    remplacera — jamais la forme qu'on aurait préférée lire, jamais ailleurs.

    ⚠️ « VIDE » EXISTE PARCE QU'IL SE DÉGUISAIT EN « SANS-LIGNE ». Un brief dont
    le contenu n'est pas descendu sur la machine ne porte évidemment aucune ligne
    d'exécution — et l'ouverture annonçait alors un défaut de rédaction du vault
    (« le vault en a peut-être changé la forme ») là où le vault n'avait rien
    fait. Le remède n'est pas le même : l'un se réécrit, l'autre se rapatrie.
    """
    etat, contenu = ouvrir(BRIEF)
    if etat == ABSENT:
        return "absent", None, None
    if etat == VIDE:
        return "vide", None, None
    if etat == ILLISIBLE:
        return "illisible", contenu, None
    zone = zone_d_execution(contenu)
    if zone:
        dit = lire_un_morceau(contenu, *zone)
        if dit:
            return dit
        # Le champ est là et ne dit ni l'un ni l'autre. Ça se nomme, et ça ne se
        # devine surtout pas ailleurs dans la page : aller chercher dans la
        # prose serait revenir exactement au défaut qu'on corrige.
        texte = " ".join(contenu[zone[0]:zone[1]].split())[:120]
        return "sans-ligne", f"le champ d'exécution dit « {texte} »", None
    # Pas d'en-tête du tout : la prose reste la seule chance qu'un brief d'avant
    # cette forme soit jugé. Elle se DIT à chaque fois, parce que c'est elle qui
    # a produit le neuvième renoncement.
    dit = lire_un_morceau(contenu, 0, len(contenu))
    if dit:
        etat_dit, detail, position = dit
        return etat_dit, f"{detail} — lu dans la prose, faute de champ", position
    return "sans-ligne", "aucun champ d'exécution, et rien dans la prose", None


# ── LES PLANS QUI ATTENDENT ─────────────────────────────────────────────────
#
# ⚠️ CE N'EST PAS UN CONTRÔLE D'ÉCART, ET ÇA NE SE RANGE PAS AVEC EUX. Un plan
# à moitié exécuté n'est ni faux ni en retard : il attend d'être repris. Il se
# dit à côté du brief, qui pose exactement la même question — qu'est-ce qui
# attend quelqu'un ? — et pas dans la section des écarts, qui dit ce qui cloche.
#
# POURQUOI IL FALLAIT LE CONSTRUIRE : à l'époque où une séance ne faisait qu'un
# palier, elle se fermait aussitôt après avoir sauvé un plan. Le plan reste
# donc SEUL dans le dépôt, sans personne pour se souvenir de lui, et rien
# n'alimentait d'index à sa naissance — la cause exacte, déjà payée quatre
# fois, qui fait qu'un catalogue ignore soixante-trois pages de séance.
#
# CE QU'IL COMPTE, ET RIEN D'AUTRE : les titres de tâche d'un plan, et les
# lignes de pied des enregistrements qui les désignent. Les cases restent dans
# les plans — elles guident l'exécution — mais PLUS RIEN NE LES LIT.
# ⚠️ ET QUAND AUCUN ENREGISTREMENT NE PORTE DE TÂCHE D'UN PLAN, LE COMPTE
# RENONCE AU LIEU D'AFFIRMER ZÉRO : « je ne sais pas » et « rien n'est fait »
# ne doivent pas se ressembler.
#
# ⚠️ UN PLAN TERMINÉ NE S'ANNONCE PLUS. C'est le fond de la règle : un index qui
# redit chaque jour ce qui est fini devient un index qu'on cesse de lire. Mais
# LE CONTRÔLE, LUI, ÉCRIT TOUJOURS SA LIGNE, avec son compte et son motif
# (règle commune 31) — sans quoi « aucun plan n'attend » et « pas tourné » se
# ressemblent. Et il NOMME les plans sur lesquels il renonce à conclure.

# ⚠️ LE NUMÉRO FAIT PARTIE DU TITRE, ET C'EST NEUF. Tant qu'on comptait des
# cases, un titre de tâche n'avait qu'à être reconnaissable ; maintenant qu'un
# enregistrement le désigne par son numéro, un titre sans numéro n'est plus
# désignable — le renoncement le dit au lieu de compter une tâche fantôme.
TITRE_DE_TACHE = re.compile(r"^#{2,3}\s+T[âa]che\s+(\d+)\b")

# Le même titre, sans exiger son numéro. Il sert à voir ce que TITRE_DE_TACHE
# LAISSE TOMBER : un plan qui mêle des titres numérotés et des titres qui ne le
# sont pas perdait les seconds en silence, et sa liste de tâches attendues
# rétrécissait — de quoi le faire basculer à « plan exécuté » alors qu'une
# tâche n'a jamais été faite.
AMORCE_DE_TACHE = re.compile(r"^#{2,3}\s+T[âa]che\b")

# La ligne de pied d'un enregistrement : « Tâche : 7 — 2026-09-10-un-plan ».
# Le tiret accepte les trois formes (cadratin, demi-cadratin, trait d'union) :
# ce qui est écrit à la main finit toujours par l'être des trois façons.
LIGNE_DE_PIED = re.compile(
    r"(?im)^\s*T[âa]che\s*:\s*(\d+)\s*[—–-]\s*(\S[^\n]*?)\s*$")


def taches_enregistrees():
    """{nom du plan sans extension: {numéros de tâche}} — lu dans les enregistrements.

    ⚠️ IL REND None QUAND GIT NE RÉPOND PAS, et jamais un dictionnaire vide :
    « aucune ligne de pied nulle part » et « je n'ai pas pu lire les
    enregistrements » ne doivent pas se ressembler (règle commune 31). Tout ce
    qui appelle cette fonction doit distinguer les deux.

    🔴 IL LIT TOUS LES ENREGISTREMENTS, ET C'EST VOULU. Un plafond aurait fait
    disparaître, un beau matin, l'avancement d'un plan exécuté trois semaines
    plus tôt — sans que rien ne l'annonce, puisque le compte se serait mis à
    renoncer proprement. Le dépôt en porte 367 le 2026-09-10 ; la lecture tient
    en une fraction de seconde.
    """
    sortie, code = git("log", "--format=%B")
    if code != 0:
        return None
    trouve = {}
    for m in LIGNE_DE_PIED.finditer(sortie):
        trouve.setdefault(m.group(2).strip(), set()).add(int(m.group(1)))
    return trouve


# Une séance d'exécution s'arrête à six tâches (pièce 2 du lot du
# 2026-09-21) : au-delà, la clôture le dit, elle ne bloque rien de plus.
COUPE_EN_TACHES = 6


def couples_de_la_seance(seance):
    """Les couples (plan, numéro) distincts enregistrés depuis l'ouverture de
    CETTE séance — None si l'instant d'ouverture manque ou si git ne répond pas.

    Lue par `taches_de_la_seance` (la coupe à six) et par `mot_de_fin` (les
    plans que la séance a touchés) : une seule lecture des lignes de pied de
    la séance, jamais deux qui finiraient par diverger.

    ⚠️ ELLE NE REGARDE QUE CETTE SÉANCE, PAS TOUT L'HISTORIQUE COMME
    `taches_enregistrees()` : la question ici est « qu'a enregistré cette
    séance-ci », pas l'avancement d'un plan. Une séance ouverte
    avant ce lot n'a pas `ouvert_a` en mémoire — elle renonce, et ce n'est
    jamais « 0 tâche » (règle commune 31).
    """
    ouvert_a = seance.get("ouvert_a")
    if not ouvert_a:
        return None
    depuis = datetime.datetime.fromtimestamp(ouvert_a).astimezone().isoformat()
    sortie, code = git("log", f"--since={depuis}", "--format=%B%x00")
    if code != 0:
        return None
    vues = set()
    for bloc in sortie.split("\x00"):
        for m in LIGNE_DE_PIED.finditer(bloc):
            vues.add((m.group(2).strip(), int(m.group(1))))
    return vues


def taches_de_la_seance(seance):
    """Nombre de tâches (plan, numéro) distinctes enregistrées dans CETTE
    séance — None si `couples_de_la_seance` renonce, 0 si rien n'est tracé."""
    vues = couples_de_la_seance(seance)
    return None if vues is None else len(vues)


def _taches_du_plan(contenu):
    """(numéros des tâches, None) ou (None, motif du renoncement).

    ⚠️ ELLE NE LIT PLUS LES CASES. Les cases restent dans le plan — c'est la
    feuille de route des sous-agents pendant l'exécution, et elle sert — mais
    plus rien ne les lit : elles étaient écrites par la séance qui se jugeait
    elle-même, à la même minute. Ce que cette fonction rend maintenant est la
    LISTE DE CE QU'IL Y A À FAIRE, et c'est ailleurs qu'on regarde ce qui a
    été fait.

    🔴 UN SEUL TITRE NON NUMÉROTABLE SUFFIT À FAIRE RENONCER, et le motif dit
    lequel des deux cas s'est produit. En laisser tomber un rétrécirait la liste
    des tâches attendues sans rien dire : le plan basculerait à « plan exécuté »
    alors qu'une tâche n'a jamais été faite. Quand le compte ne peut pas
    conclure, il le dit et il s'efface.
    """
    numeros, sans_numero = [], 0
    for ligne in contenu.splitlines():
        if not AMORCE_DE_TACHE.match(ligne):
            continue
        m = TITRE_DE_TACHE.match(ligne)
        if m:
            numeros.append(int(m.group(1)))
        else:
            sans_numero += 1
    if sans_numero and numeros:
        return None, (f"{sans_numero} titre(s) de tâche sans numéro, "
                      f"mêlé(s) à {len(numeros)} numéroté(s)")
    if not numeros:
        return None, "aucun titre de tâche numéroté"
    return numeros, None


# ---------------------------------------------------------------------------
# Où en est chaque sujet — les cinq états d'une brique
# ---------------------------------------------------------------------------
# Un palier est un moment de travail qui se termine par un objet écrit qu'une
# séance suivante peut lire à froid. C'est le critère, et pas la durée : si rien
# d'écrit n'en sort, ce n'était pas un palier.
#
# 🔴 CHAQUE PALIER A UNE SOURCE, JAMAIS DEUX. C'est toute la garde de ce bloc.
# Un état qui s'écrit à un endroit ET se déduit d'un autre finit par se
# contredire, et rien ne corrige — c'est le défaut que la règle commune 29
# interdit pour le brief, et il vaut ici mot pour mot.
#
#   cadrage écrit    le fichier de cadrage existe          — COMPTÉ
#   planche validée  personne ne peut le déduire           — DÉCLARÉ
#   plan sauvé       un plan cite ce cadrage               — COMPTÉ
#   plan exécuté     un enregistrement porte la tâche      — COMPTÉ
#   revue rendue     personne ne peut le déduire           — DÉCLARÉ
#
# 🔴 QUAND LE COMPTE CONCLUT, IL GAGNE — ET IL NOMME LA DÉCLARATION QU'IL
# ÉCARTE. Cette règle a été amendée, et ce que l'ancienne règle protégeait se
# nomme avant d'être remplacé (règle commune 36) : elle disait « le code n'a
# pas forcément raison contre la déclaration — une case oubliée existe autant
# qu'une ligne écrite à tort », et c'était juste. Ce qui a changé n'est pas
# l'arbitrage, c'est la NATURE DE L'UNE DES DEUX SOURCES : une case oubliée
# était une omission crédible d'un geste manuel de fin de séance ; une ligne de
# pied absente sur les enregistrements d'une exécution ne l'est pas de la
# même façon. La protection ne disparaît pas — ELLE S'EST DÉPLACÉE DANS LE
# RENONCEMENT : le seul cas où le compte pourrait avoir tort contre la
# déclaration est celui où il ne voit rien, et là il ne tranche pas, il
# s'efface. Il ne gagne que lorsqu'il a vu quelque chose.
#
# ⚠️ ET RIEN NE RELIE UN CADRAGE À SON PLAN PAR LE NOM : un plan peut porter un
# tout autre nom que son cadrage. Ce qui les relie est que LE PLAN CITE SON
# CADRAGE en toutes lettres. Un plan qui ne cite aucun cadrage n'est pas perdu
# pour autant : il devient un sujet à lui seul, et le dit.

SPECS = os.path.join(DEPOT, "docs", "superpowers", "specs")

MARQUEUR_A_CADRER = "[À CADRER]"

BLOC_DE_CODE = re.compile(r"```.*?```", re.DOTALL)
ACCENT_GRAVE = re.compile(r"`[^`\n]*`")


def _marqueur_present(texte):
    """Test brut, sans nettoyage : le marqueur d'attente, en casse et accents
    aplatis. La seule brique de comparaison — `en_clair` l'applique ligne par
    ligne pour garder une citation qui le porte encore, et
    `marqueur_a_cadrer_present` l'applique au texte déjà nettoyé. Jamais
    l'inverse : `en_clair` ne peut pas s'appeler elle-même."""
    return aplatir(MARQUEUR_A_CADRER).lower() in aplatir(texte).lower()


def en_clair(texte):
    """Le texte sans ce qui PARLE d'une chose sans l'être.

    🔴 UNE PHRASE QUI PARLE PROPREMENT D'UNE CHOSE FINIT TOUJOURS PAR ÊTRE PRISE
    POUR CETTE CHOSE. Le cadrage du 2026-09-10 nomme le marqueur « à cadrer »
    trois fois — pour décrire cette porte-ci —, toujours entre accents graves :
    lu naïvement, le contrôle refuserait le cadrage qui le commande. C'est le
    même piège que l'ancre inversée du registre, qui doit ignorer les
    commentaires pour ne pas crier quand on documente ce qu'elle surveille.

    Trois choses sortent, et rien d'autre : les blocs de code, les fragments
    entre accents graves, et les lignes de citation — celles qui portent les
    consignes d'écriture d'une page, jamais son contenu.

    ⚠️ SAUF LE MARQUEUR LUI-MÊME, DANS UNE CITATION. Le cadrage du lot des
    reliquats porte son en-tête et trois réponses d'Adam en citations : une
    ligne comme « > ⚠️ [À CADRER] la date » partait entière avec les consignes
    d'écriture qu'elle n'était pas, et le marqueur devenait invisible aux deux
    portes qui le lisent. Trouvé le 2026-09-10, à la relecture large du lot.
    Une citation qui NE porte PAS le marqueur continue de partir : seule celle
    qui le porte reste.

    ⚠️ DES DÉLIMITEURS NON BALANCÉS (un nombre IMPAIR de « ``` ») NE SE LAISSENT
    PAS NETTOYER. Un motif non gourmand pairerait le premier délimiteur avec le
    prochain qu'il trouve — pas forcément celui qui le ferme vraiment — et
    avalerait tout le texte réel entre les deux, marqueur compris. Trouvé le
    2026-09-10 en relisant la tâche 7 : mieux vaut ne rien retirer que retirer
    trop ; un bloc de code qui reste en clair coûte moins cher qu'un marqueur
    avalé.
    """
    if texte.count("```") % 2 == 0:
        sans = BLOC_DE_CODE.sub(" ", texte)
    else:
        sans = texte
    sans = ACCENT_GRAVE.sub(" ", sans)
    return "\n".join(l for l in sans.splitlines()
                      if not l.lstrip().startswith(">") or _marqueur_present(l))


def marqueur_a_cadrer_present(texte):
    """Si le marqueur d'attente est encore ouvert en clair.

    🔴 LA SEULE PORTE, APPELÉE PAR LES DEUX CONTRÔLES QUI EN DÉPENDENT —
    `porte_du_cadrage` et `controle_d_origine`. Trouvé le 2026-09-10, à la
    relecture large du lot : la première comparait en aplatissant accents et
    casse, la seconde, écrite après, avait réécrit sa PROPRE comparaison, en
    casse et accents exacts — `[à cadrer]`, `[A CADRER]` et `[a cadrer]`
    étaient refusés par la première porte et passaient la seconde. Une seule
    fonction pour les deux : le prochain correctif ne peut plus diverger.
    """
    return _marqueur_present(en_clair(texte))


DOMAINES_DE_COUVERTURE = 9


def porte_du_cadrage(contenu):
    """Ce qui manque à un cadrage pour que son palier se déclare — vide si rien.

    ⚠️ ELLE DIT CE QUI MANQUE, ELLE NE CORRIGE RIEN ET N'EFFACE RIEN. Un cadrage
    refusé reste sur le disque : c'est le palier qui ne se déclare pas.
    """
    manques = []
    lignes = en_clair(contenu).splitlines()

    # ⚠️ LA SECTION SE CHERCHE PAR SON TITRE, DANS LE TEXTE NETTOYÉ — jamais par
    # ses mots, jamais dans le brut. Un cadrage où « contre-cas » et « source »
    # traînent quelque part dans la prose, sans section dédiée, passait à
    # tort ; un titre de contre-cas ou une source simplement MONTRÉS dans un
    # bloc de code, pour illustrer ce que la porte attrape, l'attrapaient
    # eux-mêmes. Les deux corrigés le 2026-09-10 — la tâche 7, puis la
    # relecture large du lot — par le même remède : chercher dans `en_clair`,
    # jamais dans la page brute.
    debut_cc = next((i for i, l in enumerate(lignes)
                      if l.startswith("## ")
                      and "contre-cas" in aplatir(l).lower()), None)
    if debut_cc is None:
        manques.append("la section du contre-cas est absente — ce que la demande "
                       "a de faux ou de trop, et ce qui se fait de mieux ailleurs")
    else:
        fin_cc = next((i for i in range(debut_cc + 1, len(lignes))
                       if lignes[i].startswith("## ")), len(lignes))
        section_cc = aplatir("\n".join(lignes[debut_cc:fin_cc])).lower()
        # ⚠️ UN MOT, PAS UNE SOUS-CHAÎNE — comme les deux contrôles voisins
        # (les domaines et les « manquant » de la table, juste en dessous) :
        # « on a regardé les ressources internes » satisfaisait la porte à
        # tort, « source » étant une sous-chaîne de « ressources ». Trouvé le
        # 2026-09-10, à la relecture large du lot.
        if not re.search(r"\bsource\b", section_cc):
            manques.append("le contre-cas ne porte aucune source — « ce que les "
                           "meilleurs outils font sur cet objet précis, AVEC la "
                           "source », même pour dire « rien trouvé ailleurs »")

    # ⚠️ LA TABLE SE CHERCHE PAR SA SECTION, JAMAIS PAR SES MOTS. Éprouvé le
    # 2026-09-10 sur les huit cadrages du dépôt : compter « toute ligne de
    # tableau qui porte clair, partiel ou manquant » attrapait, dans le cadrage
    # de la timeline, deux lignes d'une feuille de GESTES MANQUANTS — un autre
    # tableau, un autre sujet, et un faux « il a une table à moitié remplie »
    # là où il n'en a aucune. Un contrôle qui se trompe de tableau est pire
    # qu'un contrôle absent : il donne un chiffre.
    debut = next((i for i, l in enumerate(lignes)
                  if l.startswith("## ")
                  and "table de couverture" in aplatir(l).lower()), None)
    if debut is None:
        manques.append("la table de couverture est absente — neuf domaines, "
                       "chacun dit clair, partiel ou manquant, sous un titre "
                       "qui porte « table de couverture »")
    else:
        fin = next((i for i in range(debut + 1, len(lignes))
                    if lignes[i].startswith("## ")), len(lignes))
        domaines = [l for l in lignes[debut:fin]
                    if l.strip().startswith("|") and l.count("|") >= 3
                    and not set(l.replace("|", "").strip()) <= set("-: ")
                    and re.search(r"(?i)\b(clair|partiel|manquant)\b", l)]
        if len(domaines) < DOMAINES_DE_COUVERTURE:
            manques.append(f"la table de couverture porte {len(domaines)} "
                           f"domaines marqués sur {DOMAINES_DE_COUVERTURE} — "
                           f"chacun doit être dit clair, partiel ou manquant")
        manquants = [l for l in domaines if re.search(r"(?i)\bmanquant\b", l)]
        if manquants:
            manques.append(f"{len(manquants)} domaine(s) encore marqué(s) "
                           f"manquant — un manquant devient une question ou un "
                           f"marqueur, jamais un palier déclaré")

    # ⚠️ PAR LA PORTE COMMUNE, PAS PAR UNE COMPARAISON À ELLE — même règle,
    # même fonction que `controle_d_origine` plus bas.
    if marqueur_a_cadrer_present(contenu):
        manques.append(f"un marqueur « {MARQUEUR_A_CADRER} » est encore ouvert en "
                       f"clair dans le cadrage — cité entre accents graves, il ne "
                       f"compterait pas ; en clair, il attend")
    return manques


CADRAGE, PLANCHE, PLAN, EXECUTE, REVUE = (
    "cadrage écrit", "planche validée", "plan sauvé", "plan exécuté", "revue rendue")
PALIERS = [CADRAGE, PLANCHE, PLAN, EXECUTE, REVUE]
PALIERS_COMPTES = {CADRAGE, PLAN, EXECUTE}

# Ce qui vient après chaque palier, dit en ce qu'on fera — jamais en nom de
# fichier. Après le dernier, plus rien : le sujet est fini et cesse de s'annoncer.
SUIVANT = {CADRAGE: "la planche", PLANCHE: "le plan", PLAN: "l'exécution",
           EXECUTE: "la revue", REVUE: None}

MARQUE_DE_PALIER = "**Palier déclaré :**"
LIGNE_DE_PALIER = re.compile(
    r"^\s*\*\*Palier déclaré\s*:\*\*\s*(.+?)\s*$", re.MULTILINE)
CITATION_DE_CADRAGE = re.compile(r"docs/superpowers/specs/([^\s`)]+\.md)")

# La ligne « **Écran :** » de tête d'un cadrage — « aucun », ou le nom de
# l'écran touché. Elle décide de ce qui vient après « cadrage écrit » : sans
# écran nommé, le plan ; la planche seulement pour un écran (brief du
# 2026-09-21, pièce 4). Lue aussi dans une citation, où les cadrages la posent.
LIGNE_ECRAN = re.compile(r"(?im)^\s*>?\s*\*\*[ÉE]cran\s*:\*\*\s*(.*?)\s*$")


def nomme_un_ecran(contenu):
    """Vrai si le cadrage nomme un écran ; faux sans ligne, ou sur « aucun »."""
    m = LIGNE_ECRAN.search(contenu or "")
    if not m:
        return False
    valeur = aplatir(m.group(1)).strip().strip("*_ .").lower()
    return bool(valeur) and valeur != "aucun"


def suivant_de(palier, ecran=True):
    """Ce qui vient après un palier : le plan, pas la planche, après un
    cadrage qui ne nomme aucun écran. Une seule source pour l'ouverture et
    pour le mot de fin."""
    if palier == CADRAGE and not ecran:
        return "le plan"
    return SUIVANT.get(palier)


def _titre(contenu, fichier):
    """Le nom d'un sujet, sans son explicatif — « la page d'accueil », pas un chemin."""
    for l in contenu.splitlines():
        if l.startswith("# "):
            nom = l[2:].strip()
            court = nom.split("—")[0].strip().rstrip(":").strip()
            return court or nom
    return fichier


def _palier_declare(contenu):
    """(palier, date) tirés de la ligne déclarée, ou (None, motif du renoncement).

    ⚠️ LA DERNIÈRE LIGNE FAIT FOI, pas la première. Le geste qui déclare réécrit
    en place ; s'il en reste deux (une réécriture ratée, un conflit recopié à la
    main), la plus basse est la plus récente et l'ancienne ne doit pas gagner.
    """
    trouvees = LIGNE_DE_PALIER.findall(contenu)
    if not trouvees:
        return None, "aucune ligne de palier déclarée"
    brut = trouvees[-1]
    date = None
    m = re.search(r"\((\d{4}-\d{2}-\d{2})\)", brut)
    if m:
        date = m.group(1)
        brut = brut[:m.start()].strip()
    nom = aplatir(brut).strip().lower()
    for p in PALIERS:
        if aplatir(p).lower() == nom:
            return p, date
    return None, f"palier déclaré non reconnu : « {brut} »"


def _plans_lus():
    """[(fichier, titre, cadrages cités, numéros des tâches, motif)] — les plans, lus une fois.

    Les renoncements sortent avec, jamais avalés : un plan qu'on n'a pas su lire
    ne doit pas faire disparaître son sujet en silence (règle commune 31).
    """
    lus, renonces = [], []
    etat, contenu = ouvrir(PLANS)
    if etat != EN_PLACE:
        return lus, ([f"le dossier des plans est {etat}"] if etat != VIDE else [])
    for f in sorted(n for n in contenu if n.endswith(".md")):
        e, c = ouvrir(os.path.join(PLANS, f))
        if e != EN_PLACE:
            renonces.append(f"le plan {f} est {e}")
            continue
        numeros, motif = _taches_du_plan(c)
        cites = set(CITATION_DE_CADRAGE.findall(c))
        if numeros is None:
            renonces.append(f"{f} : {motif}")
        lus.append((f, _titre(c, f), cites, numeros, motif))
    return lus, renonces


# Les quatre causes d'un renoncement du compte, nommées séparément parce que
# l'ouverture ne les annonce pas de la même façon. Une seule — « rien vu » —
# rejoint le groupe des plans d'avant la ligne de pied ; les ranger toutes
# ensemble imprimait une cause fausse sur un plan écrit le jour même.
RIEN_VU, HORS_PLAN, PLAN_ILLISIBLE, GIT_MUET = (
    "rien vu", "vu hors plan", "plan illisible", "git muet")


def _compte_de_taches(faites, attendues):
    """« 1 tâche sur 3 », « 2 tâches sur 3 » — l'accord se fait, c'est lu chaque matin."""
    return f"{faites} tâche{'s' if faites > 1 else ''} sur {attendues}"


def _palier_compte(plans_du_sujet, traces):
    """(palier, preuve, renoncement) — le palier que les FAITS portent.

    Le renoncement, quand il y en a un, est un couple (cause, motif) : la cause
    dit LAQUELLE des quatre s'est produite, et le motif dit la vérité de ce
    cas-là. Un seul appelant les lit, et il n'annonce pas les quatre pareil.

    🔴 LE RENONCEMENT N'EST PAS UN ZÉRO, ET C'EST LA PIÈCE 3 DU CADRAGE. Un plan
    dont aucune tâche ne porte de ligne de pied ne vaut pas « zéro tâche faite »
    — il vaut « je ne sais pas ». Les sept plans d'avant la convention du
    2026-09-10 sont tous dans ce cas, et rien ne les réécrira ; un plan frais,
    sauvé et pas encore exécuté, y est aussi, et son cadrage dit déjà « plan
    sauvé ». Dans les deux cas la bonne réponse est de s'effacer.

    ⚠️ « RIEN VU » N'EST PAS « VU, MAIS RIEN QUI SOIT DU PLAN » — même partage
    que la porte, pris au même endroit qu'elle : sur l'ensemble BRUT des numéros
    portés sous ce nom de plan, jamais sur leur intersection avec les attendues.
    Une faute de frappe sur un numéro de ligne de pied sépare les deux, et le
    compte annonçait alors « aucun enregistrement » d'un plan qui en a, pendant
    que la porte refusait le soir même en disant qu'elle avait vu quelque chose.
    """
    if not plans_du_sujet:
        return CADRAGE, None, None
    if traces is None:
        return PLAN, None, (GIT_MUET, "les enregistrements ne se lisent pas")
    preuve, vu_quelque_chose, hors_plan, illisibles = None, False, [], []
    # Les plans se parcourent dans l'ordre alphabétique de leur nom de fichier,
    # celui que `_plans_lus` a posé. Le premier plan complet rencontré rend
    # « plan exécuté » ; sinon la preuve gardée est celle du DERNIER plan
    # partiel. Quel plan fait foi quand un sujet en porte deux n'est pas
    # tranché ici : c'est une orientation, et elle attend ailleurs.
    for fichier, _titre_du_plan, _cites, numeros, motif in plans_du_sujet:
        if numeros is None:
            illisibles.append(f"{fichier} : {motif}")
            continue
        attendues = set(numeros)
        portees = traces.get(os.path.splitext(fichier)[0], set())
        vues = portees & attendues
        if not vues:
            if portees:
                hors_plan.append(
                    f"{fichier} : des enregistrements portent, sous ce nom de "
                    f"plan, la ou les tâches "
                    + ", ".join(str(n) for n in sorted(portees))
                    + ", dont aucune n'est une tâche de ce plan, qui en attend "
                    + ", ".join(str(n) for n in sorted(attendues)))
            continue
        vu_quelque_chose = True
        if vues >= attendues:
            return EXECUTE, _compte_de_taches(len(attendues), len(attendues)), None
        preuve = _compte_de_taches(len(vues), len(attendues))
    if not vu_quelque_chose:
        # L'ordre dit la cause la plus parlante quand un sujet porte plusieurs
        # plans : avoir vu des numéros étrangers l'emporte sur un plan qu'on
        # n'a pas su lire, et les deux l'emportent sur le silence.
        if hors_plan:
            return PLAN, None, (HORS_PLAN, " · ".join(hors_plan))
        if illisibles:
            return PLAN, None, (PLAN_ILLISIBLE, " · ".join(illisibles))
        return PLAN, None, (RIEN_VU,
                            "aucun enregistrement ne porte de tâche de ce plan")
    return PLAN, preuve, None


def _ligne_de_sujet(nom, compte, preuve, renoncement, declare, date_declaree,
                     ecran=True):
    """La ligne d'un sujet : son palier, sa preuve, et ce qui vient."""
    # 🔴 QUAND LE COMPTE N'A RIEN VU, IL S'EFFACE — IL NE DIT JAMAIS ZÉRO. La
    # ligne s'en tient alors à ce que le cadrage déclare, et le motif du
    # renoncement se dit une fois en bas du bloc, jamais sur chaque sujet : ils
    # sont sept dans ce cas le 2026-09-10, et ce texte se lit chaque matin.
    if renoncement:
        if not declare:
            return (f"  · ⚠️ {nom} — personne ne l'a déclaré, et aucun "
                    f"enregistrement ne porte de tâche")
        dit = f"  · {nom} — {declare}"
        if date_declaree:
            dit += f" (déclaré le {date_declaree})"
        suivant = suivant_de(declare, ecran)
        return dit + (f" → vient : {suivant}" if suivant else "")

    rang_compte = PALIERS.index(compte)
    rang_declare = PALIERS.index(declare) if declare else -1

    # 🔴 LA CONTRADICTION SE TRANCHE, ET LA DÉCLARATION ÉCARTÉE SE NOMME. Elle
    # n'existe que sur un palier COMPTABLE : déclarer « plan exécuté » sur un
    # plan à 3 sur 10 est réfutable, déclarer « planche validée » ne l'est pas —
    # rien ne peut le démentir, et c'est justement pourquoi ce palier-là se
    # déclare. Ici le compte a vu des enregistrements : c'est un fait, et un
    # fait l'emporte sur une phrase. Ce qui ne se fait jamais, c'est l'écarter
    # en silence.
    #
    # 🔴 ET SANS PREUVE, IL N'ÉCARTE RIEN — C'EST LE MÊME GARDE, À L'AUTRE BOUT.
    # Une preuve absente sans renoncement n'a qu'une cause : AUCUN PLAN NE CITE
    # CE SUJET. Un cadrage renommé, un plan archivé, une citation de chemin
    # retouchée suffisent, et la ligne annonçait alors « à refaire » un sujet
    # construit depuis des jours — le mal exact que ce bloc existe pour retirer,
    # rentré par une autre porte. Le compte n'a consulté aucune trace : il ne
    # gagne pas, la déclaration l'emporte, et la ligne suit son cours plus bas.
    if preuve is not None and declare in PALIERS_COMPTES and declare != compte:
        dit = f"  · {nom} — {compte} ({preuve})"
        dit += (f" — le cadrage déclarait « {declare} », écarté : "
                f"les enregistrements font foi")
        suivant = suivant_de(compte, ecran)
        return dit + (f" → vient : {suivant}" if suivant else "")

    palier = declare if rang_declare > rang_compte else compte
    dit = f"  · {nom} — {palier}"
    if palier == compte and preuve:
        dit += f" ({preuve})"
    elif palier == declare and date_declaree:
        dit += f" (déclaré le {date_declaree})"
    suivant = suivant_de(palier, ecran)
    return dit + (f" → vient : {suivant}" if suivant else "")


def paliers_des_sujets():
    """Où en est chaque sujet — un sujet par ligne, le palier et ce qui vient."""
    etat, contenu = ouvrir(SPECS)
    plans, renonces = _plans_lus()
    traces = taches_enregistrees()
    if traces is None:
        renonces.append("les enregistrements ne se lisent pas : git n'a pas "
                        "rendu la liste — seules les déclarations parlent")

    if etat == ABSENT:
        return "  · aucun sujet : le dossier des cadrages n'existe pas"
    if etat == ILLISIBLE:
        return f"  · ⚠️ le dossier des cadrages ne s'ouvre pas : {contenu}"
    fichiers = sorted(n for n in contenu if n.endswith(".md")) if etat == EN_PLACE else []

    lignes, finis, cites, sans_trace = [], 0, set(), []
    for f in fichiers:
        e, c = ouvrir(os.path.join(SPECS, f))
        if e != EN_PLACE:
            renonces.append(f"le cadrage {f} est {e}")
            continue
        siens = [p for p in plans if f in p[2]]
        cites.update(p[0] for p in siens)
        compte, preuve, renoncement = _palier_compte(siens, traces)
        declare, date = _palier_declare(c)
        if declare == REVUE:
            finis += 1
            continue
        # ⚠️ SEUL « RIEN VU » REJOINT LE GROUPE, ET LE GROUPE DIT « d'avant la
        # ligne de pied » : y ranger les trois autres causes imprimait cette
        # phrase-là sur un plan écrit le jour même. Le silence de git se dit
        # déjà une fois plus haut ; un plan illisible est déjà nommé par
        # `_plans_lus` ; des lignes de pied aux numéros étrangers ne sont dites
        # nulle part ailleurs, et se disent donc ici, en toutes lettres.
        if renoncement and traces is not None:
            cause, motif = renoncement
            if cause == RIEN_VU:
                sans_trace.append(_titre(c, f))
            elif cause == HORS_PLAN:
                renonces.append(f"{_titre(c, f)} — {motif}")
        lignes.append(_ligne_de_sujet(_titre(c, f), compte, preuve,
                                      renoncement, declare, date,
                                      ecran=nomme_un_ecran(c)))

    # ⚠️ UN PLAN QUI NE CITE AUCUN CADRAGE NE DISPARAÎT PAS. Il devient un sujet
    # à lui seul, et sa ligne dit ce qui lui manque : sans cadrage, personne ne
    # peut confronter le plan à ce qui avait été demandé — le trou exact qui a
    # fait construire le mauvais écran le 2026-09-04.
    for f, titre, _c, numeros, _motif in plans:
        if f in cites:
            continue
        etat_dit = (f"{len(set(numeros))} tâches" if numeros is not None
                    else "tâches illisibles")
        lignes.append(f"  · ⚠️ {titre} — un plan sans cadrage cité "
                      f"({etat_dit}) : rien ne dit ce qu'il devait faire")

    if not lignes:
        lignes.append("  · aucun sujet en cours" +
                      (f" — {finis} fini(s)" if finis else ""))
    elif finis:
        lignes.append(f"    ({finis} sujet(s) fini(s), plus annoncé(s))")
    if sans_trace:
        lignes.append(f"    (le compte ne conclut pas sur {len(sans_trace)} "
                      f"sujet(s) : aucun enregistrement ne porte de tâche de "
                      f"leur plan — ce sont les plans d'avant la ligne de pied, "
                      f"posée le 2026-09-10, et rien ne les réécrira. "
                      + " · ".join(sans_trace) + ")")
    if renonces:
        lignes.append("    (aucune conclusion sur : " + " · ".join(renonces) + ")")
    return "\n".join(lignes)


ORIGINE = re.compile(r"(?im)^\s*\*\*Origine\s*:\*\*\s*(.*)$")
TACHE = re.compile(r"(?im)^##\s+T[âa]che\s+\d+")
CONTREDIT = re.compile(r"(?i)contredit\s+(D-\d+[a-z]?)")
VIDE_OU_TIRET = re.compile(r"^[\s\-–—]*$")


def controle_d_origine(plan, cadrage):
    """(ce qui refuse, ce qui se dit sans bloquer) — le plan face à son cadrage.

    ⚠️ IL REFUSE LE PALIER, IL N'EFFACE JAMAIS LE PLAN. Adam, 2026-09-10 :
    « d'accord pour ne pas effacer un plan refusé ». Le fichier reste sur le
    disque, et le programme dit LAQUELLE des tâches n'a pas d'origine — effacer
    le travail d'une séance pour un défaut de citation coûterait plus cher que
    le défaut.

    ⚠️ LE CONTRÔLE EST POSITIONNEL, JAMAIS UN COMPTE GLOBAL. Comparer le nombre
    de lignes d'origine au nombre de tâches laissait une tâche à deux origines
    en masquer une qui n'en a aucune — démontré en relecture le 2026-09-10, sur
    un plan fabriqué, et le défaut tenait tout entier dans ce que le contrôle ne
    pouvait annoncer qu'un nombre. Corrigé : chaque tâche est découpée par son
    propre titre « ## », et c'est DANS SON DÉCOUPAGE À ELLE que sa ligne
    d'origine se cherche — le contrôle nomme la tâche fautive, jamais un compte.

    ⚠️ UNE LIGNE D'ORIGINE VIDE OU RÉDUITE À UN TIRET NE COMPTE PAS NON PLUS —
    même relecture, même famille de défaut. Sa seule présence ne disait rien :
    « **Origine :** » suivi de rien, ou d'un tiret seul, n'a pas cité le
    cadrage. Le contenu de la ligne se vérifie, pas seulement son étiquette.

    ⚠️ UNE TÂCHE QUI CONTREDIT UNE LIGNE DU REGISTRE EST NOMMÉE, PAS BLOQUÉE.
    Une décision se rouvre par un cadrage qui nomme ce qu'il défait, jamais en
    silence — mais nommer suffit, et arrêter le plan pour ça reviendrait à
    interdire de rouvrir.
    """
    refus, dits = [], []

    # ⚠️ EN CLAIR, COMME LA PORTE DU CADRAGE — SUR LES QUATRE CONTRÔLES, PAS
    # SUR UN SEUL. Trouvé le 2026-09-10, à la re-relecture du lot : seul le
    # contrôle des contradictions plus bas lisait `en_clair(plan)`, les trois
    # autres (les tâches, leur ligne d'origine, la table de couverture des
    # décisions) lisaient encore `plan.splitlines()` — le texte brut. Deux
    # défauts, prouvés dans les deux sens : un titre de tâche montré dans un
    # bloc de code, sans ligne d'origine, refusait tout le plan ; un plan sans
    # vraie table de couverture, qui n'en montrait le titre que dans un bloc
    # de code, passait la porte. Nettoyer une seule fois ici, pour que les
    # quatre contrôles lisent la même chose que leur jumelle.
    lignes = en_clair(plan).splitlines()
    debuts = [i for i, l in enumerate(lignes) if TACHE.match(l)]
    if not debuts:
        refus.append("le plan ne porte aucune tâche reconnaissable — un titre de "
                     "niveau 2 par tâche, « ## Tâche N — … »")
    else:
        for i in debuts:
            fin = next((j for j in range(i + 1, len(lignes))
                        if lignes[j].startswith("## ")), len(lignes))
            titre = lignes[i].lstrip("#").strip()
            contenus = []
            for l in lignes[i:fin]:
                m = ORIGINE.match(l)
                if m:
                    contenus.append(m.group(1).strip())
            if not contenus:
                refus.append(f"la tâche « {titre} » n'a pas de ligne « **Origine :** » "
                             f"— chaque tâche cite la partie du cadrage dont elle "
                             f"vient. Le plan n'est pas effacé : c'est le palier "
                             f"qui attend")
            elif all(VIDE_OU_TIRET.match(c) for c in contenus):
                refus.append(f"la tâche « {titre} » a une ligne « **Origine :** » "
                             f"vide ou réduite à un tiret — elle doit citer la "
                             f"partie du cadrage dont elle vient, pas seulement "
                             f"porter l'étiquette")

    # ⚠️ LA TABLE SE CHERCHE PAR SA SECTION, ET LES CELLULES VIDES NE SE
    # CHERCHENT QUE DEDANS — MAIS LE DÉCOUPAGE PAR SECTION NE SUFFIT PAS À LUI
    # SEUL. Un plan porte d'autres tableaux, et des blocs de code qui MONTRENT
    # des tableaux — dont l'épreuve de ce contrôle-ci, qui écrit exprès une
    # cellule vide DANS un bloc de code, À L'INTÉRIEUR de cette section-là :
    # une section se borne par ses titres « ## », pas par ses blocs de code,
    # et un bloc fautif logé dans la bonne section y reste tant que le texte
    # n'a pas été nettoyé avant d'être découpé. D'où `en_clair(plan)` plus
    # haut, avant tout découpage — jamais une deuxième passe ici.
    debut = next((i for i, l in enumerate(lignes)
                  if l.startswith("## ")
                  and "table de couverture des decisions" in aplatir(l).lower()), None)
    if debut is None:
        refus.append("le plan ne porte pas sa table de couverture des décisions "
                     "— chaque décision du cadrage y a sa tâche, ou y est "
                     "déclarée garée")
    else:
        fin = next((i for i in range(debut + 1, len(lignes))
                    if lignes[i].startswith("## ")), len(lignes))
        vides = [l for l in lignes[debut:fin]
                 if l.strip().startswith("|") and re.search(r"\|\s*\|", l)
                 and not set(l.replace("|", "").strip()) <= set("-: ")]
        if vides:
            refus.append(f"{len(vides)} ligne(s) de la table de couverture des "
                         f"décisions ont une cellule vide — une décision sans "
                         f"tâche se déclare garée, elle ne se laisse pas en blanc")

    # ⚠️ PAR LA PORTE COMMUNE, PAS PAR SA PROPRE COMPARAISON. Ce contrôle
    # réécrivait ici sa propre copie de la règle, en casse et accents exacts —
    # `[à cadrer]`, `[A CADRER]` et `[a cadrer]` la passaient à tort, là où
    # `porte_du_cadrage` les refusait déjà. Trouvé le 2026-09-10, à la
    # relecture large du lot ; corrigé en appelant la même fonction que l'autre
    # porte, jamais une seconde règle.
    if marqueur_a_cadrer_present(cadrage):
        refus.append(f"un marqueur « {MARQUEUR_A_CADRER} » est encore ouvert en "
                     f"clair dans le cadrage — le plan ne s'enregistre pas "
                     f"tant qu'il y est")

    # ⚠️ EN CLAIR ICI AUSSI, ET POUR LA MÊME RAISON QUE LE MARQUEUR. L'épreuve
    # de ce contrôle-ci écrit « contredit D-175 » dans un bloc de code, pour
    # montrer ce qu'il attrape : lu brut, il s'attraperait lui-même.
    for ligne in CONTREDIT.findall(en_clair(plan)):
        dits.append(f"une tâche dit contredire {ligne} — nommé, et rien de plus : "
                    f"une décision se rouvre par un cadrage qui nomme ce qu'il "
                    f"défait")
    return refus, dits


def porte_du_palier_execute(plans_du_sujet, traces):
    """(ce qui refuse, ce qui se dit sans bloquer) — le plan face à ses enregistrements.

    ⚠️ ELLE REFUSE LE PALIER, ELLE N'EFFACE JAMAIS LE PLAN — même règle que ses
    deux sœurs. Le fichier reste sur le disque, et elle dit LESQUELLES des
    tâches n'ont aucun enregistrement à leur nom, jamais un compte seul.

    🔴 ELLE NE REFUSE QUE LORSQU'ELLE A VU QUELQUE CHOSE. Un plan dont AUCUN
    enregistrement ne porte de ligne de pied à son nom ne vaut pas « rien n'a
    été fait » : il vaut « je ne sais pas ». Les sept plans d'avant la
    convention du 2026-09-10 sont tous dans ce cas, et rien ne les réécrira —
    les refuser interdirait de déclarer le palier réel de sujets qui sont
    construits depuis des jours. Elle renonce alors, le dit, et laisse le
    palier tenir à la déclaration seule. C'est la même protection que celle du
    compte, au même endroit : il ne gagne que lorsqu'il a vu quelque chose.

    ⚠️ « RIEN VU » N'EST PAS « VU, MAIS RIEN QUI SOIT DU PLAN ». Des lignes de
    pied qui existent sous la souche du plan sans qu'aucun de leurs numéros y
    soit — une faute de frappe sur le numéro suffit — sont quelque chose de vu,
    et la porte REFUSE : renoncer là-dessus imprimerait une cause fausse et
    laisserait déclarer « plan exécuté » un plan dont on ne sait rien. Le seul
    renoncement est l'ensemble vide. ⚠️ Un plan RENOMMÉ retombe dans ce
    renoncement et rien ne peut l'en sortir : ses lignes de pied vivent sous
    l'ancienne souche, la porte ne les voit pas, et pour elle rien n'a été vu.

    ⚠️ ET ELLE ÉCRIT MÊME QUAND ELLE NE TROUVE RIEN (règle commune 31) : « la
    porte est passée » et « il n'y a pas de porte » ne doivent pas se
    ressembler. C'est `declarer_palier()` qui imprime, sur les deux listes.
    """
    refus, dits = [], []
    if not plans_du_sujet:
        refus.append("aucun plan ne cite ce cadrage — le palier « plan exécuté » "
                     "n'a rien à regarder. Ce qui relie un plan à son cadrage "
                     "est que LE PLAN CITE SON CADRAGE en toutes lettres")
        return refus, dits
    # ⚠️ UNE ABSENCE DE RÉPONSE N'EST PAS UN FEU VERT. Si git ne rend pas la
    # liste, on ne sait rien : la porte refuse au lieu de laisser passer sur un
    # silence — c'est le seul endroit du lot où le renoncement bloque, parce
    # qu'ici s'effacer voudrait dire ouvrir.
    if traces is None:
        refus.append("les enregistrements ne se lisent pas : git n'a pas rendu "
                     "la liste. La porte ne conclut pas, et ne laisse pas "
                     "passer sur une absence de réponse")
        return refus, dits
    for fichier, _titre_du_plan, _cites, numeros, motif in plans_du_sujet:
        if numeros is None:
            refus.append(f"{fichier} : {motif}")
            continue
        souche = os.path.splitext(fichier)[0]
        attendues = sorted(set(numeros))
        vues = traces.get(souche, set())
        sans = [n for n in attendues if n not in vues]
        # 🔴 LE RENONCEMENT SE PREND SUR L'ENSEMBLE VIDE, JAMAIS SUR « aucune
        # des attendues ». Les deux tests coïncident presque toujours, et le
        # cas où ils divergent est exactement celui que la porte existe pour
        # attraper : des lignes de pied vues sous cette souche dont pas un
        # numéro n'est du plan.
        if not vues:
            dits.append(f"{fichier} : aucun enregistrement ne porte de tâche — "
                        f"le compte renonce et ne refuse rien. C'est un plan "
                        f"d'avant la ligne de pied : le palier tient à la "
                        f"déclaration seule")
            continue
        if len(sans) == len(attendues):
            refus.append(
                f"{fichier} : des enregistrements portent une tâche sous ce nom "
                f"de plan — " + ", ".join(str(n) for n in sorted(vues)) +
                f" — mais aucun de ces numéros n'est une tâche de ce plan, qui "
                f"en attend " + ", ".join(str(n) for n in attendues) + ". La "
                f"porte a vu quelque chose : elle ne renonce pas. Une ligne de "
                f"pied ne se rajoute pas dans le passé : le remède est un "
                f"enregistrement de plus qui porte « Tache : N — {souche} » (avec "
                f"l'accent) et dit ce qui s'est passé, au besoin vide "
                f"(git commit --allow-empty). Le plan n'est pas effacé : c'est "
                f"le palier qui attend")
            continue
        if sans:
            refus.append(
                f"{fichier} : {len(sans)} tâche(s) n'ont aucun enregistrement à "
                f"leur nom — " + ", ".join(str(n) for n in sans) + ". Une ligne "
                f"de pied ne se rajoute pas dans le passé : le remède est un "
                f"enregistrement de plus qui porte « Tache : N — {souche} » (avec "
                f"l'accent) et dit ce qui s'est passé, au besoin vide "
                f"(git commit --allow-empty). Le plan n'est pas effacé : c'est "
                f"le palier qui attend")
    return refus, dits


def declarer_palier(fragment=None, palier=None):
    """Inscrit le palier atteint dans le cadrage du sujet — geste délibéré.

    Deux paliers sur cinq ne se déduisent d'aucun fichier : la planche validée
    et la revue rendue. Cette commande est leur unique source, et c'est pour ça
    qu'elle refuse à voix haute au lieu de deviner :

      · aucun cadrage ne correspond           → elle le dit, elle n'en crée pas ;
      · plusieurs correspondent               → elle les nomme et ne tranche pas.
        Une ancre se résout par son chemin ; un fragment qui désigne deux
        cadrages ne conclut pas, il se range dans les renoncements ;
      · le palier n'est pas l'un des cinq     → elle rappelle lesquels.

    Trois des cinq paliers ont maintenant leur porte : « cadrage écrit » a la
    sienne, « plan sauvé » a le contrôle d'origine, et « plan exécuté » a la
    porte des enregistrements. Les deux qui restent — la planche validée, la
    revue rendue — n'en auront jamais : rien dans le dépôt ne peut les
    démentir, et c'est justement pourquoi ils se déclarent.

    🔴 LA LIGNE DE PALIER S'ÉCRIT PAR CETTE COMMANDE, JAMAIS À LA MAIN DANS LE
    CADRAGE : une ligne posée à la main contourne les portes ci-dessus en
    silence, et le palier se déclare alors sans que rien n'ait été regardé.

    ⚠️ ELLE RÉÉCRIT LA LIGNE, ELLE N'EN EMPILE PAS UNE DEUXIÈME. Deux lignes de
    palier dans un même cadrage, c'est la contradiction silencieuse que tout ce
    bloc existe pour empêcher.
    """
    if not fragment or not palier:
        print("il manque un argument. Usage :\n"
              "  python3 scripts/etapes-de-seance.py palier "
              "\"<un bout du nom du cadrage>\" \"<palier>\"\n"
              "  paliers : " + " · ".join(PALIERS))
        return 1

    voulu = next((p for p in PALIERS
                  if aplatir(p).lower() == aplatir(palier).strip().lower()), None)
    if not voulu:
        print(f"« {palier} » n'est pas un palier. Les cinq : " + " · ".join(PALIERS))
        return 1

    etat, contenu = ouvrir(SPECS)
    if etat != EN_PLACE:
        print(f"le dossier des cadrages est {etat} — rien à déclarer dedans")
        return 1

    cherche = aplatir(fragment).lower()
    trouves = []
    for f in sorted(n for n in contenu if n.endswith(".md")):
        e, c = ouvrir(os.path.join(SPECS, f))
        if e != EN_PLACE:
            continue
        if cherche in aplatir(f).lower() or cherche in aplatir(_titre(c, f)).lower():
            trouves.append((f, c))

    if not trouves:
        print(f"aucun cadrage ne répond à « {fragment} ». "
              f"Les cadrages : " + " · ".join(sorted(
                  n for n in contenu if n.endswith(".md"))))
        return 1
    if len(trouves) > 1:
        print(f"« {fragment} » désigne {len(trouves)} cadrages, je ne tranche pas : "
              + " · ".join(f for f, _ in trouves))
        return 1

    fichier, texte = trouves[0]

    if voulu == CADRAGE:
        manques = porte_du_cadrage(texte)
        if manques:
            print(f"le palier « {CADRAGE} » ne se déclare pas — le cadrage "
                  f"« {_titre(texte, fichier)} » n'a pas ses portes :")
            for m in manques:
                print(f"  · {m}")
            print("le cadrage n'est pas effacé : il reste sur le disque, "
                  "c'est le palier qui attend.")
            return 1
        # Il écrit MÊME QUAND IL NE TROUVE RIEN (règle commune 31) : « la porte
        # est passée » et « il n'y a pas de porte » ne doivent pas se ressembler.
        print("les portes du cadrage sont passées : contre-cas sourcé, "
              f"{DOMAINES_DE_COUVERTURE} domaines couverts sans manquant, "
              "aucun marqueur ouvert.")

    if voulu == PLAN:
        siens = [p for p in _plans_lus()[0] if fichier in p[2]]
        if not siens:
            print(f"le palier « {PLAN} » ne se déclare pas — aucun plan ne cite "
                  f"« {fichier} ». Ce qui relie un plan à son cadrage est que LE "
                  f"PLAN CITE SON CADRAGE en toutes lettres, jamais leurs noms.")
            return 1
        refus, dits = [], []
        for nom, _t, _c, _numeros, _motif in siens:
            e, contenu = ouvrir(os.path.join(PLANS, nom))
            if e != EN_PLACE:
                refus.append(f"le plan {nom} est {e}")
                continue
            r, d = controle_d_origine(contenu, texte)
            refus += [f"{nom} : {x}" for x in r]
            dits += [f"{nom} : {x}" for x in d]
        for d in dits:
            print(f"  · {d}")
        if refus:
            print(f"le palier « {PLAN} » ne se déclare pas — le contrôle "
                  f"d'origine n'est pas passé :")
            for r in refus:
                print(f"  · {r}")
            print("aucun plan n'a été effacé : ils sont tous sur le disque, "
                  "c'est le palier qui attend.")
            return 1
        print("le contrôle d'origine est passé : chaque tâche cite son cadrage, "
              "la table de couverture des décisions est pleine, aucun marqueur "
              "ouvert.")

    if voulu == EXECUTE:
        siens = [p for p in _plans_lus()[0] if fichier in p[2]]
        refus, dits = porte_du_palier_execute(siens, taches_enregistrees())
        for d in dits:
            print(f"  · {d}")
        if refus:
            print(f"le palier « {EXECUTE} » ne se déclare pas — la porte des "
                  f"enregistrements n'est pas passée :")
            for r in refus:
                print(f"  · {r}")
            print("aucun plan n'a été effacé : ils sont tous sur le disque, "
                  "c'est le palier qui attend.")
            return 1
        # Il écrit MÊME QUAND IL NE TROUVE RIEN (règle commune 31), et les deux
        # phrases ne disent pas la même chose : passée, ou incapable de conclure.
        # ⚠️ ÇA SE DIT DE LA PORTE ENTIÈRE, JAMAIS D'UN PLAN. Un sujet peut en
        # porter deux — un vieux sans aucune trace, qui renonce, et un neuf
        # entièrement tracé, qui conclut. Annoncer alors que le palier tient à
        # la déclaration seule serait faux : un plan a conclu, et il l'emporte.
        if dits and len(dits) == len(siens):
            print("la porte du palier « plan exécuté » ne conclut pas : le "
                  "palier tient à la déclaration seule, et le compte s'efface "
                  "derrière elle.")
        else:
            print("la porte du palier « plan exécuté » est passée : chaque "
                  "tâche du plan a au moins un enregistrement à son nom.")

    ligne = f"{MARQUE_DE_PALIER} {voulu} ({jour_de_travail():%Y-%m-%d})"
    if LIGNE_DE_PALIER.search(texte):
        # UNE SEULE LIGNE SURVIT. La première prend la valeur neuve, les
        # éventuelles suivantes s'effacent : deux lignes de palier dans un même
        # cadrage, c'est la contradiction silencieuse qu'on interdit.
        temoin = "\x00palier\x00"
        neuf = LIGNE_DE_PALIER.sub(temoin, texte, count=1)
        neuf = LIGNE_DE_PALIER.sub("", neuf)
        neuf = neuf.replace(temoin, ligne)
        geste = "réécrite"
    else:
        # ⚠️ ELLE POSE UNE LIGNE, ELLE N'ABÎME PAS LE FICHIER — deux dégâts
        # payés sur quatre cadrages sur neuf. Le « \n » collé devant la ligne
        # ajoutait une ligne vide que la branche « réécrire » ne met pas, et le
        # splitlines/join mangeait le retour à la ligne final du fichier.
        lignes = texte.splitlines()
        i = next((k for k, l in enumerate(lignes) if l.startswith("# ")), -1)
        lignes.insert(i + 1, ligne)
        neuf = "\n".join(lignes) + ("\n" if texte.endswith("\n") else "")
        geste = "posée"
    try:
        with open(os.path.join(SPECS, fichier), "w", encoding="utf-8") as f:
            f.write(neuf)
    except OSError as e:
        print(f"le cadrage ne s'écrit pas : {type(e).__name__} — {e}")
        return 1
    print(f"palier {geste} dans « {_titre(texte, fichier)} » : {voulu}")
    return 0


# ---------------------------------------------------------------------------
# Le compteur de fin de séance
# ---------------------------------------------------------------------------
# 🔴 ILS NE COUPENT RIEN, ILS DISENT. Un crochet de pause qui refuserait la
# pause enfermerait la séance ; celui-ci ajoute un message et rend la main. Il
# ne se déclenche PAS quand un sous-agent finit — c'est un autre crochet —,
# donc une exécution à dix tâches ne le fait pas sonner dix fois.
#
# ⚠️ LE REMPLISSAGE EST UN SIGNAL, JAMAIS UNE COUPE (règle refondue du
# 2026-09-21). La seule coupe est six tâches par séance d'exécution, comptée
# dans les enregistrements par `taches_de_la_seance` et dite par la clôture.
# Le remplissage ne fait que prévenir : il ne dit ni où couper, ni quand.

REMPLISSAGE_MAX = 0.70

# ⚠️ LA TRANSCRIPTION DONNE LES JETONS, JAMAIS LA TAILLE DE LA FENÊTRE. Elle
# nomme le modèle, rien de plus. D'où cette table — et d'où la branche qui, sur
# un modèle absent, donne les jetons et SE TAIT sur le pourcentage.
# Une séance a divisé par 200 000 par réflexe et annoncé 70 % là où l'écran
# disait 16 % : un pourcentage inventé est pire qu'un chiffre absent.
# claude-opus-5 : 1 000 000, mesuré le 2026-09-04 contre l'affichage de /context
# (158 215 jetons pour 16 % → fenêtre déduite 988 844).
# claude-opus-5-5 : même fenêtre, ajouté le 2026-11-19 — sans lui, le signal
# n'avait jamais sonné : toutes les séances tournent sur ce modèle.
FENETRES = {"claude-opus-5": 1_000_000, "claude-opus-5-5": 1_000_000}


def remplissage(transcription):
    """(part, jetons, modèle) — ce que la séance occupe. part vaut None si on ne sait pas.

    ⚠️ LES TOURS DES SOUS-AGENTS SONT ÉCARTÉS. Ils vivent dans la même
    transcription, avec leur propre contexte : compter le dernier tour venu d'un
    sous-agent ferait lire SA fenêtre comme celle de la séance.
    """
    if not transcription or not os.path.exists(transcription):
        return None, None, None
    dernier, modele = None, None
    try:
        with open(transcription, encoding="utf-8") as f:
            for ligne in f:
                try:
                    o = json.loads(ligne)
                except ValueError:
                    continue
                if o.get("isSidechain"):
                    continue
                message = o.get("message") or {}
                u = message.get("usage")
                if u:
                    dernier = u
                    modele = message.get("model") or modele
    except OSError:
        return None, None, None
    if not dernier:
        return None, None, modele
    jetons = (dernier.get("input_tokens", 0)
              + dernier.get("cache_creation_input_tokens", 0)
              + dernier.get("cache_read_input_tokens", 0))
    fenetre = FENETRES.get(modele)
    return ((jetons / fenetre) if fenetre else None), jetons, modele


def compteurs(donnees, seance):
    """Retiré le 2026-11-19 : rend toujours None.

    Il affichait « remplissage à X % » à Adam toutes les demi-heures, même en
    pleine réflexion, et n'avait jamais sonné (la table des fenêtres ignorait
    claude-opus-5-5). Le signal utile est `signal_de_contexte`, dit à Claude,
    une fois, au message d'Adam. Gardé comme fonction pour que la clôture
    n'ait pas à changer de forme.
    """
    return None


def page_de_cette_seance():
    """(page, motif) — la page de séance que la clôture a vue apparaître, ou None.

    ⚠️ ELLE VIENT DE LA MÉMOIRE DES ÉTAPES, JAMAIS DU DOSSIER. Le dispositif
    prenait « la page du jour la plus récemment modifiée » : une page de séance
    vault retouchée dans l'après-midi, ou celle d'une autre séance de code, et
    le brief se marquait exécuté au nom d'une page qui ne l'avait pas exécuté —
    en annonçant un succès. Ce que la clôture a noté quand la page est apparue
    est la seule chose qui lie une page à une séance, et c'est ça qu'on lit.

    ⚠️ ET C'EST LA SÉANCE EN COURS QUI EST LUE, PAS « LA PAGE LA PLUS RÉCENTE ».
    Un seul écrivain à la fois (règle commune 28) : la séance en cours est la
    dernière ouverte. Si SA page n'a pas encore été vue, rien n'est marqué, et
    c'est dit — prendre la page d'une séance d'avant serait exactement le défaut
    qu'on corrige. La page s'écrit d'abord, le marquage vient ensuite, dans le
    même geste de clôture.
    """
    m = lire_memoire()
    if not m:
        return None, "la mémoire des trois étapes est vide — aucune séance connue"
    courante = max(m.values(), key=lambda s: s.get("ouvert_a") or 0)
    page = courante.get("page")
    if isinstance(page, str) and page.endswith(".md"):
        return page, None
    if page:
        return None, (f"la clôture de cette séance n'a pas de page à citer : "
                      f"« {page} »")
    return None, ("la clôture n'a pas encore vu la page de cette séance — elle "
                  "s'écrit avant le marquage, ou son nom se donne en argument")


# ---------------------------------------------------------------------------
# Les lignes du registre qu'un brief promet de faire changer d'état
# ---------------------------------------------------------------------------
# Un brief est le seul endroit qui sait D'AVANCE quelles lignes du registre vont
# bouger : il les nomme, sous « Ce qui se ferme en exécutant ». Le marquage les
# relit ici et dit si chacune a changé. Il dit, il ne corrige pas, il ne bloque
# pas (règle commune 31 : il écrit même quand tout est retourné).
#
# Ce qui compte comme « retournée » : l'étiquette d'état ne fait plus partie de
# celles qui attendent quelqu'un, ET la date entre parenthèses sur la ligne
# d'état est postérieure ou égale à la pose du brief. Une ligne « AU CODE
# (2026-08-28) » sous un brief posé le 2026-09-01 n'a pas bougé pour lui.

PHRASE_DES_LIGNES = re.compile(r"lignes?\W+du\W+registre", re.IGNORECASE)
NUMERO_DE_LIGNE = re.compile(r"\bD-\d+\b")
DATE_DU_BRIEF = re.compile(r"^date_creation:\s*(\d{4}-\d{2}-\d{2})", re.MULTILINE)
DATE_DE_L_ETAT = re.compile(r"\((\d{4}-\d{2}-\d{2})\)")


def lignes_promises_par_le_brief(contenu):
    """Les D-nn nommés dans le paragraphe du brief qui parle des lignes du registre."""
    numeros = []
    for paragraphe in re.split(r"\n\s*\n", contenu):
        if PHRASE_DES_LIGNES.search(aplatir(paragraphe)) and "etat" in aplatir(paragraphe).lower():
            numeros += NUMERO_DE_LIGNE.findall(paragraphe)
    # Dans l'ordre, sans doublon.
    return list(dict.fromkeys(numeros))


def retour_des_lignes(contenu):
    """Les phrases à dire sur chaque ligne promise — et celles qui n'ont pas bougé.

    Rend (dites, manquees). `dites` se lit telle quelle ; `manquees` est le
    sous-ensemble qui appelle un geste, et il part aussi dans la trace.
    """
    numeros = lignes_promises_par_le_brief(contenu)
    if not numeros:
        return ["le brief ne nomme aucune ligne du registre à faire changer "
                "d'état — rien à vérifier"], []
    date_brief = DATE_DU_BRIEF.search(contenu)
    date_brief = date_brief.group(1) if date_brief else None
    try:
        registre = _controle_du_registre()
        lignes, panne = registre.lire_le_registre()
    except Exception as e:
        panne, lignes, registre = f"{type(e).__name__} — {e}", None, None
    if lignes is None:
        dit = f"les lignes du registre promises ({', '.join(numeros)}) ne sont pas vérifiables : {panne}"
        return [dit], [dit]
    par_numero = {l["numero"]: l for l in lignes}
    dites, manquees = [], []
    for n in numeros:
        l = par_numero.get(n)
        if not l:
            dit = f"{n} — introuvable au registre"
            dites.append(dit); manquees.append(dit)
            continue
        etat = l.get("etat") or "sans ligne d'état"
        etiquette = l.get("etiquette")
        quand = DATE_DE_L_ETAT.search(etat)
        quand = quand.group(1) if quand else None
        attend = etiquette in getattr(registre, "ATTENDENT", ())
        anterieure = bool(date_brief and quand and quand < date_brief)
        if attend or anterieure or not quand:
            pourquoi = ("attend encore quelqu'un" if attend
                        else f"état daté d'avant la pose du brief ({date_brief})" if anterieure
                        else "état sans date")
            dit = f"{n} — n'a pas changé d'état : « {etat} » — {pourquoi}"
            dites.append(dit); manquees.append(dit)
        else:
            dites.append(f"{n} — retournée : « {etat} »")
    return dites, manquees


def marquer_le_brief(page=None):
    """Inscrire dans le brief qu'il vient d'être exécuté, et le dire si ça rate.

    ⚠️ LE GESTE EST DÉLIBÉRÉ, ET C'EST LE FOND DU DISPOSITIF. Seule la séance
    sait si elle a exécuté le brief. Marquer tout seul dès qu'une séance a
    travaillé estamperait « fait » un brief que personne n'a ouvert — et un
    brief marqué à tort n'est plus jamais servi : le travail demandé
    disparaîtrait sans bruit, ce qui est pire que le défaut qu'on corrige. Ce
    qui rappelle ce geste, c'est docs/fermeture.md ; le nom de la page se donne en
    argument, car la clôture ne la voit qu'à la pause suivante.
    """
    etat_brief, detail, position = lire_le_brief()
    if etat_brief == "fait":
        print(f"le brief porte déjà sa ligne d'exécution : {detail}")
        return 0
    if etat_brief == "absent":
        print("⚠️ le brief n'est pas atteignable : rien n'a été marqué")
        renoncer("le brief devait être marqué exécuté : il n'est pas atteignable")
        return 1
    if etat_brief == "vide":
        print("⚠️ le brief s'ouvre et ne rend rien — son contenu n'est pas "
              "descendu sur cette machine. Rien n'a été marqué : écrire "
              "dedans écraserait un fichier dont on ne connaît pas le texte.")
        renoncer("le brief devait être marqué exécuté : il s'ouvre et ne rend "
                 "rien, son contenu n'est pas descendu sur cette machine")
        return 1
    if etat_brief == "illisible":
        print(f"⚠️ le brief n'est pas lisible ({detail}) : rien n'a été marqué")
        renoncer(f"le brief devait être marqué exécuté : il n'est pas lisible — "
                 f"{detail}")
        return 1
    if etat_brief == "sans-ligne":
        attendues = " » ou « ".join(BRIEF_A_FAIRE)
        print(f"⚠️ {detail} — aucune des formulations attendues "
              f"(« {attendues} ») : rien n'a été marqué")
        renoncer(f"le brief devait être marqué exécuté : {detail} — le vault en "
                 f"a peut-être changé la forme")
        return 1

    if not page:
        page, pourquoi = page_de_cette_seance()
        if not page:
            print(f"⚠️ {pourquoi} : rien n'a été marqué")
            renoncer(f"le brief devait être marqué exécuté : {pourquoi}")
            return 1
    ligne = f"{BRIEF_FAIT} le {jour_de_travail():%Y-%m-%d} · séance « {page} » · sur {machine()}"
    try:
        with open(BRIEF, encoding="utf-8") as f:
            contenu = f.read()
        # Les lignes du registre que ce brief promettait de faire bouger : dites
        # avant le marquage, et dites même quand tout est retourné.
        dites, manquees = retour_des_lignes(contenu)
        print("lignes du registre promises par le brief :")
        for d in dites:
            print(f"  · {'⚠️ ' if d in manquees else ''}{d}")
        for d in manquees:
            renoncer(f"brief marqué exécuté, mais {d}")
        # À la position lue, jamais à la première occurrence du document : deux
        # endroits peuvent porter la même phrase, et un seul est le champ.
        if position is not None and contenu[position:position + len(detail)] == detail:
            neuf = contenu[:position] + ligne + contenu[position + len(detail):]
        else:
            neuf = contenu.replace(detail, ligne, 1)
        with open(BRIEF, "w", encoding="utf-8") as f:
            f.write(neuf)
    except OSError as e:
        print(f"⚠️ le brief n'a pas pu s'écrire : {e}")
        renoncer(f"le brief devait être marqué exécuté, l'écriture a échoué : {e}")
        return 1
    print(f"brief marqué : {ligne}")
    return 0


# ---------------------------------------------------------------------------
# Ouverture
# ---------------------------------------------------------------------------

# Le dernier mot de chaque ouverture. Réécrit le 2026-11-19 : il annonçait une
# clôture qui « ne rendra pas le clavier », ce qui est faux depuis que la
# clôture ne bloque plus (comportement 16), et récitait le jargon de la maison.
RECLAMATION = """Avant d'écrire du code : le cadrage, dont le texte est dans la page des
règles de dépôt, posée à côté des règles communes.

Pour fermer : quand une étape livrée est finie et que le dépôt a changé, propose-le
en une phrase, jamais en plein travail. Si Adam accepte ou le demande, le geste
est écrit dans docs/fermeture.md. Rien ne bloque la séance."""


# ⚠️ PAS D'IMPORT « @ » : le raccourci sort du dépôt, et Claude Code refuse sans
# rien dire un import dont le vrai emplacement est hors du projet (relu dans
# la version 2.1.259). ⚠️ PAS DANS LE TEXTE D'OUVERTURE NON PLUS : passé 10 000
# signes il est remplacé par un aperçu de 2 000, ce qui arrivait à 28 des 30
# dernières ouvertures de l'application d'administration.
VAULT_PAR_DEFAUT = os.path.expanduser(
    "~/Library/Mobile Documents/com~apple~CloudDocs/Oumami Vault/"
    "00-systeme/facons-de-penser.md")
TITRE_DES_COMPORTEMENTS = "## Ce que j'attends de Claude — les 16 comportements"
# Ajoutés le 2026-11-24 : ces règles valent pour chaque réponse, et l'essai en
# vraie séance a montré qu'elles dépendaient d'une lecture que Claude peut sauter.
TITRE_DES_REGLES_DE_CHAQUE_REPONSE = "## Les règles qui gouvernent chaque réponse"
AMORCE_DE_LA_PORTE_D_ENTREE = "**Pour qu'une règle entre ici, quatre questions**"
LIMITE_D_UN_CROCHET = 10_000
DELAI_DES_COMPORTEMENTS = 15  # secondes : iCloud peut tenir un fichier déchargé


def section_des_comportements(texte):
    """(section, motif) — la section entière, ou None et ce qui ne va pas."""
    debut = texte.find(TITRE_DES_COMPORTEMENTS)
    if debut < 0:
        return None, "le titre de la section n'est plus dans la page"
    fin = texte.find("\n---", debut)
    section = (texte[debut:fin] if fin >= 0 else texte[debut:]).strip()
    numeros = [int(n) for n in re.findall(r"^(\d+)\. \*\*", section, re.MULTILINE)]
    if numeros != list(range(1, 17)):
        return None, f"la section porte les numéros {numeros}, pas 1 à 16"
    if len(section) >= LIMITE_D_UN_CROCHET:
        return None, (f"la section fait {len(section)} signes : Claude Code la "
                      f"couperait à partir de {LIMITE_D_UN_CROCHET}")
    return section, None


def le_reste_de_chaque_reponse(texte):
    """(morceaux, manques) — la porte d'entrée et les règles de chaque réponse."""
    morceaux, manques = [], []
    k = texte.find(AMORCE_DE_LA_PORTE_D_ENTREE)
    if k < 0:
        manques.append("la ligne d'entrée d'une règle (« quatre questions »)")
    else:
        fin = texte.find("\n", k)
        morceaux.append(texte[k:fin if fin >= 0 else len(texte)].strip())
    debut = texte.find(TITRE_DES_REGLES_DE_CHAQUE_REPONSE)
    if debut < 0:
        manques.append("la section « Les règles qui gouvernent chaque réponse »")
    else:
        fin = texte.find("\n---", debut)
        morceaux.append((texte[debut:fin] if fin >= 0 else texte[debut:]).strip())
    return morceaux, manques


def texte_des_regles(section, texte):
    """Ce qui se dit au démarrage : les 16, puis la porte d'entrée et les règles
    de chaque réponse — chacune dite manquante si elle l'est, et le tout tenu
    sous la limite d'un crochet, les 16 passant toujours en premier."""
    tete = "Règles communes d'Adam — à tenir pendant toute la séance.\n\n"
    morceaux, manques = le_reste_de_chaque_reponse(texte)
    complet = tete + section + "".join("\n\n" + m for m in morceaux)
    if len(complet) + 400 >= LIMITE_D_UN_CROCHET:
        manques.append(f"les règles de chaque réponse ne tiennent plus sous "
                       f"{LIMITE_D_UN_CROCHET} signes ({len(complet)}) : seules les 16 "
                       f"sont dites")
        complet = tete + section
    if manques:
        complet += ("\n\n🔴 MANQUE AU DÉMARRAGE : " + " · ".join(manques) +
                    ". Ouvre la page des règles communes (docs/facons-de-penser.md, "
                    "ou " + VAULT_PAR_DEFAUT + ") et dis-le à Adam.")
    complet += ("\n\nLes autres règles communes attendent leur moment : leur liste "
                "est en bas de docs/facons-de-penser.md, à ouvrir quand ce moment vient.")
    return complet, manques


def comportements(_donnees):
    """Dit les 16 comportements et les règles de chaque réponse, ou dit fort ce
    qui n'a pas pu être lu."""
    motifs = []
    try:
        signal.signal(signal.SIGALRM, _trop_long)
        signal.alarm(DELAI_DES_COMPORTEMENTS)
    except (ValueError, AttributeError):
        pass
    try:
        for chemin in (REGLES_COMMUNES, VAULT_PAR_DEFAUT):
            etat_page, contenu = ouvrir(chemin)
            if etat_page != EN_PLACE:
                motifs.append(f"{chemin} : {etat_page}")
                continue
            section, motif = section_des_comportements(contenu)
            if section:
                signal.alarm(0)
                dit, manques = texte_des_regles(section, contenu)
                print(dit, flush=True)
                if manques:
                    try:
                        signal.alarm(DELAI_SECOURS)
                        renoncer("règles du démarrage incomplètes — " + " · ".join(manques))
                        signal.alarm(0)
                    except TropLong:
                        pass
                return 0
            motifs.append(f"{chemin} : {motif}")
    except TropLong:
        motifs.append(f"lecture arrêtée après {DELAI_DES_COMPORTEMENTS} s : iCloud "
                      f"n'a probablement pas rendu le fichier")
    signal.alarm(0)
    dit = " · ".join(motifs)
    # ⚠️ L'ALERTE PART AVANT LA TRACE : la trace écrit dans le vault, le fichier
    # même qui vient peut-être de ne pas répondre.
    print("🔴 LES 16 COMPORTEMENTS D'ADAM N'ONT PAS PU ÊTRE LUS (" + dit + "). "
          "Avant toute chose, ouvre la page des règles communes à cette adresse : "
          + VAULT_PAR_DEFAUT + " — et dis à Adam si elle ne s'ouvre pas. "
          "En attendant : réponds en français, sans jargon, et ne lance rien "
          "avant son oui.", flush=True)
    try:
        signal.alarm(DELAI_SECOURS)
        renoncer(f"les 16 comportements n'ont pas pu être dits — {dit}")
        signal.alarm(0)
    except TropLong:
        pass
    return 0


def seance_precedente_sans_page(sid, memoire):
    """La phrase à dire si la séance d'avant a changé le dépôt sans page, ou None."""
    ici = memoire.get(sid) or {}
    avant = [s for cle, s in memoire.items()
             if cle != sid and (s.get("ouvert_a") or 0) < (ici.get("ouvert_a") or 0)]
    if not avant:
        return None
    derniere = max(avant, key=lambda s: s.get("ouvert_a") or 0)
    if not derniere.get("change") or derniere.get("page"):
        return None
    quand = datetime.datetime.fromtimestamp(derniere["ouvert_a"]).astimezone()
    return (f"⚠️ la séance précédente (ouverte le {quand:%d/%m à %H:%M}) a changé le "
            f"dépôt sans laisser de page de séance. Dis-le à Adam en une phrase et "
            f"propose de l'écrire à la prochaine pause ; le travail demandé passe "
            f"d'abord.")


def ouverture(donnees):
    sid = donnees.get("session_id") or "sans-nom"
    source = donnees.get("source") or "startup"

    m = lire_memoire()
    connue = m.get(sid)
    if not connue:
        tete, sale = empreinte()
        m[sid] = {"ouvert_a": maintenant().timestamp(), "tete": tete,
                  "sale": sale, "blocages": 0, "page": None}
        ranger_memoire(m)

    # Après un résumé de contexte, la séance a déjà commencé : lui reservir le
    # contrôle d'ouverture serait faux. Le travail CONTINUE — dire « la clôture
    # reste due » poussait à fermer au moment où Adam voulait continuer
    # (comportements 15 et 16). Le signal de contexte se réarme ici.
    if source == "compact":
        if connue is not None and connue.get("contexte_dit"):
            connue["contexte_dit"] = False
            ranger_memoire(m)
        print("séance — le contexte vient d'être résumé, le travail continue. "
              "La fermeture se fait quand Adam accepte une pause ou la demande "
              "(docs/fermeture.md).")
        return 0

    lignes = ["séance — OUVERTURE", ""]
    # ⚠️ EN TÊTE : si ce texte dépasse 10 000 signes, seuls les 2 000 premiers
    # arrivent à Claude.
    sans_page = seance_precedente_sans_page(sid, lire_memoire())
    if sans_page:
        lignes += [sans_page, ""]
    lignes += ["À poser avant tout — les pièces qui ne signalent jamais leur absence"]
    pieces = pieces_a_poser()
    manquantes = [(nom, mal) for nom, mal in pieces if mal]
    if manquantes:
        for nom, mal in manquantes:
            lignes.append(f"  · ⚠️ {nom} : {mal}")
    else:
        lignes.append("  · les quatre sont posées")

    lignes += ["", "Contrôle d'ouverture (règle 30)"]
    lignes += ["  " + l for l in controle_douverture()]
    lignes += ["", "Dispositifs du dépôt"]

    etats = dispositifs()
    fautifs = [(nom, mal) for nom, mal in etats if mal]
    for nom, mal in fautifs:
        lignes.append(f"  · ⚠️ {nom} : {mal}")
    if manquantes:
        lignes.append("  · les dispositifs ne sont pas tous en place : "
                      f"{len(manquantes)} pièce(s) à poser, dites plus haut")
    elif not fautifs:
        lignes.append(f"  · les {len(etats)} sont en place")
    else:
        lignes.append(f"  · les {len(etats) - len(fautifs)} autres sont en place")
    etat_brief, detail, _ = lire_le_brief()
    if etat_brief == "a-faire":
        lignes.append(f"  · un brief attend dans le dossier de documentation — "
                      f"sa ligne d'exécution n'est pas remplie : « {detail} »")
    elif etat_brief == "fait":
        lignes.append(f"  · ⚠️ le brief affiché a DÉJÀ ÉTÉ EXÉCUTÉ — sa ligne "
                      f"d'exécution est remplie : {detail}. Rien de neuf n'est "
                      f"venu du vault depuis : demander la tâche du jour plutôt "
                      f"que de le refaire.")
    elif etat_brief == "sans-ligne":
        lignes.append(f"  · ⚠️ impossible de dire si le brief est frais ou déjà "
                      f"fait : {detail}")
    elif etat_brief == "vide":
        lignes.append("  · 🔴 le brief S'OUVRE ET NE REND RIEN — son contenu n'est "
                      "pas descendu sur cette machine. Il n'est pas vide au vault : "
                      "le geste est dans le Finder, pas un raccourci à reposer. "
                      "Tant qu'il ne rend rien, la tâche du jour ne se lit nulle part")
    elif etat_brief == "illisible":
        lignes.append(f"  · ⚠️ le brief n'est pas lisible, et ce n'est ni absent ni "
                      f"vide : {detail}")
    elif not any(nom == "le raccourci vers le brief" for nom, _ in manquantes):
        # ⚠️ ABSENT, IL EST DÉJÀ DIT EN TÊTE, parmi les pièces à poser.
        lignes.append("  · ⚠️ le brief est ABSENT — son raccourci vers le vault ne "
                      "résout pas, il faut le reposer")

    # ⚠️ LA PORTE DE REPRISE PASSE DEVANT LES PALIERS, ET CE N'EST PAS UN
    # GOÛT DE MISE EN PAGE. Les paliers disent où en est un sujet qu'on a déjà
    # ouvert ; la porte dit ce qui attend quelqu'un, et sa première section
    # s'appelle « à la reprise, EN PRIORITÉ ». Ce qui bloque passe devant ce qui
    # avance.
    lignes += ["", "À la reprise — ce qui t'attend"]
    lignes.append(porte_de_reprise())

    # ⚠️ LES PALIERS SE DISENT AVEC LE BRIEF, PAS AVEC LES ÉCARTS. Les deux
    # répondent à « qu'est-ce qui attend quelqu'un ? » ; un écart répond à
    # « qu'est-ce qui cloche ? ». Les mélanger ferait lire un plan à reprendre
    # comme un défaut.
    lignes += ["", "Où en est chaque sujet"]
    lignes.append(paliers_des_sujets())
    lignes.append("  · avant de cadrer : la liste des tâches de la demande, en dix "
                  "lignes au plus. Si un écran change, si la base change ou s'il "
                  "y a plus de quatre tâches, le travail passe par le cadrage "
                  "complet, le dessin et un plan ; sinon il se fait directement. "
                  "Une séance qui exécute un plan s'arrête à six tâches.")
    lignes.append("  · le cadrage complet a trois contrôles : chercher ce que la "
                  "demande a de faux et ce qui se fait de mieux ailleurs · vérifier "
                  "neuf sujets (périmètre, données, parcours, échecs, droits, "
                  "services extérieurs, mots, fin, exclusions) · rattacher chaque "
                  "tâche du plan au cadrage. Texte complet : la page des règles "
                  "de dépôt.")

    # ⚠️ SA PROPRE SECTION, ET PAS AVEC LES ÉCARTS. Ces lignes-là ne sont pas
    # fausses : elles attendent quelqu'un, et personne ne les voit parce que le
    # registre ne se relit jamais en bloc. Les ranger sous « écart » ferait
    # croire à un défaut du dépôt, et le troisième contrôle, lui, sort à la
    # clôture — les deux ne parlent pas au même moment.
    lignes += ["", "Ce que le registre des décisions attend"]
    lignes.append(lignes_du_registre_en_attente())

    # ⚠️ LE POIDS DE LA PAGE D'ÉTAT, ET IL SE DIT DANS LES DEUX CAS. C'est le
    # seul surveillant machine que le vault ait : il ne se déclenche que sur une
    # séance de code, et cette limite est écrite dans le dispositif lui-même.
    lignes += ["", "Poids de la page d'état du chantier"]
    lignes.append(controle_du_poids(sid))

    lignes += ["", "Plafonds des pages de règles"]
    lignes.append(controle_des_plafonds())

    lignes += ["", RECLAMATION]
    print("\n".join(lignes))
    return 0


# ---------------------------------------------------------------------------
# Clôture
# ---------------------------------------------------------------------------

def page_de_seance(depuis):
    """Une page de séance écrite depuis l'ouverture — les journaux ne comptent pas.

    Les deux journaux automatiques ne portent pas de date en tête de leur nom :
    ils sont écartés par la seule forme du nom, sans liste à tenir à jour.

    ⚠️ UN SEUL JOUR EST ACCEPTÉ, CELUI DE L'OUVERTURE. Le jour courant figurait
    ici à côté de lui, et c'est ce qui laissait passer une page nommée du
    lendemain : le dispositif validait précisément ce que la règle interdit.
    """
    jours = {f"{jour_de_travail(datetime.datetime.fromtimestamp(depuis).astimezone()):%Y-%m-%d}-"}
    try:
        noms = os.listdir(SESSIONS)
    except OSError:
        return None
    for nom in noms:
        if not nom.endswith(".md") or not any(nom.startswith(j) for j in jours):
            continue
        try:
            if os.path.getmtime(os.path.join(SESSIONS, nom)) + 1 >= depuis:
                return nom
        except OSError:
            continue
    return None


def _dire_alerte(alerte):
    """Affiche le signal du remplissage en systemMessage, si `compteurs` en a rendu un.

    ⚠️ APPELÉE SUR LES CHEMINS DE CLÔTURE QUI NE COMPOSENT PAS LEUR PROPRE
    MESSAGE (rien touché, chantier hors d'atteinte, abandon après blocages).
    « déjà tenue » et la clôture normale composent leur liste elles-mêmes,
    avec la coupe, en un seul systemMessage — elles ne passent pas par ici.
    Sans elle, `compteurs` aurait noté l'instant de son signal (le repos
    d'une demi-heure) sans qu'aucun écran l'ait montré.
    """
    if alerte:
        print(json.dumps({"systemMessage": alerte}, ensure_ascii=False))


def mot_de_fin(seance):
    """Ce que CETTE séance a fait avancer, en une phrase par sujet — ou None.

    Elle ne parle que de ce que la séance a touché, jamais de tout
    l'historique : parcourir tous les plans lui faisait annoncer, le
    2026-09-21, un plan coupé en route que personne n'avait touché depuis cinq
    jours, en masquant tout le reste.

      · les plans dont au moins une tâche a été enregistrée depuis
        `seance["ouvert_a"]` (`couples_de_la_seance`). Pour chacun, le compte
        des enregistrements gagne, comme à l'ouverture : toutes ses tâches
        tracées dans l'historique → « état atteint : plan exécuté » ; sinon
        « coupé en route », avec la tâche où la suivante reprend (le plus
        petit numéro non tracé). Un plan qu'on ne sait pas lire se tait.
      · plus les cadrages dont la ligne « **Palier déclaré :** » porte la date
        du jour de travail (`jour_de_travail()`, la journée change à 4 h) et
        qu'un plan ci-dessus ne nomme pas déjà.

    `ouvert_a` absent → seulement les cadrages déclarés aujourd'hui. Rien à
    dire → None, et l'appelant n'ajoute aucune phrase.

    Un plan à moitié fait n'est pas un état atteint : le dire ferait croire un
    plan fini, et la séance suivante repartirait d'un état imaginaire.
    """
    phrases, deja_nommes = [], set()

    touches = couples_de_la_seance(seance)
    traces = taches_enregistrees() if touches else None
    if touches and traces is not None:
        noms_touches = {plan for plan, _n in touches}
        plans, _ = _plans_lus()
        for fichier, titre, cites, numeros, _motif in plans:
            nom = os.path.splitext(fichier)[0]
            if nom not in noms_touches or numeros is None:
                continue
            attendues = set(numeros)
            vues = traces.get(nom, set()) & attendues
            deja_nommes |= cites
            if vues >= attendues:
                phrases.append(f"état atteint : {EXECUTE} — {titre} ; "
                               f"la suivante reprend à : {SUIVANT[EXECUTE]}.")
            else:
                phrases.append(f"coupé en route : {titre}, "
                               f"{_compte_de_taches(len(vues), len(attendues))} ; "
                               f"la suivante reprend à la tâche "
                               f"{min(attendues - vues)}.")

    aujourdhui = f"{jour_de_travail():%Y-%m-%d}"
    etat, contenu = ouvrir(SPECS)
    fichiers = sorted(n for n in contenu if n.endswith(".md")) if etat == EN_PLACE else []
    for f in fichiers:
        if f in deja_nommes:
            continue
        e, c = ouvrir(os.path.join(SPECS, f))
        if e != EN_PLACE:
            continue
        declare, date = _palier_declare(c)
        if not declare or date != aujourdhui:
            continue
        titre = _titre(c, f)
        suivant = suivant_de(declare, nomme_un_ecran(c))
        if suivant is None:
            phrases.append(f"état atteint : {declare} — {titre} ; la brique est finie.")
        else:
            phrases.append(f"état atteint : {declare} — {titre} ; "
                           f"la suivante reprend à : {suivant}.")
    return " ".join(phrases) if phrases else None


def phrase_de_coupe(n):
    return (f"{n} tâches enregistrées dans cette séance — la coupe est à six : "
            f"n'en entame pas d'autre.")


def cloture(donnees):
    sid = donnees.get("session_id")

    # ⚠️ SANS IDENTIFIANT, C'EST UNE MAIN, PAS UN CROCHET — ET ELLE NE FABRIQUE
    # RIEN. Une entrée neuve inventée ici donnait une borne d'ouverture fausse,
    # et la clôture prenait alors une page de séance QUELCONQUE du jour : le
    # 2026-09-04 à 23 h 45, elle a annoncé « les trois index citaient déjà la
    # séance » alors qu'aucun ne la citait. La page se lit dans la mémoire des
    # étapes, jamais dans le dossier — le correctif déjà appliqué au marquage
    # du brief.
    if not sid:
        page, motif = page_de_cette_seance()
        if page:
            print(f"clôture à la main — la séance en cours a déjà sa page : "
                  f"« {page} ». Rien à réclamer, rien de déposé.")
        else:
            print(f"clôture à la main — {motif}. Elle ne devine pas de page à "
                  f"la place du crochet : relancer la clôture par une pause de "
                  f"la séance, ou donner le nom de la page à "
                  f"« brief-execute ».")
        return 0

    m = lire_memoire()
    seance = m.get(sid)

    if not seance:
        # Séance ouverte avant que ce dispositif existe, ou mémoire effacée : on
        # ne bloque pas sur une comparaison qu'on n'a pas. On la prend ici, pour
        # que la pause suivante ait sa référence.
        tete, sale = empreinte()
        m[sid] = {"ouvert_a": maintenant().timestamp(), "tete": tete,
                  "sale": sale, "blocages": 0, "page": None}
        ranger_memoire(m)
        return 0

    # ⚠️ LES COMPTEURS PASSENT AVANT LA SORTIE « DÉJÀ TENUE ». Une séance qui a
    # écrit sa page continue souvent de travailler — c'est même le cas le plus
    # fréquent d'une séance longue. Les ranger après la sortie les rendrait
    # muets exactement quand ils servent.
    alerte = compteurs(donnees, seance)
    ranger_memoire(m)  # l'instant du signal se retient : il se retait une demi-heure

    # ⚠️ LA COUPE NE REFUSE RIEN : elle se dit, elle ne bloque pas plus qu'avant
    # (pièce 2 du lot du 2026-09-21). `n is None` quand l'instant d'ouverture
    # manque ou que git ne répond pas ; aucune tâche enregistrée rend 0, et le
    # silence vient alors de 0 < 6. Où la suivante reprend, c'est `mot_de_fin`
    # qui le dit, sur le chemin où la page apparaît.
    n = taches_de_la_seance(seance)
    coupe = None
    if n is not None and n >= COUPE_EN_TACHES:
        coupe = phrase_de_coupe(n)

    if seance.get("page"):
        # ⚠️ UN SEUL systemMessage, COMME LA CLÔTURE NORMALE. Deux appels à
        # `print` sur ce chemin, un pour l'alerte et un pour la coupe, en
        # perdaient un des deux au tour où les deux tombent ensemble — c'est
        # le correctif du 2026-09-21, tour 1.
        dit = []
        if alerte:
            dit.append(alerte)
        if coupe and not seance.get("coupe_dite"):
            seance["coupe_dite"] = True
            ranger_memoire(m)
            dit.append(coupe)
        if dit:
            print(json.dumps({"systemMessage": "\n".join(dit)}, ensure_ascii=False))
        return 0  # déjà tenue : une séance ne bloque qu'une fois

    tete, sale = empreinte()
    change = (tete, sale) != (seance.get("tete"), seance.get("sale"))
    # Noté à chaque pause, pour la trace de fin de séance : elle se déclenche à
    # la fermeture, parfois des heures plus tard, et n'a plus le droit de lire
    # l'état du dépôt à ce moment-là — il mélangerait cette séance et la suivante.
    seance["change"] = change
    ranger_memoire(m)
    if not change:
        _dire_alerte(alerte)
        return 0  # rien touché : cette séance ne doit pas de page

    if not os.path.isdir(SESSIONS):
        # Bloquer sur une exigence qu'on ne peut pas satisfaire enfermerait la
        # séance. Le chantier hors d'atteinte est justement le cas où personne ne
        # verra le trou : il se dit ici.
        seance["page"] = "chantier hors d'atteinte"
        ranger_memoire(m)
        renoncer("le dépôt a changé mais le chantier est hors d'atteinte — "
                 "aucune page de séance n'a pu être réclamée")
        # La coupe se dit ici aussi, dans le même systemMessage que le signal :
        # sans page, `mot_de_fin` n'a pas d'instant où parler, et la coupe
        # serait sinon repoussée à la pause suivante.
        if coupe and not seance.get("coupe_dite"):
            seance["coupe_dite"] = True
            ranger_memoire(m)
            alerte = "\n".join(x for x in (alerte, coupe) if x)
        _dire_alerte(alerte)
        return 0

    ecrite = page_de_seance(seance["ouvert_a"])
    if ecrite:
        seance["page"] = ecrite
        # L'instant compte : c'est lui qui dit, plus tard, quelle page est celle
        # de LA séance en cours — la plus récemment apparue, et aucune autre.
        seance["page_a"] = maintenant().timestamp()
        # ⚠️ ICI, ET PAS À LA FERMETURE. La page vient d'apparaître : c'est le
        # seul instant où la séance est encore vivante ET où il y a une page à
        # citer. Un index qui n'a pas trouvé sa section peut donc se réparer
        # dans la foulée — déposé à la fermeture, le trou se découvrirait des
        # jours plus tard, ce qui est exactement le défaut qu'on corrige.
        resume, motifs, manques = lignes_dindex(ecrite)
        # Le repli des piles, à côté des trois lignes d'index (pièce 10 du
        # cadrage du 2026-09-21) : la même occasion, le seul instant où le
        # dépôt est dans son état final et où la séance est encore vivante.
        repli = repli_des_piles()
        # Le compte part avec son motif jusque dans la trace : « 1 sur 3 » tout
        # seul oblige à chercher lequel a manqué, et personne ne cherche.
        seance["index"] = (resume + (" — " + " · ".join(manques) if manques else "")
                            + "\n  · " + repli)
        ranger_memoire(m)
        # Le compte part avec son motif, et il part MÊME QUAND TOUT VA BIEN
        # (règle commune 31) : « 2 sur 3 » et « 3 sur 3 » doivent se distinguer
        # sans aller vérifier, sinon un silence ressemble à un succès.
        for manque in manques:
            renoncer(f"lignes d'index — {manque}")

        # ⚠️ ICI AUSSI, ET POUR LA MÊME RAISON QUE LES LIGNES D'INDEX. C'est le
        # seul instant où le dépôt est dans son état final ET où la séance est
        # encore vivante : un écart annoncé maintenant se répare dans la foulée,
        # annoncé à la fermeture il se découvrirait des jours plus tard. Une
        # fois par séance, comme tout ce qui se passe dans cette branche.
        registre = controle_du_registre()

        dit = []
        if resume:
            dit.append(resume + "".join(f"\n  · {m}" for m in motifs))
        dit.append(repli)
        # Il sort même sans écart (règle commune 31) : « aucun écart » et « il
        # n'a pas tourné » doivent se distinguer sans aller vérifier.
        dit.append(registre.strip())
        # ⚠️ ICI, ET PAS AILLEURS. C'est le seul instant où la page existe : nommer
        # l'état atteint avant elle daterait une chose qui n'existe pas encore.
        # Elle peut n'avoir rien à dire — aucun plan touché, aucune déclaration
        # du jour — et alors n'ajoute aucune phrase.
        mot = mot_de_fin(seance)
        if mot:
            dit.append(mot)
        if coupe and not seance.get("coupe_dite"):
            seance["coupe_dite"] = True
            ranger_memoire(m)
            dit.append(coupe)
        if alerte:
            dit.append(alerte)
        print(json.dumps({"systemMessage": "clôture — " + "\n".join(dit)},
                         ensure_ascii=False))
        return 0

    # ⚠️ ELLE NE BLOQUE PLUS (comportement 16, validé par Adam le 2026-11-19 :
    # « la clôture ne m'interrompt jamais en plein travail »). Le blocage partait
    # à la première pause après un changement du dépôt, donc en plein travail.
    # La page s'écrit quand Adam accepte la pause proposée (comportement 15) ; dès
    # qu'elle apparaît, la branche ci-dessus fait le reste, à la pause suivante.
    # Une séance qui finit sans page le laisse dans la trace (règle commune 31).
    if not seance.get("sans_page_dit"):
        seance["sans_page_dit"] = True
        ranger_memoire(m)
        renoncer("le dépôt a changé et la page de séance n'existe pas encore — "
                 "la clôture ne la réclame plus en plein travail")
    _dire_alerte(alerte)
    return 0


SEUIL_DE_CONTEXTE = 400_000


def signal_de_contexte(donnees):
    """La phrase à dire à CLAUDE quand le contexte devient gros, ou None.

    Comportement 15, validé par Adam le 2026-11-19 : proposer de compacter à une
    pause naturelle, jamais en pleine réflexion ni en plein design ; en pleine
    construction, finir l'étape puis proposer une séance neuve avec une note de
    reprise. Une fois tant que le contexte reste au-dessus du seuil ; il se
    RÉARME dès qu'il redescend (après un résumé). Seuil en jetons : il ne dépend
    pas de la table des fenêtres. Environ 0,4 s de lecture de la transcription.
    """
    m = lire_memoire()
    seance = m.get(donnees.get("session_id"))
    if not seance:
        return None
    _part, jetons, _modele = remplissage(donnees.get("transcript_path"))
    if not jetons:
        return None
    if jetons < SEUIL_DE_CONTEXTE:
        if seance.get("contexte_dit"):
            seance["contexte_dit"] = False
            ranger_memoire(m)
        return None
    if seance.get("contexte_dit"):
        return None
    seance["contexte_dit"] = True
    ranger_memoire(m)
    return (f"le contexte de cette séance dépasse {SEUIL_DE_CONTEXTE // 1000} 000 jetons. "
            f"À la prochaine pause naturelle (une étape finie, un choix validé), propose "
            f"à Adam de compacter — jamais en pleine réflexion ni en plein design ; en "
            f"pleine construction, finis l'étape puis propose une séance neuve avec une "
            f"note de reprise (comportement 15).")


def avant_message(donnees):
    """Crochet du message d'Adam (UserPromptSubmit) : le signal de contexte, vu par
    Claude seul (additionalContext), jamais affiché comme une alerte."""
    dit = signal_de_contexte(donnees)
    if dit:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                                 "additionalContext": dit}},
                         ensure_ascii=False))
    return 0


def apres_outil(donnees):
    """La coupe à six, dite ENTRE DEUX TÂCHES — juste après qu'un sous-agent
    a rendu la main, ou qu'une commande a enregistré.

    Une exécution menée d'un seul tenant n'atteint la pause du crochet de fin
    de tour qu'après sa septième tâche : c'est ce que la séance du 2026-09-21
    a trouvé. Même phrase que la clôture, dite une fois par séance — les deux
    chemins partagent `coupe_dite`. Elle ne bloque rien.
    """
    outil = donnees.get("tool_name") or ""
    commande = (donnees.get("tool_input") or {}).get("command") or ""
    if outil not in ("Agent", "Task") and not (outil == "Bash" and "git commit" in commande):
        return 0  # rien n'a pu être enregistré : on ne lit pas git pour rien
    m = lire_memoire()
    seance = m.get(donnees.get("session_id"))
    if not seance or seance.get("coupe_dite"):
        return 0
    n = taches_de_la_seance(seance)
    if n is None or n < COUPE_EN_TACHES:
        return 0
    seance["coupe_dite"] = True
    ranger_memoire(m)
    dit = phrase_de_coupe(n)
    print(json.dumps({"systemMessage": dit,
                      "hookSpecificOutput": {"hookEventName": "PostToolUse",
                                             "additionalContext": dit}},
                     ensure_ascii=False))
    return 0


# ---------------------------------------------------------------------------

def etat():
    print(f"dépôt                : {DEPOT}")
    for ligne in controle_douverture():
        print(f"  {ligne}")
    for nom, mal in dispositifs():
        print(f"{nom:<38} : {mal or 'en place'}")
    etat_brief, detail, _ = lire_le_brief()
    dit = f"{etat_brief} — {detail}" if detail else etat_brief
    print(f"{'le brief du jour':<38} : {dit}")
    m = lire_memoire()
    print(f"séances en mémoire   : {len(m)}")
    for sid, s in list(m.items())[-3:]:
        quand = datetime.datetime.fromtimestamp(s.get("ouvert_a", 0)).astimezone()
        print(f"  · {quand:%Y-%m-%d %H:%M} · blocages {s.get('blocages', 0)} "
              f"· page {s.get('page') or 'pas écrite'}")
    return 0


MODES = {"ouverture": ouverture, "comportements": comportements,
         "cloture": cloture, "apres-outil": apres_outil,
         "avant-message": avant_message}

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "etat"
    try:
        if mode == "palier":
            # Écrit dans un fichier du dépôt (docs/superpowers/specs), jamais
            # dans le vault — pas les fichiers iCloud pour lesquels la
            # minuterie existe.
            sys.exit(declarer_palier(*sys.argv[2:4]))
        if mode in ("etat", "brief-execute"):
            # ⚠️ DEUX COMMANDES QUI TOUCHENT LE VAULT, ET LA MÊME MINUTERIE QUE
            # LE RESTE. `brief-execute` ÉCRIT dans le brief du vault, `etat` le
            # LIT : ce sont exactement les fichiers iCloud pour lesquels la
            # minuterie de sortie en temps borné existe — et les deux
            # sortaient avant qu'elle soit armée. Trouvé le 2026-09-10, à la
            # relecture large du lot.
            try:
                signal.signal(signal.SIGALRM, _trop_long)
                signal.alarm(DELAI_MAX)
            except (ValueError, AttributeError):
                pass  # pas de minuterie ici : on continue sans elle, sans rien dire de faux
            resultat = etat() if mode == "etat" else marquer_le_brief(
                sys.argv[2] if len(sys.argv) > 2 else None)
            signal.alarm(0)
            sys.exit(resultat)
        donnees = {}
        try:
            brut = sys.stdin.read()
            donnees = json.loads(brut) if brut.strip() else {}
        except ValueError:
            pass
        # ⚠️ IL REND LA MAIN AU LIEU DE SE TAIRE. Deux fois le 2026-09-05, la
        # clôture a tenu onze minutes sans rien écrire et sans rien dire : un
        # dispositif qui tient une séance en otage est pire que pas de
        # dispositif. Il ne répare pas la cause, il la rend AUDIBLE.
        try:
            signal.signal(signal.SIGALRM, _trop_long)
            signal.alarm(DELAI_MAX)
        except (ValueError, AttributeError):
            pass  # pas de minuterie ici : on continue sans elle, sans rien dire de faux
        # ⚠️ UN MODE INCONNU SE TAIT. Il lançait l'ouverture : un réglage plus récent
        # que le programme aurait récité l'ouverture à chaque message d'Adam.
        action = MODES.get(mode)
        if action is None:
            signal.alarm(0)
            sys.exit(0)
        resultat = action(donnees)
        signal.alarm(0)
        sys.exit(resultat)
    except TropLong:
        raison = (f"mode « {mode} » — la main a été rendue après {DELAI_MAX} "
                   f"secondes sans réponse. Rien n'a été écrit. La cause la "
                   f"plus probable est un fichier du vault qu'iCloud "
                   f"rematérialise : l'ouvrir une fois dans le Finder")
        # ⚠️ LE SECOURS N'EST PAS PROTÉGÉ PAR DÉFAUT : `renoncer()` écrit
        # D'ABORD dans le vault (le journal du mois), donc dans le fichier même
        # qui vient probablement de tenir la minuterie principale 90 secondes.
        # Sans garde ici, ce chemin retombe dans le blocage qu'il existe pour
        # rendre audible — silencieusement, cette fois, puisque l'alarme
        # d'origine ne se redéclenche pas d'elle-même. On la réarme, courte,
        # pour ce seul appel.
        try:
            signal.alarm(DELAI_SECOURS)
            renoncer(raison)
            signal.alarm(0)
        except TropLong:
            # Le secours a bloqué à son tour — vraisemblablement le même
            # fichier du vault. Plus aucune minuterie ne protège ce chemin :
            # on écrit directement là où rien ne peut bloquer (REPLI, un
            # fichier du dépôt, jamais du vault), sans repasser par le journal.
            try:
                with open(REPLI, "a", encoding="utf-8") as f:
                    f.write(_ligne_de_renoncement(
                        raison + " — le secours a bloqué à son tour, écrit "
                        "en repli direct") + "\n")
            except OSError:
                pass  # plus rien à tenter : gêner une séance serait pire
        except Exception:
            pass
        sys.exit(0)
    except Exception as e:
        # ⚠️ L'ALARME PEUT ENCORE COURIR ICI, ET C'EST CE QUI LA REND NON
        # RATTRAPÉE. Une exception venue d'une fonction de mode laisse
        # `signal.alarm(DELAI_MAX)` armé — la ligne qui l'aurait désarmée,
        # juste après l'appel, n'est jamais atteinte. Sans ce désarmement, le
        # `renoncer()` ci-dessous peut se faire couper par sa PROPRE minuterie :
        # une TropLong que ce bloc-ci ne rattrape pas, donc un traceback et une
        # sortie non nulle depuis un crochet. Trouvé le 2026-09-10, à la
        # relecture large du lot ; on la désarme avant d'écrire quoi que ce soit.
        try:
            signal.alarm(0)
        except (ValueError, AttributeError):
            pass
        # L'erreur se dit au lieu d'être avalée. Elle ne remonte pas pour autant :
        # ce dispositif ne casse jamais une séance, il la tient.
        try:
            renoncer(f"erreur en mode « {mode} » : {type(e).__name__} — {e}")
        except Exception:
            pass
        sys.exit(0)
