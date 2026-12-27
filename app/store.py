"""Storage: one SQLite file for content versions, settings, requests, messages, emails and sign-ins."""
import os, json, sqlite3, time, copy, secrets, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get('YA_DATA') or os.path.join(ROOT, 'data')
UPLOADS = os.path.join(DATA, 'uploads')
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

SCHEMA = '''
CREATE TABLE IF NOT EXISTS versions(id INTEGER PRIMARY KEY, body TEXT NOT NULL, by_user TEXT, at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS draft(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL, rev INTEGER NOT NULL, by_user TEXT, at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY, ref TEXT UNIQUE NOT NULL, token TEXT NOT NULL, slot TEXT NOT NULL, mode TEXT NOT NULL,
  name TEXT NOT NULL, phone TEXT NOT NULL, email TEXT NOT NULL, lang TEXT NOT NULL, page_lang TEXT NOT NULL, advocate TEXT, subject TEXT, note TEXT,
  status TEXT NOT NULL, reply TEXT DEFAULT '', office_note TEXT DEFAULT '', history TEXT NOT NULL DEFAULT '[]', at INTEGER NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS one_per_slot ON requests(slot) WHERE status IN ('new','confirmed','proposed');
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, name TEXT, reach TEXT, body TEXT, lang TEXT, done INTEGER DEFAULT 0, at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS emails(id INTEGER PRIMARY KEY, to_addr TEXT, subject TEXT, body TEXT, ics TEXT, ref TEXT, status TEXT, error TEXT DEFAULT '', at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL COLLATE NOCASE, pass TEXT NOT NULL, at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS resets(user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE, code TEXT NOT NULL, expires INTEGER NOT NULL, tries INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS hits(k TEXT NOT NULL, at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS hits_k ON hits(k, at);
CREATE TABLE IF NOT EXISTS hindi(en TEXT NOT NULL, hi TEXT NOT NULL, kind TEXT NOT NULL, PRIMARY KEY(en, hi));
CREATE INDEX IF NOT EXISTS hindi_hi ON hindi(hi);
CREATE TABLE IF NOT EXISTS subscribers(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL COLLATE NOCASE, lang TEXT NOT NULL, token TEXT NOT NULL, status TEXT NOT NULL, at INTEGER NOT NULL, asked INTEGER);
CREATE TABLE IF NOT EXISTS posts(id TEXT PRIMARY KEY, at INTEGER NOT NULL, by_user TEXT);
CREATE TABLE IF NOT EXISTS visits(day TEXT NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL DEFAULT '', n INTEGER NOT NULL, PRIMARY KEY(day, kind, name));
CREATE TABLE IF NOT EXISTS reactions(article TEXT NOT NULL, kind TEXT NOT NULL, who TEXT NOT NULL, at INTEGER NOT NULL, PRIMARY KEY(article, kind, who));
CREATE TABLE IF NOT EXISTS seen(day TEXT NOT NULL, who TEXT NOT NULL, PRIMARY KEY(day, who));
CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY, cnr TEXT UNIQUE, number TEXT NOT NULL DEFAULT '', court TEXT NOT NULL DEFAULT '', petitioner TEXT NOT NULL DEFAULT '', respondent TEXT NOT NULL DEFAULT '',
  side TEXT NOT NULL DEFAULT '', subject TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'pending', stage TEXT NOT NULL DEFAULT '', next TEXT NOT NULL DEFAULT '', next_by TEXT NOT NULL DEFAULT '', court_next TEXT NOT NULL DEFAULT '',
  last TEXT NOT NULL DEFAULT '', judge TEXT NOT NULL DEFAULT '', filed TEXT NOT NULL DEFAULT '', decided TEXT NOT NULL DEFAULT '', client TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '', share INTEGER NOT NULL DEFAULT 1,
  notes TEXT NOT NULL DEFAULT '', archived INTEGER NOT NULL DEFAULT 0, seen INTEGER NOT NULL DEFAULT 0, gone INTEGER NOT NULL DEFAULT 0, asked INTEGER NOT NULL DEFAULT 0, checked INTEGER NOT NULL DEFAULT 0, by_user TEXT NOT NULL DEFAULT '', at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS cases_phone ON cases(phone);
CREATE TABLE IF NOT EXISTS hearings(id INTEGER PRIMARY KEY, case_id INTEGER NOT NULL REFERENCES cases(id) ON DELETE CASCADE, day TEXT NOT NULL, purpose TEXT NOT NULL DEFAULT '', result TEXT NOT NULL DEFAULT '', by_user TEXT NOT NULL DEFAULT '', at INTEGER NOT NULL, UNIQUE(case_id, day));
CREATE INDEX IF NOT EXISTS hearings_day ON hearings(day);
CREATE TABLE IF NOT EXISTS case_people(case_id INTEGER NOT NULL REFERENCES cases(id) ON DELETE CASCADE, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, PRIMARY KEY(case_id, user_id));
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, case_id INTEGER NOT NULL REFERENCES cases(id) ON DELETE CASCADE, file TEXT NOT NULL, day TEXT NOT NULL DEFAULT '', kind TEXT NOT NULL DEFAULT '', summary TEXT NOT NULL DEFAULT '', at INTEGER NOT NULL, UNIQUE(case_id, file));
CREATE TABLE IF NOT EXISTS listings(id INTEGER PRIMARY KEY, day TEXT NOT NULL, k TEXT NOT NULL, case_id INTEGER REFERENCES cases(id) ON DELETE CASCADE, cnr TEXT, number TEXT, party TEXT, court TEXT, room TEXT, item TEXT, judge TEXT, purpose TEXT, name TEXT, state TEXT NOT NULL DEFAULT '', at INTEGER NOT NULL, UNIQUE(day, k));
CREATE TABLE IF NOT EXISTS runs(kind TEXT NOT NULL, day TEXT NOT NULL, state TEXT NOT NULL, tried INTEGER NOT NULL DEFAULT 0, at INTEGER NOT NULL, data TEXT NOT NULL DEFAULT '{}', PRIMARY KEY(kind, day));
CREATE TABLE IF NOT EXISTS spend(id INTEGER PRIMARY KEY, day TEXT NOT NULL, kind TEXT NOT NULL, item TEXT NOT NULL DEFAULT '', paise INTEGER NOT NULL, state TEXT NOT NULL, by_user TEXT NOT NULL DEFAULT '', at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS spend_day ON spend(day);
CREATE TABLE IF NOT EXISTS once(k TEXT PRIMARY KEY, body TEXT, at INTEGER NOT NULL);
'''

