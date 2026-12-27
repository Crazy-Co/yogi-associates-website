"""The case diary: cases, dates, results, who sees what, the evening list of hearings, and the page where clients look up their date."""
import re, json, sqlite3, threading, traceback, datetime as dt
from . import store, staff, booking, mail, chat, ecourts, sheet, backup

TEXT = dict(number=80, court=160, petitioner=200, respondent=200, side=20, subject=160, stage=160, judge=200, client=80, notes=8000)
LIST = 'id,cnr,number,court,petitioner,respondent,side,subject,status,stage,next,next_by,court_next,last,judge,client,archived,gone,checked'
HIDE = ('notes', 'phone', 'share', 'client')  # not for people who only enter dates and results
line = lambda v, n=200: re.sub(r'[\x00-\x1f]+', ' ', str(v or '')).strip()[:n]
nice = lambda d: dt.date.fromisoformat(d).strftime('%A %d %B %Y').replace(' 0', ' ')


class Bad(Exception): pass


def iso(v, empty=True):
    v = str(v or '').strip()
    if not v and empty: return ''
    try: d = dt.date.fromisoformat(v)
    except ValueError: raise Bad('Choose a date.')
    if not 1950 <= d.year <= 2100: raise Bad('Check the year of the date.')
    return v


def mine(u): return ('1=1', ()) if staff.main(u) or u['cases'] != 'own' else ('id IN (SELECT case_id FROM case_people WHERE user_id=?)', (u['id'],))


def one(c, u, i):
    w, a = mine(u); r = c.execute(f'SELECT * FROM cases WHERE id=? AND {w}', (i, *a)).fetchone()
    if not r: raise Bad('This case is not in your diary.')
    return r


# ---------- dates ----------
def set_next(c, i, day, by, purpose=None):
    """Moves the case to its next date. A date that has not come yet is replaced; one that has passed stays in the list, so its result can still be written."""
    r = c.execute('SELECT next,stage FROM cases WHERE id=?', (i,)).fetchone(); t = store.today().isoformat()
    if r['next'] and r['next'] != day and r['next'] >= t: c.execute("DELETE FROM hearings WHERE case_id=? AND day=? AND result=''", (i, r['next']))
    p = r['stage'] if purpose is None else purpose
    if day: c.execute('INSERT INTO hearings(case_id,day,purpose,by_user,at) VALUES(?,?,?,?,?) ON CONFLICT(case_id,day) DO UPDATE SET purpose=excluded.purpose,by_user=excluded.by_user,at=excluded.at', (i, day, p, by, store.now()))
    c.execute("UPDATE cases SET next=?,next_by=?,court_next='',stage=? WHERE id=?", (day, 'court' if by == 'Court data' else 'office' if day else '', p, i))


def court_says(c, r, x):
    """Takes over what the court data says. What the office wrote stays; a different date is shown beside it."""
    t = store.today().isoformat(); d = x.get('next') or ''; new = {k: x[k] for k in ('number', 'court', 'petitioner', 'respondent', 'subject', 'filed') if x.get(k) and not r[k]}
    for k in ('judge', 'last'):
        if x.get(k): new[k] = x[k]
    if x.get('status') == 'decided' and r['status'] != 'decided': new.update(status='decided', decided=x.get('decided') or '')
    new.update(checked=store.now(), gone=0); c.execute(f"UPDATE cases SET {','.join(k + '=?' for k in new)} WHERE id=?", (*new.values(), r['id']))
    if d >= t and x.get('status') != 'decided':
        if d == r['next']: c.execute("UPDATE cases SET court_next='' WHERE id=?", (r['id'],))
        elif not r['next'] or r['next'] < t or r['next_by'] == 'court': set_next(c, r['id'], d, 'Court data', x.get('stage') or None)
        else: c.execute('UPDATE cases SET court_next=? WHERE id=?', (d, r['id']))


