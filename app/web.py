"""Routes. A plain WSGI application, so it runs on its own or behind any Python web host."""
import os, shutil, sqlite3, zlib, re, io, json, gzip, time, hmac, hashlib, secrets, zipfile, mimetypes, threading, traceback, urllib.parse as up, datetime as dt
from http.cookies import SimpleCookie
from . import store, auth, booking, mail, pages, content

for a, b in (('.woff2', 'font/woff2'), ('.js', 'text/javascript'), ('.svg', 'image/svg+xml'), ('.webp', 'image/webp'), ('.css', 'text/css')): mimetypes.add_type(b, a)
RENDER = os.environ.get('RENDER') == 'true'  # Render.com: every visit comes through its own https proxy, which names the visitor in CF-Connecting-IP
PROXY = RENDER or os.environ.get('YA_PROXY') == '1'  # set only when a reverse proxy in front adds X-Forwarded-For and X-Forwarded-Proto
CSP = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; frame-src 'self' https://www.google.com; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'"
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
def view(r, site):
    """What a visitor may see of their own request."""
    return dict(ref=r['ref'], slot=r['slot'], mode=r['mode'], status=r['status'], reply=r['reply'], key=r['token'])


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
    mail.visitor(c, 'received', r, site, q.base()); mail.office(c, r, 'New meeting request', q.base())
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
        r = booking.update(c, r, 'confirmed', 'Visitor accepted the suggested time'); mail.visitor(c, 'confirmed', r, site, q.base()); mail.office(c, r, 'Suggested time accepted', q.base())
    elif a == 'cancel' and r['status'] in booking.HOLD:
        r = booking.update(c, r, 'cancelled', 'Visitor cancelled', reply=''); mail.office(c, r, 'Visitor cancelled', q.base())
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
    m = store.get(q.c, 'mail')
    if m['office']: mail.queue(q.c, m['office'], 'New message from the website', f"{v['name']}\n{v['reach']}\n\n{v['body']}\n")
    return dict(ok=True)


# ---------- admin ----------
def cookie(q, token, age=auth.DAYS * 86400):
    q.head.append(('Set-Cookie', f"ya_session={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={age}{'; Secure' if q.secure else ''}"))


def person(f, c):
    name, email = str(f.get('name') or '').strip()[:80], str(f.get('email') or '').strip()[:120]
    if len(name) < 2: raise Stop(422, 'Enter a name.')
    if not booking.EMAIL.match(email): raise Stop(422, 'Enter an email address, such as name@example.com.')
    w = auth.weak(str(f.get('password') or ''))
    if w: raise Stop(422, w)
    if c.execute('SELECT 1 FROM users WHERE email=?', (email,)).fetchone(): raise Stop(422, 'Someone already signs in with that email address.')
    return c.execute('INSERT INTO users(name,email,pass,at) VALUES(?,?,?,?)', (name, email, auth.make(f['password']), store.now())).lastrowid


def full(r): d = dict(r); d['history'] = json.loads(d['history']); d.pop('token'); return d


def decide(q, ref, u):
    f = q.json(); c = q.c; r = c.execute('SELECT * FROM requests WHERE ref=?', (ref,)).fetchone()
    if not r: raise Stop(404, 'This request no longer exists.')
    a, site = f.get('act'), store.published(c); reply = str(f.get('reply') or '').strip()[:1000]; sent = None
    if a == 'note': c.execute('UPDATE requests SET office_note=? WHERE id=?', (str(f.get('note') or '')[:4000], r['id'])); return dict(request=full(c.execute('SELECT * FROM requests WHERE id=?', (r['id'],)).fetchone()))
    if a == 'delete':
        c.execute('DELETE FROM emails WHERE ref=?', (ref,)); c.execute('DELETE FROM requests WHERE id=?', (r['id'],)); return dict(ok=True)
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
    if kind: sent = mail.visitor(c, kind, n, site, q.base())
    return dict(request=full(n), mail=sent)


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
    for x in f['closed']: b['closed'].append(dict(date=dt.date.fromisoformat(x['date']).isoformat(), reason=str(x.get('reason') or '')[:80]))
    b['closed'].sort(key=lambda x: x['date']); return b


