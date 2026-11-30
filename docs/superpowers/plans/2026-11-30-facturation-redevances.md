# Facturation d'Oumami Records — plan

> **Pour qui exécute :** sous-skill requis, superpowers:executing-plans (choix d'Adam : Claude construit dans la séance). Les étapes se cochent (`- [ ]`). Chaque tâche finit par un enregistrement qui porte sa ligne de pied `Tâche : <N> — 2026-11-30-facturation-redevances`.

**But :** une app locale qui produit en deux minutes une facture conforme aux couleurs d'Oumami (redevances, concerts, acomptes, avoirs), la range sur le NAS, tient une page de suivi dans le vault et suit les paiements.

**Démarche :** un petit serveur Flask local sert les écrans. Les règles (numéros, dates, mentions, acomptes, états) vivent dans un module pur et testé. La base SQLite est tenue par des migrations versionnées. La facture est un gabarit HTML imprimé en PDF par Chrome sans fenêtre.

**Outils :** Python 3.12 géré par `uv` (`~/.local/bin/uv`), Flask, Jinja2, SQLite (bibliothèque standard), pytest, Google Chrome (`/Applications/Google Chrome.app`) en mode `--headless=new --print-to-pdf`.

**Cadrage :** `docs/superpowers/specs/2026-11-30-facturation-redevances-design.md`, à lire avec ce plan.

## Contraintes globales

- L'interface est entièrement en français.
- Les montants sont stockés en centimes (entiers), jamais en nombres à virgule flottante. Ils s'affichent `1 234,56 €`.
- Le numéro suit le format `AAAA-NNN` (`2026-001`), avec une série par année, sans trou ni doublon. Factures, factures d'acompte et avoirs partagent la même série.
- Une facture validée ne se modifie plus et ne se supprime plus.
- La date de facture est le jour de la validation. L'échéance vaut cette date plus le délai des réglages (30 jours par défaut), et peut être avancée, jamais reculée au-delà de ce délai.
- Le client doit avoir un SIREN, ou à défaut un RNA. Tous les clients sont en France et paient en euros.
- Le numéro de TVA FR87… n'apparaît nulle part.
- Pas de signature, pas d'envoi d'e-mail, pas de relance automatique, pas d'import de relevé, pas de reprise des anciennes factures.
- Rangement : `/Volumes/Oumami_Records/Comptabilité/Factures/AAAA/<Client>/` (réglable). Page de suivi : `~/Library/Mobile Documents/com~apple~CloudDocs/Oumami Vault/01-label/finances/factures.md` (réglable). L'app n'écrit rien d'autre dans le vault.
- Pages de réglages et de clients : chaque champ s'enregistre à la sortie du champ (et sur Entrée) ; une liste ou un bouton à positions s'enregistre au changement. Un mot bref près du champ confirme l'enregistrement ; jamais de fenêtre ni de redirection. La liste des champs acceptés est fermée dans l'action.
- Tout le reste s'enregistre au bouton.
- Les migrations sont versionnées dans `facturation/migrations/` ; jamais de schéma modifié à la main.

## Points de vigilance

1. **Le NAS ne répond pas au moment de valider** (Tailscale coupé, volume démonté) : la facture reste un brouillon, aucun numéro n'est consommé, et l'écran le dit. Test en tâche 3.
2. **La validation est envoyée deux fois de suite** (double clic, retour arrière) : une seule facture et un seul numéro. Test en tâche 2.
3. **La première facture de janvier** : la série repart à `AAAA-001`, sauf si le premier numéro réglé pour cette année est plus haut. Test en tâche 1.
4. **Un montant saisi « 81,30 », « 81.30 » ou « 81,3 »** donne 8130 centimes. « abc », un champ vide ou un nombre négatif sont refusés, avec le nom du champ. Test en tâche 2.
5. **Un acompte déjà déduit d'une facture finale** ne se déduit pas une seconde fois. **Une facture annulée par un avoir** ne s'annule pas deux fois et sort du total dû. Test en tâche 2.

---

### Tâche 1 : Le socle — base, migrations, numérotation

**Fichiers :**
- Créer : `pyproject.toml`, `facturation/__init__.py`, `facturation/base.py`, `facturation/migrations/001_depart.sql`, `facturation/numeros.py`
- Tests : `tests/test_base.py`, `tests/test_numeros.py`

**Interfaces :**
- Produit :
  - `ouvrir(chemin: Path) -> sqlite3.Connection`, qui applique les migrations manquantes, avec `row_factory=sqlite3.Row` et `foreign_keys=ON` ;
  - `prochain_numero(cx, annee: int) -> str` ;
  - `reserver_numero(cx, annee: int) -> str`, à appeler dans une transaction ouverte par `BEGIN IMMEDIATE`.
- Tables :
  - `migrations(version)` ;
  - `association(id=1, nom, adresse, code_postal, ville, siret, siren, naf, rna, contact, telephone, iban, bic, delai_jours DEFAULT 30, mention_tva CHECK IN ('franchise','non_assujettie'), dossier_rangement, page_vault, premier_numero_json DEFAULT '{}')` ;
  - `clients(id, nom, adresse, code_postal, ville, siren NULL, rna NULL)` ;
  - `factures(id, numero UNIQUE NULL, sorte CHECK IN ('facture','acompte','avoir'), rang_acompte NULL, client_id, date_facture NULL, echeance NULL, echeance_choisie NULL, statut CHECK IN ('brouillon','validee'), avoir_de NULL REFERENCES factures, paye_le NULL, piece_chemin NULL, pdf_chemin NULL, jeton UNIQUE)` ;
  - `lignes(id, facture_id, libelle, date_prestation NULL, montant_centimes)` ;
  - `acomptes_deduits(facture_id, acompte_id UNIQUE)`.

- [ ] **Étape 1 : préparer le projet.** Lancer `uv init --python 3.12 --no-workspace`, puis `uv add flask` et `uv add --dev pytest`. Vérifier : `uv run python -c "import flask"` ne dit rien.
- [ ] **Étape 2 : écrire les tests qui échouent.**
  - `test_ouvrir_applique_les_migrations_une_seule_fois` : deux appels successifs à `ouvrir()`, et `SELECT count(*) FROM migrations` vaut le nombre de fichiers.
  - `test_premier_numero_de_l_annee` : sur une base vide, `prochain_numero(cx, 2026) == "2026-001"`.
  - `test_suite_de_la_serie` : après deux réservations, le numéro suivant est `"2026-003"`.
  - `test_premier_numero_regle` : avec `premier_numero_json='{"2026": 7}'`, on obtient `"2026-007"` puis `"2026-008"`.
  - `test_nouvelle_annee_repart_a_un` : alors qu'une `2026-012` existe, `prochain_numero(cx, 2027) == "2027-001"`.
- [ ] **Étape 3 : vérifier l'échec.** `uv run pytest tests -q` échoue avec « No module named facturation.base ».
- [ ] **Étape 4 : écrire le code.** `base.py` lit les fichiers `migrations/NNN_*.sql` dans l'ordre. `numeros.py` prend le plus grand suffixe parmi les numéros de l'année, sans descendre sous le premier numéro réglé.
- [ ] **Étape 5 : vérifier.** `uv run pytest tests -q` passe entièrement.
- [ ] **Étape 6 : enregistrer.** `git commit -m "Socle de la facturation : base, migrations, numéros"`, avec la ligne de pied.

### Tâche 2 : Les règles de la facture

**Fichiers :**
- Créer : `facturation/regles.py`, `facturation/montants.py`, `facturation/migrations/002_immuable.sql`
- Tests : `tests/test_regles.py`, `tests/test_montants.py`

**Interfaces :**
- Consomme : `ouvrir`, `reserver_numero` (tâche 1).
- Produit :
  - `lire_montant(texte: str) -> int`, qui lève `ValueError` ; `afficher_montant(centimes: int) -> str` ;
  - `MENTIONS_TVA: dict[str, str]` ; `MENTIONS_PAIEMENT: str` ;
  - `champs_manquants(cx, facture_id: int) -> list[str]`, qui rend les noms en français ;
  - `totaux(cx, facture_id) -> dict` avec les clés `total`, `acomptes` (liste de `{numero, date, montant}`), `deduit` et `a_payer` ;
  - `valider(cx, facture_id: int, aujourd_hui: date, apres: Callable[[int], None]) -> str` : réserve le numéro, pose les dates, puis appelle `apres(facture_id)`. Si `apres` lève, tout est annulé (`ROLLBACK`) et l'exception remonte. Idempotente par `jeton`.
  - `annuler_par_avoir(cx, facture_id, aujourd_hui, apres) -> str` ;
  - `deduire_acomptes(cx, facture_id, acompte_ids: list[int]) -> None`, qui refuse un acompte d'un autre client, un acompte non validé ou un acompte déjà déduit ;
  - `etat(cx, facture_id, aujourd_hui: date) -> Literal['brouillon','a_payer','en_retard','payee','annulee']` ;
  - `total_du(cx, aujourd_hui) -> int`.

- [ ] **Étape 1 : vérifier les mentions.** Lire sur impots.gouv.fr la formulation en vigueur de la mention de franchise (article 293 B, avec la nouvelle formulation annoncée par la réforme) et celle d'un organisme non assujetti. Les copier mot pour mot dans `MENTIONS_TVA`, avec l'adresse de la page en commentaire. Si la page ne tranche pas pour le cas non assujetti, le dire à Adam avant de continuer.
- [ ] **Étape 2 : écrire les tests qui échouent.**
  - `lire_montant` : `"81,30"` donne 8130, `"81.30"` donne 8130, `"81,3"` donne 8130, `"1 234,56"` donne 123456 ; `""`, `"abc"` et `"-5"` lèvent une erreur.
  - `afficher_montant(16289) == "162,89 €"` et `afficher_montant(123456) == "1 234,56 €"`, avec une espace fine insécable (U+202F).
  - `MENTIONS_PAIEMENT` contient « trois fois le taux d'intérêt légal », « 40 € » et « Pas d'escompte ».
  - `test_client_sans_siren_ni_rna` : `champs_manquants` contient `"SIREN ou RNA du client"`, et `valider` lève une erreur sans consommer de numéro.
  - `test_client_avec_rna_seul` : la facture est validée.
  - `test_valider_pose_dates` : validée le 2026-11-30 avec un délai de 30 jours, elle a `date_facture='2026-11-30'` et `echeance='2026-12-30'`. Avec `echeance_choisie='2026-12-07'`, l'échéance vaut `2026-12-07` ; une `echeance_choisie` postérieure au délai est refusée.
  - `test_valider_deux_fois_meme_jeton` : un seul numéro est consommé.
  - `test_apres_qui_echoue_ne_consomme_rien` : si `apres` lève `OSError`, la facture reste au statut `brouillon` et `prochain_numero` ne change pas.
  - `test_facture_validee_immuable` : un `UPDATE lignes` sur une facture validée lève une erreur (déclencheur SQL).
  - `test_acomptes` : deux acomptes de 406 € et 300 € et une finale de 1 012 € donnent `deduit=70600` et `a_payer=30600`. Déduire le même acompte sur une seconde facture lève une erreur. Un acompte d'un autre client lève une erreur.
  - `etat` : échéance future donne `a_payer` ; échéance dépassée donne `en_retard` ; `paye_le` posé donne `payee` ; un avoir lié donne `annulee`.
  - `test_avoir_une_seule_fois` : un second `annuler_par_avoir` lève une erreur, et `total_du` exclut la facture annulée.
- [ ] **Étape 3 : vérifier l'échec.** `uv run pytest tests -q`.
- [ ] **Étape 4 : écrire le code.** `montants.py`, `regles.py`, `migrations/002_immuable.sql`.
- [ ] **Étape 5 : vérifier.** `uv run pytest tests -q` passe entièrement.
- [ ] **Étape 6 : enregistrer.** `git commit -m "Règles de la facture : mentions, validation, acomptes, avoir, états"`.

### Tâche 3 : Le PDF, le rangement sur le NAS, la page du vault

**Fichiers :**
- Créer : `facturation/gabarits/facture.html`, `facturation/pdf.py`, `facturation/rangement.py`, `facturation/vault.py`
- Tests : `tests/test_pdf.py`, `tests/test_rangement.py`, `tests/test_vault.py`

**Interfaces :**
- Consomme : `afficher_montant`, `MENTIONS_TVA`, `MENTIONS_PAIEMENT`, `totaux`, `etat`, `total_du` (tâche 2).
- Produit :
  - `rendre_html(cx, facture_id) -> str` ;
  - `imprimer_pdf(html: str, sortie: Path) -> None`, avec Chrome lancé en `--headless=new --no-pdf-header-footer --print-to-pdf=...`, format A4 ;
  - `ranger(cx, facture_id, racine: Path) -> Path` : écrit `racine/AAAA/<Client>/<numero> — <Client> — <objet>.pdf`, où l'objet est formé des libellés courts joints par une virgule et tronqué à 60 caractères. Copie la pièce jointe à côté sous `<numero> — pièce jointe<ext>`. Lève `OSError` si `racine` n'existe pas.
  - `ecrire_page_vault(cx, chemin: Path, aujourd_hui) -> bool` : réécrit toute la page et rend `False` sans lever d'erreur si le dossier parent n'existe pas.
- Gabarit : il reprend la disposition de l'ancienne facture. Le logo et le titre (« Facture », « Facture d'acompte n° X » ou « Avoir ») sont en tête, avec le numéro et les dates. L'association est à gauche, le client encadré à droite. Viennent ensuite les lignes « Description / Date / Montant », le bloc des totaux (acomptes déduits et reste à payer s'il y en a), la mention TVA, les mentions de paiement et les coordonnées bancaires. Il reste sobre, en noir et blanc : l'allure vient en tâche 5. Il porte les mentions de la partie « Ce que la facture doit porter » du cadrage, sans numéro de TVA.
- Page du vault : un en-tête YAML (`type: suivi`, `mis_a_jour: AAAA-MM-JJ`), une ligne « Page écrite par l'app de facturation — ne pas modifier à la main », le total dû, puis un tableau `Numéro | Date | Client | Objet | Montant | État | PDF`, la facture la plus récente en haut.

