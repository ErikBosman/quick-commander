# QuickCommander : guide rapide

[English](en.md) · [Nederlands](nl.md) · [Frysk](fy.md) · [Grunnegs](gos.md) · [Español](es.md) · [Español (Argentina)](es_AR.md) · **Français** · [Deutsch](de.md) · [Italiano](it.md) · [Português](pt.md) · [Português (Brasil)](pt_BR.md) · [Polski](pl.md) · [Türkçe](tr.md) · [Bahasa Indonesia](id.md) · [Tiếng Việt](vi.md) · [Русский](ru.md) · [Українська](uk.md) · [中文](zh.md) · [日本語](ja.md) · [한국어](ko.md) · [हिन्दी](hi.md) · [العربية](ar.md)

L'essentiel sur une page. Tout le reste est dans le [manuel complet](../fr/manual.md).

![Deux panneaux](../panels.png)

## Installer et lancer

Il vous faut Linux avec Python 3.12 ou plus récent, mais pas besoin d'être root.

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

S'il manque quelque chose, consultez la [page d'installation](../fr/install.md).

**Votre langue :** appuyez sur F9 et choisissez *Options › Language…*. En français, cela s'appelle
*Options › Langue (Language)…*.

## Comment ça marche

Vous voyez deux panneaux, chacun avec un dossier. Le panneau dont la barre est claire est actif. Les
fichiers vont du panneau actif vers l'autre.

1. Déplacez-vous avec ↑ et ↓. Enter ouvre un dossier, et Enter sur `..` remonte.
2. Tab passe à l'autre panneau. Ouvrez-y le dossier où les fichiers doivent aller.
3. Appuyez de nouveau sur Tab, placez la barre sur un fichier et appuyez sur F5. Enter le copie.

## Les touches les plus importantes

| Touche | Ce qu'elle fait |
|---|---|
| F1 | afficher toutes les touches |
| F9 | ouvrir le menu |
| Ctrl+K | trouver toute fonction par son nom |
| Tab | passer à l'autre panneau |
| Insert | sélectionner un fichier |
| F3 | voir un fichier |
| F4 | éditer un fichier |
| F5 | copier |
| F6 | déplacer ou renommer |
| F7 | créer un dossier |
| F8 | mettre à la corbeille |
| Ctrl+Z | annuler une suppression, un déplacement ou un changement de nom |
| Alt+F7 | rechercher des fichiers |
| Alt+. | afficher ou masquer les fichiers cachés |
| F10 | quitter |

La souris fonctionne aussi : clic, double-clic pour ouvrir, clic droit pour sélectionner.

**Une touche ne fait rien ?** Votre bureau l'utilise peut-être lui-même. Appuyez sur Esc, puis sur
un chiffre : Esc 5 correspond à F5, et Esc 0 à F10.

## Bon à savoir

- **Supprimer :** F8 utilise la corbeille, et Alt+Del l'ouvre. Shift+F8 supprime définitivement.
  Dans les archives, sur d'autres ordinateurs et en root, il n'y a pas de corbeille.
- **Archives :** Enter ouvre un zip, tar ou 7z comme un dossier. Alt+F5 compresse des fichiers et
  Alt+F6 les extrait.
- **Clés USB :** Alt+F1 affiche les disques. Enter ouvre une clé, et Del la retire en toute
  sécurité.
- **Autres ordinateurs :** choisissez *Connexion SSH…* dans cette même liste.
- **Commandes :** tapez simplement, et Enter exécute la commande dans ce dossier. `? disque` cherche
  des exemples.
- **Root :** Ctrl+X active et désactive le mode root. Soyez prudent : vous pouvez endommager le
  système.

## Réglages

Appuyez sur F9 et ouvrez *Options*. Vous y trouverez les réglages, les thèmes de couleurs (aussi
pour les daltoniens), la langue et l'économiseur d'écran.