def short(c, u):
    """The numbers for the Home page."""
    w, a = mine(u); t = store.today(); n = lambda x, *y: c.execute(f'SELECT COUNT(*) FROM cases WHERE archived=0 AND {w} AND {x}', (*a, *y)).fetchone()[0]
    out = dict(today=n('next=?', t.isoformat()), tomorrow=n('next=?', (t + dt.timedelta(1)).isoformat()), cases=n("status='pending'"), missing=n("id IN (SELECT case_id FROM hearings WHERE day<? AND day>? AND result='')", t.isoformat(), (t - dt.timedelta(400)).isoformat()))
    if staff.main(u): out['check'] = n("court_next<>''") + c.execute("SELECT COUNT(*) FROM listings WHERE day>=? AND case_id IS NULL AND state=''", (t.isoformat(),)).fetchone()[0]
    return out


# ---------- from the court data to our own fields ----------
def join(v, n=200): return line(', '.join(str(x) for x in v if x) if isinstance(v, list) else v, n)
def cut(v): v = str(v or '')[:10]; return v if re.fullmatch(r'\d{4}-\d\d-\d\d', v) else ''
def fields(x, court=''):
    n = line(x.get('registrationNumber') or x.get('filingNumber'), 60); k = line(x.get('caseTypeRaw') or str(x.get('caseType') or '').replace('_', ' '), 30)
    return dict(cnr=line(x.get('cnr'), 16).upper(), number=f'{k} {n}'.strip() if n else '', court=line(court or x.get('courtName'), 160), petitioner=join(x.get('petitioners')), respondent=join(x.get('respondents')), judge=join(x.get('judges')), subject=line(str(x.get('caseCategory') or '').capitalize(), 160),
                status='decided' if str(x.get('caseStatus')).upper() in ('DISPOSED', 'DECIDED') else 'pending', next=cut(x.get('nextHearingDate')), last=cut(x.get('lastHearingDate')), filed=cut(x.get('filingDate')), decided=cut(x.get('decisionDate')), stage=line(x.get('purpose'), 160))


def create(c, u, v):
    """v is already clean. Returns the number of the new case, or None when its CNR is in the diary."""
    t = store.today().isoformat(); d = v.pop('next', ''); by = v.pop('next_by', u['name']); v = {**v, 'cnr': v.get('cnr') or None, 'by_user': u['name'], 'at': store.now()}
    if d and d < t: v['last'] = max(v.get('last') or '', d); d = ''
    try: i = c.execute(f"INSERT INTO cases({','.join(v)}) VALUES({','.join('?' * len(v))})", tuple(v.values())).lastrowid
    except sqlite3.IntegrityError: return None
    if d and v.get('status') != 'decided': set_next(c, i, d, by)
    if not staff.main(u) and u['cases'] == 'own': c.execute('INSERT INTO case_people VALUES(?,?)', (i, u['id']))
    return i


def clean(f, some=False):
    """What a person typed. With some=True only the fields that were sent."""
    v = {k: (str(f.get(k) or '').strip()[:n] if k == 'notes' else line(f.get(k), n)) for k, n in TEXT.items() if k in f or not some}
    if 'cnr' in f or not some:
        n = re.sub(r'[\s-]', '', str(f.get('cnr') or '')).upper()
        if n and not ecourts.CNR.match(n): raise Bad('A CNR has 16 letters and numbers, such as RJHC020012342024.')
        v['cnr'] = n or None
    if 'phone' in f or not some:
        p = str(f.get('phone') or '').strip(); v['phone'] = (booking.phone(p) or '') if p else ''
        if p and not v['phone']: raise Bad('Enter a 10-digit Indian mobile number.')
    if 'status' in f: v['status'] = 'decided' if f['status'] == 'decided' else 'pending'
    for k in ('filed', 'decided'):
        if k in f: v[k] = iso(f[k])
    if 'share' in f: v['share'] = int(bool(f['share']))
    return v


