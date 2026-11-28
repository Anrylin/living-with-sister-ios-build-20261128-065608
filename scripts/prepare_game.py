#!/usr/bin/env python3
"""Import complete MV assets from the pinned upstream APK; overlay this checkout."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import struct
import subprocess
import tempfile
import urllib.request
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
APK_URL = ('https://github.com/ArchiDreamZ/'
           'Living_With_Sister-Monochrome_Fantasy-Android-Chinese_Localization/'
           'releases/download/2026.8.30/'
           'NoColored-Imouto_Life_Fantasy-v1.2.8-ArchiDreamZ-v2026.8.30.apk')
APK_SHA256 = '3d8162ad8820a832bb4ac4a18e7d6c6aa7585aab3d2f936f5a6e71ebf9466c9e'
UPSTREAM_COMMIT = '8750d1042056f1750aeccdffc2865019dfec0b46'
ASSET_ROOTS = {'js', 'data', 'img', 'audio', 'fonts', 'movies', 'icon'}
MAX_UNCOMPRESSED = 2 * 1024 ** 3


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def extract_assets(apk, target):
    with ZipFile(apk) as archive:
        entries = []
        for entry in archive.infolist():
            if not entry.filename.startswith('assets/www/'):
                continue
            relative = entry.filename[len('assets/www/'):]
            path = PurePosixPath(relative)
            if (path.is_absolute() or '..' in path.parts or '\\' in relative
                    or stat.S_ISLNK(entry.external_attr >> 16)):
                raise ValueError('Unsafe APK asset path')
            if not path.parts or path.parts[0] not in ASSET_ROOTS or entry.is_dir():
                continue
            entries.append((entry, path))
        if sum(entry.file_size for entry, _ in entries) > MAX_UNCOMPRESSED:
            raise ValueError('APK asset size exceeds 2 GiB')
        for entry, relative in entries:
            destination = target.joinpath(*relative.parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as source, destination.open('wb') as output:
                shutil.copyfileobj(source, output)
    if not entries:
        raise ValueError('No assets/www resources found in APK')


def read_plugins(path):
    text = Path(path).read_text(encoding='utf-8-sig')
    match = re.search(r'var\s+\$plugins\s*=\s*(\[.*\])\s*;?\s*$', text, re.S)
    if not match:
        raise ValueError('Cannot parse RPG Maker plugins.js')
    plugins = json.loads(match.group(1))
    if not isinstance(plugins, list):
        raise ValueError('Invalid plugin list')
    return plugins


def adapt_plugins(game):
    path = game / 'js/plugins.js'
    plugins = read_plugins(path)
    for plugin in plugins:
        if plugin['name'] == 'KRD_AndroidMain':
            plugin['status'] = False
    plugins = [p for p in plugins if p['name'] != 'IOSRuntime']
    if not any(p['name'] == 'ExternalStorageSaveManager' and p['status'] for p in plugins):
        raise ValueError('Active ExternalStorageSaveManager is required')
    if not any(p['name'] == 'AudioStreaming' and p['status']
               and p['parameters'].get('mode', '').startswith('1') for p in plugins):
        raise ValueError('Active Ogg AudioStreaming is required for the Ogg-only assets')
    plugins.append({'name': 'IOSRuntime', 'status': True,
                    'description': 'iOS lifecycle and storage checks', 'parameters': {}})
    path.write_text('var $plugins =\n' + json.dumps(plugins, ensure_ascii=False, indent=2)
                    + ';\n', encoding='utf-8')
    shutil.copy2(ROOT / 'ios/Web/ios-runtime.js', game / 'js/plugins/IOSRuntime.js')


def standalone_font(data):
    """Extract TTC face zero as standalone SFNT; WebKit webfonts need a single face."""
    if data[:4] != b'ttcf':
        return data
    face = struct.unpack_from('>I', data, 12)[0]
    count = struct.unpack_from('>H', data, face + 4)[0]
    result = bytearray(data[face:face + 12] + b'\0' * (16 * count))
    head_offset = None

    def checksum(table):
        padded = table + b'\0' * ((-len(table)) % 4)
        return sum(struct.unpack('>' + 'I' * (len(padded) // 4), padded)) & 0xffffffff

    for index in range(count):
        tag, _, offset, length = struct.unpack_from('>4sIII', data, face + 12 + index * 16)
        if offset + length > len(data):
            raise ValueError('Invalid TTC table extent')
        table = bytearray(data[offset:offset + length])
        if tag == b'head':
            if len(table) < 12:
                raise ValueError('Invalid font head table')
            table[8:12] = b'\0' * 4
            head_offset = len(result)
        struct.pack_into('>4sIII', result, 12 + index * 16, tag, checksum(table), len(result), length)
        result.extend(table)
        result.extend(b'\0' * ((-len(result)) % 4))
    if head_offset is None:
        raise ValueError('Font is missing head table')
    struct.pack_into('>I', result, head_offset + 8, (0xB1B0AFBA - checksum(result)) & 0xffffffff)
    return bytes(result)


def adapt_font(game):
    css_path = game / 'fonts/gamefont.css'
    css = css_path.read_text(encoding='utf-8-sig')
    font = re.search(r'url\([\'\"]?([^\)\'\"]+)', css)
    if not font:
        raise ValueError('No GameFont source found')
    source = (game / 'fonts' / font.group(1)).resolve()
    if not source.is_relative_to((game / 'fonts').resolve()):
        raise ValueError('Unsafe font path')
    (game / 'fonts/gamefont.ttf').write_bytes(standalone_font(source.read_bytes()))
    css_path.write_text(css.replace(font.group(1), 'gamefont.ttf'), encoding='utf-8')


def validate(game):
    required = ['index.html', 'fonts/gamefont.css', 'data/System.json', 'data/MapInfos.json',
                'js/main.js', 'js/libs/pixi.js', 'js/libs/lz-string.js',
                'js/rpg_core.js', 'js/rpg_managers.js', 'js/rpg_objects.js',
                'js/rpg_scenes.js', 'js/rpg_sprites.js', 'js/rpg_windows.js',
                'js/plugins/stbvorbis_stream.js', 'js/plugins/stbvorbis_stream_asm.js']
    for path in required:
        if not (game / path).is_file():
            raise ValueError('Missing game resource: ' + path)
    for group in ['img/system', 'img/pictures', 'img/virtualButton', 'audio']:
        if not (game / group).is_dir() or not any((game / group).rglob('*')):
            raise ValueError('Missing game resource directory: ' + group)
    for plugin in read_plugins(game / 'js/plugins.js'):
        name = plugin['name']
        if '/' in name or '\\' in name or '..' in name:
            raise ValueError('Unsafe plugin name')
        if plugin['status'] and not (game / 'js/plugins' / (name + '.js')).is_file():
            raise ValueError('Missing active plugin: ' + name)
    for match in re.finditer(r'(?:src|href)="([^"]+)"', (game / 'index.html').read_text()):
        if not (game / match.group(1)).is_file():
            raise ValueError('Missing index resource: ' + match.group(1))
    for path in (game / 'data').glob('*.json'):
        json.loads(path.read_text(encoding='utf-8-sig'))
    font_css = (game / 'fonts/gamefont.css').read_text(encoding='utf-8-sig')
    for name in re.findall(r'url\([\'\"]?([^\)\'\"]+)', font_css):
        if not (game / 'fonts' / name).is_file():
            raise ValueError('Missing font: ' + name)


def prepare(apk, output):
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        extra = [p for p in output.iterdir() if p.name != '.gitkeep']
        if extra and not (output / 'ios-port-resources.json').is_file():
            raise ValueError('Output is not an empty or previously generated resource directory')
    for folder in ['js', 'data', 'img (黑白版贴图)']:
        if not (ROOT / folder).is_dir():
            raise ValueError('Missing checkout folder: ' + folder + '. Expand sparse checkout first.')
    with tempfile.TemporaryDirectory(prefix='ios-game-', dir=output.parent) as temporary:
        staging = Path(temporary) / 'Game'
        staging.mkdir()
        extract_assets(apk, staging)
        for folder in ['js', 'data']:
            shutil.copytree(ROOT / folder, staging / folder, dirs_exist_ok=True)
        shutil.copytree(ROOT / 'img (黑白版贴图)', staging / 'img', dirs_exist_ok=True)
        shutil.copy2(ROOT / 'ios/Web/index.html', staging / 'index.html')
        adapt_plugins(staging)
        adapt_font(staging)
        validate(staging)
        commit = None
        if (ROOT / '.git').exists():
            commit = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()
        manifest = {'upstream_commit': UPSTREAM_COMMIT, 'checkout_commit': commit, 'apk_sha256': sha256(apk),
                    'variant': 'monochrome', 'resource_files': sum(p.is_file() for p in staging.rglob('*'))}
        (staging / 'ios-port-resources.json').write_text(json.dumps(manifest, indent=2) + '\n')
        # Validation finishes before replacing any previous generated resource tree.
        backup = Path(temporary) / 'PreviousGame'
        if output.exists():
            output.rename(backup)
        try:
            staging.rename(output)
        except BaseException:
            if backup.exists():
                backup.rename(output)
            raise
        (output / '.gitkeep').touch()
    print(f'Ready: {output} ({manifest["resource_files"]} files)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--apk', type=Path, help='Existing upstream monochrome APK')
    group.add_argument('--download', action='store_true', help='Download and verify the pinned upstream APK')
    parser.add_argument('--check', action='store_true', help='Validate existing resources without importing')
    parser.add_argument('--output', type=Path, default=ROOT / 'ios/Game')
    args = parser.parse_args()
    if args.check:
        validate(args.output)
        print('Game resources OK')
        return
    if not args.apk and not args.download:
        parser.error('Use --apk PATH, --download, or --check')
    apk = args.apk
    if args.download:
        apk = ROOT / 'downloads/upstream-monochrome-2026.8.30.apk'
        apk.parent.mkdir(exist_ok=True)
        if not apk.exists() or sha256(apk) != APK_SHA256:
            temporary = apk.with_suffix('.part')
            try:
                print('Downloading upstream APK...', flush=True)
                with urllib.request.urlopen(APK_URL, timeout=60) as source, temporary.open('wb') as output:
                    shutil.copyfileobj(source, output)
                if sha256(temporary) != APK_SHA256:
                    raise ValueError('Downloaded APK checksum mismatch')
                temporary.replace(apk)
            finally:
                temporary.unlink(missing_ok=True)
    prepare(apk, args.output)


if __name__ == '__main__':
    main()
