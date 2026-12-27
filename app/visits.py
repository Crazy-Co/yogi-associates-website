"""Counts visitors without cookies. Only daily totals are kept: how many people came, how they found the website and what they opened.
The mark that tells two people apart is scrambled with a secret that changes every day, and it is deleted the next day."""
import re, hmac, hashlib, secrets, urllib.parse as up, datetime as dt
from . import store, pages

BOT = re.compile(r'bot|crawl|spider|slurp|headless|lighthouse|preview|facebookexternalhit|whatsapp/|monitor|uptime|curl|wget|python|java/|go-http|okhttp|scrapy|axios|node', re.I)
LINKS = ('whatsapp', 'facebook', 'instagram', 'linkedin', 'card', 'profile', 'other')   # links made in the panel end in ?from=…
KINDS = [('ai', r'(^|\.)(chatgpt\.com|openai\.com|perplexity\.ai|claude\.ai|gemini\.google\.com|copilot\.microsoft\.com|deepseek\.com)$'), ('site', r'^(mail|docs|sites|classroom|meet|accounts)\.google\.'),
         ('google', r'(^|\.)google\.[a-z.]+$|googlequicksearchbox'), ('search', r'(^|\.)(bing|duckduckgo|ecosia|yandex|baidu|qwant|startpage)\.[a-z.]+$|search\.(yahoo|brave)\.'),
         ('social', r'(^|\.)(facebook|instagram|linkedin|youtube|twitter|reddit|whatsapp|threads|pinterest|telegram)\.(com|net|org)$|(^|\.)(x\.com|t\.co|lnkd\.in|youtu\.be|t\.me|wa\.me)$|com\.whatsapp|com\.linkedin|org\.telegram')]


def source(ref, tag, own):
    """How this person arrived: (kind, detail)."""
    if tag == 'newsletter': return 'news', ''
    if tag in LINKS: return 'link', 'link:' + tag
    try: h = (up.urlsplit(ref or '').hostname or '').lower()
    except ValueError: h = ''
    if not h or h == own: return 'direct', ''
    k = next((k for k, x in KINDS if re.search(x, h)), 'site'); h = re.sub(r'^(www|m|l|lm|out)\.', '', h)
    return k, h[:80] if re.fullmatch(r'[a-z0-9.-]+', h) else ''


def add(c, kind, name='', n=1, day=None): c.execute('INSERT INTO visits(day,kind,name,n) VALUES(?,?,?,?) ON CONFLICT(day,kind,name) DO UPDATE SET n=n+excluded.n', (day or store.today().isoformat(), kind, name, n))


def count(c, ip, agent, path, ref, tag, own, D):
    """One page was opened by a visitor."""
    if not agent or BOT.search(agent): return
    lang = 'hi' if path == '/hi' or path.startswith('/hi/') else 'en'; p = path[3:] or '/' if lang == 'hi' else path
    apart = {('/' if x['id'] in pages.OWN else '/page/') + x['id'] for x in D['layout'] if x['show'] and x.get('page')}
    if p not in apart and p not in ('/', '/articles', '/privacy', '/terms', '/disclaimer', '/sitemap', '/meeting', '/updates', '/help', '/urgent', '/papers') and p not in {'/help/' + x['id'] for x in D['help']['problems'] if x['show']} and p not in {'/articles/' + a['id'] for a in D['articles'] if a['show']}: return
    day = store.today().isoformat(); s = store.get(c, 'salt')
    if not s or s['day'] != day: s = dict(day=day, key=secrets.token_hex(16)); store.put(c, 'salt', s); c.execute('DELETE FROM seen WHERE day<>?', (day,))
    who = hmac.new(s['key'].encode(), f'{ip}|{agent}'.encode(), hashlib.sha256).hexdigest()[:20]
    add(c, 'view'); add(c, 'page', p); add(c, 'lang', lang)
    if c.execute('INSERT OR IGNORE INTO seen(day,who) VALUES(?,?)', (day, who)).rowcount:
        k, d = source(ref, tag, own); add(c, 'visitor'); add(c, 'source', k)
        if d: add(c, 'from', d)
        add(c, 'device', 'tablet' if re.search(r'iPad|Tablet|Android(?!.*Mobile)', agent) else 'phone' if re.search(r'Mobi|iPhone', agent) else 'computer')


def insights(c, at, D):
    """Everything for one month (2027-01) or one year (2027), with the totals of the period before it."""
    now = store.today()
    if not re.fullmatch(r'20\d\d(-(0[1-9]|1[0-2]))?', at or ''): at = now.isoformat()[:7]
    y = int(at[:4]); m = int(at[5:]) if len(at) > 4 else 0
    if m: days = (dt.date(y + m // 12, m % 12 + 1, 1) - dt.timedelta(1)).day; bars = [f'{at}-{d:02d}' for d in range(1, days + 1)]; old = f'{y - 1}-12' if m == 1 else f'{y}-{m - 1:02d}'; new = f'{y + 1}-01' if m == 12 else f'{y}-{m + 1:02d}'
    else: bars = [f'{at}-{x:02d}' for x in range(1, 13)]; old, new = str(y - 1), str(y + 1)
    n = len(bars[0]); per = {}
    for r in c.execute("SELECT substr(day,1,?) d, kind, SUM(n) n FROM visits WHERE day LIKE ? AND kind IN ('visitor','view') GROUP BY d, kind", (n, at + '-%')): per.setdefault(r['d'], {})[r['kind']] = r['n']
    tot = lambda a: {r['kind']: r['n'] for r in c.execute("SELECT kind, SUM(n) n FROM visits WHERE day LIKE ? AND kind IN ('visitor','view','request','message','signup') GROUP BY kind", (a + '-%',))}
    top = lambda k: [[r['name'], r['n']] for r in c.execute('SELECT name, SUM(n) n FROM visits WHERE day LIKE ? AND kind=? GROUP BY name ORDER BY n DESC, name LIMIT 12', (at + '-%', k))]
    T = {'/page/' + x['id']: x['title'][0] for x in D['custom']} | {'/articles/' + a['id']: a['title'][0] for a in D['articles']} | {'/help/' + x['id']: x['title'][0] for x in D['help']['problems']}; first = c.execute('SELECT MIN(day) d FROM visits').fetchone()['d'] or now.isoformat(); here = now.isoformat()[:len(at)]
    return dict(at=at, bars=[[b, per.get(b, {}).get('visitor', 0), per.get(b, {}).get('view', 0)] for b in bars], total=tot(at), before=tot(old), old=old if old >= first[:len(at)] else '', new=new if new <= here else '', here=here, first=first,
                source=top('source'), sites=top('from'), pages=[[T.get(p, p), k] for p, k in top('page')], device=top('device'), lang=top('lang'))
