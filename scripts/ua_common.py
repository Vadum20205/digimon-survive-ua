"""Shared paths and loaders for the translation scripts."""
import json
from pathlib import Path
import UnityPy

UA = Path(__file__).resolve().parents[1]
GAME = UA.parent / 'DigimonSurvive_Data/StreamingAssets/StandaloneWindows64'
TEXT = GAME / 'gamesystem/game'
TRANSLATION = UA / 'translation'


def assets(path):
    """Yield (name, script) of every TextAsset in a bundle."""
    for obj in UnityPy.load(str(path)).objects:
        if obj.type.name == 'TextAsset':
            asset = obj.parse_as_object()
            yield asset.m_Name, asset.m_Script


def tables(path):
    """Yield (asset name, table name, rows) of a text bundle."""
    for name, script in assets(path):
        for table, rows in json.loads(script.lstrip('﻿')).items():
            yield name, table, rows


def clean(value):
    # invisible word joiner used by the English text; no glyph in the fonts
    return value.replace('⁠', '')


def english():
    """All English strings of the game: key -> value."""
    return {r['key']: clean(r.get('value', ''))
            for sub in ('systemtext/en', 'script/text/en')
            for _, _, rows in tables(TEXT / sub) for r in rows}


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except json.JSONDecodeError as error:
        raise SystemExit(f'broken JSON in {path}: {error}')


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')


def translations():
    """Merge every translation/**/*_uk.json (flat key -> string).

    Empty values are skipped, so partial drafts fall back to English.
    Returns (merged, list of keys that have different values in two files).
    """
    merged, origin, clashes = {}, {}, []
    for path in sorted(TRANSLATION.rglob('*_uk.json')):
        for key, value in read_json(path).items():
            if not value:
                continue
            if key in merged and merged[key] != value:
                clashes.append((key, origin[key], path.name))
            merged[key], origin[key] = value, path.name
    return merged, clashes


def font_chars(weight, root=None):
    """Characters available in a patched Italian-slot font (from build/)."""
    env = UnityPy.load(str((root or UA / 'build') / f'font/textmeshpro/it/tudshingopr6-{weight} sdf'))
    font = next(t for o in env.objects if o.type.name == 'MonoBehaviour'
                for t in [o.parse_as_dict()] if 'm_GlyphTable' in t)
    return {chr(c['m_Unicode']) for c in font['m_CharacterTable']}
