"""Routes. A plain WSGI application, so it runs on its own or behind any Python web host."""
import os, shutil, sqlite3, zlib, re, io, json, gzip, time, hmac, hashlib, secrets, zipfile, mimetypes, threading, traceback, urllib.parse as up, datetime as dt
from http.cookies import SimpleCookie
from . import store, auth, booking, mail, pages, content, hindi, meet, news, chat, visits, staff, diary, ecourts, sheet, backup

for a, b in (('.woff2', 'font/woff2'), ('.js', 'text/javascript'), ('.svg', 'image/svg+xml'), ('.webp', 'image/webp'), ('.css', 'text/css')): mimetypes.add_type(b, a)
RENDER = os.environ.get('RENDER') == 'true'  # Render.com: every visit comes through its own https proxy, which names the visitor in CF-Connecting-IP
PROXY = RENDER or os.environ.get('YA_PROXY') == '1'  # set only when a reverse proxy in front adds X-Forwarded-For and X-Forwarded-Proto
CSP = "default-src 'self'; connect-src 'self' https://api.mymemory.translated.net; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; frame-src 'self' https://www.google.com; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'"
BODY, UPLOAD, IMPORT = 2_000_000, 8_000_000, 200_000_000
_gz, _lock = {}, threading.Lock()


class Stop(Exception):
    def __init__(s, code, error, **more): s.code, s.data = code, dict(error=error, **more)


class Req:
    def __init__(s, env):
        s.env, s.path, s.method = env, env.get('PATH_INFO', '/').encode('latin1').decode('utf8', 'replace'), env['REQUEST_METHOD']
        s.q = {k: v[0] for k, v in up.parse_qs(env.get('QUERY_STRING', '')).items()}
        fwd = (RENDER and env.get('HTTP_CF_CONNECTING_IP', '').strip() or env.get('HTTP_X_FORWARDED_FOR', '').split(',')[-1].strip()) if PROXY else ''
        s.ip = fwd or env.get('REMOTE_ADDR', ''); s.secure = (env.get('HTTP_X_FORWARDED_PROTO') if PROXY else env.get('wsgi.url_scheme')) == 'https'
        s.host = env.get('HTTP_HOST', ''); s.local = s.ip in ('127.0.0.1', '::1') and re.sub(r':\d+$', '', s.host) in ('127.0.0.1', 'localhost', '[::1]') and not env.get('HTTP_X_FORWARDED_FOR')
        s.cookies = SimpleCookie()
        try: s.cookies.load(env.get('HTTP_COOKIE', ''))
        except Exception: pass
        s.db = None; s.head = []
    @property
    def c(s):
        if not s.db: s.db = store.connect()
        return s.db
    def body(s, limit=BODY):
        try: n = int(s.env.get('CONTENT_LENGTH') or 0)
        except ValueError: n = 0
        if n > limit: raise Stop(413, 'That is too large to send.')
        return s.env['wsgi.input'].read(n) if n else b''
    def json(s):
        if 'application/json' not in s.env.get('CONTENT_TYPE', ''): raise Stop(415, 'Send JSON.')
        try: v = json.loads(s.body() or b'{}')
        except ValueError: raise Stop(400, 'The request could not be read.')
        if not isinstance(v, dict): raise Stop(400, 'The request could not be read.')
        return v
    def same(s): # refuse writes that another website triggers
        o = s.env.get('HTTP_ORIGIN')
        if o and up.urlsplit(o).netloc != s.host: raise Stop(403, 'This request came from another website.')
    def user(s):
        t = s.cookies.get('ya_session'); return auth.who(s.c, t.value if t else '')
    def base(s):
        a = store.get(s.c, 'site')['address'].rstrip('/')
        return a or (f"http://{s.host}" if s.local else '')
    def key(s): return hmac.new(store.get(s.c, 'secret').encode(), s.ip.encode(), hashlib.sha256).hexdigest()[:16]  # visitors' addresses are never stored as they are


# ---------- public ----------
def once(kind, do):
    """The same form sent again, because the answer got lost or a button was pressed twice, gets the first answer and is not saved twice."""
    def run(q):
        f = q.json(); key = f.pop('once', None); q.json = lambda: f
        if not isinstance(key, str) or not re.fullmatch(r'[a-f0-9]{24}', key): return do(q)
        c = q.c; k = hashlib.sha256((kind + key + json.dumps(f, sort_keys=True)).encode()).hexdigest(); c.execute('DELETE FROM once WHERE k=? AND body IS NULL AND at<?', (k, store.now() - 60))
        if not c.execute('INSERT OR IGNORE INTO once VALUES(?,NULL,?)', (k, store.now())).rowcount:
            for _ in range(20):
                r = c.execute('SELECT body FROM once WHERE k=?', (k,)).fetchone()
                if not r: break
                if r['body']: return json.loads(r['body'])
                time.sleep(.25)
            raise Stop(503, 'fail')
        try: d = do(q)
        except BaseException: c.execute('DELETE FROM once WHERE k=?', (k,)); raise
        c.execute('UPDATE once SET body=? WHERE k=?', (json.dumps(d, ensure_ascii=False), k)); return d
    return run


def view(r, site):
    """What a visitor may see of their own request."""
    return dict(ref=r['ref'], slot=r['slot'], mode=r['mode'], status=r['status'], reply=r['reply'], key=r['token'], meet=r['meet'] if r['status'] == 'confirmed' else '')


def book(q):
    f = q.json(); c = q.c; site = store.published(c); b = store.get(c, 'booking')
    if f.get('website'): return dict(ref='YA-000000-000', slot=str(f.get('slot'))[:16], mode='chamber', status='new', reply='', key='')  # a robot filled the hidden box
    if not b['on']: raise Stop(409, 'closed')
    v, e = booking.clean(f, site)
    if v['mode'] not in b['modes']: e['form'] = 'mode'
    if not booking.is_open(c, v['slot']): e['slot'] = 'slot'
    if e: raise Stop(422, 'fields', fields=e)
    if c.execute(f"SELECT COUNT(*) FROM requests WHERE (phone=? OR email=?) AND status IN {booking.HOLD}", (v['phone'], v['email'])).fetchone()[0] >= 3: raise Stop(429, 'many')
    if store.limited(c, 'book:' + q.key(), 6, 3600) or store.limited(c, 'book:all', 60, 3600): raise Stop(429, 'many')
    r = booking.create(c, v)
    if not r: raise Stop(422, 'fields', fields={'slot': 'slot'})
    mail.visitor(c, 'received', r, site, q.base()); mail.office(c, r, 'New meeting request', q.base()); chat.alert(c, r, 'New meeting request'); visits.add(c, 'request')
    return view(r, site)


def owned(q, f):
    c = q.c
    if store.limited(c, 'find:' + q.key(), 20, 900): raise Stop(429, 'many')
    r = c.execute('SELECT * FROM requests WHERE ref=?', (str(f.get('ref') or '').strip().upper(),)).fetchone()
    ok = r and (hmac.compare_digest(r['token'].encode(), str(f.get('key') or '').encode()) or (f.get('phone') and booking.phone(str(f['phone'])) == r['phone']))
    if not ok: raise Stop(404, 'nothing')
    return r


def act(q):
    f = q.json(); r = owned(q, f); c = q.c; site = store.published(c); a = f.get('act')
    if a == 'accept' and r['status'] == 'proposed' and r['slot'] > dt.datetime.now(store.IST).isoformat()[:16]:
        r = meet.attach(c, booking.update(c, r, 'confirmed', 'Visitor accepted the suggested time'), site); chat.alert(c, r, 'The client accepted the new time'); mail.visitor(c, 'confirmed', r, site, q.base()); mail.office(c, r, 'Suggested time accepted', q.base())
    elif a == 'cancel' and r['status'] in booking.HOLD:
        r = booking.update(c, r, 'cancelled', 'Visitor cancelled', reply=''); meet.drop(c, r); chat.alert(c, r, 'The client cancelled'); mail.office(c, r, 'Visitor cancelled', q.base())
    else: raise Stop(409, 'late')
    return view(r, site)