def admin(q, p):
    c = q.c; M = q.method
    if M != 'GET': q.same(); (q.env.get('HTTP_X_YA') == '1') or (_ for _ in ()).throw(Stop(403, 'This request was refused.'))
    first = not c.execute('SELECT 1 FROM users').fetchone()
    if p == 'state':
        u = q.user(); return dict(setup=first, code=first and not q.local, user=dict(u) if u else None)
    if p == 'setup' and M == 'POST':
        f = q.json()
        if not first: raise Stop(409, 'The first sign-in already exists.')
        if store.limited(c, 'login:' + q.key(), 10, 900): raise Stop(429, 'Too many tries. Wait 15 minutes.')
        if not q.local and not hmac.compare_digest(str(f.get('code') or '').strip().encode(), auth.setup_code().encode()): raise Stop(403, 'The setup code is not right. It is in the file data/setup-code.txt on the server.')
        cookie(q, auth.start(c, person(f, c))); return dict(ok=True)
    if p == 'login' and M == 'POST':
        f = q.json(); email = str(f.get('email') or '')[:120]
        if store.limited(c, 'login:' + q.key(), 10, 900) or store.limited(c, 'login:' + hashlib.sha256(email.lower().encode()).hexdigest()[:16], 20, 900): raise Stop(429, 'Too many tries. Wait 15 minutes.')
        t = auth.sign_in(c, email, str(f.get('password') or '')[:200])
        if not t: raise Stop(403, 'The email address or password is not right.')
        cookie(q, t); return dict(ok=True)
    u = q.user()
    if not u: raise Stop(401, 'Please sign in.')
    if p == 'logout': c.execute('DELETE FROM sessions WHERE token=?', (auth.sha(q.cookies['ya_session'].value),)); cookie(q, '', 0); return dict(ok=True)
    if p == 'password':
        f = q.json(); row = c.execute('SELECT * FROM users WHERE id=?', (u['id'],)).fetchone()
        if store.limited(c, 'login:' + q.key(), 10, 900): raise Stop(429, 'Too many tries. Wait 15 minutes.')
        if not auth.check(str(f.get('old') or ''), row['pass']): raise Stop(422, 'Your current password is not right.')
        w = auth.weak(str(f.get('password') or ''))
        if w: raise Stop(422, w)
        c.execute('UPDATE users SET pass=? WHERE id=?', (auth.make(f['password']), u['id'])); c.execute('DELETE FROM sessions WHERE user_id=?', (u['id'],)); cookie(q, auth.start(c, u['id'])); return dict(ok=True)
    if p == 'users':
        if M == 'POST': person(q.json(), c)
        return dict(users=[dict(r) for r in c.execute('SELECT id,name,email,at FROM users ORDER BY id')])
    m = re.fullmatch(r'users/(\d+)/delete', p)
    if m and M == 'POST':
        if int(m[1]) == u['id']: raise Stop(422, 'You cannot remove yourself.')
        c.execute('DELETE FROM sessions WHERE user_id=?', (m[1],)); c.execute('DELETE FROM users WHERE id=?', (m[1],)); return dict(ok=True)
    if p == 'requests': return dict(requests=[full(r) for r in c.execute('SELECT * FROM requests ORDER BY at DESC, id DESC LIMIT 1000')], mail=mail.ready(store.get(c, 'mail')), length=store.get(c, 'booking')['length'], address=store.published(c)['contact']['address'][0], retention=store.get(c, 'site')['retention'], today=store.today().isoformat())
    m = re.fullmatch(r'requests/([A-Z0-9-]+)', p)
    if m and M == 'POST': return decide(q, m[1], u)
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
            try: d = content.clean(f.get('content')); content.try_all(d, content.config(c))
            except content.Bad as e: raise Stop(422, str(e))
            rev = store.save_draft(c, d, int(f.get('rev') or 0), u['name'])
            if rev is None: raise Stop(409, 'Someone else has changed the content since you opened it. Reload the page to see their version.')
            return dict(rev=rev)
        d, rev, has = store.draft(c); v = c.execute('SELECT id,by_user,at FROM versions ORDER BY id DESC LIMIT 1').fetchone()
        return dict(content=d, rev=rev, draft=has, icons=pages.ICON, last=dict(v), compliance=store.get(c, 'compliance'))
    if p == 'publish' and M == 'POST': ok = store.publish(c, u['name']); return dict(published=ok, rev=store.draft(c)[1])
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
        return dict(booking=store.get(c, 'booking'))
    if p == 'mail':
        m = store.get(c, 'mail')
        if M == 'PUT':
            f = q.json(); n = {k: re.sub(r'[\r\n]', '', str(f.get(k) or '')).strip()[:200] for k in ('host', 'user', 'sender', 'office')}
            try: n['port'] = int(f.get('port') or 587)
            except ValueError: raise Stop(422, 'The port is a number, usually 587 or 465.')
            for k in ('sender', 'office'):
                if n[k] and not booking.EMAIL.match(n[k]): raise Stop(422, 'Enter full email addresses, such as name@example.com.')
            n['password'] = str(f['password']) if f.get('password') else ('' if n['host'] != m['host'] or n['user'] != m['user'] else m['password']); store.put(c, 'mail', n); m = n
        return dict(mail={**m, 'password': ''}, saved=bool(m['password']), ready=mail.ready(m), emails=[dict(r) for r in c.execute('SELECT id,to_addr,subject,body,ref,status,error,at FROM emails ORDER BY id DESC LIMIT 200')])
    if p == 'mail/test' and M == 'POST':
        m = store.get(c, 'mail')
        if not mail.ready(m): raise Stop(422, 'Save the mail server and sender address first.')
        try: mail.deliver(m, u['email'], 'Test from the Yogi Associates website', 'Email is working.')
        except Exception as e: raise Stop(422, f'The email could not be sent. The mail server said: {e}')
        return dict(to=u['email'])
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
        tmp = os.path.join(store.DATA, f'backup-{secrets.token_hex(4)}.db')
        try:
            c.execute('VACUUM INTO ?', (tmp,)); z = io.BytesIO()
            with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as f:
                f.write(tmp, 'data/site.db')
                for n in os.listdir(store.UPLOADS): f.write(os.path.join(store.UPLOADS, n), 'data/uploads/' + n)
        finally:
            if os.path.exists(tmp): os.remove(tmp)
        return File(z.getvalue(), 'application/zip', f'website-backup-{store.today().isoformat()}.zip')
    raise Stop(404, 'Not found.')


