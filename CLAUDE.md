# CLAUDE.md — <nom du projet>

> **Les 16 comportements validés par Adam et les règles communes qui valent pour chaque réponse arrivent à chaque démarrage et après chaque résumé**, dits par le programme de séance, qui alerte s'il n'a pas pu les lire. **Les autres règles communes attendent leur moment** : leur liste est en bas de `docs/facons-de-penser.md`, à ouvrir quand ce moment vient — un raccourci vers le vault ; dans une copie de travail git, où il n'existe pas : `~/Library/Mobile Documents/com~apple~CloudDocs/Oumami Vault/00-systeme/facons-de-penser.md`. Le déroulé d'un travail dans le dépôt — cadrage, dessin, plan, sous-agents, capture au lieu des tests — vit dans la page des règles de dépôt, posée à côté, et se lit à l'ouverture d'une séance de code. **Le chantier (`docs/wiki/`) ne se lit pas au démarrage**, seulement quand la tâche demande pourquoi quelque chose a été décidé.

## Ce qui est validé ici

@docs/choix-valides.md

## Où s'écrit quoi

| Ce qu'on écrit | Où |
|---|---|
| Une règle de produit, dans sa forme finale | le fichier de règles de son domaine, s'il en a un |
| Un choix validé par Adam | `docs/choix-valides.md` — une allure seulement à la fin du travail, quand il l'a validée |
| Une règle propre à ce dépôt — principe, périmètre, stack, convention | ce fichier |
| Le motif d'une règle, l'historique d'une décision | `docs/wiki/decisions/` |
| Une décision rendue en séance | `docs/wiki/registre-des-decisions.md`, par la séance elle-même |
| L'avancement, le compte-rendu d'une séance | `docs/wiki/sessions/` |
| Le métier du projet | le savoir stable du vault, hors de ce dépôt |
| La spec et la cartographie technique | ce dépôt |

Ce fichier ne change que quand une règle change : aucun paragraphe daté, aucun compte-rendu.

## Conventions de travail

- Une séance = une brique livrable : partir d'un état qui marche, livrer un état qui marche.
- **Un brief exécuté ne se modifie plus ; un nouveau besoin fait un nouveau brief.** Un brief dont la ligne d'exécution est vide a le droit de grandir ; un brief marqué exécuté part au cimetière tel quel.
- **Un commit qui ne pose qu'une règle le dit dans son titre.**
- Un enregistrement qui exécute une tâche d'un plan porte sa ligne de pied (`Tâche : <numéro> — <nom du plan>`) ; le détail est dans la page de fermeture.
- Migrations versionnées dans le dépôt, jamais de modification de schéma à la main.
- **Un choix qui surgit en codant** se pose comme une option, en ce qu'Adam fera différemment ; s'il ne se dit pas comme ça, je le tranche seul et je l'inscris au marquage de la fermeture (comportement 14). Plusieurs cas à comparer : l'application tourne devant Adam plutôt qu'une deuxième explication.
- **Une orientation ne se tranche pas au milieu d'une séance de code** : elle se note et attend un cadrage ou une séance vault. Se tranche en codant : un nom de variable, un choix réversible. **Une correction d'allure demandée par Adam sur un travail en cours n'est pas une orientation : elle se fait dans la séance**, un réglage à la fois, sans toucher au reste (comportements 2, 7 et 8).
- **Tout s'enregistre au bouton — sauf sur une page de réglages, où chaque changement s'enregistre quand on quitte le champ.** Une page de réglages est un écran où l'on corrige des faits déjà posés, jamais un écran qui crée quelque chose. Ses actions ne redirigent pas, elles rendent un résultat, et **un mot bref près du champ dit que l'enregistrement a eu lieu** — jamais une fenêtre, jamais une page qui change. Un champ texte s'enregistre à la sortie du champ (et sur Entrée) ; une date, une liste, un bouton à positions s'enregistrent au changement, puisque le choix est la sortie. La liste des champs qu'une action accepte est fermée dans l'action.
- Langue de l'interface : français. Identité visuelle : non prioritaire en v1.
- **Aucun instrument neuf** (programme, crochet, contrôle) tant que la règle qu'il tiendrait n'a pas été enfreinte deux fois sans lui ; un contrôle qui a menti deux fois se retire dans la séance qui le constate, et ne revient que par un cadrage qui nomme ce qu'il protégeait.