def message(q):
    f = q.json(); s = lambda k, n: re.sub(r'[\x00-\x08\x0b-\x1f]', '', str(f.get(k) or '')).strip()[:n]
    if f.get('website'): return dict(ok=True)
    v = dict(name=s('name', 80), reach=s('reach', 120), body=s('body', 2000)); e = {}
    if len(v['name']) < 2: e['name'] = 'name'
    if not (booking.EMAIL.match(v['reach']) or booking.phone(v['reach'])): e['reach'] = 'reach'
    if len(v['body']) < 5: e['body'] = 'body'
    if e: raise Stop(422, 'fields', fields=e)
    if store.limited(q.c, 'msg:' + q.key(), 5, 3600) or store.limited(q.c, 'msg:all', 60, 3600): raise Stop(429, 'many')
    q.c.execute('INSERT INTO messages(name,reach,body,lang,at) VALUES(?,?,?,?,?)', (v['name'], v['reach'], v['body'], 'hi' if f.get('lang') == 'hi' else 'en', store.now()))
    chat.alert(q.c, line='New message', who=f"{v['name']}, {v['reach']}"); visits.add(q.c, 'message'); m = store.get(q.c, 'mail')
    if m['office']: mail.queue(q.c, m['office'], 'New message from the website', f"{v['name']}\n{v['reach']}\n\n{v['body']}\n")
    return dict(ok=True)


def case_status(q):
    """A client asks for the next date of their own case. A wrong number and a wrong mobile get the same answer."""
    f = q.json(); c = q.c
    if f.get('website'): raise Stop(404, 'nocase')
    if store.limited(c, 'case:' + q.key(), 10, 900) or store.limited(c, 'case:all', 300, 3600): raise Stop(429, 'many')
    ph = booking.phone(str(f.get('phone') or ''))
    if ph and store.limited(c, 'case:' + hashlib.sha256((store.get(c, 'secret') + ph).encode()).hexdigest()[:16], 20, 3600): raise Stop(429, 'many')
    R = diary.lookup(c, str(f.get('no') or '')[:80], ph) if diary.status_on(c) else []
    if not R: raise Stop(404, 'nocase')
    return dict(cases=R)


def visit(q):
    """Sent by each page a visitor opens. People who are signed in to the panel are not counted."""
    f = q.json(); c = q.c; s = lambda k, n: str(f.get(k) or '')[:n]
    if not q.user() and not store.limited(c, 'visit:' + q.key(), 240, 3600): visits.count(c, q.ip, q.env.get('HTTP_USER_AGENT', '')[:300], s('path', 120), s('ref', 300), s('from', 20), re.sub(r':\d+$', '', q.host).lower(), store.published(c))
    return dict(ok=True)


def react(q):
    """Like, take a like back, or count a share. Each device counts once for an article; it is known only by a number it made up itself."""
    f = q.json(); c = q.c; a, k, key = str(f.get('article') or ''), f.get('kind'), f.get('key'); D = store.published(c)
    if k not in ('like', 'share') or not D['react'][k] or not isinstance(key, str) or not re.fullmatch(r'[a-f0-9]{24}', key): raise Stop(422, 'fields')
    if not any(x['id'] == a and x['show'] for x in D['articles']) or 'articles' not in pages.Page(D, 'en', content.config(c)).layout: raise Stop(404, 'nothing')
    if store.limited(c, 'react:' + q.key(), 40, 3600): raise Stop(429, 'many')
    who = hashlib.sha256(key.encode()).hexdigest()[:32]
    if f.get('on') is False and k == 'like': c.execute('DELETE FROM reactions WHERE article=? AND kind=? AND who=?', (a, k, who))
    else: c.execute('INSERT OR IGNORE INTO reactions VALUES(?,?,?,?)', (a, k, who, store.now()))
    return {x: content.reactions(c).get(a, {}).get(x, 0) for x in ('like', 'share')}


def signup(q):
    f = q.json(); c = q.c; email = str(f.get('email') or '').strip()[:120]
    if f.get('website'): return dict(ok=True)
    if not store.get(c, 'news')['on']: raise Stop(409, 'late')
    if not booking.EMAIL.match(email): raise Stop(422, 'fields', fields={'email': 'email'})
    if store.limited(c, 'news:' + q.key(), 5, 3600) or store.limited(c, 'news:all', 100, 3600): raise Stop(429, 'many')
    news.join(c, email, 'hi' if f.get('lang') == 'hi' else 'en', store.published(c), q.base()); return dict(ok=True)


def updates(q):
    """The page behind the link in newsletter emails: confirm, or stop."""
    f = q.json(); c = q.c
    if store.limited(c, 'news-key:' + q.key(), 30, 900): raise Stop(429, 'many')
    r = c.execute('SELECT * FROM subscribers WHERE token=?', (str(f.get('key') or ''),)).fetchone(); a = f.get('act')
    if not r: return dict(status='gone')
    if a == 'confirm' and r['status'] != 'on': c.execute("UPDATE subscribers SET status='on' WHERE id=?", (r['id'],)); visits.add(c, 'signup'); return dict(status='on')
    if a == 'stop': c.execute('DELETE FROM subscribers WHERE id=?', (r['id'],)); return dict(status='gone')
    return dict(status=r['status'])


# ---------- admin ----------
KEEP = {True: auth.DAYS * 86400, False: None}


def cookie(q, token, age=auth.DAYS * 86400):  # age None: the browser forgets it when it closes
    q.head.append(('Set-Cookie', f"ya_session={token}; Path=/; HttpOnly; SameSite=Strict{'' if age is None else f'; Max-Age={age}'}{'; Secure' if q.secure else ''}"))


def team(f):
    """Runs a change of the team or the diary and puts what went wrong into words for the panel."""
    try: return f()
    except (staff.Bad, diary.Bad, sheet.Bad, ecourts.No) as e: raise Stop(422, str(e))
    except PermissionError: raise Stop(403, 'Your sign-in does not include this. Ask the main advocate.')
    except (TypeError, ValueError, KeyError, OverflowError): raise Stop(400, 'The request could not be read.')


TRIAL = 'This is a free trial address that erases everything when it restarts. Use the diary with real cases on the office computer, or on paid hosting.'
def trial(): return RENDER and not os.path.ismount(store.DATA)


def cases(q, u, p):
    c = q.c; M = q.method
    if p == 'diary': return diary.everything(c, u) | dict(trial=TRIAL if trial() else '')
    if p == 'diary/case' and M == 'POST':
        if not staff.can(u, 'cases'): raise PermissionError
        f = q.json(); v = diary.clean(f); v['next'] = diary.iso(f.get('next'))
        if not (v['cnr'] or v['number']): raise diary.Bad('Enter the case number or the CNR.')
        i = diary.create(c, u, v)
        if i is None: raise diary.Bad('This case is already in the diary.')
        return dict(id=i)
    m = re.fullmatch(r'diary/case/(\d+)', p)
    if m: return diary.change(c, u, int(m[1]), q.json()) if M == 'POST' else diary.whole(c, u, int(m[1]))
    if M != 'POST': raise Stop(404, 'Not found.')
    if p in ('diary/import', 'diary/save', 'diary/cnr') and trial(): raise diary.Bad(TRIAL)
    if p == 'diary/import': return dict(sheets=diary.preview(c, sheet.cases(q.body(UPLOAD))))
    if p == 'diary/found': return dict(sheets=[dict(name='Found under your names', check=False, rows=[{**x, 'have': x['cnr'] in diary.known(c)[0]} for x in (store.get(c, 'court_new') or {}).get('rows') or []])])
    if p == 'diary/save': return diary.save_rows(c, u, q.json().get('rows'))
    if p == 'diary/cnr': return diary.by_cnr(c, u, q.json())
    m = re.fullmatch(r'diary/listing/(\d+)', p)
    if m: return diary.listing(c, u, int(m[1]), q.json())
    raise Stop(404, 'Not found.')


