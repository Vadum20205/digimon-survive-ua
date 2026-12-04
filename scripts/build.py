"""Build the Ukrainian version of the Italian language slot into _UA/build.

Always reads originals from _UA/backup and DigimonSurvive_Data .../en, never
from its own output, so it is safe to run repeatedly.
"""
import json
import re
from pathlib import Path
import freetype
import numpy as np
import UnityPy
from scipy.ndimage import distance_transform_edt
from ua_common import UA, GAME, translations as load_translations

BACKUP, BUILD = UA / 'backup', UA / 'build'
FONT_FILE = 'C:/Windows/Fonts/NotoSans-Regular.ttf'
SIZE, SS, EM = 1024, 8, 53          # atlas size, supersampling, Noto em in atlas px
WEIGHT = {'regular': 0.0, 'medium': 0.7}   # SDF dilation in atlas px
WANTED = [*range(0x400, 0x460), 0x490, 0x491, *map(ord, '«»„“”‘’ʼ№–—…₴')]


def render(face, code, dilate, gradient):
    face.load_char(code, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING)
    slot = face.glyph
    bmp = slot.bitmap
    advance = slot.linearHoriAdvance / 65536 / SS
    if bmp.width == 0:
        return None, (0, 0, 0, 0, advance)
    ink = np.array(bmp.buffer, np.uint8).reshape(bmp.rows, bmp.pitch)[::-1, :bmp.width] > 127
    grow = int(np.ceil(dilate))
    w = int(np.ceil(bmp.width / SS)) + 2 * grow
    h = int(np.ceil(bmp.rows / SS)) + 2 * grow
    border = (gradient + grow) * SS
    canvas = np.zeros((h * SS + 2 * gradient * SS, w * SS + 2 * gradient * SS), bool)
    o = gradient * SS + grow * SS
    canvas[o:o + bmp.rows, o:o + bmp.width] = ink
    dist = np.where(canvas, distance_transform_edt(canvas) - 0.5, 0.5 - distance_transform_edt(~canvas))
    dist = dist / SS + dilate
    c = SS // 2
    sampled = (dist[c - 1::SS, c - 1::SS] + dist[c::SS, c::SS]) / 2
    sdf = np.clip(0.5 + sampled / (2 * gradient), 0, 1)
    tile = np.round(sdf * 255).astype(np.uint8)   # includes `gradient` px margin
    bearing_x = slot.bitmap_left / SS - grow
    bearing_y = (slot.bitmap_top - bmp.rows) / SS - grow + h
    return tile, (w, h, bearing_x, bearing_y, advance)


def build_font(weight):
    rel = f'font/textmeshpro/it/tudshingopr6-{weight} sdf'
    env = UnityPy.load(str(BACKUP / rel))
    objects = list(env.objects)
    texture = next(o for o in objects if o.type.name == 'Texture2D')
    font_obj, font = next((o, t) for o in objects if o.type.name == 'MonoBehaviour'
                          for t in [o.parse_as_dict()] if 'm_GlyphTable' in t)
    tex = texture.parse_as_object()
    old_w, old_h, padding = tex.m_Width, tex.m_Height, font['m_AtlasPadding']
    assert (old_w, old_h, tex.m_TextureFormat) == (512, 512, 1)
    atlas = np.zeros((SIZE, SIZE), np.uint8)
    # Row 0 is the bottom row, as in m_GlyphRect, so old rects stay valid.
    atlas[:old_h, :old_w] = np.frombuffer(tex.get_image_data(), np.uint8)[:old_w * old_h].reshape(old_h, old_w)

    face = freetype.Face(FONT_FILE)
    face.set_pixel_sizes(0, EM * SS)
    gradient = padding + 1
    have = {c['m_Unicode'] for c in font['m_CharacterTable']}
    index = max(g['m_Index'] for g in font['m_GlyphTable'])
    x, y, row = old_w + 2, 2, 0          # first fill right of the old atlas
    left, added = old_w + 2, 0
    for code in WANTED:
        if code in have or face.get_char_index(code) == 0:
            continue
        tile, (w, h, bx, by, adv) = render(face, code, WEIGHT[weight], gradient)
        rect = (0, 0, 0, 0)
        if tile is not None:
            th, tw = tile.shape
            if x + tw > SIZE:
                x, y, row = left, y + row + 2, 0
            if left and y + th > old_h:   # right half full: continue above old atlas
                left, x, y, row = 0, 2, old_h + 2, 0
            assert y + th <= SIZE, 'atlas full'
            atlas[y:y + th, x:x + tw] = tile
            rect = (x + gradient, y + gradient, w, h)
            x, row = x + tw + 2, max(row, th)
        index += 1
        added += 1
        font['m_GlyphTable'].append({
            'm_Index': index,
            'm_Metrics': {'m_Width': float(w), 'm_Height': float(h), 'm_HorizontalBearingX': bx,
                          'm_HorizontalBearingY': by, 'm_HorizontalAdvance': adv},
            'm_GlyphRect': dict(zip(('m_X', 'm_Y', 'm_Width', 'm_Height'), rect)),
            'm_Scale': 1.0, 'm_AtlasIndex': 0})
        font['m_CharacterTable'].append(
            {'m_ElementType': 1, 'm_Unicode': code, 'm_GlyphIndex': index, 'm_Scale': 1.0})
    font['m_AtlasWidth'] = font['m_AtlasHeight'] = SIZE
    font_obj.patch(font)

    tex.m_Width = tex.m_Height = SIZE
    tex.m_CompleteImageSize = SIZE * SIZE
    tex.image_data = atlas.tobytes()
    tex.m_StreamData.offset = tex.m_StreamData.size = 0
    tex.m_StreamData.path = ''
    tex.save()

    for obj in objects:
        if obj.type.name == 'Material':
            mat = obj.parse_as_dict()
            floats = mat['m_SavedProperties']['m_Floats']
            mat['m_SavedProperties']['m_Floats'] = [
                (k, float(SIZE) if k in ('_TextureWidth', '_TextureHeight') else v) for k, v in floats]
            obj.patch(mat)

    out = BUILD / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(env.file.save(packer='lz4'))
    from PIL import Image
    Image.fromarray(atlas[::-1]).save(UA / f'build/atlas_{weight}.png')
    print(rel, 'added glyphs', added)


