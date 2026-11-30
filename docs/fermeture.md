# La fermeture d'une séance — ce qui s'écrit, et où

> **Se lit seulement au moment de fermer**, quand Adam a accepté la pause proposée ou l'a demandée — jamais en plein travail (comportement 16). Texte déplacé tel quel le 2026-11-19 depuis le fichier de règles du dépôt et depuis le message que le programme de fin de séance imposait en bloquant ; seuls en sont sortis la revue placée à la clôture (elle se fait avant de montrer, comportement 9), le blocage et le rappel de vider la séance.

## Le geste, dans l'ordre

Écrire dans le chantier :

1. **la page de séance du jour** — nommée par sa date et son sujet, jamais par un moment de la journée. ⚠️ **La date est celle du jour où la séance a commencé**, et la journée de travail ne change pas à minuit : elle change à 4 h. Une séance ouverte à 23 h et fermée à 0 h 50 porte le jour de la veille ;
2. **l'état actuel du chantier, réécrit** — pas complété, réécrit ;
3. **les deux listes du marquage** : ce qui est à trancher (ce que l'équipe paye si je me suis trompé) et mes déductions (tout le reste, qui ne se présente pas) ;
4. **la pile des tranchés**, vidée de ce qui vient d'être écrit dans le dépôt ;
5. **l'état atteint, si c'en est un des cinq** (`cadrage écrit` · `planche validée` · `plan sauvé` · `plan exécuté` · `revue rendue`) — la planche validée et la revue rendue ne se déduisent d'aucun fichier, et cette commande est leur seule source :

   ```bash
   python3 scripts/etapes-de-seance.py palier "<un bout du nom du cadrage>" "<palier>"
   ```

6. **si cette séance a exécuté le brief du jour** — elle seule le sait, personne ne le devine à sa place —, inscrire sa ligne d'exécution, **en donnant le nom de la page** : juste après l'avoir écrite, le programme ne la connaît pas encore. La commande dit d'elle-même si elle n'y arrive pas :

   ```bash
   python3 scripts/etapes-de-seance.py brief-execute "<nom de la page de séance>.md"
   ```

**Croiser avant d'écrire (règle 25)** : contre l'état réel du dépôt, contre ce qui avait été demandé, contre le compte-rendu précédent.

⚠️ **Si la séance continue après la pause acceptée, la page se pose quand même à ce moment-là**, quitte à la reprendre à la fin : une page posée en cours de route est le seul filet quand une séance meurt sans se fermer.

## Ce que la fermeture produit

La page de séance · l'état actuel du chantier réécrit · les deux listes du marquage · la pile des tranchés vidée de ce qui vient d'être écrit ici · la ligne d'exécution du brief s'il a été exécuté · l'état atteint s'il est l'un des cinq. **À la pause qui suit l'apparition de la page de séance**, un programme du dépôt dépose les trois lignes d'index et confronte le registre des décisions au dépôt.

**Une séance d'exécution s'arrête à six tâches enregistrées, et la clôture le dit.** **Et la clôture replie la porte de reprise** — les déductions des trois dernières séances restent, huit paris au plus, le reste descend à l'archive des paris ; le compte s'écrit dans la trace.

## Le registre des décisions

La décision rendue en séance entre au registre **et c'est la séance qui l'y colle, jamais un geste humain d'après coup.** *Une décision qui attend quelqu'un pour entrer au registre est une décision que le contrôle de clôture ne voit pas, et que l'ouverture suivante annonce comme absente pendant des jours.* **La séance met à jour les lignes du registre que son propre lot a touchées** — construite, défaite, ancre déplacée — et le dit dans sa page. **« À la main » ne reste que quand le code et le registre se contredisent sur une décision qu'elle n'a pas prise.**

## La ligne de pied d'une tâche

- **Un enregistrement qui exécute une tâche d'un plan porte sa ligne de pied**, à côté de celle du co-auteur : `Tâche : <numéro> — <nom du fichier du plan, sans son dossier ni son extension>`. C'est elle, et **plus les cases**, qui dit l'avancement d'un plan. **Une tâche est tracée dès qu'AU MOINS UN enregistrement porte sa ligne** — jamais « exactement un » : c'est ce qui laisse passer une tâche coupée en deux et un rattrapage écrit après coup, sans quoi la porte refuserait du travail honnête. Les cases restent dans le plan, feuille de route des sous-agents pendant l'exécution ; **plus rien ne les lit.** ⚠️ **Rien ne l'impose au moment d'enregistrer** : l'immense majorité des enregistrements ne viennent d'aucune tâche, et un crochet qui les refuserait s'apprendrait à se contourner. **C'est le plan qui la porte, tâche par tâche, en toutes lettres**, et **la porte du palier *plan exécuté* la réclame à la fin.** Une ligne oubliée ne se rajoute pas dans le passé : le remède est un enregistrement de plus qui porte la ligne et dit ce qui s'est passé, au besoin vide (`git commit --allow-empty`). 🔴 **Et un exemple de cette ligne ne s'écrit jamais dans un message d'enregistrement** — il y deviendrait une trace, et fabriquerait une tâche faite qui n'existe pas.

## Où chaque chose s'écrit

**Le tableau « Où s'écrit quoi », dans le fichier de règles du dépôt, fait foi.** Ce qui s'y ajoute à la clôture, et rien d'autre : le code part en enregistrement normal, et l'avancement s'écrit en deux endroits — la page d'état actuel du chantier, réécrite, et une page de séance.

**Et si la séance a exécuté le brief, elle le marque dedans** — elle seule le sait, personne ne le devine à sa place, et un brief marqué à tort ne serait plus jamais servi. C'est le geste 6 ci-dessus.

**Le seul contrôle d'écart du dépôt tourne ici, et pas à l'ouverture : il confronte le registre des décisions au dépôt**, à l'instant où la page de séance apparaît. C'est le seul moment où le dépôt est dans son état final **et** où la séance est encore vivante pour réparer ; à l'ouverture, il aurait jugé le travail de la veille. Trois écarts, et **les deux sens comptent** : une ligne qui se dit **au code** dont l'ancre ne se retrouve plus · une ligne qui se dit **absente** dont l'ancre se retrouve maintenant · une ancre qui **nomme un fichier disparu**. Il dit, il ne corrige pas, **il ne bloque jamais**, il porte les deux versions du fait, il écrit même quand il ne trouve rien, et il nomme les lignes sur lesquelles il renonce à conclure.

⚠️ **Un écart trouvé par un contrôle du dépôt est un défaut de la séance qui l'a produit : elle le corrige avant de fermer, et le côté qui colle au cadrage gagne.** Sans cadrage qui tranche, l'écart se note *sans origine* et attend le prochain cadrage du sujet. **« À la main » ne reste que si l'autre côté a un autre auteur.**

⚠️ **Trois pièges, et les trois ont été payés avant d'être écrits.** L'étiquette d'état se lit **en tête de ligne**, jamais dans la phrase — une ligne raconte en toutes lettres qu'elle a dit « absent » à tort, et une lecture naïve l'attrape. Une ancre **inversée** (« trouvée = écart ») **ignore les commentaires**, sinon documenter proprement une décision la fait crier — mais **une ancre de présence les lit**, parce que quatre décisions vivent légitimement dans un commentaire qui les explique. Et une ancre se résout **par son chemin** : un nom de fichier seul qui désigne plusieurs homonymes ne conclut pas, il se range dans les renoncements.

**Les trois lignes d'index ne se rédigent plus.** Dès que la page de séance apparaît, un programme du dépôt dépose sa ligne au **catalogue du chantier**, à la **porte de reprise** — où la ligne qui entre fait sortir les jours tombés hors de la fenêtre des deux derniers — et au **journal du chantier**. La trace automatique, elle, **nomme désormais la page qu'elle accompagne**. ⚠️ **Il dépose une ligne, il ne résume rien** : ce qui a été décidé, tranché ou déduit se lit dans la page, et c'est la page qui reste entièrement à écrire.

**Son compte se dit à la clôture, avec son motif** — « 2 lignes sur 3, le journal du chantier n'a pas trouvé où s'accrocher » —, il s'écrit dans la trace de fin de séance, et **l'ouverture de la séance suivante annonce un point d'accroche disparu**. Un index qui cesse de grandir en silence est exactement ce que ce dispositif existe pour empêcher : la séance du 2026-09-01 à 15 h 28 avait réécrit la porte de reprise **sans s'y citer**, et le catalogue ignorait 68 de ses 118 pages de séance.

⚠️ **Une séance vault n'est pas couverte, et c'est le prix nommé de l'option choisie** : elle ne tourne pas dans le dépôt, donc sa ligne reste à écrire à la main. ⚠️ **Et rien n'est rattrapé en arrière** — les pages absentes du catalogue y restent.

**Le fichier de règles d'un domaine ne se réécrit que quand une règle change** — jamais pour journaliser ; l'amendement s'écrit comme le dit la règle commune **26**.

**Rien de tout cela ne s'écrit avant le croisement de la règle commune 25** — le compte-rendu d'une séance de code est le cas type d'un rapport dont l'auteur est aussi l'unique témoin.
