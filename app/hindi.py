"""Writes the Hindi from the English. Hindi written or corrected by a person is never replaced on its own."""
import re, json, time, html, urllib.request, urllib.parse, urllib.error, concurrent.futures as cf
from . import store

SERVICES = ('free', 'azure', 'google')
WORD, DEV = re.compile(r'[A-Za-z]{2}'), re.compile('[\u0900-\u097f]')
FREE = 'https://api.mymemory.translated.net/get'; AZURE = 'https://api.cognitive.microsofttranslator.com/translate'; GOOGLE = 'https://translation.googleapis.com/language/translate/v2'


class Full(Exception): pass   # the service's daily or monthly allowance is used up
class Need(Exception): pass   # sentences that the browser is asked to translate


def fetch(url, body=None, head=None, timeout=20):
    r = urllib.request.Request(url, json.dumps(body).encode() if body is not None else None, {'User-Agent': 'website-office', **({'Content-Type': 'application/json'} if body is not None else {}), **(head or {})})
    with urllib.request.urlopen(r, timeout=timeout) as f: return json.loads(f.read())


# ---------- which texts need Hindi ----------
def pairs(o):
    """Every [English, Hindi] pair in the content."""
    if isinstance(o, dict):
        for v in o.values(): yield from pairs(v)
    elif isinstance(o, list):
        if len(o) == 2 and all(isinstance(x, str) for x in o): yield o
        else:
            for v in o: yield from pairs(v)


body = lambda d: {k: v for k, v in d.items() if k not in ('layout', 'brand', 'pictures')}


def seed(c, d):
    """The Hindi that came with the website counts as automatic, so it follows the English when an advocate changes it."""
    c.executemany("INSERT OR IGNORE INTO hindi(en,hi,kind) VALUES(?,?,'auto')", {x for a, b in pairs(body(d)) if a.strip() and b.strip() and a != b for x in [(a, b)] + lines(a, b)})


def lines(a, b):
    """The separate lines of a long text, so that a change in one line does not translate the others again."""
    A, B = a.split('\n'), b.split('\n'); return [(x, y) for x, y in zip(A, B) if x.strip() and y.strip()] if len(A) == len(B) > 1 else []


def look(c, d):
    """Compares the texts with what is known. Outdated automatic Hindi is emptied, so visitors never read a wrong translation.
    Returns (todo, check): English that needs Hindi, and Hindi written by a person whose English has changed since."""
    if not store.get(c, 'translate')['on']: return [], []
    todo, check = [], []; c.execute('BEGIN IMMEDIATE')
    try:
        for p in pairs(body(d)):
            en, hi = p
            if not hi.strip():
                if WORD.search(en): todo.append([en, hi])
                continue
            if c.execute('SELECT 1 FROM hindi WHERE en=? AND hi=?', (en, hi)).fetchone() or not DEV.search(hi): continue
            kinds = {r['kind'] for r in c.execute('SELECT kind FROM hindi WHERE hi=?', (hi,))}
            if 'hand' in kinds: check.append([en, hi])
            elif kinds:
                p[1] = ''
                if WORD.search(en): todo.append([en, hi])
            else: c.execute("INSERT INTO hindi(en,hi,kind) VALUES(?,?,'hand')", (en, hi))
    finally: c.execute('COMMIT')
    once = lambda L: [list(x) for x in dict.fromkeys(map(tuple, L))]
    return once(todo), once(check)


def keep(c, en, hi, kind='hand'): c.execute('INSERT INTO hindi(en,hi,kind) VALUES(?,?,?) ON CONFLICT(en,hi) DO UPDATE SET kind=excluded.kind', (en, hi, kind))


# ---------- translating ----------
def to_html(s):
    """The editor's marks as tags, which translation services leave in place."""
    s = html.escape(s, quote=False)
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s); s = re.sub(r'\[([^\]]+)\]\((https?://[^\s)]+)\)', lambda m: f'<a href="{m[2]}">{m[1]}</a>', s)
    return re.sub(r'(\{[a-z]+\}|https?://[^\s<"]+(?![^<]*">))', r'<i translate="no">\1</i>', s)


def from_html(s):
    s = re.sub(r'<\s*i[^>]*>\s*(.*?)\s*<\s*/\s*i\s*>', r'\1', s); s = re.sub(r'<\s*b\s*>\s*(.+?)\s*<\s*/\s*b\s*>', r'**\1**', s)
    s = re.sub(r'<\s*a\s+href\s*=\s*"\s*([^"]+?)\s*"\s*>\s*(.+?)\s*<\s*/\s*a\s*>', r'[\2](\1)', s)
    return html.unescape(re.sub(r'<[^>]{1,60}>', '', s)).strip()


