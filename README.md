# Vampire Killer — MSX2 vers Mega Drive, édition FM

Version modifiée du portage Mega Drive de *Vampire Killer* (Akumajō Dracula,
Konami, 1986, MSX2, RC-744), avec un son réorchestré pour la console et un
menu de démarrage.

## Crédits

- **Jeu original :** Konami.
- **Portage Mega Drive, son FM, menu, god mode, choix du niveau :** 5Customs.

Le dépôt ne doit pas être publié avec les ROM : elles contiennent le jeu de Konami.

## Fonctions ajoutées

### Menu de démarrage

| Commande | Effet |
|---|---|
| Haut / Bas | Son **FM** (par défaut) ou **PSG** d'origine |
| Gauche / Droite | Niveau de départ, de 00 à 18 |
| ↑ ↑ ↓ ↓ ← → ← → B A | Active ou désactive le god mode |
| Start (ou A, B, C) | Lance le jeu |

Les choix sont perdus au reset, qui ramène au menu.

- **Niveau de départ :** il se charge après le titre et l'intro. Il ne sert
  qu'une fois : après un game over, la partie repart au niveau 00.
  Cette fonction vient du jeu lui-même : elle exploite le choix du niveau prévu
  pour la cartouche **コナミのゲームを10倍楽しむカートリッジ** de Konami. La
  cartouche n'est pas nécessaire : le menu reproduit les écritures de la routine
  présente en `$5E34` dans la ROM MSX2.
- **God mode :** la vie est remise au maximum après chaque coup et les vies en
  réserve ne descendent pas sous 2. Simon recule toujours quand il est touché.

### Son FM

| Canal | Rôle |
|---|---|
| FM 1 à 3 | Voies A, B et C du MSX2 (lead, accompagnement, basse) |
| FM 4 et 5 | Doublures désaccordées de A (à droite) et B (à gauche) |
| FM 6 (DAC) | Grosse caisse, caisse claire, charleston |
| PSG | Bruit des effets sonores |

Les partitions et les enveloppes de volume sont celles du jeu. En mode PSG, la
routine son de la v1.2 est utilisée et le pilote Z80 n'est pas chargé.

## Construire la ROM

### Prérequis

- Python 3
- `sdcc` (fournit `sdasz80`, `sdldz80`, `sdobjcopy`)
- binutils `m68k-elf` (`as`, `ld`, `objcopy`, `nm`)

### ROM de départ

Placer à la racine du projet le zip de la ROM MSX2 d'origine, sous un nom terminé
par `RC-744].zip`.

| Fichier | Taille | SHA-256 |
|---|---|---|
| ROM MSX2 | 131 072 | `99eabaaeb2b6c02220e131043d5a6401d0d8c5f413d89204547adcc04d65e7e2` |

`src/base.bps` transforme cette ROM en base Mega Drive (v1.2). Les sources de ce
portage sont perdues : ce fichier est à conserver, il ne peut pas être régénéré
depuis le projet.

### Construction

```sh
python3 tools/build.py
blastem build/VampireKiller_MD_FM.md
```

`build.py` refuse toute autre ROM de départ.

## Organisation

| Fichier | Contenu |
|---|---|
| `src/base.bps` | Portage Mega Drive v1.2, en patch de la ROM MSX2 |
| `src/driver.z80` | Pilote sonore Z80 : FM, percussions, bruit |
| `src/relay.s` | Code 68000 : menu, god mode, niveau, transfert vers le Z80 |
| `tools/build.py` | Assemblage, instruments, échantillons, police, patchs de la ROM |
| `tools/make_patch.py` | Patch BPS et notice dans `release/` (après `build.py`) |
| `tools/harness.py` | Émulation sans interface (libretro) pour les tests |
| `tools/check.py` | Contrôle du suivi des voies, de la batterie et de la justesse |
| `tools/test_menu.py` | Essais du menu : niveau de départ et code Konami |
| `tools/sheet.sh` | Planche de captures d'écran (`ffmpeg`) |

Les instruments se règlent dans `PATCHES` et `LEVELS`, dans `tools/build.py`.

## Notes techniques

### La base v1.2

Le code Z80 du jeu est recompilé en 68000. La ROM MSX2 est copiée intacte en
`$1F5ED2`, et un interpréteur Z80 prend le relais pour le code non traduit.
La RAM MSX `$C000-$FFFF` se trouve en `$FF9000`.

### Points modifiés

| Adresse ROM | Modification |
|---|---|
| `$000270` | L'initialisation vidéo passe d'abord par le menu |
| `$00429A` | Accroche appelée à chaque tick : god mode, niveau, son |
| `$004398` | La sortie PSG d'origine ne s'exécute qu'en mode PSG |
| `$00439C` | Deux trampolines, logés dans un ancien code jamais appelé |
| `$230000` | Code ajouté, pilote Z80 et échantillons |

La somme de contrôle de l'en-tête est recalculée.

### Mémoire

| Adresse | Usage |
|---|---|
| `$FFD300-$FFD305` | Variables ajoutées (zone libre du runtime) |
| `$FF808E` | Copie des 14 registres du PSG MSX2, tenue par le runtime |
| Z80 `$1F00-$1F0E` | Boîte aux lettres 68000 → Z80 |
| Z80 `$0C00` | Échantillons de batterie (8878 Hz) |

### Variables du jeu (adresses MSX)

| Adresse | Rôle |
|---|---|
| `$C000` | État : 2 démonstration, 3 intro, 4 chargement, 5 jeu |
| `$C410` | Vies en réserve |
| `$C411` | Niveau affiché (décimal codé) |
| `$C415` | Vie de Simon (32 au maximum) |
| `$D000` | Niveau réel (0 à 18) |
| `$D002` | Bloc du château (table en `$5E6A`) |

## Tests

```sh
mkdir -p build/run
python3 -I tools/harness.py build/VampireKiller_MD_FM.md build/run/fm \
    --frames 3660 --press 60:start:5 --press 660:start:10 --press 960:start:10 \
    --zdump --shot 2560
python3 -I tools/check.py
```

`check.py` attend exactement ce scénario. Le banc de test utilise le cœur
`genesis_plus_gx_libretro.so` dans `/usr/lib/libretro/`.

## État et limites

Testé en émulation (Genesis Plus GX, plus un essai rapide sous BlastEm).

- **Console réelle :** jamais essayée.
- **Contenu non vérifié :** boss, fin du jeu, une grande partie des bruitages,
  enchaînement après un niveau choisi au menu, mort par chute en god mode.
- **Percussions :** reconnues d'après leurs réglages sonores. Un bruitage qui
  leur ressemble serait joué comme un coup de batterie.
- **Machines 50 Hz :** les tables de hauteur sont calculées pour le 60 Hz.