# columns that later versions added to older tables
ADDED = [('requests', 'meet', "TEXT DEFAULT ''"), ('requests', 'event', "TEXT DEFAULT ''"), ('emails', 'stop', "TEXT DEFAULT ''"),
         ('users', 'role', "TEXT NOT NULL DEFAULT 'main'"), ('users', 'areas', "TEXT NOT NULL DEFAULT '[]'"), ('users', 'cases', "TEXT NOT NULL DEFAULT 'all'"), ('users', 'reach_mail', "TEXT NOT NULL DEFAULT ''"), ('users', 'reach_phone', "TEXT NOT NULL DEFAULT ''"),
         ('users', 'alerts', 'INTEGER NOT NULL DEFAULT 0'), ('users', 'fresh', 'INTEGER NOT NULL DEFAULT 0'), ('users', 'off', 'INTEGER NOT NULL DEFAULT 0')]  # whoever could sign in before there were roles stays a main advocate

DEFAULTS = {
    'booking': {'on': True, 'week': {'1': [['10:30', '13:00'], ['14:00', '17:00']], '2': [['10:30', '13:00'], ['14:00', '17:00']], '3': [['10:30', '13:00'], ['14:00', '17:00']],
                                     '4': [['10:30', '13:00'], ['14:00', '17:00']], '5': [['10:30', '13:00'], ['14:00', '17:00']], '6': [['10:30', '13:00']], '7': []},
                'length': 45, 'gap': 15, 'notice': 24, 'ahead': 60, 'closed': [], 'modes': ['chamber', 'video', 'phone']},
    'mail': {'host': '', 'port': 587, 'user': '', 'password': '', 'sender': '', 'office': ''},
    'site': {'live': False, 'address': '', 'retention': 12, 'privacy_reviewed': False},
    'translate': {'on': True, 'by': 'free', 'key': '', 'region': ''},
    'google': {'link': '', 'client_id': '', 'secret': '', 'refresh': '', 'all': False, 'error': ''},
    'chat': {'on': False, 'phone_id': '', 'token': '', 'secret': '', 'verify': '', 'account': '', 'people': []},
    'news': {'on': True, 'auto': False},
    'backup': {'on': True, 'folder': ''},
    'search': {'google': '', 'bing': '', 'profiles': []},
    'court': {'key': '', 'names': [], 'state': 'RJ', 'month': 500, 'day': 50, 'alert': False, 'search': False, 'at': '19:00', 'weekly': False, 'page': True, 'prices': {'list': 3, 'search': .6, 'refresh': .15, 'case': 1.5, 'order': 7.5}},
    'compliance': {},  # section -> {by, at}; needed before a restricted section can appear on the live website
}
RESTRICTED = ('practice', 'help', 'statistics', 'testimonials')   # 'help' also covers the common questions


