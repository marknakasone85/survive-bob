#!/usr/bin/env python3
"""Build the offline download: dist/SurviveBob.zip.

The zip holds one self-contained page, "Play Survive Bob.html", with every script, the stylesheet,
the fonts and the icon built in. Double-click it and it plays in any web browser on Mac, Windows or
Linux, with no install, no server and no internet.

Run from anywhere:  python3 tools/make_download.py
Needs only Python 3 (no extra packages).
"""
import base64
import re
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / 'dist'
FOLDER = 'Survive Bob'           # the folder you get when you unzip
PAGE = 'Play Survive Bob.html'

# The offline page has everything inline, so its security policy allows inline code and data: URLs,
# and still blocks every network request.
OFFLINE_CSP = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; font-src data:; "
               "img-src data: blob:; media-src data: blob:; connect-src 'none'; object-src 'none'; "
               "base-uri 'none'; form-action 'none'")


def git(*args, default=''):
    try:
        return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return default


def data_url(path, mime):
    return f'data:{mime};base64,' + base64.b64encode((ROOT / path).read_bytes()).decode('ascii')


def sub_once(pattern, repl, text):
    new, n = re.subn(pattern, lambda m: repl, text, count=1)
    if n != 1:
        raise SystemExit(f'make_download: could not find {pattern!r} in index.html')
    return new


def build_page():
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    commit = git('rev-parse', '--short', 'HEAD', default='unknown')

    html = sub_once(r'<!-- Security:[^\n]*-->',
                    '<!-- Offline copy of Survive Bob (built from commit ' + commit + '). '
                    'Everything is built into this one file, and it sends nothing anywhere. -->', html)
    html = sub_once(r'<meta http-equiv="Content-Security-Policy" content="[^"]*">',
                    f'<meta http-equiv="Content-Security-Policy" content="{OFFLINE_CSP}">', html)

    # Link previews and "Add to Home Screen" only matter on the website.
    html = re.sub(r'<!-- Link previews[^\n]*-->\n', '', html)
    html = re.sub(r'<meta (property="og:|name="twitter:)[^>]*>\n', '', html)
    html = sub_once(r'<!-- Icons, and[^\n]*-->\n', '', html)
    html = re.sub(r'<link rel="(apple-touch-icon|manifest|preload)"[^>]*>\n', '', html)
    html = re.sub(r'<meta name="(mobile-web-app-capable|apple-mobile-web-app-[a-z-]+)"[^>]*>\n', '', html)
    html = sub_once(r'href="assets/icons/favicon-32.png"', 'href="' + data_url('assets/icons/favicon-32.png', 'image/png') + '"', html)

    css = (ROOT / 'style.css').read_text(encoding='utf-8')
    for font in re.findall(r"url\('(assets/fonts/[^']+\.woff2)'\)", css):
        css = css.replace(f"url('{font}')", f"url('{data_url(font, 'font/woff2')}')")
    html = sub_once(r'<link rel="stylesheet" href="style.css">', '<style>\n' + css + '</style>', html)

    def inline_script(m):
        code = (ROOT / m.group(1)).read_text(encoding='utf-8').replace('</script', '<\\/script')
        return f'<script>/* {m.group(1)} */\n{code}</script>'
    html, n = re.subn(r'<script src="(js/[a-z0-9-]+\.js)"></script>', inline_script, html)
    if n < 10:
        raise SystemExit(f'make_download: only {n} scripts found in index.html')

    left = re.findall(r'(?:src|href)="(?!data:|https?:|#)([^"]+)"', html)
    if left:
        raise SystemExit(f'make_download: the page still points at other files: {left}')
    return html


HOW_TO_PLAY = """SURVIVE BOB
A run-and-gun game you play in your web browser.

TO PLAY
Double-click "Play Survive Bob.html". It opens in your web browser (Chrome, Edge, Firefox or Safari)
on a Mac, Windows or Linux computer. Nothing to install, and no internet needed.
If it opens in another program, right-click it, choose Open With, and pick your web browser.

CONTROLS
Move: arrow keys or A D            Jump: Space, W or up arrow (hold for higher)
Drop through a platform: S or down  Aim: mouse
Shoot: J or click                   Grenade: K or right-click
Switch gun: Q or 1-9                Pause and pick any level: P or Esc
Mute / music on-off: M / N          Full screen: F
A game controller works too.

Your best Waves score is saved in this web browser on this computer.

Play online: https://marknakasone85.github.io/survive-bob/
Code and updates: https://github.com/marknakasone85/survive-bob

Survive Bob is a cartoon comedy. Bob and every other character are made up.
(c) 2026 Mark A. Nakasone. All rights reserved. Free to play; please ask before reusing it.
Provided "as is", without warranty of any kind.
The fonts Bungee and Rubik are under the SIL Open Font License 1.1 (see the Font licences folder).
"""


def main():
    page = build_page()
    DIST.mkdir(exist_ok=True)
    (DIST / PAGE).write_text(page, encoding='utf-8')

    # Same date on every file (the commit's), and no extra owner or computer details in the zip.
    stamp = int(git('log', '-1', '--format=%ct', default='0') or 0)
    import time
    when = time.gmtime(stamp)[:6] if stamp else (2026, 1, 1, 0, 0, 0)
    files = [
        (PAGE, page.encode('utf-8')),
        ('How to play.txt', HOW_TO_PLAY.replace('\n', '\r\n').encode('utf-8')),
        ('Font licences/OFL-Bungee.txt', (ROOT / 'assets/fonts/OFL-Bungee.txt').read_bytes()),
        ('Font licences/OFL-Rubik.txt', (ROOT / 'assets/fonts/OFL-Rubik.txt').read_bytes()),
    ]
    out = DIST / 'SurviveBob.zip'
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in files:
            info = zipfile.ZipInfo(f'{FOLDER}/{name}', date_time=when)
            info.create_system = 3                 # Unix-style permissions: readable, not executable
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    print(f'{out.relative_to(ROOT)}: {out.stat().st_size // 1024} KB  (page {len(page) // 1024} KB)')


if __name__ == '__main__':
    main()