def imported(L):
    """Rows of a sheet as cases of ours, with a mark when they are not likely to be wanted."""
    out = []
    for r in L:
        n = re.sub(r'[\s-]', '', r.get('cnr', '')).upper(); no = r.get('number') or ''; k = r.get('type', '').replace('_', ' ')
        if no and k and re.match(r'\d', no): no = f'{k} {no}'
        elif not no and r.get('filing'): no = f"{k} filing {r['filing']}".strip()
        out.append(dict(cnr=n if ecourts.CNR.match(n) else '', number=line(no, 80), court=line(r.get('court'), 160), petitioner=line(r.get('petitioner')), respondent=line(r.get('respondent')), side=line(r.get('side'), 20), subject=line(r.get('subject'), 160), judge=line(r.get('judge')), stage=line(r.get('stage'), 160),
                        status='decided' if re.match(r'(?i)dispos|decid|closed', r.get('status', '')) else 'pending', next=sheet.day(r.get('next')), filed=sheet.day(r.get('filed')), decided=sheet.day(r.get('decided')), client=line(r.get('client'), 80), phone=booking.phone(r.get('phone', '')) or '', notes=str(r.get('notes', ''))[:8000], part=bool(re.match(r'(?i)application', r.get('kind', '')))))
    return out


def key(v):  # the same case without a CNR: same number, same court, same first party
    return tuple(re.sub(r'\W', '', str(v[k] or '').lower())[:40] for k in ('number', 'court', 'petitioner'))


def known(c):
    R = c.execute('SELECT cnr,number,court,petitioner FROM cases').fetchall(); return {r['cnr'] for r in R if r['cnr']}, {key(r) for r in R if r['number']}


def preview(c, sheets):
    A, B = known(c); out = []
    for name, L in sheets:
        D = imported(L); seen = set()
        for x in D: k = x['cnr'] or key(x); x['have'] = (x['cnr'] in A if x['cnr'] else key(x) in B) or k in seen; seen.add(k)
        out.append(dict(name=name, check=bool(re.search(r'(?i)check', name)), rows=D))
    return out


def save_rows(c, u, rows):
    if not isinstance(rows, list) or len(rows) > 1000 or not all(isinstance(x, dict) for x in rows): raise Bad('The list could not be read.')
    A, B = known(c); n = skip = bad = 0; c.execute('BEGIN IMMEDIATE')
    try:
        for x in rows:
            try: v = clean({**x, 'status': x.get('status')}); v.update(filed=iso(x.get('filed')), decided=iso(x.get('decided')), next=iso(x.get('next')))
            except Bad: bad += 1; continue
            if v['cnr'] in A if v['cnr'] else key(v) in B: skip += 1; continue
            if create(c, u, v) is None: skip += 1
            else: n += 1; A.add(v['cnr']); B.add(key(v))
        c.execute('COMMIT')
    except BaseException: c.execute('ROLLBACK'); raise
    return dict(added=n, had=skip, bad=bad)


# ---------- what the panel shows ----------
def hidden(u, r): return dict(r) if staff.can(u, 'cases') else {k: v for k, v in dict(r).items() if k not in HIDE}


def everything(c, u):
    w, a = mine(u); t = store.today().isoformat(); W = c.execute(f'SELECT {LIST} FROM cases WHERE {w} ORDER BY id DESC', a).fetchall(); P = {}
    for r in c.execute('SELECT * FROM case_people'): P.setdefault(r['case_id'], []).append(r['user_id'])
    H = [dict(r) for r in c.execute(f"SELECT h.id,case_id,day,purpose,result FROM hearings h JOIN cases ON cases.id=case_id WHERE archived=0 AND day>=? AND cases.{w if a else 'id>0'} ORDER BY day", ((store.today() - dt.timedelta(400)).isoformat(), *a))]
    main = staff.main(u); L = [dict(r) for r in c.execute('SELECT * FROM listings WHERE day>=? ORDER BY day,court,room', (t,)) if r['case_id'] or main]; ids = {r['id'] for r in W}; L = [x for x in L if x['state'] != 'no' and (not x['case_id'] or x['case_id'] in ids)]
    out = dict(cases=[{k: v for k, v in hidden(u, r).items() if v not in ('', 0, None)} | dict(id=r['id'], status=r['status'], people=P.get(r['id'], [])) for r in W], hearings=H, listings=L, today=t, edit=staff.can(u, 'cases'), main=main, people=[dict(id=r['id'], name=r['name'], role=r['role'], own=r['cases'] == 'own') for r in c.execute("SELECT id,name,role,cases FROM users WHERE off=0 AND (role='main' OR areas LIKE '%\"diary\"%') ORDER BY id")])
    r = c.execute("SELECT day,state,at FROM runs WHERE kind='evening' ORDER BY day DESC LIMIT 1").fetchone(); out['evening'] = dict(r) if r else None
    if main: C = store.get(c, 'court'); u2 = ecourts.used(c); out['court'] = dict(ready=ecourts.ready(C), prices=C['prices'], month=C['month'] * 100, day=C['day'] * 100, used=u2, found=len((store.get(c, 'court_new') or {}).get('rows') or []))
    return out


