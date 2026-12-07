# 2026-12-01 — L'app de facturation sur les deux Mac

> Séance ouverte le 2026-12-01 (lancée par la séance de l'app de facturation), fermée le 2026-12-07. Page écrite dans le dépôt : le chantier du vault n'est toujours pas relié à ce dépôt (raccourcis absents, l'ouverture le signale). **À déplacer dans `sessions/` du chantier quand le lien sera posé.**

## Ce qui a été fait

- **Cadrage** : `docs/superpowers/specs/2026-12-07-deux-mac-design.md` (contre-cas sourcés, table de couverture sans manquant, relecture en dix lignes à Adam).
- **Dessins** des trois écrans (bandeau sans NAS, refus de valider, écran des deux Mac), dans l'allure App 3, regardés à 1280 px avant de les montrer.
- **Plan** de six tâches : `docs/superpowers/plans/2026-12-07-deux-mac.md`, exécuté dans la séance, six tâches sur six.
- **Construction** : module de synchronisation (tampon tiré à chaque envoi, marque « changé depuis le dernier envoi »), migration 006, verrou de validation sur le NAS, PDF jamais écrasé, pièces jointes envoyées avec la base, écran des deux Mac, bandeau, page du vault retrouvée sur un autre compte.
- **Essai à deux Mac simulés** : deux apps réelles (ports 5191 et 5192, `scripts/essai-deux-mac.py`) sur un faux NAS : premier lancement du MacBook, refus de valider, bandeau sans NAS, écran des deux Mac puis reprise, version écartée posée sur le NAS. Deux écarts avec le dessin corrigés (bouton centré, « Factures » non marqué).
- **Deux validations à la même seconde** : un seul numéro sort, 25 passes sur 25 au total. Un premier essai a montré que les deux Mac pouvaient prendre le verrou ensemble (verrou encore vide pris pour abandonné) : corrigé.
- **Passage sur les vraies données, sur copies** : la base de l'iMac (2026-001, 2026-002) et la sauvegarde du NAS se reconnaissent comme la même (« avant-synchro »), l'iMac envoie, un MacBook neuf reprend les deux factures. Vraies données non touchées.
- **Marche à suivre du MacBook** en quatre étapes dans `LISEZ-MOI.md`.
- 130 tests passent (`uv run pytest -q`).

## Décisions d'Adam (mot pour mot)

- Les deux Mac ont changé chacun de leur côté : « Je refais à la main » (la version du NAS gagne, l'app liste ce qui est à refaire).
- Façon de faire (tampon plutôt que dates des fichiers) : « ok ».
- Les trois dessins : « Oui, ça me va ».
- Cadrage : « Oui, construis ».
- Fermeture : « yes ferme la seance ».

## À trancher (ce qu'Adam paye si je me suis trompé)

- **Avant chaque changement, l'app reprend d'abord la version du NAS** (ajout après les dessins, pour qu'un paiement noté depuis une page restée ouverte n'ouvre pas l'écran des deux Mac). Prix : un brouillon modifié depuis une page restée ouverte sur un Mac remplace la version que l'autre Mac venait d'enregistrer de ce même brouillon.
- **Un verrou de validation de plus de cinq minutes est tenu pour abandonné.** Prix : une validation qui durerait plus de cinq minutes (Chrome bloqué) pourrait laisser l'autre Mac valider en même temps ; le PDF jamais écrasé reste alors le dernier filet.
- **Un client ajouté de chaque côté avec le même numéro intérieur** s'affiche comme deux clients ajoutés ; une modification du même client va à « À refaire ».

## Mes déductions

- La copie du mois s'écrit avant la copie à jour, pour que celle-ci ne change que si tout a réussi.
- Chaque comparaison avec le NAS prend le verrou : jamais d'envoi pendant que l'autre Mac numérote.
- Une base qui avait déjà validé (l'iMac) reçoit le tampon « avant-synchro », le même que l'ancienne copie du NAS ; une base neuve n'en a pas et reprend celle du NAS.
- Un ancien test qui rejouait « toutes les migrations depuis la 4 » est restreint aux migrations 4 et 5, qu'il visait.
- Les mots des écrans viennent des dessins validés ; « Un PDF porte déjà ce numéro sur le NAS… » et « L'autre Mac est en train de valider une facture… » sont de ma main.

## État atteint

Plan exécuté (6 tâches sur 6). Vient : la revue.

## Ce qui suit

- **Gestes d'Adam** : rouvrir l'icône sur l'iMac (l'app redémarre et envoie sa base) ; installer le MacBook avec la marche à suivre (il faut le nom Tailscale du NAS).
- Toujours en attente de la séance précédente : poser le lien du dépôt vers le chantier du vault ; cadrer « reste à payer par artiste ».
