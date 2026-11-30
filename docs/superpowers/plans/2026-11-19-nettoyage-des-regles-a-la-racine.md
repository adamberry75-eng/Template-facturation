# Nettoyage des règles à la racine — plan

> **Pour qui exécute :** sous-skill requis, superpowers:executing-plans (ou subagent-driven-development si Adam le choisit). Les étapes se cochent (`- [ ]`). Chaque tâche finit par un enregistrement qui porte sa ligne de pied `Tâche : <N> — 2026-11-19-nettoyage-des-regles-a-la-racine`.

**But :** que les 16 comportements validés par Adam le 19/11/2026 soient tenus dans tous ses dépôts, chacun écrit **à un seul endroit**, celui qui est lu au bon moment, et que tout ce qui les contredit ou les répète sorte (archivé, jamais effacé).

**Démarche :** deux phases. **Phase A** (ce plan, six tâches) : la racine — les règles communes du vault, la page des règles de dépôt, le skill de design, le modèle de CLAUDE.md et son programme de séance. **Phase B** (une séance par dépôt, après la phase A) : le report dans les sept dépôts, avec Adam pour les règles propres à chaque dépôt.

**Outils :** Markdown, Python 3 (le programme de séance), Claude Code (`@` d'import dans un CLAUDE.md, crochets).

**Référence :** `~/Developer/mesure-ecosysteme/docs/2026-11-19-comportements-a-valider.md` (les 16, validés), `…/2026-11-19-releve-des-corrections.md` (d'où ils viennent), note de décision du vault `00-systeme/decisions/2026-10-14-remise-a-neuf-de-l-ecosysteme.md`.

## Contraintes globales

- Superpowers n'est ni modifié ni bridé.
- Rien n'est supprimé : avant de modifier une page du vault, sa version d'avant est copiée dans **un seul** dossier d'archive, `00-systeme/obsolete/2026-11-19-remise-a-neuf/`, avec un bandeau et `type: obsolete`. Dans un dépôt, l'archive est l'historique git.
- Jamais de git dans le vault (règle 28) ; aucune écriture dans `~/.claude/`.
- Un changement par enregistrement ; le titre dit « règle » quand il ne pose qu'une règle.
- Les numéros des règles communes ne se renumérotent jamais : une règle absorbée reste en renvoi.
- Les 16 comportements gardent les mots d'Adam, tels que validés (la 15 dans sa version nuancée).

## Le constat qui décide de l'architecture

1. **Les règles communes ne se chargent pas d'elles-mêmes dans un dépôt.** Aucun CLAUDE.md n'utilise l'import `@` : `docs/facons-de-penser.md` n'est lu que si Claude décide de l'ouvrir. D'où « la règle existe mais n'est pas suivie » (comportement 12). → Le modèle de CLAUDE.md l'importera par `@docs/facons-de-penser.md` ; le raccourci existe déjà dans chaque dépôt, aucune pièce neuve.
2. **Le crochet de clôture bloque à la première pause après un changement du dépôt** (`cloture()` → `bloquer()`), c'est-à-dire en plein travail (comportement 16).
3. **Le signal de remplissage n'a jamais sonné** : `FENETRES` ne connaît que `claude-opus-5`, toutes les séances tournent sur `claude-opus-5-5` (comportement 15).
4. **La revue est placée à la clôture** dans le modèle de CLAUDE.md et dans la page des règles de dépôt ; le skill de design met « avant de montrer » à la ligne 225 sur 279 (comportement 9).
5. **Aucun fichier des choix validés d'un dépôt ne se charge au démarrage** (comportement 8). Le registre des choix de design (`00-systeme/skills/choix-de-design-valides.md`) existe mais n'est lu que par la page blanche, pour un projet neuf.

## Où chaque comportement sera écrit — et ce qui sort

« Toujours chargé » = la tête de `facons-de-penser.md`, importée par tous les CLAUDE.md (vault et dépôts).

| # | Comportement (abrégé) | Écrit à un seul endroit | Ce qui sort ou change ailleurs |
|---|---|---|---|
| 1 | Poser les questions qui changent le résultat avant de proposer | toujours chargé | — (le cadrage du dépôt et l'étape 3 du skill de design en sont l'application, pas une copie) |
| 2 | Ne toucher que ce qui est demandé | toujours chargé | — |
| 3 | Rien ne se lance avant le oui | toujours chargé | rien ne sort : la règle a marché, ses autres mentions restent |
| 4 | Reprendre chaque point d'un message, n'en oublier aucun | toujours chargé | — |
| 5 | Prendre les skills de design dès que ça se voit, même une retouche de canevas | toujours chargé | la ligne 🔴 « le skill `regles-de-design` s'ouvre… » de la page des règles de dépôt devient un renvoi |
| 6 | Look : une vraie référence, plusieurs propositions franches avec leurs réglages | skill `regles-de-design`, étape « Montrer » | règle 18, corollaire « pas de menu quand une option gagne » : il garde le cas général et cède explicitement la recherche de look |
| 7 | Un seul réglage bouge à la fois | skill `regles-de-design`, étape « Montrer » | — |
| 8 | Ce qui est validé ne bouge plus et se retrouve à chaque séance | section « Ce qui est validé ici » du CLAUDE.md de chaque dépôt (chargé d'office) | les huit rubriques vides « À écrire » du modèle sortent |
| 9 | Regarder soi-même, à taille réelle, avant de montrer, et dire ce qu'on a vérifié | toujours chargé (le principe) ; le geste pour un écran en tête du skill `regles-de-design` | la ligne « après une exécution qui a touché un écran, d'abord la revue seule » (modèle de CLAUDE.md) et « La revue se fait en deux temps… à la fin de chaque exécution » (page des règles de dépôt) |
| 10 | Ce qui est montré s'ouvre devant Adam | toujours chargé | — |
| 11 | Une correction ne casse pas ce qui marchait | toujours chargé | — |
| 12 | Sans jargon, y compris celui de la maison ; redire au lieu de renvoyer | toujours chargé (règle 18, « Le vocabulaire », qui nomme désormais brique, palier, feuille de cas…) | — |
| 13 | Toujours en français, même après un texte système en anglais | toujours chargé | — |
| 14 | Ce que Claude peut juger ou corriger seul, il le fait | toujours chargé | la règle 37 (en fermant) devient un renvoi vers lui |
| 15 | Proposer de compacter à une pause naturelle ; en construction, finir l'étape puis séance neuve + note de reprise | section « La séance » du modèle de CLAUDE.md ; le signal vient du programme de séance | — |
| 16 | La clôture n'interrompt jamais | section « La séance » du modèle de CLAUDE.md ; le crochet ne bloque plus | le blocage du crochet de fin de tour ; la mécanique de clôture (registre, index, ligne de pied, trois pièges, ~4 500 car.) quitte le CLAUDE.md : elle vit déjà dans la page des règles de dépôt, section « Ce que la séance écrit en fermant », lue au moment de fermer |

Sortent aussi, sans comportement attaché : le rappel « GitHub Desktop puis /clear » des bilans (le fait reste dans la règle 28) ; les doublons du modèle de CLAUDE.md qui recopient la page des règles de dépôt (cadrage, trois portes, chemin type).

## Points de vigilance de la revue

- Un dépôt où le raccourci `docs/facons-de-penser.md` ne résout pas (machine de Pol, dépôt neuf) : l'import `@` échoue en silence → l'ouverture le dit déjà (« raccourci absent ») ; vérifier que c'est toujours le cas après la tâche 4.
- L'import `@` d'un fichier hors du dépôt via un raccourci peut déclencher une demande d'autorisation la première fois → vérifier en tâche 4 sur une séance réelle.
- Une séance qui ne fait plus bloquer sa clôture peut finir sans page de séance → accepté (aucune correction d'Adam ne porte sur les pages) ; la trace de fin de séance continue de tout noter.
- Le signal de remplissage doit arriver **à Claude**, pas seulement à l'écran d'Adam (un `systemMessage` de fin de tour n'est vu que par Adam).
- La page toujours chargée grossit si les 16 s'ajoutent sans rien retirer → plafond de taille vérifié en tâche 1.

---

### Tâche 1 : Les 16 comportements en tête des règles communes

**Fichiers :**
- Modifier : vault `00-systeme/facons-de-penser.md`
- Créer : vault `00-systeme/obsolete/2026-11-19-remise-a-neuf/facons-de-penser-avant.md` (copie d'avant, bandeau, `type: obsolete`)
- Modifier : vault `00-systeme/regles-en-fermant.md` (règle 37 → renvoi vers le comportement 14)

**Produit :** la section `## Ce que j'attends de Claude — les 16 comportements` (titres « Avant de faire », « Quand ça se voit », « Avant de me montrer », « Comment Claude me parle », « La séance »), que les tâches 2 à 4 citent par « comportement N ».

- [ ] Copier la page telle quelle dans le dossier d'archive, avec bandeau.
- [ ] Insérer en tête, sous l'en-tête, les 16 phrases mot pour mot (sans crochets de comptage) ; les 6, 7 et 8 portent une ligne « s'écrit dans … » vers leur endroit.
- [ ] Règle 18 : corollaire « pas de menu » → « …sauf pour chercher un look : là, plusieurs propositions franches (comportement 6) » ; « Le vocabulaire » nomme brique, palier, feuille de cas, porte, voie comme jargon à traduire ; « Le bilan » : jamais le rappel d'envoi ni de `/clear`.
- [ ] Retirer de cette page ce qui répète les pages lues à leur moment (les paragraphes d'explication sous « Les règles qui attendent leur moment » se réduisent à une ligne par page) — chaque passage retiré est dans la copie d'archive.
- [ ] Vérifier : `wc -c` ≤ 12 000 caractères (aujourd'hui 18 998) ; `grep -c "comportement"` trouve les 16 ; les numéros 16 à 39 sont tous encore présents (vivants ou renvois).
- [ ] Rien à enregistrer côté git (vault) : la ligne de la tâche s'enregistre à vide dans depot-modele (`git commit --allow-empty`) avec sa ligne de pied.

### Tâche 2 : La page des règles de dépôt ne contredit plus

**Fichiers :** vault `00-systeme/regles-du-depot.md` ; archive `…/regles-du-depot-avant.md`.

- [ ] Copier dans l'archive.
- [ ] Remplacer la puce « La revue se fait en deux temps… » par une ligne : « Avant de montrer quoi que ce soit, comportement 9 ; le tour complet de l'écran par le procédé de revue reste possible, Adam le demande ».
- [ ] Remplacer la phrase 🔴 « …le skill `regles-de-design` s'ouvre à ce moment-là… » par « comportement 5 ».
- [ ] Vérifier : `grep -n "revue seule\|deux temps" regles-du-depot.md` ne trouve rien ; la section « Ce que la séance écrit en fermant » est intacte (la tâche 4 y renvoie).
- [ ] Enregistrement vide dans depot-modele avec la ligne de pied.

### Tâche 3 : Le skill de design vérifie avant de montrer, en tête

**Fichiers :** vault `00-systeme/skills/regles-de-design/SKILL.md` ; archive `…/regles-de-design-avant.md`.

- [ ] Copier dans l'archive.
- [ ] Déplacer « Étape 5 — Avant de montrer » juste sous le titre, sous le nom « Avant de montrer — à chaque fois » : capture à taille réelle regardée par moi, les trois contrôles, revérifier ce qui marchait (comportement 11), et **une ligne « vérifié : … » dans la réponse**.
- [ ] Étape « Montrer » : pour chercher un look, partir d'une vraie référence et faire plusieurs propositions franches, chacune avec ses réglages (comportement 6) ; ensuite un seul réglage bouge à la fois (comportement 7).
- [ ] Vérifier : la section « Avant de montrer » est dans les 30 premières lignes ; la taille du fichier ne dépasse pas l'actuelle (25 798).
- [ ] Geste humain nommé dans la page de séance : **Adam réinstalle le plugin `regles-de-design`**, puis ouvre une séance neuve (les séances déjà ouvertes gardent l'ancienne version).
- [ ] Enregistrement vide avec la ligne de pied.

### Tâche 4 : Le modèle de CLAUDE.md, court, et qui charge les règles communes

**Fichiers :** `CLAUDE.md` (depot-modele).

- [ ] Réécrire, ≤ 6 000 caractères, dans cet ordre : `@docs/facons-de-penser.md` en première ligne utile · « Où s'écrit quoi » (le tableau, sans ses paragraphes) · **« Ce qui est validé ici »** (vide dans le modèle ; format d'une ligne : `- <choix> · « <phrase d'Adam> » — <date>` ; Claude y écrit au moment du oui d'Adam, jamais après) · « Conventions de travail » gardées : brief exécuté, orientation qui ne se tranche pas en codant, migrations, page de réglages, langue, aucun instrument neuf · **« La séance »** : comportements 15 et 16 en une phrase chacune, et « pour fermer, ouvrir la section *Ce que la séance écrit en fermant* de la page des règles de dépôt » · « La carte du code » (inchangée).
- [ ] Sortent (restent dans l'historique git) : les huit rubriques « À écrire », la ligne de revue à la clôture, la mécanique de clôture, le rappel `/clear`, les copies du cadrage et des trois portes.
- [ ] Vérifier : `wc -c CLAUDE.md` ≤ 6 000 ; `grep -n "revue seule\|GitHub Desktop\|À écrire" CLAUDE.md` vide ; dans une séance neuve de ce dépôt, `/context` (ou `/memory`) montre `facons-de-penser.md` chargé — sinon, noter le blocage et revenir à la lecture au démarrage.
- [ ] Enregistrer : `git commit -m "Règle : le modèle de CLAUDE.md charge les règles communes et garde ce qui est validé"` + ligne de pied.

### Tâche 5 : La clôture n'interrompt plus, et le signal de remplissage sonne

**Fichiers :** `scripts/etapes-de-seance.py` (depot-modele).

- [ ] `cloture(donnees)` ne renvoie plus jamais `{"decision": "block"}` : elle retient que le dépôt a changé et fait le reste (lignes d'index, contrôle du registre) quand la page apparaît, comme aujourd'hui.
- [ ] `FENETRES` gagne `"claude-opus-5-5": 1_000_000`.
- [ ] Le signal de remplissage passe par le crochet d'après-outil en `hookSpecificOutput.additionalContext` (vu par Claude) : « le contexte devient gros — propose de compacter ou une séance neuve à la prochaine pause naturelle (comportement 15) ». Seuil : 400 000 tokens, une fois par séance.
- [ ] La ligne « le bouton de GitHub Desktop, en partant » quitte la sortie d'ouverture (le contrôle « à jour avec le distant » reste).
- [ ] Vérifier : `echo '{"session_id":"essai"}' | python3 scripts/etapes-de-seance.py cloture` après une modification du dépôt → aucune sortie contenant `"block"` ; `python3 -c` sur une transcription réelle de plus de 400 000 tokens → le signal sort une fois ; `python3 scripts/etapes-de-seance.py ouverture` ne contient plus « GitHub Desktop, en partant ».
- [ ] Enregistrer : `git commit -m "La clôture ne bloque plus en plein travail ; le signal de remplissage connaît opus-5-5"` + ligne de pied.

### Tâche 6 : La date « après », et la marche à suivre de la phase B

**Fichiers :** vault `00-systeme/decisions/2026-10-14-remise-a-neuf-de-l-ecosysteme.md` (une ligne) ; note de reprise dans le dossier de notes partagé de la séance.

- [ ] Écrire dans la note de décision : « Racine changée le AAAA-MM-JJ ; la mesure après part du premier dépôt reporté » — la date « après » de la mesure est celle du **report dans le premier dépôt** (depot-modele n'a pas de séances à mesurer).
- [ ] Note de reprise : l'ordre de la phase B et, par dépôt, la liste des règles à revoir avec Adam.
- [ ] Enregistrement vide avec la ligne de pied.

---

## Phase B — le report, une séance par dépôt (hors de ce plan)

Ordre, du plus corrigé au moins : **oumami-website** (site) · **Recall-matos** · **AB-metering-plugin-** · **OUMAMI_APP** (programme de séance différent du modèle : fusion à faire) · **comp-el-rey** · **Synthese-Profil** · **montage-video-auto**. poaperitivo-commandes n'a pas de CLAUDE.md : hors champ.

Dans chaque dépôt, une séance : contrôle d'ouverture · copier le modèle de CLAUDE.md et le programme de séance · **garder les ajouts propres au dépôt** · remplir « Ce qui est validé ici » avec ce qu'Adam a déjà validé (registre du chantier, choix de design validés de ce projet), en lui relisant la liste · **une question à la fois** sur chaque règle qu'il contredit sans dommage (site : le téléphone dessiné en même temps, « ni arrondis ni ombres », « un clip est un lien YouTube ») · enregistrer · Adam envoie par GitHub Desktop.

Après le premier dépôt reporté : `cd ~/Developer/mesure-ecosysteme && python3 -m mesure --depuis AAAA-MM-JJ`.
