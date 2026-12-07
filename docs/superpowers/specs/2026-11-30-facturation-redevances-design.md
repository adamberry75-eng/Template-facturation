# Facturation d'Oumami Records
**Palier déclaré :** plan exécuté (2026-12-01)

*Cadrage du 2026-11-30 · validé par Adam : « on part sur cette première base, on verra si j'ai besoin de plus plus tard » · élargi le même jour aux autres factures du label : « prends aussi en compte les autres presta de facturation que tu as remarqué »*

## Pourquoi

Oumami Records (association loi 1901) facture plusieurs sortes de clients : les distributeurs qui lui reversent les redevances de streaming (z0ne, chaque trimestre), Diggers Factory (redevances mensuelles sur un vinyle), la SPPF (répartitions de droits), et les organisateurs de concerts (recette d'une soirée, cachet d'un artiste, acomptes à la signature d'un contrat). Toutes ces factures sortent aujourd'hui du même modèle Excel : il faut dupliquer le fichier, recopier les chiffres, refaire la mise en page, puis ranger le résultat. Ce qu'Adam veut : **un rangement rapide, une saisie fiable, une facture belle, aux couleurs du label**, et un historique qu'il retrouve vite.

À terme (étape 2, hors de ce cadrage), Adam veut savoir quel artiste a généré quoi, pour simplifier les virements aux artistes.

## Ce qu'on trouve dans les anciennes factures (dossier Comptabilité du NAS, 2022-2026)

- Un seul modèle pour tout. Chaque facture a une ou plusieurs lignes, chacune avec un libellé et un montant, sans quantité ni prix unitaire.
- Les numéros sont tirés de la date, et pas toujours de la même façon : `20260116` et `20261601` ont été émises le même jour, et `20241510` place le jour avant le mois. La nouvelle série corrige ça.
- **La mention TVA change selon les factures** : « article 293 B » (franchise) pour les redevances, « article 261 » (exonération) pour les concerts. Les deux ne peuvent pas être vraies en même temps pour la même association, sauf si une opération précise est exonérée. C'est à poser aux impôts avec la question de l'assujettissement (voir « La TVA »).
- Toutes portent le numéro de TVA FR87…, qui est inconnu du registre européen.
- L'échéance varie entre 7 et 15 jours.

## Ce qu'on construit

Une petite app qui tourne sur le Mac d'Adam, s'ouvre dans le navigateur, et ne sert qu'à lui (« moi seul »).

### Les trois sortes de factures

- **Facture** : le cas ordinaire, qu'il s'agisse de redevances, de répartitions, d'une recette de soirée ou d'un cachet.
- **Facture d'acompte** : elle porte le titre « Facture d'acompte », le numéro d'ordre de l'acompte, la prestation concernée et sa date.
- **Avoir** : il annule une facture entière (voir « Choix de Claude »).

Quand une prestation a donné lieu à des acomptes, la facture finale les rappelle (numéro, date, montant), les déduit, et affiche le reste à payer.

### Le parcours

1. Adam ouvre l'app : il voit la liste de ses factures (numéro, date, client, objet, montant, état).
2. « Nouvelle facture » : il choisit le client et la sorte de facture, puis ajoute une ligne par élément facturé. Exemples : « Redevance du 4e trimestre 2024 » pour un trimestre, « Redevance mai 2025 » pour un mois, « Répartition 02 2025 », « Cachet artiste Kashama — 12/10/2024 ». Chaque ligne peut porter une date de prestation. Il joint le relevé ou le contrat s'il y en a un.
3. Il voit la facture telle qu'elle sortira, puis valide au bouton.
4. L'app attribue le numéro, produit le PDF et le range sur le NAS. Elle met aussi à jour la page de suivi dans le vault.
5. Quand le virement arrive, il clique sur « Payée » et saisit la date de réception (aujourd'hui par défaut).

Variante : Adam me donne un relevé, je le lis et je lui dis le montant de chaque ligne ; c'est lui qui les saisit.

### Les données

- **L'association** : nom, adresse, SIRET, SIREN, code NAF, RNA, contact, téléphone, coordonnées bancaires, délai de paiement, mention TVA, dossier de rangement. Tout se saisit une fois, sur une page de réglages.
- **Les clients** : nom, adresse et SIREN. Pour une association sans SIREN, son RNA le remplace. Tous les clients sont en France et paient en euros. Ils se gèrent sur une page « Clients » où chaque champ s'enregistre quand on le quitte, avec un mot bref qui le confirme.
- **Les factures** : numéro, sorte, date, échéance, client, lignes (libellé, date de prestation facultative, montant), acomptes déduits, pièce jointe, état du paiement.

La pièce jointe et l'objet de chaque facture sont gardés dès la v1, pour que l'étape 2 trouve l'historique déjà rangé.

### Ce que la facture doit porter (normes françaises, entre professionnels)

- Un numéro unique, sans trou, dans l'ordre chronologique ; la date de la facture ; la date d'échéance.
- L'association : nom, adresse, SIRET, RNA.
- Le client : nom, adresse, SIREN (ou RNA à défaut).
- La nature de l'opération (prestation de services) et la date ou la période de la prestation, quand elle diffère de la date de facture.
- Les lignes, le total, la mention TVA, les acomptes déduits s'il y en a, le montant à payer.
- Les pénalités de retard (taux au moins égal à trois fois le taux d'intérêt légal), l'indemnité forfaitaire de 40 € pour frais de recouvrement, et « pas d'escompte pour paiement anticipé ».
- Les coordonnées bancaires.
- **Pas** de numéro de TVA tant que les impôts ne l'ont pas confirmé. **Pas** de signature : une facture n'a pas à être signée en France.

### La TVA

Adam pose aux impôts, par la messagerie de son espace professionnel, deux questions à la fois : l'association est-elle assujettie à la TVA, et quelle mention vaut pour les concerts (293 B ou 261) ? En attendant la réponse, la mention est un réglage de l'association qui a deux positions :
- **assujettie, en franchise** : mention « TVA non applicable, art. 293 B du CGI », et la facture électronique devient obligatoire à partir du 1er septembre 2027 ;
- **non assujettie** : la mention correspondante, et la réforme ne s'applique pas.

Si les impôts répondent qu'une sorte d'opération a sa propre mention, le réglage devient une mention par sorte d'opération. Ce sera une retouche, pas une refonte. Le libellé exact se vérifie sur impots.gouv avant la construction.

### La numérotation

Une série par année : `2026-001`, `2026-002`… Les factures, les factures d'acompte et les avoirs partagent la même série. Une facture validée ne se modifie plus et ne se supprime plus.

### Le rangement

- **Les PDF et les pièces jointes** vont sur le NAS, dans le dossier Comptabilité où sont déjà toutes les anciennes factures : `Oumami_Records/Comptabilité/Factures/<AAAA>/`, un dossier par année, chaque fichier nommé `2026-001 — Facture — z0ne.pdf` (« Facture d'acompte » ou « Avoir » selon la sorte). À côté : `2026-001 — pièce jointe.pdf`. Les anciennes factures ont été rangées de la même façon, la date à la place du numéro, « Reçue » pour celles que d'autres ont adressées à Oumami (rangement décidé avec Adam le 2026-12-01 : « je valide le rangement ok »). Le NAS est joignable depuis tous les ordinateurs d'Adam grâce à Tailscale. Il n'y a donc pas de dossier de secours : si le NAS ne répond pas, la facture n'est pas validée et l'app le dit.
- **Le vault reçoit une seule page de suivi**, `01-label/finances/factures.md`, et aucun PDF. L'app réécrit cette page entière à chaque validation, paiement ou avoir. Elle contient un tableau (numéro, date, client, objet, montant, état, chemin du PDF) et le total encore dû. Seule l'app écrit dans cette page. La page trésorerie renvoie vers elle. C'est Adam qui l'a proposé : « faudrait qu'il y ait un pdf enregistré quelque part et un md dans le vault ».

### Le suivi des paiements

Chaque facture a l'un de ces états, visibles dans la liste et dans la page du vault :
- **À payer** : l'échéance n'est pas dépassée ;
- **En retard** : l'échéance est dépassée et le paiement n'est pas noté. L'app le calcule seule et le met en évidence ;
- **Payée** : avec la date de réception ;
- **Annulée** : la facture a été annulée par un avoir.

En haut de la liste figure le total encore dû. On peut filtrer la liste par état et par client.

### Qui saisit quoi

- **Au premier lancement**, Claude pré-remplit les informations de l'association et les six clients des anciennes factures (z0ne, Diggers Factory, SPPF, Purple Jungle Production, À Facettes – ADCEP, Persona Grata), avec leur SIREN tiré de l'annuaire public. Adam vérifie.
- **Ensuite, Adam saisit tout lui-même dans l'app.** Claude n'intervient que si Adam lui donne une pièce à lire.

### L'allure

La facture suit l'identité Oumami (logo, typographie, couleurs), prise dans le nuancier du label et pas composée à la main. Plusieurs propositions sont montrées à Adam, et il en choisit une. L'ancienne facture sert de point de départ pour la disposition, pas pour le style.

### Quand ça échoue

- Le NAS ne répond pas : la facture n'est pas validée, aucun numéro n'est consommé, et l'app le dit en clair.
- Le vault n'est pas joignable : la facture est validée quand même (le PDF fait foi), l'app le signale et réécrit la page au prochain enregistrement.
- Un champ obligatoire manque : la validation refuse et dit lequel.
- Deux validations à la suite (double clic, retour arrière) ne créent qu'une seule facture.

## Les façons de faire envisagées

| | Ce que ça donne | Ce que ça coûte |
|---|---|---|
| **1. Une petite app à Oumami** — *retenue* | Rapide, numérotation et rangement automatiques, allure Oumami complète | Quelques séances de construction ; un branchement à une plateforme agréée en 2027 si l'association est assujettie |
| 2. Un logiciel de facturation existant | Aux normes tout de suite, réforme 2027 incluse | Allure du logiciel, abonnement possible, menus pensés pour des commerçants |
| 3. Le tableur, amélioré | Peu de travail | C'est exactement ce qui fait perdre du temps aujourd'hui |

Adam a choisi la 1 : « je dirai la 1 ».

## Objectifs

- Une facture conforme et belle, en moins de deux minutes.
- Retrouver n'importe quelle facture, sa pièce jointe et son état en un coup d'œil, dans l'app comme dans le vault.

## Hors du périmètre

- La répartition par artiste et les virements : c'est l'étape 2.
- La lecture automatique des relevés.
- L'envoi par e-mail et les relances automatiques : Adam envoie et relance lui-même.
- Le multi-utilisateur.
- Les clients étrangers et les autres devises.
- La reprise des anciennes factures dans l'app : elles restent sur le NAS. La page du vault ne liste que les nouvelles factures.
- Le livre de comptes, arrêté en août 2024 : ce n'est pas une app de comptabilité.
- La plateforme agréée de 2027 : un autre cadrage, seulement si les impôts disent « assujettie ».

## Ce qui serait un échec, même si ça marche

- Une facture dont la mise en page bouge selon le contenu.
- Un numéro sauté ou en double.
- Devoir encore ouvrir un tableur.
- Une page du vault qui dit autre chose que l'app.

## Choix de Claude, à vérifier par Adam

- **Technique** : un petit serveur local en Python, une base SQLite avec migrations versionnées, une facture écrite en HTML et transformée en PDF par Chrome sans fenêtre (Chrome est déjà installé, alors que WeasyPrint demanderait des bibliothèques absentes de ce Mac). La base vit sur le Mac, hors du NAS.
- **Avoir** : il annule toujours la facture entière. On refait ensuite une facture juste. Il n'y a pas d'avoir partiel.
- **Acomptes** : la facture finale déduit les acomptes déjà facturés pour la même prestation. Adam les choisit dans la liste des acomptes du client.
- **Dates** : la date de la facture est le jour de la validation, impossible à choisir. L'échéance se calcule avec un délai fixe pris dans les réglages, 30 jours par défaut, modifiable facture par facture vers une date plus proche.
- **Historique** : le premier numéro de l'app se règle une fois dans les réglages.
- **Client sans SIREN** : son RNA est accepté à la place ; si le client n'a ni l'un ni l'autre, la validation refuse.
- **La variante « je lis la pièce »** : pas de porte d'entrée spéciale pour Claude.
- **Les sources de la disposition** : l'ancienne facture z0ne et le modèle `Template Facture Oumami_.xlsx` du NAS. Le logo et le nuancier viennent du skill d'identité Oumami.
