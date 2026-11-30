"""Build a local patched Glowback from the reviewed, pinned upstream Git blob."""
import base64
import hashlib
import json
from pathlib import Path
import urllib.request
import sys
import shutil

ROOT = Path(__file__).resolve().parent
BLOB = '5a6fc4c86df86b24cd8e9863460b388b1f7451d4'
URL = 'https://api.github.com/repos/Ilyomix/glowback/git/blobs/' + BLOB


def patch(source, backend):
    def replace(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError('Upstream anchor not unique: ' + old[:80])
        source = source.replace(old, new, 1)
    replace('def open_devices(device_filter, known=(), args=None):\n    devs, skipped = [], []',
            backend + '\n\ndef open_devices(device_filter, known=(), args=None):\n    devs, skipped = open_aoc_devices(device_filter, known)')
    replace('def cmd_list(args):\n    monitors = list_monitors()',
            'def cmd_list(args):\n    _aoc_list(args)\n    monitors = list_monitors()')
    # Separate preferences/logs from the installed application.
    replace('else os.path.join(LOCAL_APPDATA, "Glowback"))', 'else os.path.join(LOCAL_APPDATA, "Glowback-AOC-preview"))')
    # Keep the local experimental program from being silently replaced by an upstream release.
    replace('if not PACKAGE:  # the Store updates the Store version', 'if False:  # AOC preview: do not start updater')
    # Ensure whole-screen average even if user switches to Screen mode (center lamp also maps to average).
    # Original UI, profiles, and output scheduling remain unchanged.
    compile(source, 'glowback.py', 'exec')
    return source


def main():
    cache = ROOT / 'upstream-glowback.py'
    if cache.exists():
        data = cache.read_bytes()
    else:
        request = urllib.request.Request(URL, headers={'User-Agent': 'Glowback-AOC-preview', 'Accept': 'application/vnd.github+json'})
        with urllib.request.urlopen(request, timeout=30) as response:
            data = base64.b64decode(json.load(response)['content'])
    actual = hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()
    if actual != BLOB:
        raise ValueError('Upstream Git blob verification failed: ' + actual)
    cache.write_bytes(data)
    # Normalize line endings for known anchors.
    source = data.decode('utf-8').replace('\r\n', '\n')
    backend = (ROOT / 'aoc_adapter.py').read_text(encoding='utf-8')
    result = patch(source, backend)
    # Bundle the exact local core; no runtime downloads or third-party dependencies.
    shutil.copytree(ROOT.parents[1] / 'aoc_light_control', ROOT / 'aoc_light_control',
                    dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    (ROOT / 'glowback.py').write_text(result, encoding='utf-8')
    print('Built Glowback AOC preview from verified upstream blob:', BLOB)
    print('Next: run start-aoc.cmd or list-aoc.cmd')

if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print('Build failed:', e, file=sys.stderr)
        sys.exit(1)