def forgot(q, p):
    """A forgotten password: a code goes to the email address of the person. The answers never tell whether a sign-in ID exists."""
    c = q.c; f = q.json(); sid = str(f.get('email') or '').strip()[:120]; k = hashlib.sha256(sid.lower().encode()).hexdigest()[:16]; wait = Stop(429, 'Too many tries. Wait 15 minutes.')
    if not mail.ready(store.get(c, 'mail')): raise Stop(409, 'This website cannot send email yet. Ask a main advocate for a new password.')
    r = c.execute('SELECT * FROM users WHERE email=? AND off=0', (sid,)).fetchone(); to = r and (r['reach_mail'] or (r['email'] if '@' in r['email'] else '')); name = store.published(c)['site']['name'][0]
    if p == 'forgot':
        if store.limited(c, 'forgot:' + q.key(), 6, 900) or store.limited(c, 'forgot:' + k, 3, 900) or store.limited(c, 'forgot-day:' + k, 10, 86400): raise wait
        if to: mail.secret(to, f'Your code for {name}', f"Dear {r['name']},\n\nYour code to choose a new password is:\n\n{auth.reset_code(c, r['id'])}\n\nIt works once, for 10 minutes. Nobody from the office will ask you for it.\nIf you did not ask for this, do nothing. Your password stays as it is.\n")
        return dict(ok=True)
    if store.limited(c, 'reset:' + q.key(), 15, 900): raise wait
    w = auth.weak(str(f.get('password') or ''))
    if w: raise Stop(422, w)
    if not r or not auth.reset(c, r['id'], re.sub(r'\D', '', str(f.get('code') or ''))[:12], str(f['password'])): raise Stop(403, 'The code is not right, or it has expired. Look at the newest email, or ask for a new code.')
    mail.queue(c, to, f'Your password for {name} was changed', f"Dear {r['name']},\n\nYour password was changed with a code from your email, and all devices were signed out.\nIf this was not you, tell a main advocate at once.\n") if to else None
    keep = f.get('keep') is not False; cookie(q, auth.start(c, r['id'], keep), KEEP[keep]); return dict(ok=True)


def set_court(q):
    """The key, the limits and the automatic work. The key itself never leaves the server again."""
    c = q.c; C = store.get(c, 'court'); u = q.user(); said = ''
    if q.method == 'PUT':
        f = q.json(); k = line(f, 'key', 200)
        if k and trial(): raise Stop(422, TRIAL)
        if k and not re.fullmatch(r'[\x21-\x7e]{16,200}', k): raise Stop(422, 'This does not look like a key. Copy it again, without spaces.')
        try: n = {x: round(float(f[x]), 2) for x in ('month', 'day')}; P = {x: round(float((f.get('prices') or C['prices'])[x]), 2) for x in C['prices']}
        except (TypeError, ValueError, KeyError): raise Stop(422, 'Enter the limits and prices as numbers.')
        if not (0 <= n['day'] <= 100000 and 0 <= n['month'] <= 100000) or not all(0.01 <= v <= 1000 for v in P.values()): raise Stop(422, 'One of the numbers is outside the allowed range.')
        N = [re.sub(r'\s+', ' ', str(x)).strip()[:80] for x in f.get('names') or [] if str(x).strip()][:6]; at = str(f.get('at') or ''); st = line(f, 'state', 2).upper()
        if any(len(x) < 4 for x in N): raise Stop(422, 'Write each name in full, as it stands in the court lists.')
        if not HM.match(at) or not '12:00' <= at <= '21:00': raise Stop(422, 'Choose a time between 12 noon and 9 pm.')
        if not re.fullmatch('[A-Z]{2}', st): raise Stop(422, 'The state is two letters, such as RJ for Rajasthan.')
        C.update(month=n['month'], day=n['day'], prices=P, names=N, at=at, state=st, **{x: bool(f.get(x)) for x in ('alert', 'search', 'weekly', 'page')}, key=k or C['key']); store.put(c, 'court', C)
    if q.method == 'POST':
        a = q.json().get('act')
        if a == 'forget': C.update(key='', search=False, weekly=False); store.put(c, 'court', C)
        elif a in ('test', 'look', 'update') and not C['key']: raise Stop(422, 'Save the key first.')
        elif a == 'test': d = team(lambda: ecourts.test(c)); said = 'The key works. ' + (f'The newest hearing list is for {diary.nice(d[0])}.' if d else 'There is no hearing list for this state yet.')
        elif a == 'update': r = team(lambda: diary.update_all(c, u['name'])); said = f"{r['updated']} {'case' if r['updated'] == 1 else 'cases'} updated. {r['fresh']} pending under your names {'is' if r['fresh'] == 1 else 'are'} not in the diary yet."
        elif a == 'look':
            if not C['names']: raise Stop(422, 'Enter the names of the advocates first.')
            day = (store.today() + dt.timedelta(1)).isoformat(); done, why = team(lambda: diary.look(c, day, u['name']))
            n = c.execute('SELECT COUNT(*) FROM listings WHERE day=?', (day,)).fetchone()[0]; said = why + ' It cost nothing.' if why else f"{n} {'entry' if n == 1 else 'entries'} found for {diary.nice(day)}. See the diary."
        elif a == 'send':
            day = (store.today() + dt.timedelta(1)).isoformat(); n = diary.tell(c, day, bool(c.execute('SELECT 1 FROM listings WHERE day=?', (day,)).fetchone()), q.base()); said = f"The list for tomorrow was prepared for {n} {'person' if n == 1 else 'people'}." if n else 'Nobody has asked for the list yet. Tick “Send the evening list” for a person under Setup, Team.'
    W = store.get(c, 'chat'); run = c.execute("SELECT * FROM runs WHERE kind='evening' ORDER BY day DESC LIMIT 1").fetchone()
    return dict(court={**C, 'key': ''}, saved=bool(C['key']), said=said, used=ecourts.used(c), last=store.get(c, 'court_last'), trial=TRIAL if trial() else '', mail=mail.ready(store.get(c, 'mail')), chat=chat.linked(W), run={**dict(run), 'data': json.loads(run['data'])} if run else None, what=ecourts.WHAT,
                readers=[r['name'] for r in c.execute('SELECT name FROM users WHERE alerts=1 AND off=0')], phones=c.execute("SELECT COUNT(*) FROM cases WHERE phone<>'' AND share=1 AND archived=0").fetchone()[0], spend=[dict(r) for r in c.execute('SELECT kind,item,paise,state,by_user,at FROM spend ORDER BY id DESC LIMIT 300')])


def full(r, site=None, base=''):
    d = dict(r); d['history'] = json.loads(d['history'])
    if site: d['wa'] = chat.client(r, site, base)
    d.pop('token'); d.pop('event'); return d


def decide(c, u, base, ref, f):
    """One answer from the office, given in the panel or on WhatsApp."""
    r = c.execute('SELECT * FROM requests WHERE ref=?', (ref,)).fetchone()
    if not r: raise Stop(404, 'This request no longer exists.')
    a, site = f.get('act'), store.published(c); reply = str(f.get('reply') or '').strip()[:1000]; sent = None
    if a == 'note': c.execute('UPDATE requests SET office_note=? WHERE id=?', (str(f.get('note') or '')[:4000], r['id'])); return dict(request=full(c.execute('SELECT * FROM requests WHERE id=?', (r['id'],)).fetchone()))
    if a == 'delete':
        meet.drop(c, r); c.execute('DELETE FROM emails WHERE ref=?', (ref,)); c.execute('DELETE FROM requests WHERE id=?', (r['id'],)); return dict(ok=True)
    can = {'confirm': ('new', 'proposed'), 'propose': ('new', 'confirmed', 'proposed'), 'decline': ('new', 'proposed'), 'cancel': ('confirmed',), 'complete': ('confirmed',)}
    if a not in can or r['status'] not in can[a]: raise Stop(409, 'The status has changed since you opened this. The page now shows the latest.')
    if a == 'confirm': n = booking.update(c, r, 'confirmed', f"{u['name']} confirmed", reply=reply); kind = 'confirmed'
    elif a == 'propose':
        s = str(f.get('slot') or '')
        if s == r['slot'] or not booking.is_open(c, s, r['id']): raise Stop(422, 'That time is not open. Choose another one.')
        n = booking.update(c, r, 'proposed', f"{u['name']} suggested {booking.slot_text(s, 'en')}", slot=s, reply=reply); kind = 'proposed'
    elif a == 'decline': n = booking.update(c, r, 'declined', f"{u['name']} declined", reply=reply); kind = 'declined'
    elif a == 'cancel': n = booking.update(c, r, 'cancelled', f"{u['name']} cancelled", reply=reply); kind = 'cancelled'
    else: n = booking.update(c, r, 'completed', f"{u['name']} marked it completed"); kind = None
    if not n: raise Stop(409, 'Another request has just taken that time.')
    if a == 'confirm': n = meet.attach(c, n, site)
    elif a in ('propose', 'cancel'): meet.drop(c, n)
    if kind: sent = mail.visitor(c, kind, n, site, base)
    n = c.execute('SELECT * FROM requests WHERE id=?', (n['id'],)).fetchone(); return dict(request=full(n, site, base), mail=sent)


