import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('prepare_game', ROOT / 'scripts/prepare_game.py')
prepare_game = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare_game)


class ImportTests(unittest.TestCase):
    def test_extract_only_game_resources(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            apk = root / 'game.apk'
            with ZipFile(apk, 'w') as archive:
                archive.writestr('assets/www/audio/se/a.ogg', b'OggS')
                archive.writestr('assets/www/cordova.js', 'android')
                archive.writestr('classes.dex', b'android')
                archive.writestr('assets/www/service-worker.js', 'cache')
            out = root / 'out'
            prepare_game.extract_assets(apk, out)
            self.assertEqual((out / 'audio/se/a.ogg').read_bytes(), b'OggS')
            self.assertEqual([p.name for p in out.iterdir()], ['audio'])

    def test_zip_traversal_and_symlinks_rejected(self):
        for bad in ['assets/www/img/../../../escape', 'assets/www//tmp/escape', 'assets/www/img/..\\escape']:
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                with ZipFile(root / 'bad.apk', 'w') as archive:
                    archive.writestr(bad, 'bad')
                with self.assertRaises(ValueError):
                    prepare_game.extract_assets(root / 'bad.apk', root / 'out')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with ZipFile(root / 'bad.apk', 'w') as archive:
                info = ZipInfo('assets/www/img/link')
                info.external_attr = 0o120777 << 16
                archive.writestr(info, '/tmp/escape')
            with self.assertRaises(ValueError):
                prepare_game.extract_assets(root / 'bad.apk', root / 'out')

    def test_plugin_adaptation_preserves_parameters(self):
        with tempfile.TemporaryDirectory() as temporary:
            game = Path(temporary)
            (game / 'js/plugins').mkdir(parents=True)
            plugins = [{'name': 'KRD_AndroidMain', 'status': True, 'parameters': {}},
                       {'name': 'AudioStreaming', 'status': True, 'parameters': {'mode': '10'}},
                       {'name': 'ExternalStorageSaveManager', 'status': True,
                        'parameters': {'enableBackup': 'true', 'debugLog': 'false'}}]
            (game / 'js/plugins.js').write_text('var $plugins = ' + json.dumps(plugins) + ';')
            prepare_game.adapt_plugins(game)
            actual = prepare_game.read_plugins(game / 'js/plugins.js')
            self.assertFalse(actual[0]['status'])
            self.assertEqual(actual[2]['parameters'], plugins[2]['parameters'])
            self.assertEqual(actual[-1]['name'], 'IOSRuntime')
            prepare_game.adapt_plugins(game)
            self.assertEqual(prepare_game.read_plugins(game / 'js/plugins.js'), actual)

    def test_missing_assets_fail_validation(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, 'Missing game resource'):
                prepare_game.validate(Path(temporary))

    def test_ttc_extraction_checksum(self):
        # Minimal synthetic collection with one head table at an absolute TTC offset.
        ttc = bytearray(b'ttcf' + struct.pack('>III', 0x10000, 1, 16))
        ttc.extend(struct.pack('>IHHHH', 0x10000, 1, 16, 0, 0))
        ttc.extend(struct.pack('>4sIII', b'head', 0, 44, 12))
        ttc.extend(b'\0' * 12)
        result = prepare_game.standalone_font(ttc)
        self.assertEqual(result[:4], b'\x00\x01\x00\x00')
        self.assertEqual(struct.unpack_from('>I', result, 20)[0], 28)
        self.assertEqual(sum(struct.unpack('>' + 'I' * (len(result) // 4), result)) & 0xffffffff, 0xB1B0AFBA)

    def test_existing_output_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temporary:
            out = Path(temporary)
            keep = out / 'keep.txt'
            keep.write_text('keep')
            with self.assertRaisesRegex(ValueError, 'not an empty'):
                prepare_game.prepare(out / 'unused.apk', out)
            self.assertEqual(keep.read_text(), 'keep')


if __name__ == '__main__':
    unittest.main()
