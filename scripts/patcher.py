"""Patcher of the public release: builds the translation from the player's own files.

patcher.py [game folder]             install or update
patcher.py --restore [game folder]   put the original files back

The release carries only our translation and a font; game files are read from
the player's copy, the originals are kept in <game>/UA_backup.
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path
import UnityPy
import build
import ua_common

FROZEN = getattr(sys, 'frozen', False)   # the .exe build
ROOT = Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parents[1]
DATA = 'DigimonSurvive_Data/StreamingAssets/StandaloneWindows64'
PICTURES = 'mainmenututorialimages/it'
FONTS = [f'font/textmeshpro/it/tudshingopr6-{w} sdf' for w in ('medium', 'regular')]
FILES = ['gamesystem/game/systemtext/it', 'gamesystem/game/script/text/it', *FONTS, PICTURES]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_game(given):
    for folder in ([Path(given)] if given else [ROOT, ROOT.parent, Path.cwd()]):
        if (folder / DATA).is_dir():
            return folder.resolve()
    if not given:
        typed = input('Вкажіть теку гри (де лежить DigimonSurvive.exe): ').strip().strip('"')
        if typed:
            return find_game(typed)
    raise SystemExit('Це не тека Digimon Survive.')


def check_closed():
    tasks = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq DigimonSurvive.exe', '/NH'],
                           capture_output=True).stdout
    if b'DigimonSurvive.exe' in tasks:
        raise SystemExit('Спершу закрийте гру.')


def has_cyrillic(path):
    env = UnityPy.load(path.read_bytes())
    return any(c['m_Unicode'] == 0x430 for o in env.objects if o.type.name == 'MonoBehaviour'
               for t in [o.parse_as_dict()] if 'm_CharacterTable' in t for c in t['m_CharacterTable'])


def read_record(backup):
    path = backup / 'installed.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}


def save_originals(data, backup):
    """Keep a copy of every original; refresh it when the game itself changed."""
    record = read_record(backup)
    fresh = []
    for rel in FILES:
        current, saved = data / rel, backup / rel
        if not current.is_file():
            raise SystemExit(f'Немає файлу гри: {rel}')
        now = digest(current)
        if saved.exists() and now in (digest(saved), record.get(rel)):
            continue
        if rel in FONTS and has_cyrillic(current):
            raise SystemExit('Файли гри вже змінені, а їхніх оригіналів немає.\n'
                             'Steam: Властивості гри -> Встановлені файли -> Перевірити цілісність.')
        fresh.append(rel)
    for rel in fresh:
        (backup / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(data / rel, backup / rel)
    print('Оригінали збережено в', backup)


def install(game):
    data, backup = game / DATA, game / 'UA_backup'
    save_originals(data, backup)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        build.GAME, build.BACKUP = data, backup
        build.UA, build.BUILD = Path(work), Path(work) / 'build'
        ua_common.TRANSLATION = ROOT / 'translation'
        build.FONT_FILE = str(ROOT / 'fonts/NotoSans-Regular.ttf')
        print('Збирання перекладу, це займе кілька хвилин...')
        try:
            build.build_images('mainmenututorialimages')
        except AssertionError as error:
            print('УВАГА: картинки навчання не замінено (інша версія гри):', error)
        for weight in build.WEIGHT:
            build.build_font(weight)
        translations, _ = build.load_translations()
        used = (build.build_text('gamesystem/game/systemtext', translations)
                | build.build_text('gamesystem/game/script/text', translations))
        print(f'Перекладено рядків: {len(used)} з {len(translations)}')
        if len(used) < len(translations):
            print('УВАГА: частини рядків у вашій версії гри немає.')
        ready = [rel for rel in FILES if (build.BUILD / rel).exists()]
        record = read_record(backup)
        record.update({rel: digest(build.BUILD / rel) for rel in ready})
        # written first, so an interrupted copy can simply be run again
        (backup / 'installed.json').write_text(json.dumps(record, indent=1), encoding='utf-8')
        for rel in ready:
            shutil.copyfile(build.BUILD / rel, data / rel)
    print('\nГотово. Виберіть у грі італійську мову:\n'
          'Steam: Властивості гри -> Мова -> Italiano.')


def restore(game):
    data, backup = game / DATA, game / 'UA_backup'
    record = read_record(backup)
    if not record:
        raise SystemExit('Переклад цим патчером не встановлювався.')
    for rel, installed in record.items():
        current, saved = data / rel, backup / rel
        if digest(current) == installed:
            shutil.copyfile(saved, current)
            print('повернуто:', rel)
        else:
            print('пропущено (файл уже інший):', rel)
    (backup / 'installed.json').unlink()


def main():
    arguments = [a for a in sys.argv[1:] if a != '--restore']
    folder = find_game(arguments[0] if arguments else None)
    check_closed()
    (restore if '--restore' in sys.argv else install)(folder)


if __name__ == '__main__':
    sys.stdout.reconfigure(errors='replace')
    code = 0
    try:
        main()
    except SystemExit as stop:
        print(stop)
        code = 1
    except PermissionError as error:
        print('Немає доступу до файлу (гра відкрита або потрібні права адміністратора):', error)
        code = 1
    except Exception:
        traceback.print_exc()
        code = 1
    if FROZEN:   # keep the window of a double-clicked .exe open
        try:
            input('\nНатисніть Enter, щоб закрити...')
        except EOFError:
            pass
    sys.exit(code)