## La séance

- **L'ouverture** est dite par un programme du dépôt au démarrage : le contrôle d'avant-code (rien en attente, sur `main`, à jour, aucune copie en trop — si l'un manque, on le dit avant de commencer), l'état des dispositifs, ce qui attend, où en est chaque brique. Le brief se lit seulement s'il n'est pas encore exécuté.
- **Une séance peut être longue.** Quand le contexte devient gros (le programme le signale), je propose de compacter à une pause naturelle — une étape finie, un choix validé —, jamais en pleine réflexion ni en plein design ; en pleine construction, je finis l'étape puis je propose une séance neuve avec une note de reprise (comportement 15).
- **La fermeture n'interrompt jamais le travail** (comportement 16). Quand une étape livrée est finie et que le dépôt a changé, je la propose **en une phrase** ; jamais en pleine réflexion, en plein design ou en pleine construction. Si Adam accepte, ou s'il la demande : **ouvrir `docs/fermeture.md`**, qui dit ce qui s'écrit et où. Une séance qui n'a rien changé au dépôt ne doit pas de page.
- **Une séance d'exécution s'arrête à six tâches enregistrées.**

## La carte du code

Une carte des liens du dépôt vit dans `graphify-out/`, reconstruite seule à chaque commit. Avant d'ouvrir des fichiers un par un pour comprendre un branchement : `graphify query "<question>"` · `graphify path "<A>" "<B>"` · `graphify explain "<concept>"`. `graphify-out/GRAPH_REPORT.md` sert aux revues d'architecture larges, jamais en première intention.

## Ce projet

L'app de facturation d'Oumami Records (association loi 1901) : redevances, concerts, acomptes, avoirs. Elle tourne sur le Mac d'Adam, seul utilisateur, et s'ouvre par l'icône « Facturation Oumami » (dossier Applications, fabriquée par `lanceur/fabriquer-app.sh`) ou par `Facturation.command` : `lanceur/lancer.sh` la démarre en arrière-plan sur le port 5170, la redémarre si son code a changé, journal dans `~/Library/Logs/Oumami Facturation.log`. Cadrage : `docs/superpowers/specs/2026-11-30-facturation-redevances-design.md`.

- **Données** : base SQLite dans `~/Library/Application Support/Oumami Facturation/`, hors du dépôt ; schéma par migrations dans `facturation/migrations/`.
- **Rangement** : les PDF sur le NAS (`/Volumes/Oumami_Records/Comptabilité/Factures/<AAAA>/`, un dossier par année, chaque nom de fichier sous la forme `<numéro> — Facture — <client>` ; joignable par Tailscale) ; une seule page dans le vault, `01-label/finances/factures.md`, réécrite entière par l'app et jamais à la main.
- **Sauvegarde** : après chaque validation, paiement ou avoir, la base est copiée sur le NAS dans `Comptabilité/Sauvegarde de l'app de facturation/` (`facturation.db` à jour, plus une copie par mois). Pour la restaurer, recopier `facturation.db` dans `~/Library/Application Support/Oumami Facturation/`.
- **Règles qui ne bougent pas** : numéro `AAAA-NNN` sans trou ; une facture validée ne se modifie plus (déclencheurs SQL) ; une erreur se corrige par un avoir ; le numéro de TVA FR87… n'apparaît nulle part tant que les impôts ne l'ont pas confirmé.
- **Stack** : Python ≥ 3.12 par `uv`, Flask, Jinja2, PDF par Chrome sans fenêtre. Tests : `uv run pytest -q`.

*Ce qui ne suit pas un dépôt d'une machine à l'autre, et comment brancher un dépôt neuf : `LISEZ-MOI.md`.*
