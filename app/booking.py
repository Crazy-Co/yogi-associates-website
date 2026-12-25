"""Meeting requests. Every time is Indian Standard Time, written as 2027-01-05T10:30."""
import re, json, secrets, sqlite3, datetime as dt
from . import store
from .store import IST

HOLD = ('new', 'confirmed', 'proposed')
PHONE = re.compile(r'^(?:\+?91|0)?([6-9]\d{9})$')
EMAIL = re.compile(r'^[^@\s,;<>"]+@[^@\s,;<>"]+\.[^@\s,;<>".]{2,}$')


def mins(t): h, m = t.split(':'); return int(h) * 60 + int(m)


def open_slots(c, extra=None):
    """{date: [times]} that can still be asked for. `extra` is a request id whose own time stays free."""
    b = store.get(c, 'booking')
    if not b['on']: return {}
    taken = {r['slot'] for r in c.execute(f"SELECT slot FROM requests WHERE status IN {HOLD} AND id IS NOT ?", (extra,))}
    closed = {x['date'] for x in b['closed']}
    now = dt.datetime.now(IST); first = now + dt.timedelta(hours=b['notice']); out = {}
    for i in range(b['ahead'] + 1):
        d = now.date() + dt.timedelta(days=i); iso = d.isoformat()
        if iso in closed: continue
        day = set()
        for a, z in b['week'].get(str(d.isoweekday()), []):
            t = mins(a)
            while t + b['length'] <= mins(z):
                s = f'{t // 60:02d}:{t % 60:02d}'
                if f'{iso}T{s}' not in taken and dt.datetime.combine(d, dt.time(t // 60, t % 60), IST) >= first: day.add(s)
                t += b['length'] + b['gap']
        if day: out[iso] = sorted(day)
    return out


def is_open(c, slot, extra=None):
    return re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d', slot or '') is not None and slot[11:] in open_slots(c, extra).get(slot[:10], [])


def phone(s):
    m = PHONE.match(re.sub(r'[\s().-]', '', s or ''))
    return '+91' + m[1] if m else None


def clean(f, site):
    """Returns (values, errors). Error values are keys the page translates."""
    e, v = {}, {}
    s = lambda k, n: re.sub(r'[\x00-\x08\x0b-\x1f]', '', str(f.get(k) or '')).strip()[:n]
    v['name'] = re.sub(r'\s+', ' ', s('name', 80))
    if len(v['name']) < 2: e['name'] = 'name'
    v['phone'] = phone(s('phone', 30))
    if not v['phone']: e['phone'] = 'phone'
    v['email'] = s('email', 120)
    if not EMAIL.match(v['email']): e['email'] = 'email'
    v['mode'] = s('mode', 10)
    v['lang'] = 'hi' if f.get('lang') == 'hi' else 'en'
    v['page_lang'] = 'hi' if f.get('page_lang') == 'hi' else 'en'
    v['advocate'] = s('advocate', 60) if s('advocate', 60) in [a['id'] for a in site['advocates']] else ''
    v['subject'] = s('subject', 120)
    v['note'] = s('note', 1000)
    v['slot'] = s('slot', 16)
    if f.get('ok') is not True: e['ok'] = 'ok'
    return v, e


def create(c, v):
    """Saves the request and returns its row, or None when the time has just been taken."""
    for _ in range(20):
        ref = f"YA-{store.today():%y%m%d}-{secrets.randbelow(900) + 100}"
        if c.execute('SELECT 1 FROM requests WHERE ref=?', (ref,)).fetchone(): ref += secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ')
        try:
            c.execute('INSERT INTO requests(ref,token,slot,mode,name,phone,email,lang,page_lang,advocate,subject,note,status,history,at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                      (ref, secrets.token_urlsafe(18), v['slot'], v['mode'], v['name'], v['phone'], v['email'], v['lang'], v['page_lang'], v['advocate'], v['subject'], v['note'], 'new', json.dumps([[store.now(), 'Request received']]), store.now()))
            return c.execute('SELECT * FROM requests WHERE ref=?', (ref,)).fetchone()
        except sqlite3.IntegrityError:
            if c.execute(f'SELECT 1 FROM requests WHERE slot=? AND status IN {HOLD}', (v['slot'],)).fetchone(): return None
    raise RuntimeError('No free reference number')


def update(c, r, status, line, slot=None, reply=None):
    """Moves a request to a new status. Returns the fresh row, or None when the time clashes with another request."""
    h = json.loads(r['history']) + [[store.now(), line]]
    try:
        c.execute('UPDATE requests SET status=?,slot=?,reply=?,history=? WHERE id=?', (status, slot or r['slot'], r['reply'] if reply is None else reply, json.dumps(h, ensure_ascii=False), r['id']))
    except sqlite3.IntegrityError:
        return None
    return c.execute('SELECT * FROM requests WHERE id=?', (r['id'],)).fetchone()


MONTHS = {'en': 'January February March April May June July August September October November December'.split(), 'hi': 'जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर'.split()}
DAYS = {'en': 'Monday Tuesday Wednesday Thursday Friday Saturday Sunday'.split(), 'hi': 'सोमवार मंगलवार बुधवार गुरुवार शुक्रवार शनिवार रविवार'.split()}


def day_text(iso, L, week=False):
    d = dt.date.fromisoformat(iso)
    return (f"{DAYS[L][d.weekday()]}{',' if L == 'hi' else ''} " if week else '') + f"{d.day} {MONTHS[L][d.month - 1]} {d.year}"


def time_text(t, L):
    m = mins(t); h = m // 60
    if L == 'en': return f"{h % 12 or 12}:{m % 60:02d} {'am' if h < 12 else 'pm'}"
    return f"{'सुबह' if h < 12 else 'दोपहर' if h < 16 else 'शाम'} {h % 12 or 12}:{m % 60:02d}"


def slot_text(s, L): return f"{day_text(s[:10], L, True)}, {time_text(s[11:], L)}"


def ics(r, length, site, method='PUBLISH'):
    a = dt.datetime.fromisoformat(r['slot']).replace(tzinfo=IST); u = lambda d: d.astimezone(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    esc = lambda s: str(s).replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,').replace('\r', '').replace('\n', '\\n')
    where = site['contact']['address'][0] if r['mode'] == 'chamber' else r['meet'] or {'video': 'Video call', 'phone': 'Telephone'}[r['mode']]
    rows = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Yogi Associates//Website//EN', 'METHOD:' + method, 'BEGIN:VEVENT', f"UID:{r['ref']}@yogi-associates", 'DTSTAMP:' + u(dt.datetime.now(IST)),
            'DTSTART:' + u(a), 'DTEND:' + u(a + dt.timedelta(minutes=length)), 'SUMMARY:' + esc(f"{site['site']['name'][0]}: meeting {r['ref']}"), 'LOCATION:' + esc(where), 'DESCRIPTION:' + esc(r['reply'] or ''), 'END:VEVENT', 'END:VCALENDAR']
    out = []
    for l in rows:  # lines longer than 75 bytes must be folded
        b = l.encode()
        while len(b) > 73:
            k = 73
            while b[k] & 0xC0 == 0x80: k -= 1
            out.append(b[:k].decode()); b = b' ' + b[k:]
        out.append(b.decode())
    return '\r\n'.join(out) + '\r\n'