def whole(c, u, i):
    r = one(c, u, i); edit = staff.can(u, 'cases')
    return dict(case=hidden(u, r), hearings=[dict(x) for x in c.execute('SELECT id,day,purpose,result,by_user,at FROM hearings WHERE case_id=? ORDER BY day DESC', (i,))], orders=[dict(x) for x in c.execute(f"SELECT id,file,day,kind{',summary' if edit else ''} FROM orders WHERE case_id=? ORDER BY day DESC,id DESC", (i,))],
                people=[x['user_id'] for x in c.execute('SELECT user_id FROM case_people WHERE case_id=?', (i,))])


def change(c, u, i, f):
    """One action on one case. The right to it is looked at again for each of them."""
    r = one(c, u, i); a = f.get('act'); edit, main = staff.can(u, 'cases'), staff.main(u)
    if a in ('save', 'archive', 'restore') and not edit or a in ('people', 'delete', 'check', 'order') and not main: raise PermissionError
    if a == 'check':
        if not r['cnr']: raise Bad('Add the CNR of this case first.')
        fresh = r['asked'] < store.now() - 3600
        if fresh: c.execute('UPDATE cases SET asked=? WHERE id=?', (store.now(), i))
        take(c, r, ecourts.case(c, r['cnr'], u['name'], fresh)); return whole(c, u, i)
    if a == 'order':
        o = c.execute('SELECT * FROM orders WHERE id=? AND case_id=?', (f.get('id'), i)).fetchone()
        if not o: raise Bad('This order is no longer in the list.')
        if not o['summary']:
            s = ecourts.order(c, r['cnr'], o['file'], u['name'])
            if not s: raise Bad('The summary is not ready yet. Press again in a minute. It cost nothing.')
            c.execute('UPDATE orders SET summary=? WHERE id=?', (ecourts.digest(s), o['id']))
        return whole(c, u, i)
    c.execute('BEGIN IMMEDIATE')
    try:
        if a == 'save':
            v = clean(f, True)
            if v:
                try: c.execute(f"UPDATE cases SET {','.join(k + '=?' for k in v)} WHERE id=?", (*v.values(), i))
                except sqlite3.IntegrityError: raise Bad('Another case in the diary has this CNR.')
            x = c.execute('SELECT * FROM cases WHERE id=?', (i,)).fetchone()
            if not (x['cnr'] or x['number']): raise Bad('Enter the case number or the CNR.')
            if v.get('status') == 'decided' and x['next'] >= store.today().isoformat(): set_next(c, i, '', u['name'])
        elif a == 'next':
            d = iso(f.get('next'))
            if d and d < store.today().isoformat(): raise Bad('The next date has already passed. Choose a later one.')
            set_next(c, i, d, u['name'], line(f['purpose'], 160) if 'purpose' in f else None)
        elif a == 'result':
            d = iso(f.get('day'), False); s = str(f.get('result') or '').strip()[:2000]; n = iso(f.get('next'))
            if d > store.today().isoformat(): raise Bad('This hearing has not taken place yet.')
            if not s: raise Bad('Write what happened, or choose one of the buttons.')
            if n and n <= d: raise Bad('The next date must be after this hearing.')
            c.execute('INSERT INTO hearings(case_id,day,result,by_user,at) VALUES(?,?,?,?,?) ON CONFLICT(case_id,day) DO UPDATE SET result=excluded.result,by_user=excluded.by_user,at=excluded.at', (i, d, s, u['name'], store.now()))
            c.execute('UPDATE cases SET last=MAX(last,?) WHERE id=?', (d, i))
            if n: set_next(c, i, n, u['name'], line(f['purpose'], 160) if f.get('purpose') else None)
            elif r['next'] == d: c.execute("UPDATE cases SET next='',next_by='' WHERE id=?", (i,))
            if f.get('decided'): set_next(c, i, '', u['name']); c.execute("UPDATE cases SET status='decided',decided=? WHERE id=?", (d, i))
        elif a == 'take' and r['court_next']: set_next(c, i, r['court_next'], 'Court data')
        elif a == 'keep': c.execute("UPDATE cases SET court_next='' WHERE id=?", (i,))
        elif a in ('archive', 'restore'): c.execute('UPDATE cases SET archived=? WHERE id=?', (int(a == 'archive'), i))
        elif a == 'people':
            ids = {int(x) for x in f.get('people') or []}; add = f.get('add')
            if add is None: c.execute('DELETE FROM case_people WHERE case_id=?', (i,))
            for x in ids: c.execute('INSERT OR IGNORE INTO case_people SELECT ?,id FROM users WHERE id=?', (i, x))
        elif a == 'delete': c.execute('DELETE FROM cases WHERE id=?', (i,))
        else: raise Bad('Nothing was changed.')
        c.execute('COMMIT')
    except BaseException: c.execute('ROLLBACK'); raise
    return dict(ok=True) if a == 'delete' else whole(c, u, i)


