#!/usr/bin/env python3
"""Packs the web pages into HeaterMeterESP32/webpages.h, which the firmware serves.

Run it after changing a page. With --check it only tells whether webpages.h is up to date.
"""
import gzip, hashlib, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / 'HeaterMeterESP32' / 'webpages.h'


def page(name):
    html = (HERE / name).read_text()
    html = html.replace('<script src="sim.js">', '<script src="device.js">')  # the preview's simulated controller
    html = re.sub(r'<meta name="claude:[^>]*>\n', '', html)
    html = re.sub(r'<link rel="stylesheet" href="([^"]+)">', lambda m: '<style>\n' + (HERE / m[1]).read_text() + '</style>', html)

    def script(m):
        text = (HERE / m[1]).read_text()
        assert '</script' not in text, m[1]
        return '<script>\n' + text + '</script>'
    html = re.sub(r'<script src="([^"]+)"></script>', script, html)
    return html.encode()


def pack(name, data):
    packed = gzip.compress(data, 9, mtime=0)
    tag = hashlib.sha256(data).hexdigest()[:16]
    lines = [','.join(map(str, packed[i:i + 32])) for i in range(0, len(packed), 32)]
    return f'#define PAGE_{name}_TAG "\\"{tag}\\""\nstatic const uint8_t PAGE_{name}[] = {{\n' + ',\n'.join(lines) + '\n};\n'


pages = {'INDEX': page('index.html'), 'SETUP': page('setup.html')}
if '--check' in sys.argv:
    text = OUT.read_text() if OUT.exists() else ''
    for name, data in pages.items():
        found = re.search(r'PAGE_%s\[\] = \{([^}]*)\}' % name, text)
        if not found or gzip.decompress(bytes(map(int, found[1].replace('\n', '').split(',')))) != data:
            sys.exit('webpages.h is out of date. Run web/build.py')
    print('webpages.h is up to date')
else:
    OUT.write_text('// Made by web/build.py from the files in web. Don\'t edit this one.\n'
                   '// Includes qrcode.js, copyright Sangmin Shim (davidshimjs), MIT License.\n#include <stdint.h>\n\n'
                   + '\n'.join(pack(*p) for p in pages.items()))
    print(OUT.name, OUT.stat().st_size, 'bytes')