HM = re.compile(r'([01]\d|2[0-3]):[0-5]\d$')
def set_booking(f):
    b = dict(on=bool(f['on']), length=int(f['length']), gap=int(f['gap']), notice=int(f['notice']), ahead=int(f['ahead']), modes=[m for m in ('chamber', 'video', 'phone') if m in f['modes']], week={}, closed=[])
    if not (10 <= b['length'] <= 240 and 0 <= b['gap'] <= 240 and 0 <= b['notice'] <= 720 and 1 <= b['ahead'] <= 180): raise Stop(422, 'One of the numbers is outside the allowed range.')
    if b['on'] and not b['modes']: raise Stop(422, 'Choose at least one way to meet, or switch online requests off.')
    for d in '1234567':
        w = sorted([str(a), str(z)] for a, z in f['week'].get(d, []))
        for i, (a, z) in enumerate(w):
            if not HM.match(a) or not HM.match(z) or a >= z: raise Stop(422, 'Each period needs a start time before its end time.')
            if i and a < w[i - 1][1]: raise Stop(422, 'Two periods on the same day overlap.')
        b['week'][d] = w
    if len(f['closed']) > 1500: raise Stop(422, 'That is too many closed days.')
    b['closed'] = [dict(date=k, reason=v) for k, v in {dt.date.fromisoformat(x['date']).isoformat(): str(x.get('reason') or '')[:80] for x in f['closed']}.items()]
    b['closed'].sort(key=lambda x: x['date']); return b


