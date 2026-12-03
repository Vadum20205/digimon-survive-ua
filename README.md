# Digimon Survive - Ukrainian translation (source)

Unofficial fan translation. This repository holds the source of the patcher and
the translated text. It contains no game files.

## Layout

| Path | What it is |
|---|---|
| `scripts/patcher.py` | the patcher: backs up the player's files, builds the Italian slot, installs or restores |
| `scripts/build.py` | adds Cyrillic glyphs to the game's fonts, inserts the text, switches tutorial pictures to English |
| `scripts/ua_common.py` | shared paths and loaders |
| `scripts/make_release.py` | assembles the release archives |
| `release_src/` | .bat files, README and requirements packed into the archives |
| `translation/` | Ukrainian text, key -> string |
| `fonts/` | Noto Sans (SIL Open Font License 1.1) |

## What the patcher does

It only reads and writes inside the game folder you point it at (originals go to
`UA_backup`) and a temporary folder. It does not use the network. The only
network access is `setup.bat` of the Python variant, which installs the
libraries of `release_src/requirements.txt` from PyPI into a local `.venv`.

## Run from source

    pip install -r release_src/requirements.txt
    python -X utf8 scripts/patcher.py "path to the game"

## Build the release archives (Windows 64-bit, Python 3.13)

    python -m venv venv
    venv\Scripts\pip install -r requirements-build.txt
    venv\Scripts\python -X utf8 scripts\make_release.py

The result appears in `release/`: `..._python.zip` (these sources) and the .exe
variant built with PyInstaller.

## AI disclosure

Most dialogue is machine translated (Google Translate); menus, system text and
part of the dialogue were drafted with Claude (Anthropic). The scripts were
written with Claude.

## Rights

Digimon Survive and all related names and text belong to their respective owners.
