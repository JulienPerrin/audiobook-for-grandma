# TODO

## On this project

### Minimum viable product

- [x] télécharger un livre
- [x] lire un livre
  - [x] with the right encoding
- [x] sauter le début inutile du livre
  - [x] skip until \*\*\* START OF THE GUTEMBERG PROJECT
- [x] choose the languages of the books to read
- [x] add a command to stop the readings, and another to resume the reading
  - [x] add the bookmark fonctionality
    - [x] save bookmark on DB
    - [x] when the app is stoped and restarted, start 5 lines before bookmark
- [x] add a command to skip to the next book
  - [x] get all the list of books
    - [x] save all books metadata
  - [x] suggestion algorithm for books
    - [x] base first suggestions on the number of downloads
    - [x] base suggestions on the percetage of the books read and their authors
    - [x] suggest based on book subject
  - [x] save skipped books and do not suggest them again
- [x] add a command to download all the database in a certain language for it to work offline

### Nice additional fonctionalities

- [x] find a way to kill current reading better than the actual stop option
- [ ] add a command to save book into favorites (too complicated ?)
  - [ ] add possiblity to remove from fav
  - [ ] add a command to read the favorites when the reading is stoped
- [x] reduce/increase volume
- [x] reduce/increase reading speed
- [x] make voice configurable in options
- [x] option file 
- [ ] moove back or forward

## Rasperry Pi interface

- [x] code a script so that when a button connected to the raspberry is pushed, a command is executed on this project
- [x] how to connect buttons to the Raspberry Pi so that my grandma can push them
  - [x] 8BidDio controller connected to the Raspberry via USB
- [ ] write tutorial on how I did it
  - buy the Raspberry Pi and the 8BitDo controller (links ?)
  - flash Linux on Raspberry (for exemple Noobs)
  - chmod +x install.sh
  - run install.sh
  - explain how to update options:
    - default volume
    - default rate of speech
    - default voice
    - default language

## Quick wins (bugs & perfs)

- [x] Corriger l'incrémentation de `lineNumber` dans `src/BookReader.py` (le marque-page n'avance pas dans la boucle `while`)
- [x] Corriger `hasGutenbergIntro()` et `skipGutenbergIntro()` dans `src/BookReader.py` (condition inversée + support de `*** START OF THE PROJECT GUTENBERG` et des livres Gallica)
- [x] Retirer `pip install` et `python -m build` de `start.sh` (les garder uniquement dans `install.sh` pour éviter lenteurs/échecs hors-ligne au boot)
- [x] Ajouter `WorkingDirectory` et `Restart=always` dans `afg.service`
- [x] Empêcher la double lecture simultanée sur le bouton B dans `read-8BitDo-usb-input.sh` (appeler `stop_reader` ou vérifier `pgrep` avant `--start`)
- [x] Utiliser `$LANGUAGE` au lieu de `fr` en dur dans `button_B` et remplacer la récursion infinie de `parse_8BitDo_USB_data` par une boucle `while true`
- [x] Passer en lazy imports dans `main.py` pour éviter 1-3s de latence à chaque appui bouton sur Raspberry Pi
- [x] Activer `PRAGMA journal_mode=WAL` et un `timeout` sur SQLite dans `src/DB.py` pour éviter les erreurs `database is locked`
- [x] Corriger `src/BookFinderGallica.py` : caster `startIndex`, `itemsPerPage`, `totalResults` en `int` et remplacer `777` par `0o777` dans `os.makedirs`
- [x] Supprimer le double appel à `downloadBookList()` dans `src/BookFinderGutenberg.py`
- [x] Migrer le packaging de `pip`/`setup.py` vers `uv` (`pyproject.toml` + `uv.lock`)

## Améliorations UX

- [ ] Ajouter un retour sonore immédiat (bip `.wav` via `aplay` ou annonce courte) à chaque appui bouton
- [ ] Mapper les boutons inutilisés (`L1`/`R1` ou `X`/`Y`) pour reculer / avancer de quelques phrases
- [ ] Améliorer le découpage des phrases dans `src/BookReader.py` (gérer `.`, `!`, `?`, `...`, abréviations comme `M.` et dialogues)

## Raspberry Pi (ARM 32/64, voix & fiabilité)

- [ ] Évaluer **Piper TTS** hors-ligne pour une voix française plus naturelle (`fr_FR-siwis-medium`, etc.)
  - [ ] En ARM64 (`aarch64`) : installation via `pip` (`piper-tts` / `onnxruntime`)
  - [ ] En ARM32 (`armv7l`) : utiliser le binaire C++ précompilé de `piper` en sous-processus (`piper | aplay`) pour éviter les soucis de wheels Python
- [ ] Explorer l'ajout de vrais livres audio lus par des humains (LibriVox, LitteratureAudio, Audiocité) lus via `mpv` / `mpg123` (quasi 0 % CPU sur ARM32 & ARM64)
- [ ] Limiter l'usure de la carte SD : ne committer le marque-page que toutes les N phrases et gérer la rotation des logs (`journald` ou `logrotate` à la place de `log/start.log` et `log/8BitDo.log` illimités)
- [ ] Ajouter une règle `udev` pour fixer un nom de périphérique stable (ex. `/dev/input/8bitdo`) au lieu de `/dev/input/js0`
- [ ] À moyen terme : remplacer `read-8BitDo-usb-input.sh` + appels CLI + `sudo kill` par un seul daemon Python (`evdev`) pour une réactivité instantanée et sans `sudo`
