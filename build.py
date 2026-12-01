"""Build the signed-in web portal into dist/index.html. No athlete data inside: it loads from Firestore after a coach signs in.

  python3 build.py

The template in templates/ is shared with the local build (../pipeline/scripts/build_portal.py), which injects the data."""
import datetime, os, pathlib, re, subprocess
from zoneinfo import ZoneInfo
root = pathlib.Path(__file__).resolve().parent
FIREBASE_SDK = '13.4.0'
src = lambda f: (root / 'src' / f).read_text()
sdk = ''.join(f'<script src="https://www.gstatic.com/firebasejs/{FIREBASE_SDK}/firebase-{m}-compat.js"></script>\n' for m in ('app', 'auth', 'firestore'))

def _sha():
    try: return os.environ.get('GITHUB_SHA') or subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True, cwd=root).stdout.strip()
    except Exception: return ''
# version stamp in the footer, Pacific time: tells whether an update has reached a device (Pages caches for 10 minutes)
_pt = datetime.datetime.now(ZoneInfo('America/Los_Angeles'))
BUILD = _pt.strftime('%b %-d, %-I:%M %p').replace('AM', 'am').replace('PM', 'pm') + (' · ' + _sha()[:7] if _sha() else '')

# One page per portal, both behind the same gate and members list: XC at the site root, track and field at tf/.
# The tf page reaches the shared icons one folder up; the gate's wording is swapped to the sport.
PAGES = [dict(key='xc', tpl='portal_template.html', dir='', name='Jesuit XC', words={}),
         dict(key='tf', tpl='track_portal_template.html', dir='tf', name='Jesuit Track',
              words={'Jesuit Cross Country': 'Jesuit Track and Field', 'Jesuit XC results': 'Jesuit track results',
                     'cross country coaches': 'track and field coaches', 'Results and projections': 'Results and records'})]
import json, shutil
(root / 'dist').mkdir(exist_ok=True)
for f in (root / 'src' / 'static').iterdir(): shutil.copy(f, root / 'dist' / f.name)   # home screen icons (Jesuit mascot art Kevin supplied)
for pg in PAGES:
    up = '../' if pg['dir'] else ''
    html = (root / 'templates' / pg['tpl']).read_text()
    DATA = '<script id="portal-data">window.D = __DATA__;</script>'
    assert DATA in html and html.count('__DATA__') == 1
    html = html.replace(DATA, '<script id="portal-data">window.D = null;</script>')
    # the portal's own script waits until the gate has signed the coach in and loaded the data
    APP = '<script id="portal-app">'
    assert html.count(APP) == 1
    html = html.replace(APP, '<script type="text/x-jx-app" id="portal-app">')
    gate_html, gate_js = src('gate.html'), src('gate.js')
    for a, b in pg['words'].items():
        assert a in gate_html + gate_js, a
        gate_html, gate_js = gate_html.replace(a, b), gate_js.replace(a, b)
    head = (f'<script>window.JX_BUILD={BUILD!r};window.JX_PORTAL={pg["key"]!r};</script>\n'
            f'<link rel="icon" type="image/png" sizes="32x32" href="{up}favicon-32.png">\n'
            f'<link rel="apple-touch-icon" href="{up}apple-touch-icon.png">\n<link rel="manifest" href="manifest.webmanifest">\n'
            '<meta name="theme-color" content="#231F20">\n<meta name="apple-mobile-web-app-capable" content="yes">\n'
            '<meta name="mobile-web-app-capable" content="yes">\n'
            f'<meta name="apple-mobile-web-app-title" content="{pg["name"]}">\n'
            '<style>' + src('gate.css') + '</style>\n' + sdk + '<script>' + src('firebase-config.js') + '</script>\n')
    html = html.replace('</head>', head + '</head>', 1)
    html = re.sub(r'(<body[^>]*>)', lambda m: m.group(1) + '\n' + gate_html, html, count=1)
    html = html.replace('</body>', '<script>' + gate_js + '</script>\n</body>', 1)
    out = root / 'dist' / pg['dir']
    out.mkdir(parents=True, exist_ok=True)
    (out / 'manifest.webmanifest').write_text(json.dumps(dict(
        name=pg['name'], short_name=pg['name'], start_url='./', scope='./', display='standalone',
        background_color='#FFFFFF', theme_color='#231F20',
        icons=[dict(src=up + 'icon-192.png', sizes='192x192', type='image/png'), dict(src=up + 'icon-512.png', sizes='512x512', type='image/png')]), indent=1))
    (out / 'index.html').write_text(html)
    print(f"wrote dist/{pg['dir'] + '/' if pg['dir'] else ''}index.html ({len(html):,} bytes)")
