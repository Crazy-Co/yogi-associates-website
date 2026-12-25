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
CREATE TABLE IF NOT EXISTS hits(k TEXT NOT NULL, at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS hits_k ON hits(k, at);
CREATE TABLE IF NOT EXISTS hindi(en TEXT NOT NULL, hi TEXT NOT NULL, kind TEXT NOT NULL, PRIMARY KEY(en, hi));
CREATE INDEX IF NOT EXISTS hindi_hi ON hindi(hi);
CREATE TABLE IF NOT EXISTS subscribers(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL COLLATE NOCASE, lang TEXT NOT NULL, token TEXT NOT NULL, status TEXT NOT NULL, at INTEGER NOT NULL, asked INTEGER);
CREATE TABLE IF NOT EXISTS posts(id TEXT PRIMARY KEY, at INTEGER NOT NULL, by_user TEXT);
CREATE TABLE IF NOT EXISTS visits(day TEXT NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL DEFAULT '', n INTEGER NOT NULL, PRIMARY KEY(day, kind, name));
CREATE TABLE IF NOT EXISTS seen(day TEXT NOT NULL, who TEXT NOT NULL, PRIMARY KEY(day, who));
'''

# columns that later versions added to older tables
ADDED = [('requests', 'meet', "TEXT DEFAULT ''"), ('requests', 'event', "TEXT DEFAULT ''"), ('emails', 'stop', "TEXT DEFAULT ''")]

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
    'search': {'google': '', 'bing': '', 'profiles': []},
    'compliance': {},  # section -> {by, at}; needed before a restricted section can appear on the live website
}
RESTRICTED = ('practice', 'statistics', 'testimonials')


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
        hindi.seed(c, json.loads(body))
    if not c.execute('SELECT 1 FROM versions').fetchone():
        c.execute('INSERT INTO versions(body,by_user,at) VALUES(?,?,?)', (json.dumps(json.loads(body), ensure_ascii=False), 'Sample content', now()))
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


def upgrade(d):
    """Adds what older saved content does not have yet, so every earlier version still opens."""
    d['brand'] = {**copy.deepcopy(BRAND), **(d.get('brand') or {})}; d.setdefault('pictures', {})
    for a in d.get('advocates', []): a.setdefault('walk', True)
    d['site'].setdefault('title', ['', '']); d.setdefault('footer', copy.deepcopy(FOOTER))
    return d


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
    c.execute('DELETE FROM hits WHERE at<?', (now() - 86400,))
    c.execute('DELETE FROM sessions WHERE expires<?', (now(),))
    return len(refs)
