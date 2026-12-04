"""Assemble the public releases in _UA/release: a .zip with an .exe patcher
and a _python .zip with the same patcher as source.

Only our own files go in: patcher, translation (*_uk.json), documents and the
Noto Sans font (SIL OFL). No game files and nothing of this copy's settings.
"""
import os
import shutil
import subprocess
import sys
from importlib.metadata import distribution
from ua_common import UA, TRANSLATION

VERSION = '0.9.2'
SOURCE = UA / 'release_src'
OUT = UA / 'release'

NAME = 'DigimonSurvive_UA'
# bundled into the .exe, so their licence texts travel with it
LIBRARIES = ['UnityPy', 'numpy', 'scipy', 'freetype-py', 'pillow', 'lz4', 'brotli', 'fsspec', 'attrs',
             'texture2ddecoder', 'etcpak', 'astc-encoder-py', 'archspec', 'tpk_ar', 'pyinstaller']


def common(folder):
    """Translation and font, the same in both variants."""
    (folder / 'fonts').mkdir(parents=True)
    own = UA / 'fonts/NotoSans-Regular.ttf'   # present in the public source folder
    shutil.copyfile(own if own.exists() else 'C:/Windows/Fonts/NotoSans-Regular.ttf',
                    folder / 'fonts/NotoSans-Regular.ttf')
    count = 0
    for path in TRANSLATION.rglob('*_uk.json'):
        target = folder / 'translation' / path.relative_to(TRANSLATION)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        count += 1
    return count


def documents(source, folder):
    for path in source.iterdir():
        if path.is_file():
            # cmd.exe needs CRLF; Notepad is happy with it too
            (folder / path.name).write_text(path.read_text(encoding='utf-8'), encoding='utf-8', newline='\r\n')


def pack(parent, suffix):
    archive = shutil.make_archive(str(OUT / f'{NAME}_v{VERSION}{suffix}'), 'zip', parent, NAME)
    print(archive, round(os.path.getsize(archive) / 1e6, 1), 'MB')


def python_variant():
    folder = OUT / 'python' / NAME
    shutil.rmtree(folder, ignore_errors=True)
    print(common(folder), 'translation files')
    documents(SOURCE, folder)
    (folder / 'patcher').mkdir()
    for name in ('patcher.py', 'build.py', 'ua_common.py'):
        shutil.copyfile(UA / 'scripts' / name, folder / 'patcher' / name)
    pack(folder.parent, '_python')


def exe_variant():
    work, parent = UA / 'release_work', OUT / 'exe'
    shutil.rmtree(parent, ignore_errors=True)
    command = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onedir', '--console',
               '--name', NAME, '--distpath', str(parent), '--workpath', str(work), '--specpath', str(work),
               '--paths', str(UA / 'scripts'), '--collect-all', 'UnityPy', '--collect-all', 'archspec',
               '--collect-all', 'tpk_ar', '--hidden-import', 'PIL.Image']
    # sound export of UnityPy is not used, and FMOD may not be redistributed
    for module in ('fmod_toolkit', 'pyfmodex'):
        command += ['--exclude-module', module]
    subprocess.run(command + [str(UA / 'scripts/patcher.py')], check=True, capture_output=True)
    folder = parent / NAME
    common(folder)
    documents(SOURCE / 'exe', folder)
    licences = folder / 'licenses'
    licences.mkdir()
    for library in LIBRARIES:
        dist = distribution(library)
        found = [f for f in dist.files if any(w in f.name.upper() for w in ('LICENSE', 'LICENCE', 'COPYING'))
                 and f.suffix not in ('.py', '.pyc')]
        for number, f in enumerate(found):
            shutil.copyfile(dist.locate_file(f), licences / f'{library}_{number}_{f.name}')
        if not found:
            meta = dist.metadata
            (licences / f'{library}.txt').write_text(
                f"{library}: {meta.get('License-Expression') or meta.get('License')}\n{meta.get('Home-page') or ''}\n",
                encoding='utf-8')
    shutil.copyfile(os.path.join(sys.base_prefix, 'LICENSE.txt'), licences / 'Python_LICENSE.txt')
    pack(parent, '')


if __name__ == '__main__':
    for old in OUT.glob(f'{NAME}*'):
        shutil.rmtree(old) if old.is_dir() else old.unlink()
    python_variant()
    exe_variant()
