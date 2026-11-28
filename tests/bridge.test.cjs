const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.join(__dirname, '..');

function boot(files = new Map(), options = {}) {
  const storage = new Map(Object.entries(options.legacy || {}));
  let failWrites = false;
  let generation = 0;
  const metadata = new Map();
  const context = vm.createContext({
    console: { log() {}, warn() {}, error() {} }, performance,
    PluginManager: { parameters() { return { enableBackup: 'true', migrateWebStorage: 'true', debugLog: 'false' }; } },
    Utils: { isNwjs() { return false; } },
    DataManager: { maxSavefiles() { return 20; } },
    StorageManager: {},
    Scene_Title: function () {},
    Scene_Gameover: function () {},
    Game_Interpreter: function () {},
    SceneManager: { _scene: {}, stop() { this.stops = (this.stops || 0) + 1; }, resume() { this.resumes = (this.resumes || 0) + 1; } },
    document: { addEventListener() {} },
    WebAudio: {},
    localStorage: {
      getItem(key) { return storage.get(key) ?? null; },
      setItem(key, value) { storage.set(key, value); },
      removeItem(key) { storage.delete(key); }
    },
    prompt(text) {
      assert.ok(text.startsWith('__IOS_SAVE__'));
      const { operation, arguments: args } = JSON.parse(text.slice('__IOS_SAVE__'.length));
      if (operation === 'writeFile' && failWrites) return JSON.stringify({ ok: false, error: 'Disk full' });
      let value;
      switch (operation) {
        case 'writeFile': files.set(args[0], args[1]); metadata.set(args[0], ++generation); value = true; break;
        case 'readFile': value = files.get(args[0]) ?? null; break;
        case 'exists': value = files.has(args[0]); break;
        case 'delete': files.delete(args[0]); value = true; break;
        case 'getFileMeta': value = files.has(args[0]) ? `${metadata.get(args[0]) || 0}|${files.get(args[0]).length}` : ''; break;
        case 'listFiles': value = [...files.keys()].join('\n'); break;
        case 'getSaveDir': value = '/Documents/Saves'; break;
        case 'log': value = true; break;
        default: throw new Error(operation);
      }
      return JSON.stringify({ ok: true, value });
    }
  });
  context.window = context;
  for (const source of ['js/rpg_core.js', 'js/libs/lz-string.js', 'js/rpg_managers.js',
      'ios/Web/native-bridge.js', 'js/plugins/UTA_CommonSave.js',
      'js/plugins/ExternalStorageSaveManager.js', 'ios/Web/ios-runtime.js']) {
    let code = fs.readFileSync(path.join(root, source), 'utf8');
    // Exercise actual storage code without initializing the rendering subsystem.
    if (source === 'js/rpg_core.js') code = code.slice(0, code.indexOf('function Utils()'));
    if (source === 'js/rpg_managers.js') code = code.slice(0, code.indexOf('function ImageManager()'));
    vm.runInContext(code, context, { filename: source });
  }
  return { context, files, storage, failWrites() { failWrites = true; } };
}

test('native bridge + real upstream plugins persist slots, config and common saves across launch', () => {
  const first = boot();
  assert.equal(first.context.ExternalStorageSaveManager.enabled, true);
  for (const id of [-1, 0, 1, 20]) {
    first.context.StorageManager.save(id, JSON.stringify({ slot: id, text: '中文' }));
    assert.equal(first.context.StorageManager.exists(id), true);
  }
  first.context.StorageManager.saveCommonSave(JSON.stringify({ switches: { 1: true } }));
  const reboot = boot(first.files);
  for (const id of [-1, 0, 1, 20]) {
    assert.equal(reboot.context.StorageManager.load(id), JSON.stringify({ slot: id, text: '中文' }));
  }
  assert.equal(reboot.context.StorageManager.loadCommonSave(), JSON.stringify({ switches: { 1: true } }));
  assert.equal(first.storage.has('RPG File1'), false);
});

test('upstream backup/restore remains compatible with native bridge', () => {
  const { context: { StorageManager: saves }, files } = boot();
  saves.save(1, '{"version":1}');
  saves.backup(1);
  saves.save(1, '{"version":2}');
  assert.equal(files.has('file1.rpgsave.bak'), true);
  saves.restoreBackup(1);
  assert.equal(saves.load(1), '{"version":1}');
  assert.equal(files.has('file1.rpgsave.bak'), false);
});

test('write failures reach game instead of silently relying on ephemeral-origin storage', () => {
  const game = boot();
  game.failWrites();
  assert.throws(() => game.context.StorageManager.save(1, '{}'), /Disk full/);
  assert.throws(() => game.context.StorageManager.saveCommonSave('{}'), /Disk full/);
});

test('lifecycle pause/resume is idempotent and waits for a booted scene', () => {
  const { context } = boot();
  const { IOSGame, SceneManager } = context;
  SceneManager._scene = null;
  IOSGame.pause(); IOSGame.resume();
  assert.equal(SceneManager.resumes, undefined);
  SceneManager._scene = {};
  IOSGame.pause(); IOSGame.pause(); IOSGame.resume(); IOSGame.resume();
  assert.equal(SceneManager.stops, 1);
  assert.equal(SceneManager.resumes, 1);
});

test('legacy localStorage migration preserves compressed save data', () => {
  const encoder = boot().context.LZString;
  const value = encoder.compressToBase64('{"migrated":true}');
  const game = boot(new Map(), { legacy: { 'RPG File1': value, 'RPG Global': encoder.compressToBase64('[]') } });
  assert.equal(game.context.StorageManager.load(1), '{"migrated":true}');
  assert.equal(game.files.get('file1.rpgsave'), value);
});