def take(c, r, d):
    """The full record of one case, with its orders."""
    x = d.get('courtCaseData') or {}; e = d.get('entityInfo') or {}; v = fields({**x, 'nextHearingDate': x.get('nextHearingDate') or e.get('nextDateOfHearing')}, x.get('courtName') or ''); court_says(c, r, v)
    for k in ('judgmentOrders', 'interimOrders'):
        for o in x.get(k) or []:
            n = str(o.get('orderUrl') or '')[:120]
            if re.fullmatch(r'[\w .()-]+', n): c.execute('INSERT INTO orders(case_id,file,day,kind,at) VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING', (r['id'], n, cut(o.get('orderDate')), line(o.get('orderType') or o.get('description') or 'Order', 80).capitalize(), store.now()))


def by_cnr(c, u, f):
    n = clean(dict(cnr=f.get('cnr')), True)['cnr']
    if not n: raise Bad('Enter the CNR.')
    if c.execute('SELECT 1 FROM cases WHERE cnr=?', (n,)).fetchone(): raise Bad('This case is already in the diary.')
    d = ecourts.case(c, n, u['name'], False); v = fields(d.get('courtCaseData') or {}); v['cnr'] = n; i = create(c, u, {**v, 'next_by': 'Court data', 'checked': store.now()})
    if i is None: raise Bad('This case is already in the diary.')
    take(c, c.execute('SELECT * FROM cases WHERE id=?', (i,)).fetchone(), d); return dict(id=i)


def listing(c, u, i, f):
    """An entry of the hearing list that only has the advocate's name in common with us."""
    r = c.execute('SELECT * FROM listings WHERE id=?', (i,)).fetchone(); a = f.get('act')
    if not r: raise Bad('This entry is no longer in the list.')
    if a == 'no': c.execute("UPDATE listings SET state='no' WHERE id=?", (i,)); return dict(ok=True)
    if a == 'link': n = one(c, u, f.get('case'))['id']
    elif a == 'add':
        P = re.split(r'(?i)\s+v(?:s|/s)?\.?\s+', r['party'] or '', maxsplit=1); n = create(c, u, dict(cnr=r['cnr'] if ecourts.CNR.match(r['cnr'] or '') else None, number=r['number'] or '', court=r['court'] or '', petitioner=P[0], respondent=P[1] if len(P) > 1 else '', judge=r['judge'] or '', stage=r['purpose'] or ''))
        if n is None: raise Bad('This case is already in the diary.')
    else: raise Bad('Nothing was changed.')
    c.execute('UPDATE listings SET case_id=? WHERE id=?', (n, i)); listed(c, n, r['day'], r['purpose']); return dict(id=n)