- [ ] **Étape 1 : écrire les tests qui échouent.**
  - `rendre_html` d'une facture d'exemple (z0ne, T4 2024 à 8130, T1 2025 à 8159) contient `162,89 €`, `SIREN`, la mention TVA du réglage, `MENTIONS_PAIEMENT` et l'IBAN, et ne contient pas `FR87`. Une finale avec acomptes contient « Acompte » et le reste à payer.
  - `imprimer_pdf` produit un fichier qui commence par `%PDF`.
  - `ranger` dans `tmp_path` crée `2026/z0ne/2026-001 — z0ne — T4 2024, T1 2025.pdf` et la pièce jointe à côté. Une `racine` absente lève `OSError`.
  - `ecrire_page_vault` écrit le tableau avec l'état `En retard` pour une échéance dépassée et le total dû. Un dossier absent rend `False`.
- [ ] **Étape 2 : vérifier l'échec.**
- [ ] **Étape 3 : écrire le code.** Le gabarit, `pdf.py`, `rangement.py` et `vault.py`. La fonction `apres` passée à `valider` enchaîne `ranger` puis `ecrire_page_vault`. Seul `ranger` peut faire échouer la validation.
- [ ] **Étape 4 : vérifier.** Les tests passent. Ouvrir ensuite le PDF d'exemple à taille réelle et contrôler : une seule page A4, rien de coupé, montants alignés à droite. Faire de même avec une facture de huit lignes (comme Diggers Factory).
- [ ] **Étape 5 : enregistrer.**

