"""Who may do what in the panel. The main advocate can do everything; everyone else only what is ticked for them."""
import re, json
from . import store, auth, booking

# area -> what it opens. "cases" is the part of the diary where cases are added and changed; "diary" alone is dates and results
AREAS = ('diary', 'cases', 'meetings', 'website', 'publish', 'news', 'times', 'visitors')
ROLES = {'main': list(AREAS), 'junior': ['diary', 'cases', 'meetings'], 'clerk': ['diary'], 'helper': ['website', 'news']}
ID = re.compile(r'[a-z0-9][a-z0-9._-]{2,30}$', re.I)

# every route of the panel and the area that opens it. A route that is missing here is for the main advocate only
GUARD = [(re.compile(p), M, a) for p, M, a in (
    (r'home|logout|password', None, ''),
    (r'requests(/.*)?|slots|messages(/\d+)?', None, 'meetings'), (r'booking', ('GET',), 'meetings times'), (r'booking', None, 'times'),
    (r'content|hindi|hindi/keep|discard|upload|versions(/\d+/restore)?', None, 'website'), (r'publish', None, 'publish'),
    (r'insights', None, 'visitors'), (r'news(\.csv|/send|/\d+/delete)?', None, 'news'),
    (r'diary|diary/case(/\d+)?', None, 'diary'))]


def main(u): return u['role'] == 'main'
def can(u, area): return main(u) or area in u['areas']


def allowed(u, path, method):
    if main(u): return True
    for p, M, a in GUARD:
        if p.fullmatch(path) and (M is None or method in M): return not a or any(can(u, x) for x in a.split())
    return False


def tidy(areas):
    """Ticks that belong together: whoever changes cases sees the diary, and whoever publishes sees the website."""
    A = {x for x in areas if x in AREAS} if isinstance(areas, list) else set()
    if 'cases' in A: A.add('diary')
    if 'publish' in A: A.add('website')
    return [x for x in AREAS if x in A]


class Bad(Exception): pass


def clean(f, first=False):
    """Name, sign-in ID, role, ticks and where alerts go."""
    s = lambda k, n: re.sub(r'[\x00-\x1f]', '', str(f.get(k) or '')).strip()[:n]
    name, sid, role = s('name', 80), s('email', 120), 'main' if first else s('role', 10)
    if len(name) < 2: raise Bad('Enter a name.')
    if not booking.EMAIL.match(sid) and (first or not ID.match(sid)): raise Bad('Enter an email address, such as name@example.com.' if first else 'The sign-in ID is an email address, or 3 to 30 letters, numbers, dots or dashes, such as ravi.clerk')
    if role not in ROLES: raise Bad('Choose a role.')
    mail = s('reach_mail', 120) or (sid if '@' in sid else ''); ph = s('reach_phone', 30); tel = booking.phone(ph) if ph else ''
    if mail and not booking.EMAIL.match(mail): raise Bad('Check the email address for alerts.')
    if ph and not tel: raise Bad('Enter a 10-digit Indian mobile number for WhatsApp.')
    return dict(name=name, email=sid, role=role, areas=json.dumps(list(AREAS) if role == 'main' else tidy(f['areas']) if 'areas' in f else ROLES[role]), cases='own' if role != 'main' and f.get('cases') == 'own' else 'all', reach_mail=mail, reach_phone=tel, alerts=int(bool(f.get('alerts'))))


def show(r): return {k: r[k] for k in ('id', 'name', 'email', 'role', 'cases', 'reach_mail', 'reach_phone', 'at')} | dict(areas=json.loads(r['areas'] or '[]'), alerts=bool(r['alerts']), fresh=bool(r['fresh']), off=bool(r['off']))


def add(c, f, first=False):
    v = clean(f, first); w = auth.weak(str(f.get('password') or ''))
    if w: raise Bad(w)
    if c.execute('SELECT 1 FROM users WHERE email=?', (v['email'],)).fetchone(): raise Bad('Someone already signs in with that ID.')
    v.update({'pass': auth.make(f['password']), 'at': store.now(), 'fresh': int(not first)})
    return c.execute(f"INSERT INTO users({','.join(v)}) VALUES({','.join('?' * len(v))})", tuple(v.values())).lastrowid


def change(c, me, uid, f):
    """edit, password, pause, resume or remove. The person is signed out at once, and one main advocate always stays."""
    a = f.get('act')
    if uid == me['id'] and a != 'edit': raise Bad('You cannot remove yourself.' if a == 'remove' else 'You cannot do this to your own sign-in.')
    v, new = (clean(f), None) if a == 'edit' else (None, None)
    if a == 'password':
        w = auth.weak(str(f.get('password') or ''))
        if w: raise Bad(w)
        new = auth.make(f['password'])
    c.execute('BEGIN IMMEDIATE')
    try:
        r = c.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
        if not r: raise Bad('This person is no longer in the team.')
        others = c.execute("SELECT COUNT(*) FROM users WHERE role='main' AND off=0 AND id<>?", (uid,)).fetchone()[0]
        if r['role'] == 'main' and not others and (a in ('remove', 'pause') or a == 'edit' and v['role'] != 'main'): raise Bad('One main advocate has to stay. Make someone else a main advocate first.')
        if a == 'edit':
            if uid == me['id'] and v['role'] != r['role']: raise Bad('Another main advocate has to change your role.')
            if c.execute('SELECT 1 FROM users WHERE email=? AND id<>?', (v['email'], uid)).fetchone(): raise Bad('Someone already signs in with that ID.')
            c.execute(f"UPDATE users SET {','.join(k + '=?' for k in v)} WHERE id=?", (*v.values(), uid))
        elif a == 'password': c.execute('UPDATE users SET pass=?,fresh=1 WHERE id=?', (new, uid))
        elif a in ('pause', 'resume'): c.execute('UPDATE users SET off=? WHERE id=?', (int(a == 'pause'), uid))
        elif a == 'remove': c.execute('DELETE FROM users WHERE id=?', (uid,))
        else: raise Bad('Nothing was changed.')
        if uid != me['id']: c.execute('DELETE FROM sessions WHERE user_id=?', (uid,))
        c.execute('COMMIT')
    except BaseException: c.execute('ROLLBACK'); raise