def admin(q, p):
    c = q.c; M = q.method
    if M != 'GET': q.same(); (q.env.get('HTTP_X_YA') == '1') or (_ for _ in ()).throw(Stop(403, 'This request was refused.'))
    first = not c.execute('SELECT 1 FROM users').fetchone()
    if p == 'state':
        u = q.user(); return dict(setup=first, code=first and not q.local, user=dict(u) if u else None, reset=mail.ready(store.get(c, 'mail')))
    if p == 'setup' and M == 'POST':
        f = q.json()
        if not first: raise Stop(409, 'The first sign-in already exists.')
        if store.limited(c, 'login:' + q.key(), 10, 900): raise Stop(429, 'Too many tries. Wait 15 minutes.')
        if not q.local and not hmac.compare_digest(str(f.get('code') or '').strip().encode(), auth.setup_code().encode()): raise Stop(403, 'The setup code is not right. It is in the file data/setup-code.txt on the server.')
        keep = f.get('keep') is not False; cookie(q, auth.start(c, team(lambda: staff.add(c, f, True)), keep), KEEP[keep]); return dict(ok=True)
    if p == 'login' and M == 'POST':
        f = q.json(); email = str(f.get('email') or '')[:120]
        if store.limited(c, 'login:' + q.key(), 10, 900) or store.limited(c, 'login:' + hashlib.sha256(email.lower().encode()).hexdigest()[:16], 20, 900): raise Stop(429, 'Too many tries. Wait 15 minutes.')
        keep = f.get('keep') is not False; t = auth.sign_in(c, email, str(f.get('password') or '')[:200], keep)
        if not t: raise Stop(403, 'The sign-in ID or password is not right.')
        cookie(q, t, KEEP[keep]); return dict(ok=True)
    if p in ('forgot', 'reset') and M == 'POST': return forgot(q, p)
    u = q.user()
    if not u: raise Stop(401, 'Please sign in.')
    if p == 'logout': c.execute('DELETE FROM sessions WHERE token=?', (auth.sha(q.cookies['ya_session'].value),)); cookie(q, '', 0); return dict(ok=True)
    if u['fresh'] and p != 'password': raise Stop(403, 'Choose your own password first.', fresh=True)
    if not staff.allowed(u, p, M): raise Stop(403, 'Your sign-in does not include this. Ask the main advocate.')
    if p == 'password':
        f = q.json(); row = c.execute('SELECT * FROM users WHERE id=?', (u['id'],)).fetchone()
        if store.limited(c, 'login:' + q.key(), 10, 900): raise Stop(429, 'Too many tries. Wait 15 minutes.')
        if not auth.check(str(f.get('old') or ''), row['pass']): raise Stop(422, 'Your current password is not right.')
        w = auth.weak(str(f.get('password') or ''))
        if w: raise Stop(422, w)
        if f['password'] == str(f.get('old')): raise Stop(422, 'Choose a password that is different from the old one.')
        keep = c.execute('SELECT expires FROM sessions WHERE token=?', (auth.sha(q.cookies['ya_session'].value),)).fetchone()['expires'] > store.now() + auth.VISIT
        c.execute('UPDATE users SET pass=?,fresh=0 WHERE id=?', (auth.make(f['password']), u['id'])); c.execute('DELETE FROM sessions WHERE user_id=?', (u['id'],)); cookie(q, auth.start(c, u['id'], keep), KEEP[keep]); return dict(ok=True)
    if p == 'users':
        if M == 'POST': team(lambda: staff.add(c, q.json()))
        return dict(users=[staff.show(r) for r in c.execute('SELECT * FROM users ORDER BY id')], roles=staff.ROLES, mail=mail.ready(store.get(c, 'mail')), chat=chat.linked(store.get(c, 'chat')))
    m = re.fullmatch(r'users/(\d+)', p)
    if m and M == 'POST': team(lambda: staff.change(c, u, int(m[1]), q.json())); return dict(ok=True)
    if p == 'diary' or p.startswith('diary/'): return team(lambda: cases(q, u, p))
    if p == 'requests': site = store.published(c); return dict(requests=[full(r, site, q.base()) for r in c.execute('SELECT * FROM requests ORDER BY at DESC, id DESC LIMIT 1000')], mail=mail.ready(store.get(c, 'mail')), meet=bool(store.get(c, 'google')['refresh'] or store.get(c, 'google')['link']), length=store.get(c, 'booking')['length'], address=site['contact']['address'][0], retention=store.get(c, 'site')['retention'], today=store.today().isoformat())
    m = re.fullmatch(r'requests/([A-Z0-9-]+)', p)
    if m and M == 'POST': return decide(c, u, q.base(), m[1], q.json())
    m = re.fullmatch(r'requests/([A-Z0-9-]+)\.ics', p)
    if m:
        r = c.execute('SELECT * FROM requests WHERE ref=?', (m[1],)).fetchone()
        if not r: raise Stop(404, 'This request no longer exists.')
        return File(booking.ics(r, store.get(c, 'booking')['length'], store.published(c)).encode(), 'text/calendar; charset=utf-8', m[1] + '.ics')
    if p == 'slots':
        r = c.execute('SELECT id FROM requests WHERE ref=?', (q.q.get('ref', ''),)).fetchone(); return dict(days=booking.open_slots(c, r['id'] if r else None))
    if p == 'messages': return dict(messages=[dict(r) for r in c.execute('SELECT * FROM messages ORDER BY id DESC LIMIT 500')])
    m = re.fullmatch(r'messages/(\d+)', p)
    if m and M == 'POST':
        a = q.json().get('act')
        if a == 'delete': c.execute('DELETE FROM messages WHERE id=?', (m[1],))
        else: c.execute('UPDATE messages SET done=? WHERE id=?', (1 if a == 'done' else 0, m[1]))
        return dict(ok=True)
    if p == 'content':
        if M == 'PUT':
            f = q.json()
            try: d = content.clean(f.get('content')); todo, check = hindi.look(c, d); content.try_all(d, content.config(c))
            except content.Bad as e: raise Stop(422, str(e))
            rev = store.save_draft(c, d, int(f.get('rev') or 0), u['name'])
            if rev is None: raise Stop(409, 'Someone else has changed the content since you opened it. Reload the page to see their version.')
            return dict(rev=rev, todo=todo, check=check, needs=content.needs(c, d, q.secure))
        d, rev, has = store.draft(c); todo, check = hindi.look(c, d); v = c.execute('SELECT id,by_user,at FROM versions ORDER BY id DESC LIMIT 1').fetchone()
        return dict(content=d, rev=rev, todo=todo, check=check, needs=content.needs(c, d, q.secure), draft=has, reactions=content.reactions(c), icons=pages.ICON, ui=pages.UI, groups=pages.WORDS, words={k: pages.UI[k] for k in ['home', 'request', *content.SECTIONS] if k in pages.UI}, last=dict(v), compliance=store.get(c, 'compliance'))
    if p == 'publish' and M == 'POST':
        old = {a['id'] for a in store.published(c)['articles'] if a['show']}; ok = store.publish(c, u['name']); D = store.published(c); new = [a for a in D['articles'] if a['show'] and a['id'] not in old]; N = store.get(c, 'news'); sent = 0
        if N['on'] and N['auto'] and can_send(q) == '':
            for a in new: sent += news.send(c, a, D, q.base(), u['name']) or 0
            new = []
        return dict(published=ok, rev=store.draft(c)[1], sent=sent, fresh=[dict(id=a['id'], title=a['title'][0]) for a in new] if N['on'] and can_send(q) == '' else [], readers=readers(c))
    if p == 'hindi' and M == 'POST':
        f = q.json(); L, G = f.get('texts'), f.get('got')
        if not isinstance(L, list) or not all(isinstance(x, str) and len(x) <= 40000 for x in L) or G is not None and not (isinstance(G, dict) and all(isinstance(v, str) and len(v) <= 4000 for v in G.values())): raise Stop(400, 'The texts could not be read.')
        if not store.get(c, 'translate')['on']: return dict(done={}, why='off', need=[])
        done, why, need = hindi.many(c, L[:200], got=G); return dict(done=done, why=why, need=need)
    if p == 'hindi/keep' and M == 'POST': f = q.json(); hindi.keep(c, str(f.get('en') or ''), str(f.get('hi') or '')); return dict(ok=True)
    if p == 'discard' and M == 'POST': c.execute('DELETE FROM draft'); return dict(ok=True)
    if p == 'versions': return dict(versions=[dict(r) for r in c.execute('SELECT id,by_user,at FROM versions ORDER BY id DESC')])
    m = re.fullmatch(r'versions/(\d+)/restore', p)
    if m and M == 'POST':
        r = c.execute('SELECT body FROM versions WHERE id=?', (m[1],)).fetchone()
        if not r: raise Stop(404, 'That version no longer exists.')
        _, rev, _ = store.draft(c); store.save_draft(c, json.loads(r['body']), rev, u['name']); return dict(ok=True)
    if p == 'booking':
        if M == 'PUT':
            try: store.put(c, 'booking', set_booking(q.json()))
            except (KeyError, TypeError, ValueError): raise Stop(422, 'Please check the times and dates.')
        return dict(booking=store.get(c, 'booking'), today=store.today().isoformat(), busy={r['d']: r['n'] for r in c.execute(f"SELECT substr(slot,1,10) d, COUNT(*) n FROM requests WHERE status IN {booking.HOLD} GROUP BY d")})
    if p == 'home':
        n = lambda s, *a: c.execute('SELECT COUNT(*) FROM ' + s, a).fetchone()[0]; t = store.today().isoformat(); D = store.published(c); v = visits.insights(c, '', D); L = content.checks(c, D, q.secure)
        out = dict(requests=n("requests WHERE status='new'"), waiting=n("requests WHERE status='proposed'"), messages=n('messages WHERE done=0'), today=n("requests WHERE status='confirmed' AND slot LIKE ?", t + '%'), coming=n("requests WHERE status='confirmed' AND slot>=?", t), readers=readers(c), visitors=v['total'].get('visitor', 0),
                    live=store.get(c, 'site')['live'], draft=store.draft(c)[2], left=[x for x in L if not x['done']], steps=len(L), needs=content.needs(c, store.draft(c)[0], q.secure), mail=mail.ready(store.get(c, 'mail')), google=bool(store.get(c, 'google')['refresh'] or store.get(c, 'google')['link']), chat=chat.ready(store.get(c, 'chat')), trouble=chat.trouble(c), temporary=trial())
        if staff.can(u, 'diary'): out['diary'] = diary.short(c, u)
        if staff.main(u): return out
        keep = {'live', 'temporary', 'diary'} | ({'requests', 'waiting', 'messages', 'today', 'coming', 'google', 'mail'} if staff.can(u, 'meetings') else set()) | ({'readers'} if staff.can(u, 'news') else set()) | ({'visitors'} if staff.can(u, 'visitors') else set()) | ({'draft', 'needs'} if staff.can(u, 'website') else set())
        out = {k: v for k, v in out.items() if k in keep}
        if 'needs' in out: out['needs'] = [x for x in out['needs'] if x['to'].startswith('content')]
        return out
    if p == 'insights': return visits.insights(c, q.q.get('at', ''), store.published(c)) | dict(address=store.get(c, 'site')['address'], live=store.get(c, 'site')['live'])
    if p == 'news': return newsletter(q)
    if p == 'news/send' and M == 'POST':
        D = store.published(c); a = next((a for a in D['articles'] if a['id'] == q.json().get('id') and a['show']), None); why = can_send(q)
        if why: raise Stop(422, why)
        if not a: raise Stop(404, 'Publish the article first.')
        n = news.send(c, a, D, q.base(), u['name'])
        if n is None: raise Stop(409, 'This article was already sent.')
        return dict(sent=n)
    if p == 'news.csv': return File(('\ufeffEmail,Language,Status,Since\r\n' + ''.join(f"{re.sub(r'^([=+@-])', chr(39) + chr(92) + '1', r['email'])},{r['lang']},{'subscribed' if r['status'] == 'on' else 'not confirmed'},{dt.datetime.fromtimestamp(r['at'], store.IST):%Y-%m-%d}\r\n" for r in c.execute('SELECT * FROM subscribers ORDER BY id'))).encode(), 'text/csv; charset=utf-8', 'newsletter.csv')
    m = re.fullmatch(r'news/(\d+)/delete', p)
    if m and M == 'POST': c.execute('DELETE FROM subscribers WHERE id=?', (m[1],)); return dict(ok=True)
    if p in LINKED: return LINKED[p](q)
    if p == 'mail':
        m = store.get(c, 'mail')
        if M == 'PUT':
            f = q.json(); n = {k: re.sub(r'[\r\n]', '', str(f.get(k) or '')).strip()[:200] for k in ('host', 'user', 'sender', 'office')}
            try: n['port'] = int(f.get('port') or 587)
            except ValueError: raise Stop(422, 'The port is a number, usually 587 or 465.')
            for k in ('sender', 'office'):
                if n[k] and not booking.EMAIL.match(n[k]): raise Stop(422, 'Enter full email addresses, such as name@example.com.')
            n['password'] = str(f['password']) if f.get('password') else ('' if n['host'] != m['host'] or n['user'] != m['user'] else m['password']); store.put(c, 'mail', n); m = n
        return dict(mail={**m, 'password': ''}, saved=bool(m['password']), ready=mail.ready(m), emails=[dict(r) for r in c.execute("SELECT id,to_addr,subject,body,ref,status,error,at FROM emails WHERE ref NOT LIKE 'post:%' OR status='failed' ORDER BY id DESC LIMIT 200")])
    if p == 'mail/test' and M == 'POST':
        m = store.get(c, 'mail'); to = u['reach_mail'] or u['email']
        if not mail.ready(m): raise Stop(422, 'Save the mail server and sender address first.')
        if '@' not in to: raise Stop(422, 'Add your email address first, under Setup, Team.')
        try: mail.deliver(m, to, 'Test from the Yogi Associates website', 'Email is working.')
        except Exception as e: raise Stop(422, f'The email could not be sent. The mail server said: {e}')
        return dict(to=to)
    m = re.fullmatch(r'mail/(\d+)/send', p)
    if m and M == 'POST':
        if not mail.ready(store.get(c, 'mail')): raise Stop(422, 'Set up email first.')
        mail.send(int(m[1])); r = c.execute('SELECT status,error FROM emails WHERE id=?', (m[1],)).fetchone(); return dict(r) if r else {}
    if p == 'launch':
        S, ok = store.get(c, 'site'), store.get(c, 'compliance')
        if M == 'PUT':
            f = q.json(); a = f.get('act')
            if a == 'confirm' and f.get('section') in store.RESTRICTED:
                if f.get('on'): ok[f['section']] = dict(by=u['name'], at=store.now())
                else: ok.pop(f['section'], None)
                store.put(c, 'compliance', ok)
            elif a == 'settings':
                w = str(f.get('address') or '').strip().rstrip('/')
                if w and not re.fullmatch(r'https?://[a-zA-Z0-9.-]+(:\d+)?', w): raise Stop(422, 'Enter the address like this: https://www.example.in')
                try: S['retention'] = max(1, min(120, int(f.get('retention') or 12)))
                except ValueError: raise Stop(422, 'Enter the number of months.')
                S.update(address=w, privacy_reviewed=bool(f.get('privacy_reviewed'))); store.put(c, 'site', S)
            elif a == 'live':
                if f.get('on'):
                    left = [x['text'] for x in content.checks(c, store.published(c), q.secure) if x['must'] and not x['done']]
                    if left: raise Stop(422, 'Finish the required items first: ' + '; '.join(left) + '.')
                S['live'] = bool(f.get('on')); store.put(c, 'site', S)
        return dict(site=S, compliance=ok, checks=content.checks(c, store.published(c), q.secure), draft=store.draft(c)[2])
    if p == 'upload' and M == 'POST':
        b = q.body(UPLOAD); ext = 'jpg' if b[:3] == b'\xff\xd8\xff' else 'png' if b[:8] == b'\x89PNG\r\n\x1a\n' else 'webp' if b[:4] == b'RIFF' and b[8:12] == b'WEBP' else None
        if not ext: raise Stop(422, 'Choose a JPG, PNG or WebP picture.')
        n = hashlib.sha256(b).hexdigest()[:24] + '.' + ext; path = os.path.join(store.UPLOADS, n)
        if not os.path.exists(path): open(path + '.part', 'wb').write(b); os.replace(path + '.part', path)
        return dict(src='/uploads/' + n)
    if p == 'import' and M == 'POST': return bring(c, q.body(IMPORT), u['name'])
    if p == 'backup':
        return File(backup.pack(c), 'application/zip', f'website-backup-{store.today().isoformat()}.zip')
    if p == 'copies':  # the daily copies; only the main advocate gets here
        if M == 'PUT':
            f = q.json(); S = store.get(c, 'backup')
            if 'on' in f: S['on'] = bool(f['on'])
            if 'folder' in f:
                if not q.local: raise Stop(422, 'The folder can only be changed on the computer where the website runs.')
                try: S['folder'] = backup.check(f['folder'])
                except backup.Bad as e: raise Stop(422, str(e))
            store.put(c, 'backup', S)
        elif M == 'POST': backup.save(c)
        return {**backup.state(c), 'local': q.local}
    raise Stop(404, 'Not found.')