### Tâche 4 : Les écrans

**Fichiers :**
- Créer : `facturation/app.py`, `facturation/gabarits/{base,liste,nouvelle,reglages,clients}.html`, `facturation/static/app.js`
- Tests : `tests/test_app.py`

**Interfaces :**
- Consomme : tout ce qui précède.
- Routes :
  - `GET /` : la liste, avec les filtres `?etat=` et `?client=` ;
  - `GET|POST /nouvelle` ;
  - `GET /factures/<id>/apercu` ;
  - `POST /factures/<id>/valider` ;
  - `POST /factures/<id>/payee` (`paye_le`, aujourd'hui par défaut ; réécrit la page du vault) ;
  - `POST /factures/<id>/avoir` ;
  - `GET /factures/<id>/pdf` ;
  - `GET /reglages` et `POST /reglages/champ` ;
  - `GET /clients`, `POST /clients/champ` et `POST /clients` (ajout).
- `POST /…/champ` reçoit `{id?, champ, valeur}` et refuse tout champ absent de la liste fermée. Il rend `{"ok": true, "mot": "Enregistré"}` ou `{"ok": false, "mot": "<raison>"}`.

- [ ] **Étape 1 : écrire les tests qui échouent** (client de test Flask).
  - La liste affiche le total dû, et le filtre `?etat=en_retard` ne garde que les retards.
  - `POST /reglages/champ` avec `champ="statut"` est refusé.
  - Valider une facture sans SIREN ni RNA rend la page avec « SIREN ou RNA du client », sans créer de numéro.
  - Valider avec un NAS absent rend la page avec « Le NAS ne répond pas : la facture n'est pas validée. Vérifie Tailscale, puis réessaie. », sans créer de numéro.
  - Valider avec un vault absent valide la facture et affiche « Facture validée. La page du vault n'a pas pu être mise à jour. »
- [ ] **Étape 2 : vérifier l'échec.**
- [ ] **Étape 3 : écrire le code.** L'app et ses gabarits.
  - **Nouvelle facture** : un choix du client (liste) et de la sorte (facture, acompte). Pour un acompte, un champ « prestation concernée ». Une ligne par élément (libellé, date facultative, montant), avec « + une ligne ». Pour une facture du client qui a des acomptes non déduits, des cases à cocher pour les déduire. Puis l'échéance (proposée), la pièce jointe, le bouton « Voir la facture », l'aperçu, et « Valider ».
  - `app.js` ne sert qu'à l'enregistrement à la sortie du champ.
- [ ] **Étape 4 : vérifier.** Les tests passent. Capturer ensuite chaque écran à taille réelle dans le navigateur intégré. Faire un parcours complet pour trois cas : une redevance z0ne, deux acomptes plus une finale, et un avoir. À chaque fois, jusqu'au PDF rangé et à la page du vault (dans un dossier de test, pas le vrai NAS).
- [ ] **Étape 5 : enregistrer.**

### Tâche 5 : L'allure Oumami

**Fichiers :**
- Modifier : `facturation/gabarits/facture.html`, `facturation/gabarits/base.html`, `facturation/static/`
- Créer : la planche des propositions dans `docs/superpowers/planches/`

- [ ] **Étape 1 :** ouvrir les skills `regles-de-design` puis `identite-oumami`, en partant de l'ancienne facture et du nuancier.
- [ ] **Étape 2 :** montrer à Adam plusieurs propositions franches de la facture imprimée, chacune avec ses réglages, ouvertes devant lui. Ensuite, un seul réglage bouge à la fois.
- [ ] **Étape 3 :** appliquer la proposition choisie à la facture, puis la même famille aux écrans.
- [ ] **Étape 4 : vérifier.** Les tests de la tâche 3 passent toujours. Regarder à taille réelle les PDF à deux lignes et à huit lignes. Faire la revue d'écran (`procede-de-revue`).
- [ ] **Étape 5 : enregistrer.** L'allure validée s'écrit dans `docs/choix-valides.md` avec la phrase d'Adam.

### Tâche 6 : Le lancement et le premier remplissage

**Fichiers :**
- Créer : `Facturation.command`, `facturation/premier_lancement.py`
- Modifier : `CLAUDE.md` (section « Ce projet » : ce que fait l'app et comment la lancer, en quelques lignes)
- Tests : `tests/test_premier_lancement.py`

**Interfaces :**
- `pre_remplir(cx) -> None` : si `association` est vide, elle pose les informations des anciennes factures. Ce sont Oumami Records, 21 rue de la Santé, 94120 Fontenay-sous-Bois ; SIRET 919 523 456 00011 ; NAF 9001Z ; RNA W942011604 ; le contact, le téléphone, l'IBAN et le BIC ; `mention_tva='franchise'` ; les deux chemins des contraintes globales. Elle pose aussi les six clients avec leur adresse :
  - z0ne, 69B boulevard de Courcelles, 75008 Paris ;
  - Diggers Factory, 4 bis rue du Dahomey, 75011 Paris ;
  - SPPF, 63 boulevard Haussmann, 75008 Paris ;
  - Purple Jungle Production, 81 rue David d'Angers, 49130 Les Ponts-de-Cé ;
  - Association À Facettes – ADCEP, 21 rue de La Villette, 75019 Paris ;
  - Persona Grata, 15 rue des Halles, 75001 Paris.

  Chaque SIREN est relevé au préalable dans l'annuaire public (`recherche-entreprises.api.gouv.fr`) et écrit en dur. Quand l'annuaire donne plusieurs résultats possibles, le champ reste vide et Adam le complète.

- [ ] **Étape 1 : relever les SIREN** des six clients et noter ceux qui restent incertains.
- [ ] **Étape 2 : écrire le test qui échoue.** Appeler `pre_remplir` deux fois donne une seule association et six clients, et une association déjà remplie n'est jamais touchée.
- [ ] **Étape 3 : écrire le code.** `pre_remplir` et `Facturation.command`, qui lance `uv run flask --app facturation.app run --port 5170` et ouvre `http://localhost:5170`. La base vit dans `~/Library/Application Support/Oumami Facturation/facturation.db`, hors du dépôt.
- [ ] **Étape 4 : vérifier.** Double-cliquer sur `Facturation.command` depuis le Finder : l'app s'ouvre, les réglages sont remplis et les six clients apparaissent. Dire à Adam quels SIREN il doit compléter.
- [ ] **Étape 5 : enregistrer.**
