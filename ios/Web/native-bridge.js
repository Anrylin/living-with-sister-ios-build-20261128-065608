(function () {
    'use strict';
    function call(operation, args) {
        try {
            var answer = window.prompt('__IOS_SAVE__' + JSON.stringify({
                operation: operation, arguments: Array.prototype.slice.call(args)
            }));
            if (answer === null) throw new Error('iOS save bridge unavailable');
            var result = JSON.parse(answer);
            if (!result.ok) throw new Error(result.error || 'iOS save failed');
            return result.value;
        } catch (error) {
            if (operation === 'writeFile') window.IOSGame.lastSaveError = error;
            throw error;
        }
    }
    var bridge = {};
    ['writeFile', 'readFile', 'exists', 'delete', 'getFileMeta', 'listFiles', 'getSaveDir', 'log']
        .forEach(function (name) {
            bridge[name] = function () { return call(name, arguments); };
        });
    Object.defineProperty(window, 'ExternalStorageSaveBridge', { value: Object.freeze(bridge) });
    window.IOSGame = {
        paused: false,
        pause: function () {
            if (!window.SceneManager || !SceneManager._scene || this.paused) return;
            this.paused = true;
            SceneManager.stop();
            if (window.Input) Input.clear();
            if (window.TouchInput) TouchInput.clear();
            if (window.WebAudio && WebAudio._context) WebAudio._context.suspend();
        },
        resume: function () {
            if (!this.paused || !window.SceneManager || !SceneManager._scene) return;
            this.paused = false;
            if (window.WebAudio && WebAudio._context) WebAudio._context.resume();
            SceneManager.resume();
        }
    };
}());
