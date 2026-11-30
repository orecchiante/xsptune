# <img src="../../src/xsptune/gui/resources/xsptune.png" alt="" width="48" height="48" align="top"> XSPtune

[![Checks](https://github.com/orecchiante/xsptune/actions/workflows/checks.yml/badge.svg)](https://github.com/orecchiante/xsptune/actions/workflows/checks.yml)
[![Dernière version](https://img.shields.io/github/v/release/orecchiante/xsptune)](https://github.com/orecchiante/xsptune/releases/latest)
[![Licence : MIT](https://img.shields.io/badge/license-MIT-blue)](../../LICENSE)

Personnalisez les sons de notification, le nom Bluetooth et l’égaliseur de l’enceinte Xiaomi Sound Pocket.

[English](../../README.md) · [简体中文](README.zh.md) · [हिन्दी](README.hi.md) · [Español](README.es.md) · [العربية](README.ar.md) · **Français** · [বাংলা](README.bn.md) · [Português](README.pt.md) · [Русский](README.ru.md) · [Bahasa Indonesia](README.id.md)

![Capture d’écran de l’écran Sons de XSPtune : un son et un niveau pour tous les sons de notification, puis la liste de chaque son avec son niveau et un bouton de lecture.](../images/xsptune-tones-fr.png)

XSPtune est une application de bureau et un outil en ligne de commande pour l’enceinte Xiaomi Sound Pocket
(MDZ-37-DB). Il modifie les sons de notification (les sons brefs que l’enceinte joue lorsqu’elle s’allume, se
connecte ou signale une batterie faible), le nom Bluetooth et l’égaliseur. Ces réglages sont enregistrés dans
la mémoire flash de l’enceinte. Avant la première modification, XSPtune effectue donc une sauvegarde complète,
vérifie chaque écriture par rapport à celle-ci et peut tout rétablir à ces valeurs.

> [!WARNING]
> XSPtune écrit dans la mémoire flash de l’enceinte. Il vérifie chaque étape et ne modifie que les sons
> d’invite, le nom et l’égaliseur, mais vous l’utilisez à vos risques et périls. Lisez d’abord
> [Sécurité et récupération](../safety.md) (en anglais). XSPtune n’est affilié ni à Xiaomi ni à JieLi.

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Prérequis](#prérequis)
- [Installation](#installation)
- [Utilisation](#utilisation)
- [Ensembles de sons](#ensembles-de-sons)
- [Langues](#langues)
- [Vos données](#vos-données)
- [Autres enceintes](#autres-enceintes)
- [Fonctionnement](#fonctionnement)
- [Assistance](#assistance)
- [Contribution](#contribution)
- [Crédits](#crédits)
- [Licence](#licence)

## Fonctionnalités

| Fonctionnalité | État sur l’enceinte de référence |
|---|---|
| Réduire les sons de notification, un par un ou tous, par pas de 1,5 dB | ✅ Vérifié (−12 et −18 dB) |
| Remplacer les sons de notification par un ensemble de sons : l’un des quatre de XSPtune ou le vôtre | ✅ Vérifié (ensemble Soft ; les autres suivent les mêmes étapes) |
| Modifier le nom Bluetooth | ✅ Vérifié |
| Régler l’égaliseur (niveau général et bandes) | ✅ Vérifié |
| Rétablir les valeurs de votre première sauvegarde pour l’un de ces réglages | ✅ Vérifié |
| Sauvegarde complète de la mémoire flash de 1 Mio avant la première modification | ✅ Vérifié |
| Volume des sons de notification, volume par défaut et délai d’extinction automatique | ❌ Indisponible : le micrologiciel de l’enceinte les ignore |

[Formats de fichier](../formats.md) (en anglais) explique chaque élément en détail.

## Prérequis

| Système | État |
|---|---|
| macOS 12 ou version ultérieure (Apple Silicon ou Intel) | Testé avec l’enceinte sur Apple Silicon |
| Linux | Tests automatisés uniquement |
| Windows 10 ou 11 | Expérimental ; tests automatisés uniquement |

Il vous faut également un câble USB-C **de données** (certains câbles ne font que recharger) et, pour sauvegarder
et écrire :

- **macOS :** [libusb](https://libusb.info) (via [Homebrew](https://brew.sh) : `brew install libusb`) et les
  outils de ligne de commande d’Apple (`xcode-select --install`).
- **Linux :** `libusb-1.0-0` et polkit (`pkexec`), ou la [règle udev](../platforms.md) (en anglais).
- **Windows :** `libusb-1.0.dll` et le pilote WinUSB, installé avec [Zadig](https://zadig.akeo.ie).

La création de vos propres ensembles de sons nécessite aussi `ffmpeg` et `lame`. Dans l’application,
**Aide → Prérequis…** vérifie ces éléments et ouvre la commande ou la page officielle d’installation pour ceux
qui manquent.

## Installation

1. Téléchargez le fichier correspondant à votre système depuis la [dernière version](https://github.com/orecchiante/xsptune/releases/latest) :
   - macOS : `XSPtune-X.Y.Z-macOS.zip`. Décompressez-le et placez **XSPtune.app** dans Applications.
   - Linux : `XSPtune-X.Y.Z-Linux.tar.gz`. Extrayez-le et exécutez `xsptune/xsptune-launcher.sh`.
   - Windows : `XSPtune-X.Y.Z-Windows.zip`. Extrayez-le et ouvrez `XSPtune.exe` (`XSPtune.cmd` fait la même
     chose sous la forme d’un script simple que vous pouvez lire).
2. Ouvrez-le. Au premier lancement, une fenêtre de terminal explique ce qui sera installé et attend que vous
   appuyiez sur Entrée. Elle installe ensuite [uv](https://docs.astral.sh/uv/) (l’installateur Python
   d’Astral, s’il est absent) et XSPtune, inclus dans le téléchargement ; uv télécharge Python et Qt depuis
   leurs sources officielles. Tout est installé dans votre dossier utilisateur, sans droits
   d’administrateur. Le téléchargement représente environ 200 Mo, une seule fois. Les lancements suivants
   ouvrent directement XSPtune.

Les lanceurs contiennent XSPtune (environ 0,6 Mo), mais aucun logiciel tiers ; Python, Qt et libusb restent
donc à jour. Ils ne sont pas signés, le système affiche donc un avertissement au premier lancement :

- **macOS :** ouvrez XSPtune.app une fois, puis choisissez Réglages Système → Confidentialité et sécurité →
  **Ouvrir quand même**.
- **Windows :** dans le message SmartScreen, choisissez **Plus d’infos** →
  **Exécuter quand même**.

Pour désinstaller XSPtune, choisissez **Aide → Désinstaller XSPtune…** dans l’application. XSPtune se ferme
et une fenêtre de terminal supprime l’application et ses raccourcis (sur macOS, XSPtune.app est déplacée
dans la Corbeille). Le terminal vous demande ensuite si vous souhaitez supprimer vos sauvegardes. Par défaut,
elles sont conservées dans `~/.xsptune`. uv reste installé, car d’autres programmes peuvent l’utiliser.
La [documentation d’uv](https://docs.astral.sh/uv/getting-started/installation/#uninstallation) (en anglais)
explique comment le désinstaller.

<details>
<summary>Installer depuis les sources</summary>

Avec Python 3.11 ou version ultérieure (testé avec 3.11 et 3.15), depuis un clone de ce dépôt :

```sh
uv tool install '.[gui]'
```

`pipx install '.[gui]'` et `pip install '.[gui]'` fonctionnent également. `xsptune` est l’outil en ligne de
commande et `xsptune-gui` l’application.

</details>

## Utilisation

### Application

1. Connectez l’enceinte avec un câble USB de données et allumez-la.
2. Dans **Accueil**, choisissez **Créer la première sauvegarde**. XSPtune la conserve comme référence d’usine.
3. Modifiez les sons de notification dans **Sons**, l’égaliseur dans **Égaliseur** ou le nom Bluetooth dans
   **Nom**. Rien n’est encore transmis à l’enceinte ; ▶ lit chaque son tel qu’il sera diffusé.
4. Choisissez **Vérifier et écrire…**, vérifiez la liste des modifications, puis écrivez-les.
5. Débranchez le câble, attendez environ 10 secondes, puis allumez l’enceinte avec son bouton d’alimentation.

La sauvegarde et l’écriture nécessitent des droits d’administrateur uniquement pour le petit outil USB de
XSPtune. Sous macOS, une fenêtre de Terminal demande votre mot de passe, que XSPtune ne voit donc jamais ; sous
Linux, le système le demande. L’application, vos fichiers et son journal restent dans votre compte utilisateur.
[Droits d’administrateur](../platforms.md#administrator-rights) (en anglais) explique les détails.

![Capture d’écran de l’écran Égaliseur de XSPtune : une courbe de réponse en fréquence au-dessus d’un curseur de niveau général et de dix curseurs de bande.](../images/xsptune-equalizer-fr.png)

**Aide**, dans la barre latérale, répond aux problèmes courants.

### Ligne de commande

Exécutez `xsptune` sans argument pour voir l’état de l’enceinte et l’étape suivante.

```sh
xsptune backup                  # sauvegarde complète ; la première sert de référence d’usine
xsptune show                    # sons de notification, nom Bluetooth et égaliseur actuels
xsptune tones -12               # chaque son de notification à 12 dB sous le niveau d’origine
xsptune name "Enceinte cuisine" # nouveau nom Bluetooth
xsptune apply                   # affiche les modifications, demande confirmation, écrit et vérifie
```

`backup` et `apply` passent l’enceinte en mode maintenance (le mode utilisé pour lire et écrire sa mémoire) et
demandent votre mot de passe pour l’outil USB. Ne lancez pas `xsptune` avec `sudo`. Pour annuler toutes les
modifications, exécutez `xsptune reset all`, puis `xsptune apply`.

<details>
<summary>Toutes les commandes</summary>

| Commande | Nécessite | Description |
|---|---|---|
| *(aucune commande)* | — | Affiche l’état de l’enceinte, vos sauvegardes et l’étape suivante |
| `doctor` | — | Vérifie Python, libusb, les autorisations et la connexion, puis explique comment résoudre les problèmes |
| `status` | Enceinte connectée | Détecte l’enceinte et affiche les informations du micrologiciel |
| `maintenance` | Mode normal | Passe au chargeur USB (`backup` et `apply` le font automatiquement) |
| `backup` | Enceinte connectée, mot de passe | Lit toute la mémoire flash ; la première sauvegarde est enregistrée dans `original.bin` |
| `show [tones\|config\|eq] [--json]` | — | Affiche les valeurs actuelles, y compris les modifications en attente |
| `tones DB [--only NAME…]` | — | Définit un niveau par rapport au niveau maximal (≤ 0, multiple de 1,5) |
| `sounds SOUND [--only NAME…]` | — | Définit un son : `original` ou un ensemble (`xsptune sets list`) ; conserve les niveaux |
| `sets list\|guide\|folder` | — | Liste les ensembles, affiche le guide de création et le dossier des ensembles |
| `sets design RECIPE` / `sets convert --name N TONE=FILE…` | lame, ffmpeg | Crée un ensemble à partir d’une recette ou de fichiers audio |
| `sets import [PATH]` / `sets remove KEY` | — | Importe un ensemble (sans chemin : les nouveaux du dossier des ensembles) ou en supprime un |
| `name TEXT` | — | Définit un nouveau nom Bluetooth (1 à 31 octets) |
| `eq {main,eq2,post} [--global DB] [--band N:DB]` | — | Définit les valeurs de l’égaliseur |
| `reset {all,tones,name,eq}` | — | Rétablit les valeurs de la référence d’usine |
| `plan` | — | Liste les modifications en attente, les secteurs à écrire et l’état de la somme de contrôle |
| `apply [--yes]` | Enceinte connectée, mot de passe | Affiche le plan, demande confirmation, écrit et vérifie (`--yes` ignore la question) |
| `discard` | — | Abandonne les modifications en attente |
| `gui` | Interface installée | Ouvre l’application |
| `language [CODE\|auto]` | — | Affiche ou définit la langue |
| `adopt-original FILE` | — | Utilise une ancienne sauvegarde complète comme référence d’usine |

</details>

## Ensembles de sons

Un ensemble remplace les sons de notification de l’enceinte. XSPtune comprend quatre ensembles originaux (Soft,
Classic, Crystal et Minimal), synthétisés pour cette enceinte et calibrés pour que tous les sons aient le même volume sur l’enceinte. Choisissez-en un dans **Sons** ou avec `xsptune sounds soft`.

Vous pouvez aussi créer votre propre ensemble à partir d’une description ou de vos fichiers audio, vous-même ou
avec un agent d’IA. **Sons → Ensembles → Créer avec l’IA…** copie des instructions prêtes à l’emploi, et
`xsptune sets guide` affiche le guide complet ([Ensembles de sons personnalisés](../custom-sets.md), en
anglais). Les ensembles sont créés dans `~/Documents/XSPtune/Sets`, et XSPtune propose d’importer les nouveaux
qu’il y trouve. Avant de pouvoir utiliser un ensemble, XSPtune vérifie que chaque son a exactement la même
taille et le même format que le fichier d’usine qu’elle remplace.

Les sons d’appel entrant et de numérotation utilisent un autre format et ne peuvent pas encore être
remplacées.

## Langues

XSPtune suit la langue du système et est disponible en English, 中文 (简体), हिन्दी, Español, العربية,
Français, বাংলা, Português, Русский et Bahasa Indonesia.

```sh
xsptune language fr      # utiliser le français à partir de maintenant
xsptune language auto    # suivre à nouveau la langue du système
```

Les versions anglaise et espagnole sont relues par les responsables du projet. Les autres traductions ont été
rédigées avec l’aide de l’IA ; les corrections de personnes parlant ces langues sont les bienvenues (voir
[Contribution](../../CONTRIBUTING.md), en anglais).

## Vos données

Les sauvegardes et les réglages sont stockés dans `~/.xsptune/` (vous pouvez utiliser un autre dossier avec
`XSPTUNE_HOME`). Les sauvegardes contiennent le micrologiciel du fabricant et des données personnelles, comme
les associations Bluetooth et l’adresse MAC. **Ne les partagez pas**, même pour signaler un problème.

## Autres enceintes

Le Sound Pocket utilise la puce JieLi JL701N (BR28), et XSPtune fonctionne avec cette puce, pas avec des
éléments propres à Xiaomi. D’autres enceintes utilisant la même puce et la même structure SDK peuvent
fonctionner, mais seul le Sound Pocket a été testé. XSPtune effectue toujours une sauvegarde complète au
préalable et refuse d’écrire s’il ne reconnaît pas la disposition de la mémoire ou le micrologiciel.
[Autres appareils](../platforms.md#other-devices) (en anglais) fournit plus de détails.

## Fonctionnement

En mode normal, l’enceinte expose le protocole de configuration de JieLi par port série USB ; en mode
maintenance, elle expose un chargeur USB présent dans sa ROM. XSPtune lit et écrit la mémoire flash par le
chargeur, ce qui permet de vérifier immédiatement chaque écriture. Les modifications sont préparées sur une
copie déchiffrée de la mémoire, les sommes de contrôle sont recalculées et seuls les secteurs de 4 Kio qui
diffèrent sont écrits. [Protocole](../protocol.md) et [Formats de fichier](../formats.md) (en anglais)
décrivent chaque étape.

## Assistance

- Problèmes courants : **Aide** dans la barre latérale de l’application.
- Questions et signalements de bugs : [issues GitHub](https://github.com/orecchiante/xsptune/issues). Indiquez ce
  que vous avez fait, votre système et la version de XSPtune (affichée au bas de la barre latérale), mais ne
  joignez jamais vos sauvegardes.
- Problèmes de sécurité : consultez la [politique de sécurité](../../SECURITY.md) (en anglais).

## Contribution

Les traductions, les tests sous Linux et Windows et les signalements concernant d’autres enceintes JL701N sont
les bienvenus. [Contribution](../../CONTRIBUTING.md) (en anglais) explique comment lancer les tests et quels
fichiers ne jamais joindre à un signalement ; [AGENTS.md](../../AGENTS.md) (en anglais) décrit le code et ses règles de sécurité.

## Crédits

- [kagaimiq/jl-uboot-tool](https://github.com/kagaimiq/jl-uboot-tool) et
  [kagaimiq/jielie](https://kagaimiq.github.io/jielie/), pour le protocole du chargeur et la documentation de
  la puce.
- Le SDK public JL701N de JieLi, pour les formats de fichier.

Les ensembles de sons de XSPtune sont synthétisés à partir de zéro avec `tools/tone_sets.py` ; ils ne
contiennent ni échantillons ni sons d’usine. Les sons d’usine de l’enceinte ne sont jamais inclus. Le
chargeur de JieLi est téléchargé depuis jl-uboot-tool à un commit fixe et vérifié avec SHA-256 ; il n’est pas
distribué avec XSPtune.

## Licence

[MIT](../../LICENSE) © XSPtune contributors.
