"""Takes screenshots of a running copy.  look.py out_dir name=WxH@url[@scroll] ...   scroll: a number in screens, #id, or p0.5 for a place in the walk"""
import sys, os, subprocess, tempfile, http.server, threading, time, urllib.parse as up, concurrent.futures as cf
ED = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'; BASE = os.environ.get('YA_BASE', 'http://127.0.0.1:8090')
def shot(a, out):
    n, r = a.split('=', 1); size, url, *s = r.split('@'); w, h = map(int, size.split('x')); s = s[0] if s else ''
    q = up.urlencode(dict(w=w, h=h, u=url, s=s)); d = os.path.join(tempfile.gettempdir(), 'ya-look', n)
    p = subprocess.run([ED, '--headless=new', '--disable-extensions', '--hide-scrollbars', '--enable-logging=stderr', f'--user-data-dir={d}', f'--window-size={max(w, 500)},{h}', f'--screenshot={os.path.abspath(out)}\\{n}.png', f'{BASE}/__look?{q}'], capture_output=True, timeout=90)
    return n, [l[:300] for l in p.stderr.decode('utf8', 'ignore').splitlines() if 'CONSOLE' in l and 'chrome-extension' not in l]
if __name__ == '__main__':
    os.makedirs(sys.argv[1], exist_ok=True)
    with cf.ThreadPoolExecutor(4) as ex:
        for n, e in ex.map(lambda a: shot(a, sys.argv[1]), sys.argv[2:]): print(n, *e, sep='\n   ')
