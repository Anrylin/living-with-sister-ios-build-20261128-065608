// Loaded as the final RPG Maker plugin, after all upstream plugins.
(function () {
    'use strict';
    // iOS owns the app lifecycle; offer a title return for the upstream quit command.
    Scene_Title.prototype.commandGameEnd = function () {
        if (window.confirm('返回标题画面？')) SceneManager.goto(Scene_Title);
        else if (this._commandWindow) this._commandWindow.activate();
    };
    SceneManager.exit = function () { SceneManager.goto(Scene_Title); };
    // Upstream falls back to localStorage after native I/O errors. Its origin uses
    // an ephemeral port here, so report failure instead of claiming a durable save.
    ['save', 'saveCommonSave'].forEach(function (name) {
        var original = StorageManager[name];
        if (!original) return;
        StorageManager[name] = function () {
            IOSGame.lastSaveError = null;
            var result = original.apply(this, arguments);
            if (IOSGame.lastSaveError) throw IOSGame.lastSaveError;
            return result;
        };
    });
    // WKWebView resumes audio on a real user gesture after a background interruption.
    document.addEventListener('touchend', function () {
        if (WebAudio._context && WebAudio._context.state === 'suspended') WebAudio._context.resume();
    }, { passive: true });
}());
