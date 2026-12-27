"""Backups: one zip file with the database and the pictures. A copy is saved by itself every day."""
import os, re, io, zipfile, secrets, datetime as dt
from . import store

KEEP = 14  # days
NAME = re.compile(r'website-daily-\d{4}-\d\d-\d\d\.zip')  # only files with this name are ever removed


class Bad(Exception): pass


def pack(c):
    tmp = os.path.join(store.DATA, f'backup-{secrets.token_hex(4)}.db')
    try:
        c.execute('VACUUM INTO ?', (tmp,)); z = io.BytesIO()
        with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as f:
            f.write(tmp, 'data/site.db')
            for n in os.listdir(store.UPLOADS): f.write(os.path.join(store.UPLOADS, n), 'data/uploads/' + n)
    finally:
        if os.path.exists(tmp): os.remove(tmp)
    return z.getvalue()


def usual(): return os.path.join(store.DATA, 'backups')
def folder(c): return store.get(c, 'backup')['folder'] or usual()


def check(path):
    """A folder that may hold the copies, or Bad. Never inside the website's own folders, where visitors could reach them."""
    p = os.path.normpath(str(path or '').strip().strip('"'))
    if not str(path or '').strip(): return ''
    if not os.path.isabs(p) or not os.path.isdir(p): raise Bad('This folder does not exist. Open it in Explorer, click the address line at the top, and copy it from there.')
    inside = lambda a, b: os.path.normcase(os.path.realpath(a) + os.sep).startswith(os.path.normcase(os.path.realpath(b) + os.sep))
    if inside(p, store.ROOT) and not inside(p, usual()): raise Bad('Choose a folder outside the website folder.')
    t = os.path.join(p, f'.try-{secrets.token_hex(4)}')
    try: open(t, 'w').close(); os.remove(t)
    except OSError: raise Bad('Nothing can be saved in this folder. Choose another one.')
    return p


def files(c):
    d = folder(c)
    try: return sorted((dict(name=e.name, size=e.stat().st_size, at=int(e.stat().st_mtime)) for e in os.scandir(d) if NAME.fullmatch(e.name)), key=lambda x: x['name'], reverse=True)
    except OSError: return []


def save(c):
    """Writes the copy of today and removes copies beyond the newest KEEP."""
    d = folder(c); f = os.path.join(d, f'website-daily-{store.today().isoformat()}.zip')
    if d == usual(): os.makedirs(d, exist_ok=True)
    try:
        with open(f + '.part', 'wb') as o: o.write(pack(c))
        os.replace(f + '.part', f)
        for x in files(c)[KEEP:]: os.remove(os.path.join(d, x['name']))
        why = ''
    except OSError as e: why = f'The copy of {store.today():%d %B} could not be saved: {e.strerror or "the folder cannot be reached"}.'
    store.put(c, 'backup_last', dict(at=store.now(), why=why)); return not why


def daily(c, claim, finish):
    """Once a day, as soon as the website runs. A failed copy is tried again after half an hour."""
    if not store.get(c, 'backup')['on'] or not c.execute('SELECT 1 FROM users').fetchone(): return
    day = store.today().isoformat()
    if claim(c, 'backup', day): finish(c, 'backup', day, 'done' if save(c) else 'again')


def state(c):
    return dict(on=store.get(c, 'backup')['on'], folder=store.get(c, 'backup')['folder'], usual=usual(), files=files(c), last=store.get(c, 'backup_last'), keep=KEEP)
