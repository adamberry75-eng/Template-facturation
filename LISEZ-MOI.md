# LISEZ-MOI

Six gestes pour brancher un dépôt né de ce moule.

## 1. Régler le chantier

Écrire son nom dans `scripts/reglages.py` :

```bash
CHANTIER = "site-web"
```

## 2. Poser les trois raccourcis vers le vault

Avec `<vault>` = `/Users/adamberry/Library/Mobile Documents/com~apple~CloudDocs/Oumami Vault` :

```bash
ln -s "<vault>/02-chantiers/<chantier>/brief.md" docs/brief.md
ln -s "<vault>/00-systeme/facons-de-penser.md" docs/facons-de-penser.md
ln -s "<vault>/02-chantiers/<chantier>" docs/wiki
```

⚠️ Les liens ne suffisent pas : le chantier, dans le vault, doit porter ce que les programmes y cherchent — sinon l'ouverture ne dit jamais « les quatre sont posées », et les lignes d'index ne s'accrochent pas. Les titres se tapent tels quels :

- `brief.md` — une ligne `LIGNE D'EXÉCUTION`, et juste en dessous, sans ligne vide : `⬜ pas encore exécuté` ;
- `sessions/` — le dossier des pages de séance ;
- `index.md` — un titre `## L'historique` ;
- `etat-actuel.md` — les titres `## À la reprise, en priorité` · `## Ce qui attend une décision de l'équipe` · `## Ce qui attend un geste humain` · `## Les séances récentes` · `## Mes déductions` · `## Paris tenus` ;
- `log.md` — au moins un titre `## `.

Et deux pages qu'aucun programme du dépôt ne cherche, mais que le vault attend de tout chantier :

- `doctrine.md` — les règles propres au chantier ; c'est elle que vise le lien de la ligne du geste 3 ;
- `interface.md` — les conclusions exposées aux autres chantiers.

Facultatifs : `registre-des-decisions.md` et `ce-qui-est-fige/paris-tenus-archives.md` — sans eux, rien à confronter et nulle part où replier les paris.

## 3. Écrire la ligne du chantier dans la carte

Dans le même geste que la pose des pages du chantier, la séance qui branche le dépôt écrit sa ligne dans la carte des chantiers de `<vault>/CLAUDE.md` — le tableau sous le titre `### Les chantiers`. Trois cases :

- son **nom**, avec le lien vers sa doctrine ;
- son **objet**, en une phrase ;
- son **état**, daté.

```
| **[[02-chantiers/<chantier>/doctrine\|<Nom du chantier>]]** | <son objet, en une phrase>. Adossé à un dépôt local. | actif — dépôt relié le <AAAA-MM-JJ> |
```

⚠️ Son absence ne se signale pas dans le dépôt — tout y tourne. Elle ne se voit qu'à l'ouverture de la séance vault suivante, qui compare la carte aux dossiers de chantiers et nomme celui qui n'a pas sa ligne. C'est le seul moment où la séance a le chemin du vault sous la main et sait déjà décrire le chantier ; après, plus aucun geste ne passe par là.

Le texte de référence est dans la page du vault « brancher un dépôt sur le vault », section « la ligne du chantier dans la carte ». Les deux se corrigent ensemble.

## 4. Armer les crochets des verrous

```bash
python3 scripts/verrou-git.py arme
```

## 5. Poser la carte du code

```bash
graphify hook install
graphify update .
```

## 6. Ouvrir une séance

L'ouverture doit dire « les quatre sont posées ».

---

Ce qui est au-delà — et le procédé du moule lui-même — vit dans la page du vault « brancher un dépôt sur le vault ».

---

## L'app de facturation sur le MacBook

Les deux Mac gardent chacun leur base et se passent la main par la copie posée sur le NAS : l'app reprend celle du NAS quand l'autre Mac a avancé, et refuse de valider tant qu'elle n'est pas à jour. Une fois :

1. **Installer uv et Chrome.** Dans le Terminal : `curl -LsSf https://astral.sh/uv/install.sh | sh` ; puis Google Chrome depuis google.com/chrome (il fabrique les PDF).
2. **Récupérer l'app.** Dans GitHub Desktop : *File → Clone Repository…* → `Template-facturation`. Puis, dans le Terminal : `cd ~/Documents/GitHub/Template-facturation && ./lanceur/fabriquer-app.sh` (l'icône « Facturation Oumami » apparaît dans Applications).
3. **Se connecter au NAS.** Tailscale allumé, dans le Finder : ⌘K → `smb://<nom Tailscale du NAS>/Oumami_Records` → *Se connecter*. Cocher « Mémoriser ce mot de passe dans mon trousseau ».
4. **Ouvrir l'icône.** Au premier lancement, l'app reprend la base du NAS : les factures de l'iMac apparaissent.

Ensuite, à chaque mise à jour de l'app : *Fetch origin* puis *Pull* dans GitHub Desktop, sur les deux Mac. Si un Mac a une app plus ancienne que l'autre, un bandeau le dit.