readers = lambda c: c.execute("SELECT COUNT(*) FROM subscribers WHERE status='on'").fetchone()[0]


def can_send(q):
    """Why the newsletter cannot be sent now, or nothing."""
    if not mail.ready(store.get(q.c, 'mail')): return 'Connect email first, under Setup.'
    if not store.get(q.c, 'site')['live'] or not q.base(): return 'The website must be live first. See Go live under Setup.'
    return '' if readers(q.c) else 'Nobody has signed up yet.'


def newsletter(q):
    c = q.c; N = store.get(c, 'news')
    if q.method == 'PUT': f = q.json(); N = dict(on=bool(f.get('on')), auto=bool(f.get('auto'))); store.put(c, 'news', N)
    if q.method == 'POST':
        if not q.base() or not mail.ready(store.get(c, 'mail')): raise Stop(422, 'Connect email and enter the website address first, under Setup.')
        D = store.published(c); return dict(asked=sum(bool(news.ask(c, r, D, q.base())) for r in c.execute("SELECT * FROM subscribers WHERE status='waiting' AND asked IS NULL LIMIT 100").fetchall()))
    P = {r['id']: r['at'] for r in c.execute('SELECT * FROM posts')}; D = store.published(c)
    return dict(news=N, why=can_send(q), people=[dict(id=r['id'], email=r['email'], lang=r['lang'], on=r['status'] == 'on', asked=bool(r['asked']), at=r['at']) for r in c.execute('SELECT * FROM subscribers ORDER BY id DESC LIMIT 2000')], articles=[dict(id=a['id'], title=a['title'][0], date=a['date'], sent=P.get(a['id'])) for a in sorted(D['articles'], key=lambda a: a['date'], reverse=True) if a['show']])


line = lambda f, k, n=300: re.sub(r'[\x00-\x1f]', '', str(f.get(k) or '')).strip()[:n]


def set_hindi(q):
    c = q.c; S = store.get(c, 'translate'); test = ''
    if q.method == 'PUT':
        f = q.json(); by = f.get('by') if f.get('by') in hindi.SERVICES else 'free'; key = line(f, 'key') or (S['key'] if by == S['by'] else '')
        if by != 'free' and not key: raise Stop(422, 'Paste the key from your account first.')
        S = dict(on=bool(f.get('on')), by=by, key='' if by == 'free' else key, region=line(f, 'region', 40)); store.put(c, 'translate', S)
    if q.method == 'POST':
        try: test = hindi.translate(S, ['The office is open from Monday to Saturday.'])[0]
        except hindi.Full: raise Stop(422, 'The free limit for today is used up. Try again tomorrow, or add your own key.')
        except Exception: raise Stop(422, 'The translation service did not accept this. Check the key and the internet connection.')
    return dict(translate={**S, 'key': ''}, saved=bool(S['key']), left=content.untranslated(store.draft(c)[0]), test=test)


def set_google(q):
    c = q.c; G = store.get(c, 'google'); origin = q.base()
    if q.method == 'PUT':
        f = q.json(); l = line(f, 'link')
        if l and not re.fullmatch(r'https://[a-zA-Z0-9.-]+/[^\s"<>]*', l): raise Stop(422, 'Paste the whole link, such as https://meet.google.com/abc-defg-hij')
        i, x = line(f, 'client_id'), line(f, 'secret')
        if i != G['client_id']: G.update(secret='', refresh='')
        G.update(link=l, client_id=i, secret=x or G['secret'], all=bool(f.get('all'))); store.put(c, 'google', G)
    if q.method == 'POST':
        if q.json().get('act') == 'off': G.update(refresh='', error=''); store.put(c, 'google', G)
        else:
            if not origin: raise Stop(422, 'Enter the website address under Go live first.')
            if not G['client_id'] or not G['secret']: raise Stop(422, 'Save the client ID and secret first.')
            return dict(url=meet.start(c, origin))
    return dict(google={**{k: G[k] for k in ('link', 'client_id', 'all', 'error')}}, saved=bool(G['secret']), connected=bool(G['refresh']), callback=origin + '/admin/google' if origin else '')


def set_chat(q):
    c = q.c; W = store.get(c, 'chat'); note = ''; steps = None
    if not W['verify']: W['verify'] = secrets.token_urlsafe(16); store.put(c, 'chat', W)
    if q.method == 'PUT':
        f = q.json(); P = []
        for x in (f.get('people') or [])[:5]:
            n = chat.digits(line(x, 'number', 30))
            if not n: continue
            if not 10 <= len(n) <= 15: raise Stop(422, 'Check the WhatsApp numbers. Use 10 digits, or start with the country code.')
            P.append(dict(name=line(x, 'name', 60) or 'Office', number=n))
        if len({p['number'] for p in P}) < len(P): raise Stop(422, 'The same number is listed twice.')
        if line(f, 'token', 600): store.put(c, 'chat_until', 0)
        if re.sub(r'\D', '', line(f, 'phone_id', 40)) != W['phone_id']: store.put(c, 'chat_heard', 0); store.put(c, 'chat_ids', {})
        W.update(on=bool(f.get('on')), phone_id=re.sub(r'\D', '', line(f, 'phone_id', 40)), account=re.sub(r'\D', '', line(f, 'account', 40)), token=line(f, 'token', 600) or W['token'], secret=line(f, 'secret', 100) or W['secret'], people=P)
        if W['on'] and not (W['phone_id'] and W['token'] and W['secret'] and P): raise Stop(422, 'To switch alerts on, fill in the phone number ID, access token, app secret and at least one office number.')
        store.put(c, 'chat', W)
    if q.method == 'POST':
        f = q.json(); a = f.get('act')
        try:
            if a in ('connect', 'check'):
                if not (W['account'] and W['phone_id'] and W['token']): raise Stop(422, 'Save the phone number ID, the business account ID and the access token first.')
                if a == 'connect':
                    pin = line(f, 'pin', 20)
                    if pin and not re.fullmatch('[0-9]{6}', pin): raise Stop(422, 'The PIN needs exactly 6 digits.')
                    chat.connect(W, pin); note = 'The number is connected.' if pin else 'The account is linked to your Meta app.'
                steps = chat.check(c, W)
            elif a == 'templates':
                if not W['account']: raise Stop(422, 'Save the business account ID first.')
                for t in chat.TEMPLATES:
                    try: chat.call(W, W['account'] + '/message_templates', t)
                    except RuntimeError as e:
                        if 'already' not in str(e).lower(): raise
                note = 'Sent to Meta. Approval usually takes a few minutes.'
            else:
                if not chat.ready(W): raise Stop(422, 'Save the details and switch alerts on first.')
                for p in W['people']: chat.post(W, p['number'], 'template', dict(name='office_update', language=dict(code='en'), components=[dict(type='body', parameters=[dict(type='text', text=t) for t in ('Test alert', u) ]) for u in ('Website panel',)] + [dict(type='button', sub_type='quick_reply', index='0', parameters=[dict(type='payload', payload='messages')])]))
                note = 'Test sent. Look at WhatsApp on the office phones.'
        except RuntimeError as e: raise Stop(422, f'WhatsApp said: {e}')
        except OSError: raise Stop(422, 'WhatsApp could not be reached. Try again.')
    return dict(chat={**W, 'token': '', 'secret': ''}, saved=dict(token=bool(W['token']), secret=bool(W['secret'])), ready=chat.ready(W), webhook=q.base() + '/api/whatsapp' if q.base() else '', last=store.get(c, 'chat_last'), note=note, steps=steps, left=chat.key_left(c), https=q.base().startswith('https://'))


