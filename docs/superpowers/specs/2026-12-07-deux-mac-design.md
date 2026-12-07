# L'app de facturation sur les deux Mac
**Palier déclaré :** plan exécuté (2026-12-07)

> Cadrage du 2026-12-02 au 2026-12-07. Principe validé par Adam (« yes ok »), cas des deux Mac tranché (« Je refais à la main »), façon de faire acceptée (« ok »), dessins validés (« Oui, ça me va »).

## Pourquoi

Adam veut faire une facture de temps en temps depuis son MacBook, qui joint le NAS par Tailscale. Chaque Mac garde sa propre base ; la copie posée sur le NAS par la sauvegarde sert de référence entre les deux. **Le danger à écarter : deux bases séparées qui donneraient deux fois le même numéro.**

## Ce qu'on construit

### Le principe (validé : « yes ok »)

1. L'app compare sa base à la copie du NAS et reprend celle du NAS si elle est plus récente.
2. Après chaque changement — brouillon, validation, paiement, avoir, client, réglage — elle renvoie sa base sur le NAS.
3. Avant de donner un numéro, elle revérifie que le NAS n'a pas avancé ; sinon elle refuse de valider et le dit.
4. Si les deux Mac ont changé chacun de leur côté, **la version du NAS gagne** et l'app liste ce qu'Adam doit refaire à la main (« Je refais à la main »).

Sans NAS : consulter et faire des brouillons, pas valider (déjà le cas).

### Comment l'app sait qui est le plus récent (façon de faire acceptée : « ok »)

Chaque base porte un **tampon** : un identifiant tiré au hasard à chaque envoi sur le NAS, écrit dans la base envoyée et gardé par le Mac qui l'envoie. Elle porte aussi une marque **« changé depuis le dernier envoi »**.

| Tampon du NAS | Ce Mac a changé ? | Ce que fait l'app |
|---|---|---|
| le même que le sien | non | rien |
| le même que le sien | oui | elle envoie sa base |
| différent | non | elle reprend la base du NAS, sans rien demander |
| différent | oui | écran « Les deux Mac ont changé » |
| NAS absent | — | bandeau « Le NAS ne répond pas » |

Les horloges des deux Mac ne servent jamais à trancher.

### Quand l'app compare

À chaque page affichée (au plus une fois toutes les quinze secondes, pour ne pas ralentir sur Tailscale), et **toujours juste avant de donner un numéro** (validation, avoir, « Corriger »). L'app reste allumée en permanence sur un Mac : « à l'ouverture » ne suffirait pas.

### Ce qui se voit (dessins validés : « Oui, ça me va »)

- **Bandeau sans NAS**, en tête de chaque page : « Le NAS ne répond pas : tu vois les factures telles qu'elles étaient le <date> à <heure>. Tu peux faire des brouillons ; pour valider, connecte le NAS. » et un bouton « Réessayer ». Aucun bandeau quand tout va bien.
- **Refus de valider** quand le NAS a avancé : l'app reprend la version du NAS, ne valide pas, et dit « L'autre Mac a changé les factures depuis tout à l'heure : l'app a repris sa version. Rien n'est validé — relis la facture, puis valide à nouveau. »
- **Écran « Les deux Mac ont changé chacun de leur côté »** : deux cartes, « À refaire » (ce que ce Mac a fait sans le NAS) et « Gardé » (ce que l'autre Mac a fait), chacune avec le nom du Mac et l'heure de son dernier changement ; un seul bouton, « Reprendre la version du NAS » ; la base de ce Mac est copiée sur le NAS avant d'être remplacée. Tant que le bouton n'est pas pressé, toutes les pages mènent à cet écran.

Tenu / écarté exprès, posés sous les dessins :
- tenu : un seul bouton mis en avant par écran [socle]
- tenu : aucune couleur ni forme nouvelle, tout reprend l'allure App 3 [l'allure]
- écarté exprès : choisir la version de ce Mac sur l'écran des deux Mac — parce qu'elle peut effacer une facture numérotée sur l'autre Mac

### Les données

Une migration ajoute une table d'une ligne : le tampon, la marque « changé depuis le dernier envoi », le nom du Mac et l'heure du dernier changement, l'heure de la dernière comparaison réussie. Rien d'autre ne change dans le schéma.

**Les différences de l'écran des deux Mac** se calculent en comparant les deux bases : factures (reconnues par leur identifiant de formulaire) créées, modifiées, validées, payées ou annulées ; clients ajoutés ou modifiés ; réglages changés.

