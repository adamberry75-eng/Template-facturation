# 2026-11-30 — L'app de facturation d'Oumami, du cadrage aux premières factures

> Séance ouverte le 2026-11-30, fermée le 2026-12-01. Page écrite dans le dépôt parce que le chantier du vault n'est pas encore relié à ce dépôt (l'ouverture le signale : raccourcis vers le chantier, le brief et les règles communes absents). **À déplacer dans `sessions/` du chantier quand le lien sera posé.**

## Ce qui a été fait

- **Cadrage, plan de 6 tâches, construction, revue finale et corrections** : l'app tourne (Python, Flask, SQLite, PDF par Chrome). Cadrage : `docs/superpowers/specs/2026-11-30-facturation-redevances-design.md`.
- **Allure** : facture E et écran App 3 du canevas « Facturation Oumami — l'allure », logo texte « OUMAMI » (le logo rond avait été mis par erreur, corrigé), SIRET groupé, mentions mot pour mot comme la planche.
- **Premières vraies factures** : 2026-001 z0ne (T1 à T3 2026, 194,06 €) et 2026-002 Diggers Factory (janvier à septembre 2026, 386,94 €, montant ajusté par Adam), validées et envoyées par Adam.
- **Rangement du NAS refait** : `Comptabilité/Factures/<année>/`, fichiers « 2026-001 — Facture — z0ne.pdf », anciennes « date — Facture|Reçue — partenaire ». 34 fichiers déplacés, contenu vérifié identique avant/après ; 13 dossiers par partenaire retirés. L'affiche Mazette reste à la racine de Factures.
- **Bouton « Corriger »** : avoir + nouveau brouillon rempli des mêmes lignes ; texte de la page réécrit pour ne plus ressembler à une pénalité.
- **Sauvegarde** de la base sur le NAS (`Comptabilité/Sauvegarde de l'app de facturation/`) après chaque validation, paiement ou avoir, plus une copie par mois.
- **Icône « Facturation Oumami »** dans Applications (et copie dans le dossier du projet) ; l'app tourne en arrière-plan et redémarre seule si son code change.
- **Police Inter installée** dans l'app : PDF identique sans internet (vérifié réseau coupé).
- **Fusion dans `main`** sur le oui d'Adam (« Oui, vas-y »), en avance rapide ; rien d'envoyé chez GitHub. 97 tests passent (un échec isolé lors d'une passe lente, non reproduit deux fois de suite).

## Décisions d'Adam (mot pour mot)

- Approche : « je dirai la 1 » (petite app locale) ; « moi seul ».
- TVA : facturer avec la mention 293 B ; la réponse des impôts n'est pas attendue pour facturer.
- Nom du PDF puis rangement : « Date + Facture + n° + client », remplacé par « je valide le rangement ok » (un dossier par année, nom par numéro).
- Coquille sur une facture validée : « Bouton « Corriger » » ; puis « ok on garde l'avoir alors ».
- Icône : « yes » ; police : « Oui, installe-la » ; fusion : « Oui, vas-y ».
- Deux Mac : « c'est pour une facture de temps en temps », puis « yes ok » pour le faire dans une séance neuve.

## À trancher (ce qu'Adam paye si je me suis trompé)

- **Classement « Reçue » des anciennes factures** : Audrey Guidoux, Citadium, HF Music Studio, Michelle Fanfant, d'après l'émetteur lu dans chaque PDF ; Paprika Records classée « Facture » (émise par Oumami). Si une est mal classée, son nom est trompeur sur le NAS.
- **Le libellé de la mention « non assujettie »** reste de ma main, à vérifier si les impôts répondent « non assujettie ».
- **La page de procédure du rangement NAS** (`docs/superpowers/plans/2026-11-30-rangement-comptabilite-nas.md`, non enregistrée, d'une autre séance) décrit encore le rangement par partenaire : périmée.

## Mes déductions

- Les changements de Clients et Réglages partent avec la sauvegarde suivante, pas tout de suite.
- Le PDF validé s'affiche dans l'app depuis le NAS (pas de copie) ; un PDF déplacé à la main dans le Finder n'est plus retrouvé.
- L'adresse de Diggers Factory est celle du siège (10 bd Arago), l'ancienne (rue du Dahomey) étant fermée depuis mars 2025 d'après l'annuaire des entreprises.

## Ce qui suit

- **Séance neuve : l'app sur les deux Mac** (synchronisation par la sauvegarde du NAS, refus de valider si pas à jour, choix d'Adam en cas de conflit, marche à suivre pour installer sur le MacBook).
- Carte en attente : cadrer « reste à payer par artiste ».
- Gestes d'Adam : noter les paiements z0ne et Diggers à leur arrivée ; poser le lien du dépôt vers le chantier du vault.
