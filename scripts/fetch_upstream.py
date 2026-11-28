#!/usr/bin/env python3
"""Fetch pinned game source for a minimal, standalone CI build repository."""
from pathlib import Path
import shutil
import subprocess
import tempfile

from prepare_game import ROOT, UPSTREAM_COMMIT

REPOSITORY = 'https://github.com/ArchiDreamZ/Living_With_Sister-Monochrome_Fantasy-Android-Chinese_Localization.git'
FOLDERS = ['js', 'data', 'img (黑白版贴图)']


def main():
    missing = [name for name in FOLDERS if not (ROOT / name).is_dir()]
    if not missing:
        print('Game source already present')
        return
    with tempfile.TemporaryDirectory(prefix='sister-ios-source-') as temporary:
        checkout = Path(temporary) / 'upstream'
        subprocess.run(['git', 'init', str(checkout)], check=True)

        def git(*arguments):
            return subprocess.check_output(['git', '-C', str(checkout), *arguments], text=True).strip()

        git('remote', 'add', 'origin', REPOSITORY)
        git('config', 'remote.origin.promisor', 'true')
        git('config', 'remote.origin.partialclonefilter', 'blob:none')
        git('fetch', '--depth', '1', '--filter=blob:none', 'origin', UPSTREAM_COMMIT)
        git('sparse-checkout', 'init', '--cone')
        git('sparse-checkout', 'set', *missing)
        git('checkout', '--detach', 'FETCH_HEAD')
        if git('rev-parse', 'HEAD') != UPSTREAM_COMMIT:
            raise ValueError('Unexpected upstream revision')
        for folder in missing:
            source = checkout / folder
            if not source.is_dir():
                raise ValueError('Missing upstream folder: ' + folder)
            shutil.copytree(source, ROOT / folder)
    print('Pinned upstream game source ready')


if __name__ == '__main__':
    main()