DIALOG_KEY = re.compile(r'EP\d|T\d{5}')
TAG = re.compile(r'<[^<>\n]*>')
LINE_LIMIT = 25.4       # dialogue window width in em of Noto Sans (1300 px at 1080p)
MIN_SIZE = 70           # percent; below this the text becomes hard to read


def line_measure():
    """Width in em of a dialogue line, tags excluded."""
    face = freetype.Face(FONT_FILE)
    face.set_char_size(1000 * 64)
    known = {}

    def width(line):
        total = 0.0
        for ch in TAG.sub('', line):
            if ch not in known:
                face.load_char(ch, freetype.FT_LOAD_NO_HINTING)
                known[ch] = face.glyph.linearHoriAdvance / 65536 / 1000
            total += known[ch]
        return total
    return width


def fit_dialog(text, width):
    """Re-break a too wide line into two; shrink the font if that is not enough."""
    lines = text.split('\n')
    if len(lines) > 2 or max(map(width, lines)) <= LINE_LIMIT:
        return text
    words = ' '.join(lines).split()
    if len(words) < 2:
        return text
    first, second = min(((' '.join(words[:i]), ' '.join(words[i:])) for i in range(1, len(words))),
                        key=lambda pair: max(map(width, pair)))
    result = first + '\n' + second
    widest = max(width(first), width(second))
    if widest > LINE_LIMIT:
        size = max(MIN_SIZE, int(100 * LINE_LIMIT / widest))
        result = f'<size={size}%>{result}</size>'
    return result


def fit_dialogs(translations):
    width = line_measure()
    result, moved, shrunk = dict(translations), 0, 0
    for key, value in translations.items():
        if DIALOG_KEY.match(key) and value:
            result[key] = fit_dialog(value, width)
            moved += result[key] != value
            shrunk += result[key].startswith('<size=')
    print('dialogue lines re-broken', moved, 'of them with smaller font', shrunk)
    return result


def text_assets(path):
    env = UnityPy.load(str(path))
    return env, {a.m_Name.lower(): (o, a) for o in env.objects if o.type.name == 'TextAsset'
                 for a in [o.parse_as_object()]}


def build_text(rel_dir, translations):
    """Italian slot := English text, overridden by Ukrainian where translated."""
    translations = fit_dialogs(translations)
    _, english = text_assets(GAME / rel_dir / 'en')
    env, target = text_assets(BACKUP / rel_dir / 'it')
    used, missing = set(), []
    for name, (_, asset) in target.items():
        if name not in english:
            missing.append(name)
            continue
        script = english[name][1].m_Script
        bom = '\ufeff' if script.startswith('\ufeff') else ''
        data = json.loads(script.lstrip('\ufeff'))
        changed = False
        for rows in data.values():
            for r in rows:
                if r.get('key') in translations:
                    r['value'] = translations[r['key']]
                    used.add(r['key'])
                    changed = True
        result = bom + json.dumps(data, ensure_ascii=False, indent=4) if changed else script
        # invisible word joiner: no glyph in either font, so drop it
        asset.m_Script = result.replace('⁠', '')
        asset.save()
    out = BUILD / rel_dir / 'it'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(env.file.save(packer='lz4'))
    print(rel_dir, 'assets', len(target), 'translated', len(used), 'not in English:', missing[:5], len(missing))
    return used


def build_images(rel_dir):
    """Italian slot pictures := English pictures (bundle paths stay Italian)."""
    def textures(env):
        return {t.m_Name: t for o in env.objects if o.type.name == 'Texture2D' for t in [o.parse_as_object()]}
    english = textures(UnityPy.load(str(GAME / rel_dir / 'en')))
    env = UnityPy.load(str(BACKUP / rel_dir / 'it'))
    target = textures(env)
    assert target.keys() == english.keys(), 'picture names differ'
    for name, tex in target.items():
        source = english[name]
        same = ('m_Width', 'm_Height', 'm_TextureFormat', 'm_MipCount')
        assert all(getattr(tex, f) == getattr(source, f) for f in same), name
        data = bytes(source.get_image_data())
        tex.m_CompleteImageSize = len(data)
        tex.image_data = data
        tex.m_StreamData.offset = tex.m_StreamData.size = 0
        tex.m_StreamData.path = ''
        tex.save()
    out = BUILD / rel_dir / 'it'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(env.file.save(packer='lz4'))
    check = textures(UnityPy.load(out.read_bytes()))   # no open handle left
    assert all(bytes(check[n].get_image_data()) == bytes(english[n].get_image_data()) for n in english)
    print(rel_dir, 'English pictures', len(check))


if __name__ == '__main__':
    build_images('mainmenututorialimages')
    for weight in WEIGHT:
        build_font(weight)
    translations, clashes = load_translations()
    for key, first, second in clashes:
        print('WARNING: different translations of', key, 'in', first, 'and', second)
    used = (build_text('gamesystem/game/systemtext', translations)
            | build_text('gamesystem/game/script/text', translations))
    unused = sorted(set(translations) - used)
    print('translations', len(translations), 'used', len(used), 'unknown keys', len(unused), unused[:5])