# ---------- the lists of the court ----------
def listed(c, i, day, purpose=''):
    r = c.execute('SELECT * FROM cases WHERE id=?', (i,)).fetchone(); t = store.today().isoformat()
    if r['next'] == day or day < t: return
    if not r['next'] or r['next'] < t or r['next_by'] == 'court': set_next(c, i, day, 'Court data', line(purpose, 160).capitalize() or None)
    else: c.execute('UPDATE cases SET court_next=? WHERE id=?', (day, i))


def number(s):
    """(number, year) at the end of a case number, however it is written."""
    m = re.findall(r'(\d{1,7})\s*(?:/|-|of|\s)\s*((?:19|20)\d\d)\b', str(s or ''), re.I); return (int(m[-1][0]), m[-1][1]) if m else None
WORDS = {'state', 'rajasthan', 'union', 'india', 'versus', 'others', 'another', 'through', 'limited', 'company', 'government', 'department', 'secretary', 'singh', 'kumar', 'devi', 'sharma', 'the', 'and', 'ors', 'anr'}
def words(s): return {w for w in re.findall(r'\w{4,}', str(s or '').lower()) if w not in WORDS and not w.isdigit()}


def note_lists(c, L, day, name):
    """Keeps the entries of one day and joins them to our cases: by CNR, or by number, year and a shared party name."""
    R = c.execute('SELECT id,cnr,number,petitioner,respondent FROM cases WHERE archived=0').fetchall(); by = {r['cnr']: r['id'] for r in R if r['cnr']}; no = {}
    for r in R:
        if (k := number(r['number'])): no.setdefault(k, []).append(r)
    for x in L:
        if not isinstance(x, dict) or cut(x.get('date')) != day: continue
        N = [str(n) for n in (x.get('caseNumber') if isinstance(x.get('caseNumber'), list) else [x.get('caseNumber')]) if n]; cnr = line(x.get('cnr'), 16).upper() or None; party = line(x.get('party')); i = by.get(cnr)
        if not i and not cnr:
            M = {r['id'] for n in N for r in no.get(number(n), []) if words(party) & words(r['petitioner'] + ' ' + r['respondent'])}; i = M.pop() if len(M) == 1 else None
        k = str(x.get('id') or cnr or ', '.join(N) + party)[:120]; court = line(x.get('courtDescription') if str(x.get('courtDescription')) not in ('None', 'UNKNOWN') else x.get('courtName'), 160)
        c.execute('INSERT INTO listings(day,k,case_id,cnr,number,party,court,room,item,judge,purpose,name,at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(day,k) DO UPDATE SET case_id=COALESCE(listings.case_id,excluded.case_id),room=excluded.room,item=excluded.item',
                  (day, k, i, cnr, line(', '.join(N), 160), party, court, line(x.get('courtNo'), 20), line(x.get('listingNo'), 20), join(x.get('judge')), line(x.get('listingFor') or x.get('status'), 100), name, store.now()))
        if i: listed(c, i, day, x.get('listingFor') or x.get('status'))