def set_search(q):
    c = q.c; F = store.get(c, 'search'); D = store.published(c)
    if q.method == 'PUT':
        f = q.json(); code = lambda k: (re.search(r'content=["\']([^"\']+)', line(f, k)) or [0, line(f, k)])[1]; P = [x.strip() for x in str(f.get('profiles') or '').split('\n') if x.strip()][:10]
        for k in ('google', 'bing'):
            if not re.fullmatch(r'[A-Za-z0-9_=.-]{0,120}', code(k)): raise Stop(422, 'Paste the whole tag, or only the code inside it.')
        if any(not pages.weburl(x) for x in P): raise Stop(422, 'Each profile needs a full address that starts with https://')
        F = dict(google=code('google'), bing=code('bing'), profiles=P); store.put(c, 'search', F)
    S = store.get(c, 'site'); i = D['site']
    return dict(search=F, checks=content.found(c, D), address=S['address'], live=S['live'], title=[i['title'][k] or i['title'][0] or f"{i['name'][k] or i['name'][0]}, {i['tagline'][k] or i['tagline'][0]}" for k in (0, 1)], description=[i['description'][k] or i['description'][0] for k in (0, 1)])


LINKED = {'translate': set_hindi, 'google': set_google, 'chat': set_chat, 'search': set_search, 'court': set_court}


def bring(c, raw, name):
    """Takes the website content and pictures out of a backup and makes them the draft. Visitors, sign-ins and settings are left behind."""
    bad = Stop(422, 'This is not a backup of this website. Choose the zip file from Setup, Backups, Save a backup.'); tmp = os.path.join(store.DATA, f'import-{secrets.token_hex(4)}.db')
    try:
        z = zipfile.ZipFile(io.BytesIO(raw)); pics = [i for i in z.infolist() if re.fullmatch(r'data/uploads/[a-f0-9]{24}\.(jpg|png|webp)', i.filename)]
        if z.getinfo('data/site.db').file_size > 500_000_000 or len(pics) > 2000 or any(i.file_size > UPLOAD for i in pics): raise bad
        with z.open('data/site.db') as a, open(tmp, 'wb') as b: shutil.copyfileobj(a, b)
        o = sqlite3.connect(f'file:{up.quote(tmp)}?mode=ro', uri=True)
        try: body = (o.execute('SELECT body FROM draft').fetchone() or o.execute('SELECT body FROM versions ORDER BY id DESC LIMIT 1').fetchone())[0]
        finally: o.close()
        d = content.clean(store.upgrade(json.loads(body))); content.try_all(d, content.config(c)); n = 0
        for i in pics:
            b, to = z.read(i), os.path.join(store.UPLOADS, i.filename[13:])
            if hashlib.sha256(b).hexdigest()[:24] == i.filename[13:37] and not os.path.exists(to): open(to + '.part', 'wb').write(b); os.replace(to + '.part', to); n += 1
    except (zipfile.BadZipFile, zlib.error, KeyError, TypeError, ValueError, RuntimeError, NotImplementedError, sqlite3.Error): raise bad
    except content.Bad as e: raise Stop(422, str(e))
    finally:
        if os.path.exists(tmp): os.remove(tmp)
    if store.save_draft(c, d, store.draft(c)[1], name) is None: raise Stop(409, 'Someone else has just changed the content. Try again.')
    return dict(ok=True, pictures=n)


class File:
    def __init__(s, data, kind, name): s.data, s.kind, s.name = data, kind, name


# ---------- dispatch ----------
def static(q, path, folder, cache):
    f = os.path.normpath(os.path.join(folder, path)); root = os.path.normpath(folder)
    if not f.startswith(root + os.sep) or not os.path.isfile(f) or os.path.basename(f).startswith('.'): return None
    st = os.stat(f); tag = f'"{st.st_mtime_ns:x}-{st.st_size:x}"'; kind = mimetypes.guess_type(f)[0] or 'application/octet-stream'
    H = [('Content-Type', kind + ('; charset=utf-8' if kind.startswith('text/') else '')), ('ETag', tag), ('Cache-Control', cache)]
    if q.env.get('HTTP_IF_NONE_MATCH') == tag: return 304, H, b''
    if kind.startswith('text/') or 'svg' in kind:
        H.append(('Vary', 'Accept-Encoding'))
        if 'gzip' in q.env.get('HTTP_ACCEPT_ENCODING', ''):
            with _lock:
                if _gz.get(f, (0,))[0] != tag: _gz[f] = (tag, gzip.compress(open(f, 'rb').read(), 6))
            return 200, H + [('Content-Encoding', 'gzip')], _gz[f][1]
    return 200, H, open(f, 'rb').read()


def html(q, code, s, cache='no-cache'):
    b = s.encode(); H = [('Content-Type', 'text/html; charset=utf-8'), ('Cache-Control', cache), ('Vary', 'Accept-Encoding')]
    if 'gzip' in q.env.get('HTTP_ACCEPT_ENCODING', ''): b = gzip.compress(b, 5); H.append(('Content-Encoding', 'gzip'))
    return code, H, b


def heard(said, base):
    c = store.connect()
    try: chat.incoming(c, said, base, decide)
    except Exception: traceback.print_exc()
    finally: c.close()