def pieces(s, most=430):
    """Splits a long line between sentences: the free service takes 500 bytes at a time."""
    out = []
    for x in re.findall(r'.+?(?:[.!?;:](?=\s)|$)\s*', s):
        if out and len((out[-1] + x).encode()) <= most: out[-1] += x
        else: out.append(x)
    r = []
    for x in out:
        while len(x.encode()) > most:
            k = x.rfind(' ', 0, most // 2)
            k = k if k > 0 else most // 2
            r.append(x[:k]); x = x[k:]
        r.append(x)
    return r


def free(L, S):
    def one(x):
        j = fetch(FREE + '?' + urllib.parse.urlencode(dict(q=x.strip(), langpair='en|hi', mt=1))); t = j['responseData']['translatedText'] or ''
        if j.get('quotaFinished') or str(j.get('responseStatus')) in ('429', '403') or 'MYMEMORY WARNING' in t: raise Full()
        if str(j.get('responseStatus')) != '200': raise RuntimeError(str(j.get('responseDetails'))[:120])
        return t
    parts = [pieces(x) for x in L]; flat = [p for x in parts for p in x]
    with cf.ThreadPoolExecutor(3) as e: done = iter(list(e.map(one, flat)))
    return [' '.join(next(done) for _ in x) for x in parts]


def browser(L, S):
    """The office's own browser translates. It gets the same short sentences as the free service, and sends them back in S['got']."""
    parts = [[p.strip() for p in pieces(x)] for x in L]; miss = [p for x in parts for p in x if p not in S['got']]
    if miss: raise Need(miss)
    out = [' '.join(S['got'][p] for p in x) for x in parts]
    for a, b in zip(L, out):   # a link or a word such as {email} must not get lost on the way
        if any(k not in from_html(b) for k in re.findall(r'\{[a-z]+\}|https?://[^\s<"]+', a)): raise RuntimeError('A part of the text got lost')
    return out


def azure(L, S):
    h = {'Ocp-Apim-Subscription-Key': S['key'], **({'Ocp-Apim-Subscription-Region': S['region']} if S['region'] else {})}
    return [x['translations'][0]['text'] for x in fetch(AZURE + '?api-version=3.0&from=en&to=hi&textType=html', [{'Text': x} for x in L], h)]


def google(L, S): return [x['translatedText'] for x in fetch(GOOGLE, dict(q=L, source='en', target='hi', format='html'), {'X-Goog-Api-Key': S['key']})['data']['translations']]


def translate(S, texts, known=lambda line: None):
    """Line by line, so headings, lists and paragraphs stay as they are."""
    rows, L = [], []
    for t in texts:
        r = []
        for line in t.split('\n'):
            m = re.match(r'(\s*(?:## |- )?)(.*?)(\s*)$', line, re.S)
            if '\n' in t and (k := known(line)): r.append((k, None))
            elif WORD.search(m[2]): r.append((m[1], len(L))); L.append(to_html(m[2]))
            else: r.append((line, None))
        rows.append(r)
    out = []
    for i in range(0, len(L), 40): out += globals()[S['by']](L[i:i + 40], S)
    return ['\n'.join(a if k is None else a + from_html(out[k]) for a, k in r) for r in rows]


def many(c, texts, seconds=15, got=None):
    """{English: Hindi} for as many texts as fit into the time, the reason when some are left, and the sentences the browser should translate.
    got: {sentence: Hindi} from the browser. With it, this server asks no service itself."""
    S = store.get(c, 'translate'); done, why, need, end = {}, '', [], time.time() + seconds
    if got is not None and S['by'] == 'free': S = {**S, 'by': 'browser', 'got': got}
    def known(t): r = c.execute('SELECT hi FROM hindi WHERE en=? ORDER BY kind DESC, rowid DESC', (t,)).fetchone(); return r and r['hi']  # a person's wording comes first
    for t in dict.fromkeys(texts):
        if h := known(t): done[t] = h; continue
        if time.time() > end or why: continue
        try:
            hi = translate(S, [t], known)[0]
            if not DEV.search(hi): raise RuntimeError('The answer was not in Hindi')
            for a, b in [(t, hi)] + lines(t, hi): c.execute("INSERT OR IGNORE INTO hindi(en,hi,kind) VALUES(?,?,'auto')", (a, b))
            done[t] = hi
        except Need as e: need += e.args[0]
        except Full: why = 'full'
        except urllib.error.HTTPError as e: why = 'full' if e.code in (403, 429) and S['by'] != 'google' else 'key' if e.code in (400, 401, 403) else 'net'
        except Exception as e:
            if S['by'] != 'browser': why = 'net'   # one bad sentence from the browser does not stop the others
    return done, why, list(dict.fromkeys(need))