def update_all(c, who):
    """All pending cases under the names of the office, from the search of the service."""
    C = store.get(c, 'court')
    if not C['names']: raise Bad('Enter the names of the advocates first, under Setup, Court data.')
    L, all_ = ecourts.pending(c, C['names'], who); R = {r['cnr']: r for r in c.execute("SELECT * FROM cases WHERE cnr IS NOT NULL AND archived=0").fetchall()}; t = store.now(); n = 0; new = []
    c.execute('BEGIN IMMEDIATE')
    try:
        for x in L:
            v = fields(x)
            if v['cnr'] in R: court_says(c, R[v['cnr']], v); c.execute('UPDATE cases SET seen=? WHERE id=?', (t, R[v['cnr']]['id'])); n += 1
            elif ecourts.CNR.match(v['cnr']): new.append({**v, 'part': str(x.get('caseType')) in ('IA', 'CMAppl')})
        if all_ and L: c.execute("UPDATE cases SET gone=1 WHERE seen>0 AND seen<? AND status='pending' AND archived=0", (t,))   # it was in the pending list before and is not any more
        c.execute('COMMIT')
    except BaseException: c.execute('ROLLBACK'); raise
    store.put(c, 'court_new', dict(at=t, rows=new[:1000])); return dict(updated=n, fresh=len(new))


# ---------- the evening list ----------
def label(r): return ', '.join(x for x in (r['number'] or r['cnr'], r['court']) if x)


def people(c, day):
    """[(person, [lines], how many to check)] for everyone who wants the list."""
    out = []; L = {r['case_id']: r for r in c.execute('SELECT * FROM listings WHERE day=? AND case_id IS NOT NULL', (day,))}; loose = c.execute("SELECT COUNT(*) FROM listings WHERE day=? AND case_id IS NULL AND state=''", (day,)).fetchone()[0]
    for p in c.execute('SELECT * FROM users WHERE alerts=1 AND off=0').fetchall():
        u = {**dict(p), 'areas': json.loads(p['areas'] or '[]')}
        if not staff.can(u, 'diary'): continue
        w, a = mine(u); R = [r for r in c.execute(f'SELECT * FROM cases WHERE archived=0 AND {w} ORDER BY court,number', a) if r['next'] == day or r['id'] in L]; T = []
        for r in R:
            x = L.get(r['id']); T.append(label(r) + (f", room {x['room']}" if x and x['room'] else '') + (f", item {x['item']}" if x and x['item'] else '') + (f". {r['stage']}" if r['stage'] else '') + (f". The diary says {nice(r['next'])}, please check" if r['next'] and r['next'] != day else ''))
        out.append((u, T, loose if staff.main(u) else 0))
    return out


def tell(c, day, looked, base):
    """Sends the list to everyone who asked for it. Returns how many people were told."""
    m = store.get(c, 'mail'); W = store.get(c, 'chat'); n = 0; how = 'the diary and the hearing lists of the court' if looked else 'the diary only. The hearing lists of the court were not available'
    for u, T, loose in people(c, day):
        if not (T or loose or staff.main(u)): continue
        head = f"Hearings on {nice(day)}"; body = '\n'.join(f'{i}. {x}' for i, x in enumerate(T, 1)) or f"None found at {dt.datetime.now(store.IST).strftime('%I:%M %p').lstrip('0').lower()}."
        more = f"\n\n{loose} more {'entry has' if loose == 1 else 'entries have'} the name of an advocate but no case in the diary. Please check them in the diary." if loose else ''
        if mail.ready(m) and u['reach_mail']: mail.queue(c, u['reach_mail'], f"{head}: {len(T) or 'none found'}", f"{head}\n\n{body}{more}\n\nThis comes from {how}. Lists can change, so please look at the official cause list too.\n" + (f'\n{base}/admin#diary\n' if base else ''), ref='diary')
        if u['reach_phone'] and chat.linked(W): chat.hearings(c, u['reach_phone'], nice(day), T, body + more)
        n += 1
    return n


def claim(c, kind, day, again=1800):
    """True for one process only. A run that broke off is taken up again after 20 minutes."""
    c.execute('BEGIN IMMEDIATE')
    try:
        r = c.execute('SELECT * FROM runs WHERE kind=? AND day=?', (kind, day)).fetchone(); t = store.now(); ok = not r or r['state'] == 'again' and r['at'] <= t - again or r['state'] == 'busy' and r['at'] < t - 1200
        if ok: c.execute("INSERT INTO runs(kind,day,state,tried,at) VALUES(?,?,'busy',1,?) ON CONFLICT(kind,day) DO UPDATE SET state='busy',tried=tried+1,at=excluded.at", (kind, day, t))
        return ok
    finally: c.execute('COMMIT')


