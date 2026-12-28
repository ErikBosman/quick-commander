# Manuel de QuickCommander

[README](../../README.md) · [Installation](install.md) · **Manuel**

[English](../manual.md) · [Nederlands](../nl/manual.md) · **Français** · [Deutsch](../de/manual.md)

**Pour commencer**
- [Les cinq premières minutes](#les-cinq-premières-minutes)
- [Les noms des touches](#les-noms-des-touches)
- [L'écran](#lécran)
- [Quand une touche ne fait rien](#quand-une-touche-ne-fait-rien)

**Au quotidien**
- [Se déplacer](#se-déplacer)
- [Sélectionner des fichiers](#sélectionner-des-fichiers)
- [Copier, déplacer et supprimer](#copier-déplacer-et-supprimer)
- [Annuler et la corbeille](#annuler-et-la-corbeille)
- [Voir et éditer](#voir-et-éditer)
- [La ligne de commande](#la-ligne-de-commande)

**D'autres lieux**
- [Archives](#archives)
- [Clés USB et disques](#clés-usb-et-disques)
- [D'autres ordinateurs par SSH](#dautres-ordinateurs-par-ssh)
- [Fichiers réservés à root](#fichiers-réservés-à-root)

**Outils**
- [Rechercher des fichiers](#rechercher-des-fichiers)
- [Comparer et synchroniser des dossiers](#comparer-et-synchroniser-des-dossiers)
- [Renommer beaucoup de fichiers](#renommer-beaucoup-de-fichiers)
- [Git](#git)
- [Utilisation du disque, doublons et autres outils](#utilisation-du-disque-doublons-et-autres-outils)
- [Système, réseau et services](#système-réseau-et-services)

**Votre propre QC**
- [Réglages, thèmes et langues](#réglages-thèmes-et-langues)
- [Le menu utilisateur](#le-menu-utilisateur)
- [Associations de fichiers](#associations-de-fichiers)
- [Les fichiers que QC garde](#les-fichiers-que-qc-garde)
- [Démarrer depuis la ligne de commande](#démarrer-depuis-la-ligne-de-commande)

**Référence**
- [Toutes les touches](#toutes-les-touches)
- [Questions](#questions)

---

## Les cinq premières minutes

Lancez `qc`. QC démarre en anglais ; pour le français, appuyez sur **F9** et choisissez *Options ›
Language…*, puis *Français*. Ce manuel utilise les noms des menus français.

Vous voyez deux panneaux, chacun avec un dossier. La plupart du travail va de l'un à l'autre : les fichiers
partent du panneau **actif**, celui où la barre du curseur est claire, et arrivent dans l'autre.

1. Déplacez-vous avec **↑** et **↓**. **Enter** ouvre un dossier, et Enter sur `..` remonte.
2. **Tab** passe à l'autre panneau. Allez-y dans le dossier où vous voulez mettre vos fichiers.
3. Revenez avec Tab, placez le curseur sur un fichier et appuyez sur **F5**. L'autre dossier est déjà
   indiqué : Enter copie donc le fichier.
4. **F3** montre le contenu d'un fichier, **Esc** le referme.
5. **F10** quitte.

Trois touches à retenir, car elles mènent à tout le reste :

| Touche | Ce qu'elle fait |
|---|---|
| **F1** | montre toutes les touches |
| **F9** | ouvre la barre de menus |
| **Ctrl+K** | trouve une fonction par son nom : tapez `doss`, par exemple, pour tout ce qui concerne les dossiers |

![Trouver une fonction avec Ctrl+K](../palette.png)

La souris fonctionne aussi : cliquez pour vous déplacer, double-cliquez pour ouvrir, faites un clic droit pour
sélectionner, faites défiler, et cliquez sur le menu, les en-têtes de colonnes et la barre des touches en bas.

Les images de ce manuel montrent la version anglaise.

## Les noms des touches

Ce manuel, les menus de QC et l'aide (F1) écrivent les touches comme sur un clavier anglais. En bas de certaines
fenêtres, QC utilise les noms français. Voici les deux :

| Ici | Sur votre clavier |
|---|---|
| Enter | Entrée |
| Esc | Échap |
| Shift | Maj |
| Del, Ins | Suppr, Inser |
| PgUp, PgDn | Page préc., Page suiv. (⇞, ⇟) |
| Home, End | Début (↖), Fin |
| Space | Espace |

## L'écran

![Deux panneaux avec la fenêtre de copie](../panels.png)

De haut en bas : la barre de menus avec la date et l'heure, les deux panneaux, la ligne de commande et la barre
des touches de fonction. Chaque panneau montre les détails du fichier sous le curseur et l'espace libre du
disque.

**Façons d'afficher un panneau**, dans les menus *Gauche* et *Droite* :

| Vue | Montre |
|---|---|
| Complet | nom, taille, date et heure |
| Bref | seulement les noms, en colonnes |
| Détaillé | aussi les droits et le propriétaire |
| Infos | des détails sur le disque et le fichier de l'autre panneau (Ctrl+L) |
| Arborescence | les dossiers en arbre ; Enter en ouvre un dans l'autre panneau |
| Aperçu rapide | le contenu du fichier de l'autre panneau, pendant que vous parcourez la liste (Ctrl+Q) |

*Complet* laisse de côté la date et l'heure quand le terminal fait moins de 84 colonnes, et *Détaillé* montre le
propriétaire à partir de 120 colonnes. Un panneau seul (Ctrl+P) a plus de place.

Choisissez à nouveau *Infos*, *Arborescence* ou *Aperçu rapide* pour retrouver les fichiers.

![Aperçu rapide](../quickview.png)

**Tri :** Ctrl+F3 à Ctrl+F7, ou un clic sur un en-tête de colonne. Choisissez le même ordre une deuxième fois pour
l'inverser. Les nombres dans les noms sont triés naturellement : `9` vient avant `10`.

**Filtre :** *Gauche › Filtre…* ne montre que certains fichiers, comme `*.py;*.md`. Laissez le champ vide pour tout
revoir. Les dossiers restent toujours visibles.

**Fichiers cachés :** Alt+. les montre ou les masque.

**Onglets :** Ctrl+T ouvre un onglet dans le panneau actif et Ctrl+W le ferme. Alt+PgUp et Alt+PgDn passent de l'un à
l'autre. QC retient vos onglets pour la prochaine fois.

**Un seul grand panneau :** Ctrl+P masque l'autre panneau. Ctrl+U échange les deux, et Ctrl+E ouvre le même dossier
des deux côtés.

## Quand une touche ne fait rien

Les bureaux et les terminaux gardent certaines touches pour eux. KDE utilise par exemple Alt+F1 et Alt+F2, et certains
terminaux ouvrent leur propre menu avec F10. Il y a toujours un autre moyen :

- **Esc puis un chiffre** vaut une touche de fonction : Esc 1 est F1, et Esc 0 est F10.
- **Shift+F1** et **Shift+F2** ouvrent la liste des disques, comme Alt+F1 et Alt+F2.
- **Ctrl+K** trouve toutes les fonctions par leur nom, sans leur touche.
- **F9** ouvre le menu, où la touche est écrite à côté de chaque fonction.

Vous pouvez aussi désactiver le raccourci dans les réglages de votre bureau ou de votre terminal.

Alt avec une lettre ne fonctionne pas ? Certains terminaux l'utilisent pour leur menu, ce qui se désactive en
général. **Ctrl+S** lance la même recherche rapide.

## Se déplacer

| Touche | Va vers |
|---|---|
| Enter | le dossier sous le curseur ; pour les fichiers, voir [Associations de fichiers](#associations-de-fichiers) |
| Ctrl+PgUp | le dossier parent, de n'importe où dans la liste |
| Alt+← et Alt+→ | le dossier précédent et le suivant, comme dans un navigateur |
| Alt et une lettre | recherche rapide : continuez à taper le nom ; ↓ et ↑ vont au résultat suivant et précédent |
| Alt+F8 ou Ctrl+F | les dossiers visités, les plus utilisés en haut ; tapez quelques lettres pour chercher |
| Ctrl+D | vos dossiers favoris ; Ins ajoute le dossier actuel, Del en retire un |
| Alt+F10 | l'arborescence de tout le disque |
| Alt+F1 et Alt+F2 | les disques, les favoris, la corbeille et SSH, pour le panneau gauche ou droit |

La ligne de commande comprend aussi `cd`, avec un plus : si le dossier n'existe pas, QC cherche parmi les dossiers que
vous avez visités. `cd proj` vous mène par exemple à `~/work/2026/projects`. `cd -` revient en arrière.

## Sélectionner des fichiers

Sans sélection, tout s'applique au fichier sous le curseur. Pour traiter plusieurs fichiers :

- **Ins** sélectionne un fichier et descend. **Space** le sélectionne sans bouger ; sur un dossier, la
  taille s'affiche aussi.
- **+** sélectionne un groupe par nom, comme `*.jpg;*.png`. **-** désélectionne un groupe, et **\*** inverse la
  sélection. + et \* ne touchent pas aux dossiers, mais pour + vous pouvez cocher *Dossiers aussi*.
- Le **clic droit** et Ctrl+clic sélectionnent aussi.

Les fichiers sélectionnés reçoivent un √ et une autre couleur, et le bas du panneau montre leur nombre et leur
taille. Les touches Space, +, - et \* ne font cela que si la ligne de commande est vide.

## Copier, déplacer et supprimer

| Touche | Action |
|---|---|
| F5 | copier vers l'autre panneau |
| F6 | déplacer vers l'autre panneau ; tapez plutôt un nouveau nom pour renommer |
| Shift+F5 | copier le fichier sous le curseur dans le même dossier |
| Shift+F6 | renommer le fichier sous le curseur |
| F7 | créer un dossier ; `a/b/c` en crée trois d'un coup |
| F8 | mettre à la corbeille |
| Shift+F8 | supprimer définitivement |

Vous pouvez changer la destination avant d'appuyer sur Enter ; un ↓ à côté d'un champ signale des réponses
précédentes, que Ctrl+↓ affiche.

**Options de copie**
- *Suivre les liens* copie le fichier vers lequel un lien pointe, au lieu du lien. Cochez cette option pour copier un
  lien de votre disque dans un zip, vers un autre ordinateur ou vers un panneau en mode root, car QC ne peut pas y créer
  de liens.
- *Vérifier ensuite* relit la copie et la compare avec la source. C'est plus long, mais utile pour une sauvegarde
  ou une vieille clé USB.

**Pendant l'opération**

| Touche | Action |
|---|---|
| P | mettre en pause et reprendre |
| B | continuer en arrière-plan, pour que vous puissiez travailler |
| N | commencer maintenant, si la tâche en attend une autre |
| Esc | abandonner |

**Ctrl+B** liste les tâches en arrière-plan. Les copies s'attendent l'une l'autre, car l'une après l'autre va plus vite
sur un même disque. Vous les préférez toutes en même temps ? Désactivez *Les copies s'attendent l'une l'autre* dans les
réglages.

**Le fichier existe déjà ?** QC montre la date et la taille des deux, et dit lequel est le plus récent. Vous pouvez
écraser, ignorer, renommer, ou décider pour tous les fichiers à la fois : *Tout*, *Tout ignorer* ou *Plus récents
seulement*. Sur votre propre ordinateur, *Ajouter* met le nouveau fichier à la fin de l'ancien.

Un fichier est d'abord copié sous un nom temporaire. Si vous abandonnez en route, ou si le disque est plein, l'ancien
fichier reste donc intact. Seul *Ajouter* écrit dans l'ancien fichier lui-même. Sur btrfs et xfs, une copie sur le même
disque est instantanée et ne prend pas de place supplémentaire tant que vous ne la modifiez pas.

## Annuler et la corbeille

**Ctrl+Z** annule ce que vous avez supprimé avec F8, déplacé ou renommé, y compris en série. QC montre d'abord ce qui va
revenir. Appuyez encore pour l'action d'avant. Cela vaut pour les actions sur votre propre ordinateur, jusqu'à ce que
vous fermiez QC. Les copies ne sont pas annulées : supprimez-les vous-même. Un fichier écrasé ne revient pas non plus.

**Alt+Del** ouvre la corbeille avec tout son contenu, y compris ce que d'autres programmes y ont mis. C'est la même
corbeille que celle de votre bureau.

| Touche | Action |
|---|---|
| Enter | remettre à sa place |
| F8 | supprimer définitivement |
| Shift+F8 | vider toute la corbeille |

Il n'y a pas de corbeille dans les archives, sur d'autres ordinateurs et en mode root. F8 y supprime définitivement, et
QC le dit avant de le faire.

## Voir et éditer

**F3** ouvre la visionneuse. Elle accepte aussi de très gros fichiers, car elle ne lit que la partie affichée.

- **F7** cherche du texte, des octets hexadécimaux ou une expression régulière ; **n** et **N** continuent.
- **F4** passe du texte à l'hexadécimal et inversement.
- **F5** va à une ligne (`120`), une position (`0x100`) ou un pourcentage (`50%`).
- **F8** essaie un autre encodage, pour les vieux fichiers avec des caractères bizarres.
- **+** et **-** vont au fichier suivant et au précédent du dossier.
- Un programme Commodore 64 en BASIC (`.prg`) s'ouvre sous forme de listing. **F9** passe du listing aux octets et
  inversement.

F3 sur un dossier calcule sa taille.

**F4** ouvre l'éditeur, et **Shift+F4** crée un nouveau fichier. L'éditeur a la coloration syntaxique, l'annulation, la
recherche et le remplacement, et utilise le presse-papiers du système. Les touches sont celles que vous connaissez :
Ctrl+C, Ctrl+X, Ctrl+V, Ctrl+Z, et Ctrl+S ou F2 pour enregistrer. F1 montre le reste. L'éditeur ouvre des fichiers
jusqu'à 64 Mo.

Ce que vous copiez ou coupez arrive dans le presse-papiers du système, sous Wayland et X11, avec les programmes de la
[page d'installation](install.md#ce-quil-faut). Sous X11, Ctrl+V ne colle que ce que vous avez copié dans QC. Pour du
texte d'un autre programme, utilisez la touche de votre terminal pour coller, souvent Ctrl+Shift+V.

Vous préférez votre propre éditeur ? Une option dans *Options › Réglages…* fait que F4 lance `$EDITOR`. Si `$VISUAL` est
défini aussi, c'est lui qui est utilisé.

![Thème Commodore 64](../c64.png)

## La ligne de commande

Tapez, tout simplement : le texte va sur la ligne de commande sous les panneaux, et Enter l'exécute dans le dossier du
panneau actif.

| Touche | Action |
|---|---|
| Tab | compléter un nom ou une commande |
| Alt+Enter ou Ctrl+J | mettre les noms des fichiers sélectionnés sur la ligne |
| Ctrl+↑ et Ctrl+↓ | commandes précédentes ; Alt+F9 en donne la liste |
| Ctrl+O | revoir la sortie des commandes précédentes |
| Ctrl+G | ouvrir un shell dans ce dossier ; `exit` vous ramène |
| Ctrl+Y ou Esc | effacer la ligne |

**Aide pour les commandes.** Tapez `?` pour une liste d'exemples de commandes, ou `? disque` pour y chercher. Enter en
place une sur la ligne de commande, avec vos fichiers sélectionnés déjà remplis, sans l'exécuter. Complétez-la
d'abord : les mots en majuscules sont à remplir. F1 ouvre la page de manuel.

![Aide pour les commandes du terminal](../commands.png)

Quand le panneau actif montre un autre ordinateur, les commandes s'y exécutent. En [mode
root](#fichiers-réservés-à-root), elles s'exécutent en root.

## Archives

**Enter** sur une archive l'ouvre comme un dossier. Copiez-en des fichiers avec F5, regardez-les avec F3.

| Type | Lire | Modifier |
|---|---|---|
| zip, jar, war, apk, cbz, whl, xpi | oui | oui : y copier, créer des dossiers, supprimer, éditer |
| tar, aussi avec gz, bz2, xz ou zst | oui | non |
| 7z, rar, cbr, iso, rpm, deb, cab, arj, lzh, lha, cpio, dmg, wim | avec `7z` | non |
| d64, d71, d81 (images de disquettes Commodore) | oui | non |

Vous ne pouvez pas renommer ni copier des fichiers à l'intérieur d'un zip. Un zip dans une autre archive ou sur un autre
ordinateur est en lecture seule : copiez-le d'abord sur votre propre disque.

**Alt+F5** compresse les fichiers sélectionnés en zip, tar.gz, tar.xz, tar.zst, tar ou 7z. **Alt+F6** extrait des
archives, chacune dans son propre dossier sauf si vous le désactivez. Pour tar.zst, il faut Python 3.14 ou plus récent,
et pour 7z le programme `7z`.

Un zip reçoit le fichier vers lequel un lien pointe, pas le lien. Les liens vers des dossiers sont laissés de côté, et
QC vous dit lesquels. Un tar garde les liens tels quels.

Les fichiers comme `.docx` et `.epub` sont en fait des zip, mais Enter les ouvre avec leur propre programme.

## Clés USB et disques

**Alt+F1** (ou Shift+F1) ouvre la liste pour le panneau gauche, et Alt+F2 pour le droit. Elle montre tous les disques avec
leur espace libre, vos favoris, la corbeille et SSH.

- Un disque marqué *(non monté)* est branché mais pas encore utilisé. **Enter** le monte et l'ouvre.
- Un disque marqué **⏏** peut être retiré. **Del** le retire en sécurité : QC écrit tout ce qui est encore en attente, et
  vous dit quand vous pouvez l'enlever.

QC utilise pour cela `udisksctl`, comme votre bureau, donc normalement sans root. S'il faut quand même un mot de passe,
le système le demande.

## D'autres ordinateurs par SSH

Choisissez *Connexion SSH…* dans la liste des disques (Alt+F1). QC propose les ordinateurs de `~/.ssh/config` et ceux que
vous avez déjà utilisés, ou vous tapez `utilisateur@ordinateur`. Un mot de passe ou une question sur la clé de l'hôte
apparaît sur l'écran normal.

Ensuite, le panneau fonctionne comme les autres : copier dans les deux sens, voir, éditer, renommer et supprimer. Un
fichier que vous éditez est rapatrié, puis renvoyé quand vous l'enregistrez. La suppression est définitive, car il n'y a
pas de corbeille de l'autre côté. *Comparer les dossiers* fonctionne aussi, mais [la plupart des outils ont besoin d'un
dossier local](#rechercher-des-fichiers).

La connexion utilise votre propre programme `ssh`, avec vos clés et vos réglages, et reste ouverte cinq minutes après la
dernière utilisation. Pour un ordinateur sur un autre port, ou avec sa propre clé, ajoutez-le à `~/.ssh/config` :

```
Host nas
    HostName 192.168.1.20
    User moi
    Port 2222
```

L'autre ordinateur a besoin des versions GNU de `find`, `cp` et `sha256sum`, comme tout Linux normal. Les petits systèmes
avec BusyBox, et certains NAS, ne les ont pas par défaut.

## Fichiers réservés à root

Vous n'avez pas le droit d'écrire quelque part ? QC propose de continuer en root, après un avertissement clair, et `sudo`
demande votre mot de passe. **Ctrl+X** active et désactive le mode root à la main.

En mode root, le titre du panneau est rouge. QC lui-même ne tourne jamais en root : seules les commandes séparées de ce
panneau le font, comme la copie d'un fichier. **Ce que vous y tapez sur la ligne de commande s'exécute aussi en root, et
Ctrl+G ouvre un shell root.** L'autre panneau reste à vous. Il n'y a ni corbeille ni annulation en mode root : prenez
votre temps.

En mode root, vous pouvez copier, déplacer, renommer, supprimer, voir, éditer, créer des dossiers et comparer. [La
plupart des autres outils](#rechercher-des-fichiers) n'y fonctionnent pas, comme *Attributs*. Utilisez alors une
commande, par exemple `chown`.

## Rechercher des fichiers

Cet outil et la plupart des suivants ne fonctionnent que dans des dossiers ordinaires de votre propre ordinateur : ni
dans une archive, ni par SSH, ni en mode root. *Comparer les dossiers* et *Comparer les fichiers* y fonctionnent, eux.

**Alt+F7** cherche à partir du dossier actuel et en dessous. Vous pouvez combiner :

- **Nom :** `rapport` trouve tous les noms qui contiennent ce mot ; `*.jpg;*.png` trouve ces types.
- **Contenu :** du texte ou une expression régulière.
- **Taille :** au moins `10M`, par exemple.
- **Date :** modifié au cours des derniers jours ; vous choisissez combien.
- Les fichiers cachés, les dossiers, et s'il faut rester sur un seul disque.

Dans la liste des résultats, Enter va au fichier, F3 le montre et F4 l'édite. **F5 met tous les résultats dans un
panneau**, où vous pouvez les sélectionner, copier et supprimer comme dans un dossier.

## Comparer et synchroniser des dossiers

Ouvrez un dossier dans chaque panneau, et choisissez dans le menu *Commandes*.

**Comparer les dossiers** marque ce qui diffère, pour que vous puissiez le copier avec F5.

| Choix | Compare |
|---|---|
| Date et taille | rapide ; sélectionne le plus récent des deux |
| Taille seulement | utile quand les dates ont été perdues |
| Contenu complet | lit tous les fichiers des deux dossiers |
| Contenu complet, avec tous les sous-dossiers | toute l'arborescence, et donne la liste des différences |

Le dernier est le moyen de contrôler une sauvegarde. Il fonctionne aussi par SSH : l'autre ordinateur calcule lui-même
les sommes de contrôle, donc les fichiers ne voyagent pas. Enter dans la liste va au fichier.

**Synchroniser les dossiers** rend identiques les fichiers de deux dossiers locaux, avec tous les sous-dossiers.
Choisissez le sens : les deux, où le fichier le plus récent gagne, ou un miroir d'un côté vers l'autre. Un miroir
supprime aussi ce qui n'existe que de l'autre côté. QC peut aussi comparer le contenu au lieu des dates, et inclure les
fichiers cachés. Vous voyez ensuite tout le plan, et rien ne se passe avant votre accord :

| Touche | Action |
|---|---|
| Space, ← ou → | changer le sens pour ce fichier |
| - | l'ignorer |
| Del | le supprimer, s'il n'existe que d'un côté |
| F3 | montrer la différence |
| Enter | exécuter le plan |

Un fichier marqué **≠** diffère, mais aucun des deux côtés n'est plus récent. Rien ne lui arrive tant que vous n'avez
pas choisi un sens.

Les fichiers supprimés vont à la corbeille, mais pas les fichiers écrasés. Les dossiers vides ne sont pas copiés, et les
dossiers ne sont jamais supprimés.

**Comparer les fichiers** montre la différence entre deux fichiers sélectionnés, ou entre les fichiers sous le curseur
des deux panneaux. Avec de très gros fichiers, cela peut durer longtemps, et Esc ne l'arrête pas.

## Renommer beaucoup de fichiers

Sélectionnez les fichiers et appuyez sur **Ctrl+N**. Le *masque* décrit le nouveau nom :

| Dans le masque | Devient |
|---|---|
| `[N]` | l'ancien nom, sans extension |
| `[N1-3]` | ses trois premiers caractères |
| `[E]` | l'extension |
| `[C]` | un compteur ; `001` au départ donne trois chiffres |
| `[D]` | la date du jour |

Quelques exemples :

| Vous voulez | Masque | Chercher → Remplacer |
|---|---|---|
| `IMG_4711.jpg` → `vacances 001.jpg` | `vacances [C].[E]`, compteur `001` | |
| `ma_vieille_chanson.mp3` → `ma vieille chanson.mp3` | `[N].[E]` | `_` → une espace |
| `notes.txt` → `2026-05-01 notes.txt` | `[D] [N].[E]` | |

Vous pouvez aussi passer les lettres en minuscules, en majuscules ou avec une première majuscule. *Aperçu* montre
d'abord tous les anciens et nouveaux noms. Enter renomme alors, Esc revient pour corriger, et Ctrl+Z annule tout
ensuite. Si un fichier ne peut pas être renommé, tous gardent leur ancien nom.

## Git

Dans un dépôt git, chaque fichier montre son état à côté de son nom :

| Marque | Signification |
|---|---|
| M | modifié |
| + | nouveau |
| ! | en conflit |
| · | ignoré |

**Ctrl+F8** ouvre l'écran Git, avec tout ce qui a changé.

![L'écran Git](../git.png)

| Touche | Action |
|---|---|
| Enter | montrer les différences de ce fichier |
| Space | choisir ce fichier pour le commit, ou le retirer (√) |
| A | tout choisir |
| C | écrire un message et faire le commit |
| L | historique |

Cet écran a quelques signes de plus : **-** est un fichier supprimé, **R** un fichier renommé, et **±** un fichier
modifié à nouveau après que vous l'avez choisi. En cas de conflit (**!**), vous ne pouvez ni tout choisir ni faire de
commit : résolvez d'abord les conflits, puis appuyez sur Space sur chaque fichier. Un commit exécute aussi les hooks du
dépôt.

QC ne fait jamais de push ni de pull : utilisez pour cela la ligne de commande. Dans un dépôt qui apporte ses propres
programmes (*filters*), l'écran reste fermé par sécurité, car il suffirait de regarder pour les exécuter.

## Utilisation du disque, doublons et autres outils

Dans le menu *Commandes* :

- **Utilisation du disque** montre ce qui prend de la place, le plus gros d'abord. Enter descend, et F5 ouvre dans le
  panneau le dossier dont vous voyez le contenu.
- **Fichiers en double** compare les contenus, pas les noms. Le résultat arrive dans un panneau, où toutes les copies sauf la
  première sont sélectionnées. Vérifiez-le avant d'appuyer sur F8.

Dans le menu *Fichiers* :

- **Attributs** (Ctrl+A) : droits, propriétaire et heure, aussi pour tout ce qui est dans les sous-dossiers. Avec
  plusieurs fichiers, vous voyez les valeurs du premier. Valider sans rien changer donne ses droits à tous. Si vous ne
  changez que le propriétaire ou l'heure, les droits restent tels quels.
- **Créer un lien**, symbolique ou physique.
- **Découper** et **Assembler** : couper un gros fichier en parties, et les réunir.
- **Somme de contrôle** : SHA-256, SHA-1, MD5, SHA-512 ou BLAKE2.

## Système, réseau et services

**Ctrl+V** ouvre trois écrans. Tab va au suivant et F10 les ferme.

**Système** montre le processeur, la mémoire, les disques et les programmes. C, M, N et P trient les programmes par
processeur, mémoire, nom ou numéro. Del arrête celui qui est choisi, après une question.

![Informations système](../system.png)

**Réseau** montre la vitesse, les adresses et les connexions, et les ports ouverts. ← et → choisissent une connexion réseau.

**Services et journal** liste les services systemd, ceux en échec en haut. La moitié inférieure montre le journal du
service choisi. Enter ouvre son journal depuis le démarrage de l'ordinateur, et E montre toutes les erreurs depuis ce
moment. Les deux montrent au plus les 5000 dernières lignes. La lecture peut prendre un moment, et Esc ne l'arrête pas.
Certains journaux ne sont visibles que pour les administrateurs.

![Services et journal](../services.png)

## Réglages, thèmes et langues

Tout est dans le menu *Options*.

**Réglages** contient des options pour la corbeille, l'attente entre les copies, l'attente d'une touche après une commande,
les fichiers cachés, les dossiers en premier, la barre de menus, votre propre éditeur, une question avant de quitter, et le
lancement de QC avec chaque terminal.

**Thème de couleurs :** bleu Norton, nuit, clair, Commodore 64, noir et blanc, un écran vert ou ambre, contraste élevé sur
fond noir, et deux pour le daltonisme : rouge-vert et bleu-jaune.

**Langue :** anglais, néerlandais, frison, gronings, espagnol (aussi pour l'Argentine), français, allemand, italien,
portugais (aussi pour le Brésil), polonais, turc, indonésien, vietnamien, russe, ukrainien, chinois, japonais, coréen,
hindi, arabe et klingon. Après le changement, vous pouvez garder la nouvelle langue ou revenir en arrière. L'arabe
dépend de la façon dont votre terminal gère le texte de droite à gauche. Le klingon n'a pas de mots pour beaucoup de
termes informatiques : certains sont donc décrits, et d'autres restent en anglais.

**Économiseur d'écran :** un ciel étoilé, la vitesse de distorsion ou les deux en alternance. Il démarre après 5 minutes
sans touche ; vous pouvez changer ce délai ou désactiver l'économiseur. Shift+F9 le lance tout de suite.

![Économiseur d'écran](../screensaver.png)

## Le menu utilisateur

**F2** ouvre un menu avec vos propres commandes. Changez-le avec *Options › Modifier le menu utilisateur*. Une ligne sans
retrait est une entrée, qui commence par sa touche ; les lignes en retrait en dessous sont exécutées :

```
b  Sauvegarder la sélection dans l'autre panneau
    rsync -avh --progress %s %D/

p  Réduire l'image
    magick %f -resize %{Largeur en pixels :} petit-%f
```

| Code | Devient |
|---|---|
| `%f` | le fichier sous le curseur |
| `%s` | tous les fichiers sélectionnés |
| `%d` | ce dossier |
| `%F` | le fichier sous le curseur de l'autre panneau, avec son chemin complet |
| `%D` | le dossier de l'autre panneau |
| `%{question}` | votre réponse à une question |
| `%%` | un signe pour cent |

Les noms sont protégés automatiquement, donc les espaces ne posent pas de problème. Ne mettez pas vous-même de
guillemets autour des codes. Les commandes ne s'exécutent que si le panneau actif montre un dossier de votre propre
ordinateur, et pas en mode root.

## Associations de fichiers

Enter ouvre un fichier avec le programme de votre bureau, ou dans la visionneuse si c'est du texte. **Un programme ou un
script exécutable est lancé** : utilisez F3 si vous voulez seulement le regarder. Les archives s'ouvrent comme un
dossier.

Pour choisir un autre programme pour un type de fichier, utilisez *Options › Modifier les associations* :

```
*.pdf = okular %f &
*.mp3 = mpv %f
```

La première ligne qui convient est utilisée. `&` à la fin lance le programme sans l'attendre. Ne le mettez pas pour les
programmes qui tournent dans le terminal.

## Les fichiers que QC garde

| Où | Quoi |
|---|---|
| `~/.config/qc/menu` | votre menu utilisateur |
| `~/.config/qc/assoc` | les associations de fichiers |
| `~/.config/qc/state.json` | les réglages, les onglets, les favoris, et l'historique des dossiers, des commandes et des fenêtres |

L'historique des commandes est enregistré en clair : ne tapez donc pas de mots de passe sur la ligne de commande. Supprimez
`state.json` pendant que QC est fermé pour repartir de zéro. QC n'établit aucune connexion de lui-même et n'envoie rien à
personne.

## Démarrer depuis la ligne de commande

```
qc [GAUCHE] [DROITE]    démarrer avec ces dossiers
qc -v FICHIER           seulement voir
qc -e FICHIER           seulement éditer
qc --saver              seulement l'économiseur d'écran
qc --cwd-file FICHIER   écrire le dernier dossier dans FICHIER en quittant
qc --shell-init         fonction shell : rester dans le dernier dossier après avoir quitté
qc --version            numéro de version
```

`qc -e` peut aussi être votre éditeur ailleurs, par exemple avec `git config --global core.editor "qc -e"`.

## Toutes les touches

Ce sont les mêmes listes que celles de F1.

<!-- keys: a test checks that these tables are the same as qclib/help.py -->

### Écran principal

| Touches de fonction | |
|---|---|
| F1 | Aide |
| F2 | Menu utilisateur |
| F3 | Voir ; sur un dossier : sa taille |
| Shift+F3 | Voir en hexa |
| F4 | Éditer |
| Shift+F4 | Nouveau fichier |
| F5 | Copier |
| Shift+F5 | Copier dans ce même dossier |
| F6 | Déplacer ou renommer |
| Shift+F6 | Renommer |
| F7 | Nouveau dossier |
| F8 | Mettre à la corbeille |
| Shift+F8 | Supprimer définitivement |
| F9 | Barre de menus |
| Shift+F9 | Lancer l'économiseur d'écran |
| F10 | Quitter |
| Alt+F1/F2, Shift+F1/F2 | Disques, panneau gauche ou droit |
| Alt+F5/F6 | Compresser / extraire |
| Alt+F7 | Rechercher des fichiers |
| Alt+F8, Ctrl+F | Dossiers visités |
| Alt+F9 | Historique des commandes |
| Alt+F10 | Arborescence des dossiers |
| Ctrl+F1/F2 | Masquer un panneau |
| Ctrl+F3..F7 | Trier par nom, extension, heure, taille, aucun |
| Ctrl+F8 | Git : changements, commit, historique |

| Panneaux | |
|---|---|
| Tab | Autre panneau ; complète le texte de la ligne de commande |
| Enter | Ouvrir dossier, archive, image disque ou fichier |
| Ctrl+PgUp/PgDn | Dossier parent / ouvrir |
| Alt+a..z, Ctrl+S | Recherche rapide par nom |
| Alt+←/→ | Dossier précédent / suivant |
| Ctrl+T/W | Ouvrir / fermer un onglet |
| Alt+PgUp/PgDn | Changer d'onglet |
| Ctrl+Q/L | Aperçu rapide / infos dans l'autre panneau |
| Ctrl+U | Échanger les panneaux |
| Ctrl+E | Même dossier dans l'autre panneau |
| Ctrl+P | Masquer l'autre panneau |
| Ctrl+D | Dossiers favoris |
| Alt+. | Fichiers cachés oui/non |
| Ctrl+R | Actualiser |

| Sélection | |
|---|---|
| Insert | Sélectionner et descendre |
| Space | Sélectionner ; montre aussi la taille d'un dossier |
| + - \* | Sélectionner, désélectionner ou inverser un groupe |

| Fichiers | |
|---|---|
| Ctrl+A | Attributs : droits, propriétaire, heure |
| Ctrl+N | Renommer plusieurs fichiers |
| Ctrl+Z | Annuler une suppression, un déplacement ou un renommage |
| Alt+Del | Corbeille : voir, restaurer ou vider |
| Ctrl+B | Tâches en arrière-plan |
| Ctrl+X | Mode root oui/non |
| Ctrl+V | Système, réseau, services |
| M + ! · | Git : modifié, nouveau, conflit, ignoré |

| Ligne de commande | |
|---|---|
| ? word | Chercher des exemples de commandes |
| cd word | Sauter à un dossier visité avec ce mot |
| Ctrl+↑/↓ | Commande précédente / suivante |
| Alt+Enter, Ctrl+J | Insérer le nom du fichier |
| Ctrl+O | Afficher la sortie des commandes |
| Ctrl+G | Shell dans ce dossier |
| Ctrl+Y | Effacer la ligne |

### Visionneuse

| Touches de fonction | |
|---|---|
| ↑ ↓ PgUp PgDn Home End | Défiler |
| F2 | Retour à la ligne oui/non ; sinon ← et → défilent |
| F4 | Hexa / texte |
| F5 | Aller à une ligne, position (0x100) ou pourcentage (50%) |
| F6 | Éditer |
| F7 | Rechercher : texte, hexa ou regex |
| n / N | Résultat suivant / précédent |
| F8 | Encodage du texte |
| F9 | Listing C64 BASIC d'un PRG oui/non |
| + / - | Fichier suivant / précédent du dossier |
| F3, F10, Esc, q | Fermer |

### Éditeur

| Touches de fonction | |
|---|---|
| F2, Ctrl+S | Enregistrer |
| Shift+F2 | Enregistrer sous |
| Shift+←↑↓→ | Sélectionner |
| F3 | Marquage oui/non |
| Ctrl+A | Tout sélectionner |
| Ctrl+C/X/V | Copier, couper, coller via le presse-papiers du système |
| Ctrl+Z/R | Annuler / rétablir |
| F7, Ctrl+F | Rechercher |
| Shift+F7 | Chercher le suivant |
| F4 | Chercher et remplacer |
| F8 | Supprimer la sélection ou la ligne |
| Ctrl+Y | Supprimer la ligne |
| Tab, Shift+Tab | Indenter ; aussi les lignes sélectionnées |
| F9, Ctrl+G | Aller à la ligne |
| F10, Esc | Fermer |

<!-- /keys -->

## Questions

**Peut-il abîmer mes fichiers ?** QC demande avant de supprimer ou d'écraser, utilise la corbeille quand c'est possible, et
laisse l'ancien fichier intact si une copie échoue. Gardez quand même une sauvegarde de ce qui compte, comme avec tout
programme qui manipule des fichiers.

**Fonctionne-t-il sous macOS ou BSD ?** Il a été fait pour Linux et n'a pas été essayé ailleurs. Les écrans système lisent
des fichiers propres à Linux : ceux-là au moins ne fonctionneront pas.

**Et par rapport à Midnight Commander ?** Les deux ont deux panneaux et à peu près les mêmes touches. QC n'exécute pas les
scripts de mc et ne lit pas ses réglages.

**Une traduction est fausse. Où la corriger ?** Dans `qclib/lang_xx.py`, une ligne par texte ; pour le français,
`qclib/lang_fr.py`. Vous pouvez la changer dans votre propre copie, ou ouvrir un ticket.

**J'ai trouvé une erreur.** [Ouvrez un ticket](https://github.com/ErikBosman/quick-commander/issues), et dites ce que vous
avez fait, ce qui s'est passé, et quelle distribution, quel terminal et quelle version (`qc --version`) vous utilisez. Elle ne
sera pas forcément corrigée : c'est un projet personnel.

**Puis-je faire ma propre version ?** Oui. Faites un fork et transformez-le en ce que vous voulez, à condition de garder le
[texte de la licence](../../LICENSE) avec.

Cette page est une traduction faite par une IA. En cas de doute, la [version anglaise](../manual.md) fait foi.