def answer(q):
    p = q.path
    if p.startswith('/api/'):
        try:
            p = p[5:]
            if p.startswith('admin/'): d = admin(q, p[6:])
            elif p == 'slots' and q.method == 'GET': d = dict(days=booking.open_slots(q.c))
            elif q.method == 'POST' and p in ('requests', 'find', 'act', 'messages', 'visit', 'newsletter', 'updates', 'case', 'react'):
                q.same(); d = {'case': case_status, 'visit': visit, 'react': react, 'newsletter': signup, 'updates': updates, 'requests': once('ask', book), 'act': act, 'messages': once('msg', message), 'find': lambda q: view(owned(q, q.json()), None)}[p](q)
            elif p == 'unsubscribe' and q.method == 'POST':  # mail programs call this when someone presses Unsubscribe
                q.c.execute('DELETE FROM subscribers WHERE token=?', (q.q.get('key', ''),)); d = dict(ok=True)
            elif p == 'whatsapp':
                W = store.get(q.c, 'chat')
                if q.method == 'GET':
                    if not W['verify'] or not hmac.compare_digest(q.q.get('hub.verify_token', '').encode(), W['verify'].encode()): raise Stop(403, 'Not allowed.')
                    return 200, [('Content-Type', 'text/plain')], q.q.get('hub.challenge', '')[:200].encode()
                raw = q.body()
                if not chat.genuine(W, raw, q.env.get('HTTP_X_HUB_SIGNATURE_256')): raise Stop(403, 'Not allowed.')
                try: said = json.loads(raw)
                except ValueError: raise Stop(400, 'The request could not be read.')
                threading.Thread(target=heard, args=(said, q.base()), daemon=True).start(); d = dict(ok=True)  # Meta wants an answer at once
            else: raise Stop(404, 'Not found.')
            if isinstance(d, File): return 200, [('Content-Type', d.kind), ('Cache-Control', 'no-store'), ('Content-Disposition', f'attachment; filename="{d.name}"')], d.data
            code = 200
        except Stop as e: code, d = e.code, e.data
        H = [('Content-Type', 'application/json; charset=utf-8'), ('Cache-Control', 'no-store')]; b = json.dumps(d, ensure_ascii=False).encode()
        if p.startswith('admin/diary') and len(b) > 20000 and 'gzip' in q.env.get('HTTP_ACCEPT_ENCODING', ''): b = gzip.compress(b, 5); H.append(('Content-Encoding', 'gzip'))
        return code, H, b
    if q.method not in ('GET', 'HEAD'): return 405, [('Allow', 'GET, HEAD')], b''
    if p.startswith('/uploads/'): return static(q, p[9:], store.UPLOADS, 'public, max-age=31536000, immutable') or missing(q)
    if p.startswith(('/css/', '/js/', '/img/', '/fonts/', '/admin/')) and p not in ('/admin/google', '/admin/app.webmanifest'):
        return static(q, p[1:], pages.PUB, 'public, max-age=31536000, immutable' if q.q.get('v') else 'public, max-age=3600' if p.startswith(('/img/', '/fonts/')) else 'no-cache') or missing(q)
    if p == '/admin/app.webmanifest':  # lets a phone keep the panel on its home screen like an app
        B = store.published(q.c)['brand']; i = pages.upload(B['icon'])
        return 200, [('Content-Type', 'application/manifest+json'), ('Cache-Control', 'no-cache')], json.dumps(dict(name='Office', short_name='Office', start_url='/admin', scope='/admin', display='standalone', background_color=B['colors']['dark'], theme_color=B['colors']['dark'], icons=[dict(src=i or '/img/apple-touch-icon.png', sizes='any' if i else '180x180')])).encode()
    if p == '/admin/google':
        why = meet.finish(q.c, q.q); G = store.get(q.c, 'google')
        if why and store.get(q.c, 'google_state') is not None: store.put(q.c, 'google', {**G, 'error': why})
        return 303, [('Location', '/admin#meet'), ('Cache-Control', 'no-store')], b''
    if p == '/admin':
        s = open(os.path.join(pages.PUB, 'admin', 'index.html'), encoding='utf8').read()
        D = store.published(q.c); B = D['brand']
        for a in re.findall(r'\{\{(/[^}]+)\}\}', s): s = s.replace('{{' + a + '}}', pages.asset(a))
        s = s.replace('{{icons}}', pages.icons(B)).replace('{{theme}}', pages.theme_css(B)).replace('{{dark}}', B['colors']['dark']).replace('{{logo}}', pages.upload(B['logo']) or '').replace('{{light}}', pages.upload(B['logoLight']) or '').replace('{{name}}', pages.escape(D['site']['name'][0] if B['name'] or not B['logo'] else ''))
        return html(q, 200, s, 'no-store')
    if p == '/favicon.ico' and (own := pages.upload(store.published(q.c)['brand']['icon'])): return static(q, own[9:], store.UPLOADS, 'public, max-age=3600') or missing(q)
    if p == '/favicon.ico': return static(q, 'img/favicon.ico', pages.PUB, 'public, max-age=86400')
    c = q.c; cfg = content.config(c); live = cfg['site']['live']; base = cfg['site']['address'].rstrip('/')
    if p == '/healthz': store.get(q.c, 'secret'); return 200, [('Content-Type', 'text/plain'), ('Cache-Control', 'no-store')], b'ok'
    if p == '/robots.txt': return 200, [('Content-Type', 'text/plain')], (f'User-agent: *\nDisallow: /admin\nDisallow: /api/\nSitemap: {base}/sitemap.xml\n' if live else 'User-agent: *\nDisallow: /\n').encode()
    dr = q.q.get('draft') == '1' and (w := q.user()) is not None and not w['fresh'] and staff.can(w, 'website'); D = store.draft(c)[0] if dr else store.published(c)
    if p == '/sitemap.xml' and live:
        new = max([a['date'] for a in D['articles'] if a['show']] or ['']); at = dt.datetime.fromtimestamp(c.execute('SELECT MAX(at) FROM versions').fetchone()[0], store.IST).date().isoformat(); arts = any(x['id'] == 'articles' and x['show'] for x in D['layout'])
        own = pages.Page(D, 'en', cfg); P = [('/', at)] + ([('/articles', new)] + [('/articles/' + a['id'], a['date']) for a in D['articles'] if a['show']] if arts and new else []) + [(x, '') for x in (*own.help_paths(), *(own.spot(i) for i in own.layout if i in own.apart and i != 'help' and not (i == 'articles' and arts and new)), '/sitemap', '/privacy', '/terms', '/disclaimer')]
        alt = lambda x: ''.join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{base}{r}{x}"/>' for l, r in (('en-IN', ''), ('hi-IN', '/hi'), ('x-default', '')))
        return 200, [('Content-Type', 'application/xml')], ('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">' + ''.join(f'<url><loc>{base}{l}{x}</loc>{f"<lastmod>{d}</lastmod>" if d else ""}{alt(x)}</url>' for x, d in P for l in ('', '/hi')) + '</urlset>').encode()
    if p == '/hi': return 308, [('Location', '/hi/' + ('?' + q.env['QUERY_STRING'] if q.env.get('QUERY_STRING') else ''))], b''
    L = 'hi' if p.startswith('/hi/') else 'en'; p = p[3:] if L == 'hi' else p
    P = pages.Page(D, L, cfg, draft=dr, every=dr and q.q.get('all') == '1', style=q.q.get('style') if dr else None); s = None
    if p == '/': s = P.homepage()
    elif p in ('/privacy', '/terms', '/disclaimer'): s = P.notice(p[1:])
    elif p == '/meeting': s = P.meeting()
    elif p == '/sitemap': s = P.sitemap()
    elif p in ('/help', '/urgent', '/papers'): s = {'/help': P.help_list, '/urgent': P.urgent, '/papers': P.papers}[p]() if 'help' in P.layout else None
    elif p.startswith('/help/'): s = P.problem(p[6:]) if 'help' in P.layout else None
    elif p == '/case': s = P.case() if cfg['cases'] or dr else None
    elif p == '/updates': s = P.updates()
    elif p == '/articles': s = P.article_list(int(q.q['page']) if re.fullmatch(r'[1-9]\d?', q.q.get('page', '')) else 1) if 'articles' in P.layout else None
    elif p.startswith('/articles/'): s = P.article(p[10:]) if 'articles' in P.layout else None
    elif (i := p[6:] if p.startswith('/page/') else p[1:]) in P.layout and p == P.spot(i): # a section with its own page; a saved link still works after it moved back to the home page
        if i not in P.apart: return 303, [('Location', P.home + P.qs + '#' + i), ('Cache-Control', 'no-store')], b''
        s = P.section(i)
    return html(q, 200, s, 'no-store' if dr else 'no-cache') if s else html(q, 404, P.missing())


def missing(q):
    c = q.c; return html(q, 404, pages.Page(store.published(c), 'en', content.config(c)).missing())


REASON = {200: 'OK', 303: 'See Other', 304: 'Not Modified', 308: 'Permanent Redirect', 400: 'Bad Request', 401: 'Unauthorized', 403: 'Forbidden', 404: 'Not Found', 405: 'Method Not Allowed', 409: 'Conflict', 413: 'Payload Too Large', 415: 'Unsupported Media Type', 422: 'Unprocessable Content', 429: 'Too Many Requests', 500: 'Internal Server Error'}


def application(env, start):
    q = Req(env)
    try: code, H, b = answer(q)
    except Stop as e: code, H, b = e.code, [('Content-Type', 'application/json')], json.dumps(e.data).encode()
    except Exception:
        traceback.print_exc()
        code, H, b = 500, [('Content-Type', 'application/json' if q.path.startswith('/api/') else 'text/html; charset=utf-8')], b'{"error":"Something went wrong on the server. Please try again."}' if q.path.startswith('/api/') else b'<!doctype html><title>Error</title><p>Something went wrong. Please try again, or call the office.</p>'
    finally:
        if q.db: q.db.close()
    H = H + q.head + [('X-Content-Type-Options', 'nosniff'), ('Referrer-Policy', 'strict-origin-when-cross-origin'), ('Content-Security-Policy', CSP), ('Permissions-Policy', 'camera=(), microphone=(), geolocation=()'), ('Content-Length', str(len(b)))]
    if q.secure: H.append(('Strict-Transport-Security', 'max-age=31536000'))
    start(f'{code} {REASON.get(code, "Error")}', H)
    return [b'' if q.method == 'HEAD' else b]


def tidy_forever():
    while True:
        try:
            c = store.connect(); store.tidy(c); c.close()
        except Exception: traceback.print_exc()
        time.sleep(6 * 3600)


def look_forever():  # the evening list and the weekly update. Each run is claimed in the database, so several processes do not do it twice
    while True:
        time.sleep(60); diary.tick(); time.sleep(240)


store.setup()
threading.Thread(target=tidy_forever, daemon=True).start()
threading.Thread(target=look_forever, daemon=True).start()