def finish(c, kind, day, state, **data): c.execute('UPDATE runs SET state=?,at=?,data=? WHERE kind=? AND day=?', (state, store.now(), json.dumps(data), kind, day))


def look(c, day, who, done=()):
    """Reads the hearing lists of one day for every name. Returns (names that are read, what went wrong)."""
    C = store.get(c, 'court'); done = list(done)
    if day not in ecourts.dates(c): return done, 'The hearing lists for this day are not out yet.'
    for n in C['names']:
        if n in done: continue
        note_lists(c, ecourts.lists(c, n, day, who), day, n); done.append(n)
    return done, ''


def evening(c, now, base):
    """At the chosen time for the next day. When the computer was off, the next morning still catches up."""
    C = store.get(c, 'court')
    if not C['alert']: return
    t = now.strftime('%H:%M'); day = now.date() + dt.timedelta(1) if t >= C['at'] else now.date() if t < '11:00' else None
    if not day: return
    d = day.isoformat(); late = t >= '21:30' or day == now.date()
    if not claim(c, 'evening', d): return
    data = json.loads(c.execute("SELECT data FROM runs WHERE kind='evening' AND day=?", (d,)).fetchone()['data']); done, why, want = data.get('done') or [], '', C['search'] and ecourts.ready(C) and C['names']
    if want:
        try: done, why = look(c, d, 'Evening list', done)
        except ecourts.No as e: why = str(e); done = [n for n in C['names'] if c.execute("SELECT 1 FROM listings WHERE day=? AND name=?", (d, n)).fetchone()]
        if why and not late: return finish(c, 'evening', d, 'again', done=done, why=why)
    finish(c, 'evening', d, 'done', done=done, why=why, told=tell(c, d, bool(want) and not why, base))


def weekly(c, now):
    C = store.get(c, 'court')
    if not (C['weekly'] and ecourts.ready(C) and C['names']) or now.hour < 6: return
    d = (now.date() - dt.timedelta(now.weekday())).isoformat()
    if not claim(c, 'week', d, 6 * 3600): return
    try: finish(c, 'week', d, 'done', **update_all(c, 'Weekly update'))
    except (ecourts.No, Bad) as e: finish(c, 'week', d, 'again', why=str(e))


def tick():
    c = store.connect()
    try:
        now = dt.datetime.now(store.IST); base = store.get(c, 'site')['address'].rstrip('/')
        for f in (lambda: evening(c, now, base), lambda: weekly(c, now), lambda: backup.daily(c, claim, finish)):
            try: f()
            except Exception: traceback.print_exc()
    finally: c.close()


# ---------- clients ----------
def status_on(c): return store.get(c, 'court')['page'] and c.execute("SELECT 1 FROM cases WHERE phone<>'' AND share=1 AND archived=0 LIMIT 1").fetchone() is not None


def lookup(c, no, phone):
    """The next date of the client's own cases: both the number of the case and their mobile number have to be right."""
    p = booking.phone(str(phone or '')); s = re.sub(r'[\s-]', '', str(no or '')).upper(); n = number(no); t = store.today().isoformat()
    R = c.execute("SELECT * FROM cases WHERE phone=? AND share=1 AND archived=0", (p,)).fetchall() if p and s else []
    R = [r for r in R if r['cnr'] and r['cnr'] == s or n and number(r['number']) == n or r['number'] and re.sub(r'[\s-]', '', r['number']).upper() == s]
    return [dict(number=r['number'] or r['cnr'], court=r['court'], decided=r['status'] == 'decided', next=r['next'] if r['next'] >= t and r['status'] != 'decided' else '', stage=r['stage'], at=max(r['checked'], c.execute('SELECT COALESCE(MAX(at),0) FROM hearings WHERE case_id=?', (r['id'],)).fetchone()[0], r['at'])) for r in R]