## Garde-fous que Claude ajoute (déductions)

- **Verrou de validation sur le NAS** : pendant qu'une facture prend son numéro, un petit fichier sur le NAS le signale ; l'autre Mac attend (« L'autre Mac est en train de valider une facture : réessaie dans une minute »). Un verrou de plus de cinq minutes est tenu pour abandonné.
- **Jamais d'écrasement de PDF** : si un PDF du même numéro existe déjà sur le NAS, la validation est refusée.
- **Versions de l'app différentes** : si la base du NAS vient d'une version de l'app plus récente que celle de ce Mac, l'app ne la reprend pas et le dit dans le bandeau : « La version du NAS vient d'une app plus récente : mets l'app à jour sur ce Mac (GitHub Desktop), puis rouvre-la. » Validation bloquée tant que ce n'est pas fait.
- **Pièces jointes** : elles sont recopiées sur le NAS avec la base, pour qu'un brouillon fait sur un Mac puisse se valider sur l'autre.
- **Page du vault** : si le chemin réglé désigne un autre compte que celui du Mac (nom d'utilisateur différent sur le MacBook), l'app le cherche dans le dossier personnel du Mac où elle tourne.
- **Premier lancement sur le MacBook** : sans base locale, l'app reprend celle du NAS ; si le NAS ne répond pas, elle le dit au lieu de créer une base vide qui ferait repartir la numérotation.

## Contre-cas : ce que la demande a de faux, ce qui se fait ailleurs

- **Mettre la base directement sur le NAS** : la documentation de SQLite déconseille une base sur un disque réseau (verrous peu fiables, corruption possible quand le réseau coupe) — sqlite.org, « SQLite Over a Network, Caveats and Considerations ». Écarté, comme Adam l'avait écarté.
- **Comparer les dates des fichiers** : une horloge en avance ou une copie faite dans le Finder fait passer une vieille version pour la plus récente. Écarté au profit du tampon.
- **Ce qui se fait ailleurs** : Dropbox, en cas de changement des deux côtés, garde les deux fichiers et nomme l'un « copie en conflit » (aide Dropbox, « conflicted copy »). On reprend l'idée — rien ne se perd, la version écartée reste sur le NAS — sans laisser deux bases vivantes, qui donneraient deux fois le même numéro.
- **« À l'ouverture » est faux ici** : l'app ne s'ouvre qu'une fois puis reste allumée ; la comparaison se fait à chaque page.

## Table de couverture

| Domaine | État | Où c'est dit |
|---|---|---|
| Périmètre et exclusions | clair | Ce qu'on construit · Hors du périmètre |
| Données et ce qui les relie | clair | Les données · le tampon |
| Parcours, écran par écran | clair | Ce qui se voit (trois dessins validés) |
| Quand ça rate, c'est vide, c'est déjà fait | clair | NAS absent, verrou, PDF existant, versions différentes, premier lancement |
| Qui voit et fait quoi | clair | Adam seul, sur deux Mac |
| Services extérieurs | clair | le NAS par Tailscale ; Chrome pour le PDF, comme aujourd'hui |
| Les mots | clair | « ce Mac », « l'autre Mac », « la version du NAS » — mêmes mots dans les trois écrans |
| À quoi on reconnaît que c'est fini | clair | Fin |
| Ce qu'on laisse de côté | clair | Hors du périmètre |

## Fin

- Les tests passent (`uv run pytest -q`), dont ceux de chaque ligne du tableau du tampon.
- **Un essai à deux bases simulées** : deux apps, deux dossiers « Mac », un dossier « NAS » ; on y joue les cinq cas du tableau, la validation simultanée et le premier lancement, et l'essai montre qu'aucun numéro n'est donné deux fois.
- **Une marche à suivre d'au plus quatre étapes** pour installer l'app sur le MacBook, dans le mode d'emploi du dépôt : uv, Chrome, le dépôt par GitHub Desktop puis l'icône, le NAS par ⌘K `smb://<nom Tailscale du NAS>/Oumami_Records`.

## Hors du périmètre

- Fusionner les deux versions toutes seules (Adam refait à la main, choix d'Adam).
- Garder la version de ce Mac contre celle du NAS.
- Travailler sur les deux Mac exactement en même temps : protégé par le verrou, pas rendu confortable.
- Synchroniser par iCloud ou un service en ligne.