class DB(sqlite3.Connection):
    pass


def connect():
    c = sqlite3.connect(os.path.join(DATA, 'site.db'), timeout=15, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c


def setup():
    os.makedirs(UPLOADS, exist_ok=True)
    c = connect()
    c.execute('PRAGMA journal_mode=WAL')
    c.executescript(SCHEMA)
    for t, k, kind in ADDED:
        if k not in [r['name'] for r in c.execute(f'PRAGMA table_info({t})')]: c.execute(f'ALTER TABLE {t} ADD COLUMN {k} {kind}')
    body = open(os.path.join(ROOT, 'content', 'default.json'), encoding='utf8').read()
    if not c.execute('SELECT 1 FROM hindi').fetchone():
        from . import hindi
        hindi.seed(c, upgrade(json.loads(body)))
    if not c.execute('SELECT 1 FROM versions').fetchone():
        c.execute('INSERT INTO versions(body,by_user,at) VALUES(?,?,?)', (json.dumps(upgrade(json.loads(body)), ensure_ascii=False), 'Sample content', now()))
    if not get(c, 'secret'):
        put(c, 'secret', secrets.token_hex(32))
    c.close()


def now(): return int(time.time())
def today(): return dt.datetime.now(IST).date()


def get(c, k):
    r = c.execute('SELECT v FROM settings WHERE k=?', (k,)).fetchone()
    base = copy.deepcopy(DEFAULTS.get(k))
    if not r: return base
    v = json.loads(r['v'])
    if k != 'compliance' and isinstance(base, dict): base.update(v); return base
    return v


def put(c, k, v): c.execute('INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v', (k, json.dumps(v, ensure_ascii=False)))


BRAND = {'logo': None, 'logoLight': None, 'icon': None, 'share': None, 'height': 40, 'name': True, 'colors': {'dark': '#101D2B', 'light': '#F5F1E8', 'accent': '#C5A46D'}, 'heading': 'serif', 'corners': 'square'}


# The foot of every page. "auto" columns fill themselves; a column can also have links of its own.
FOOTER = {'text': ['', ''], 'rights': ['', ''], 'cols': [
    {'id': 'pages', 'auto': 'pages', 'show': True, 'title': ['Pages', 'पृष्ठ'], 'count': 4, 'links': []}, {'id': 'official', 'auto': 'links', 'show': True, 'title': ['Official sites', 'आधिकारिक वेबसाइटें'], 'count': 4, 'links': []},
    {'id': 'notices', 'auto': 'policies', 'show': True, 'title': ['Notices', 'सूचनाएँ'], 'count': 4, 'links': []}, {'id': 'contact', 'auto': 'contact', 'show': False, 'title': ['Contact', 'संपर्क'], 'count': 4, 'links': []}]}

# The line of links at the top of every page. "auto" names a section of the home page; an empty name means the usual one. Links of the office's own have no "auto".
MENU = {'items': [{'auto': k, 'show': True, 'name': ['', ''], 'url': ''} for k in ('home', 'about', 'help', 'practice', 'approach', 'resources', 'articles', 'contact')], 'ask': {'show': True, 'name': ['', '']}}


EXTRAS = dict(walk=True, ink=True, cursor=True, dots=True, quick=True, map=True, message=True, smap=True)  # parts of the website that can be switched off


def in_order(d):
    """The links to the sections stand in the menu as the sections stand on the home page, until the office sets its own order. Own links keep their places."""
    M = d['menu']; I = M['items']; pos = {x['id']: i for i, x in enumerate(d['layout'])}
    if not M.setdefault('follow', True): return d
    for g in {x.get('into') or '' for x in I}:
        at = [i for i, x in enumerate(I) if x.get('auto') and (x.get('into') or '') == g]
        for i, x in zip(at, sorted((I[i] for i in at), key=lambda x: pos.get(x['auto'], -1 if x['auto'] == 'home' else 99))): I[i] = x
    return d


def upgrade(d):
    """Adds what older saved content does not have yet, so every earlier version still opens."""
    d['brand'] = {**copy.deepcopy(BRAND), **(d.get('brand') or {})}; d.setdefault('pictures', {})
    for a in d.get('advocates', []): a.setdefault('walk', True)
    d['site'].setdefault('title', ['', '']); d.setdefault('footer', copy.deepcopy(FOOTER)); d.setdefault('menu', copy.deepcopy(MENU)); d.setdefault('react', {'like': True, 'share': True})
    d.setdefault('words', {}); d['extras'] = {**EXTRAS, **(d.get('extras') or {})}
    if 'help' not in d or 'whatsapp' not in d['contact']:
        H = json.load(open(os.path.join(ROOT, 'content', 'help.json'), encoding='utf8')); d['contact'].setdefault('whatsapp', H['whatsapp']); d.setdefault('help', H['help'])
        for k, v in H['headings'].items(): d['headings'].setdefault(k, v)
        for k, after in (('help', 'resources'), ('questions', 'testimonials')):
            L = d['layout']; at = [x['id'] for x in L]
            if k not in at: L.insert(at.index(after) + 1 if after in at else len(L), {'id': k, 'show': True})
    for A in (d.get('advocates'), d.get('practice'), d.get('links'), d.get('principles'), d.get('figures'), d['help']['questions']):
        for x in A or []: x.setdefault('show', True)
    return in_order(d)


def published(c): return upgrade(json.loads(c.execute('SELECT body FROM versions ORDER BY id DESC LIMIT 1').fetchone()['body']))


def base_rev(c): return -c.execute('SELECT MAX(id) FROM versions').fetchone()[0]  # without a draft, the revision names the published version


def draft(c):
    r = c.execute('SELECT * FROM draft').fetchone()
    return (upgrade(json.loads(r['body'])), r['rev'], True) if r else (published(c), base_rev(c), False)


def save_draft(c, body, rev, user):
    """Returns the new revision, or None when somebody else saved in between."""
    c.execute('BEGIN IMMEDIATE')
    try:
        r = c.execute('SELECT rev FROM draft').fetchone()
        if (r['rev'] if r else base_rev(c)) != rev: return None
        n = max(rev + 1, now())  # never repeats, even after a publish clears the draft
        c.execute('INSERT INTO draft(id,body,rev,by_user,at) VALUES(1,?,?,?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body,rev=excluded.rev,by_user=excluded.by_user,at=excluded.at', (json.dumps(body, ensure_ascii=False), n, user, now()))
        return n
    finally:
        c.execute('COMMIT')


def publish(c, user):
    body, rev, exists = draft(c)
    if exists:
        c.execute('BEGIN IMMEDIATE')
        c.execute('INSERT INTO versions(body,by_user,at) SELECT body,?,? FROM draft', (user, now()))
        c.execute('DELETE FROM draft')
        c.execute('DELETE FROM versions WHERE id NOT IN (SELECT id FROM versions ORDER BY id DESC LIMIT 50)')
        c.execute('COMMIT')
    return exists


def limited(c, key, limit, seconds):
    """True when `key` has been used `limit` times in the window. Counts this use otherwise."""
    t = now()
    n = c.execute('SELECT COUNT(*) FROM hits WHERE k=? AND at>?', (key, t - seconds)).fetchone()[0]
    if n >= limit: return True
    c.execute('INSERT INTO hits VALUES(?,?)', (key, t))
    return False


def tidy(c):
    """Deletes what the privacy policy promises to delete."""
    months = max(1, int(get(c, 'site')['retention']))
    cut = now() - int(months * 30.44 * 86400)
    old = (cut, today().isoformat())  # a meeting that is still to come is kept until its day has passed
    refs = [r['ref'] for r in c.execute('SELECT ref FROM requests WHERE at<? AND slot<?', old)]
    c.execute('DELETE FROM requests WHERE at<? AND slot<?', old)
    c.execute('DELETE FROM messages WHERE at<?', (cut,))
    c.execute('DELETE FROM emails WHERE at<? AND ref NOT IN (SELECT ref FROM requests)', (cut,))
    c.execute("DELETE FROM subscribers WHERE status='waiting' AND at<?", (now() - 30 * 86400,))
    c.execute("DELETE FROM emails WHERE (ref='news' OR ref LIKE 'post:%') AND at<?", (now() - 30 * 86400,))
    c.execute('DELETE FROM seen WHERE day<>?', (today().isoformat(),))
    c.execute('DELETE FROM hits WHERE at<?', (now() - 86400,)); c.execute('DELETE FROM once WHERE at<?', (now() - 86400,))
    c.execute('DELETE FROM listings WHERE day<?', ((today() - dt.timedelta(30)).isoformat(),))
    c.execute('DELETE FROM sessions WHERE expires<?', (now(),)); c.execute('DELETE FROM resets WHERE expires<?', (now(),))
    return len(refs)