def bring(c, raw, name):
    """Takes the website content and pictures out of a backup and makes them the draft. Visitors, sign-ins and settings are left behind."""
    bad = Stop(422, 'This is not a backup of this website. Choose the zip file from History > Download a backup.'); tmp = os.path.join(store.DATA, f'import-{secrets.token_hex(4)}.db')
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


def answer(q):
    p = q.path
    if p.startswith('/api/'):
        try:
            p = p[5:]
            if p.startswith('admin/'): d = admin(q, p[6:])
            elif p == 'slots' and q.method == 'GET': d = dict(days=booking.open_slots(q.c))
            elif q.method == 'POST' and p in ('requests', 'find', 'act', 'messages'):
                q.same(); d = {'requests': book, 'act': act, 'messages': message, 'find': lambda q: view(owned(q, q.json()), None)}[p](q)
            else: raise Stop(404, 'Not found.')
            if isinstance(d, File): return 200, [('Content-Type', d.kind), ('Cache-Control', 'no-store'), ('Content-Disposition', f'attachment; filename="{d.name}"')], d.data
            code = 200
        except Stop as e: code, d = e.code, e.data
        return code, [('Content-Type', 'application/json; charset=utf-8'), ('Cache-Control', 'no-store')], json.dumps(d, ensure_ascii=False).encode()
    if q.method not in ('GET', 'HEAD'): return 405, [('Allow', 'GET, HEAD')], b''
    if p.startswith('/uploads/'): return static(q, p[9:], store.UPLOADS, 'public, max-age=31536000, immutable') or missing(q)
    if p.startswith(('/css/', '/js/', '/img/', '/fonts/', '/admin/')):
        return static(q, p[1:], pages.PUB, 'public, max-age=31536000, immutable' if q.q.get('v') else 'public, max-age=3600' if p.startswith(('/img/', '/fonts/')) else 'no-cache') or missing(q)
    if p == '/admin':
        s = open(os.path.join(pages.PUB, 'admin', 'index.html'), encoding='utf8').read()
        B = store.published(q.c)['brand']
        for a in re.findall(r'\{\{(/[^}]+)\}\}', s): s = s.replace('{{' + a + '}}', pages.asset(a))
        s = s.replace('{{icons}}', pages.icons(B)).replace('{{theme}}', pages.theme_css(B)).replace('{{logo}}', pages.upload(B['logo']) or '')
        return html(q, 200, s, 'no-store')
    if p == '/favicon.ico' and (own := pages.upload(store.published(q.c)['brand']['icon'])): return static(q, own[9:], store.UPLOADS, 'public, max-age=3600') or missing(q)
    if p == '/favicon.ico': return static(q, 'img/favicon.ico', pages.PUB, 'public, max-age=86400')
    c = q.c; cfg = content.config(c); live = cfg['site']['live']; base = cfg['site']['address'].rstrip('/')
    if p == '/healthz': store.get(q.c, 'secret'); return 200, [('Content-Type', 'text/plain'), ('Cache-Control', 'no-store')], b'ok'
    if p == '/robots.txt': return 200, [('Content-Type', 'text/plain')], (f'User-agent: *\nDisallow: /admin\nDisallow: /api/\nSitemap: {base}/sitemap.xml\n' if live else 'User-agent: *\nDisallow: /\n').encode()
    dr = q.q.get('draft') == '1' and q.user() is not None; D = store.draft(c)[0] if dr else store.published(c)
    if p == '/sitemap.xml' and live:
        P = ['/', '/privacy', '/terms', '/disclaimer'] + ['/articles/' + a['id'] for a in D['articles'] if a['show']]
        return 200, [('Content-Type', 'application/xml')], ('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join(f'<url><loc>{base}{l}{x}</loc></url>' for x in P for l in ('', '/hi')) + '</urlset>').encode()
    if p == '/hi': return 308, [('Location', '/hi/' + ('?' + q.env['QUERY_STRING'] if q.env.get('QUERY_STRING') else ''))], b''
    L = 'hi' if p.startswith('/hi/') else 'en'; p = p[3:] if L == 'hi' else p
    P = pages.Page(D, L, cfg, draft=dr, every=dr and q.q.get('all') == '1', style=q.q.get('style') if dr else None); s = None
    if p == '/': s = P.homepage()
    elif p in ('/privacy', '/terms', '/disclaimer'): s = P.notice(p[1:])
    elif p == '/meeting': s = P.meeting()
    elif p.startswith('/articles/'): s = P.article(p[10:]) if 'articles' in P.layout else None
    return html(q, 200, s, 'no-store' if dr else 'no-cache') if s else html(q, 404, P.missing())


def missing(q):
    c = q.c; return html(q, 404, pages.Page(store.published(c), 'en', content.config(c)).missing())


REASON = {200: 'OK', 304: 'Not Modified', 308: 'Permanent Redirect', 400: 'Bad Request', 401: 'Unauthorized', 403: 'Forbidden', 404: 'Not Found', 405: 'Method Not Allowed', 409: 'Conflict', 413: 'Payload Too Large', 415: 'Unsupported Media Type', 422: 'Unprocessable Content', 429: 'Too Many Requests', 500: 'Internal Server Error'}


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


store.setup()
threading.Thread(target=tidy_forever, daemon=True).start()
