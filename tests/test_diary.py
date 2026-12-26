"""Tests for the team, the case diary, the paid court data and the page for clients, against a stand-in for eCourtsIndia. No money is spent."""
import os, io, re, json, time, zipfile, threading, unittest, http.server, urllib.parse as up, concurrent.futures as cf, datetime as dt
from unittest import mock
from tests import test_server as base
from tests.test_server import Client, wipe, PW
from app import web, store, staff, diary, ecourts, sheet, mail, chat

LOG = []; S = {}
T = lambda n=0: (store.today() + dt.timedelta(n)).isoformat()
CNR = lambda n: f'RJHC02{n:06d}2024'
def entry(i, **k): return {**dict(id=i, date=T(1), caseNumber=[f'CRLMA/{i}/2024'], party='Meena Sample Vs. State of Rajasthan', judge=['Justice Sample'], courtNo='5', listingNo=14, status='ARGUMENTS', courtName='High Court, Jaipur', cnr=None), **k}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def out(s, o, code=200):
        b = json.dumps(o).encode(); s.send_response(code); s.send_header('Content-Length', str(len(b))); s.end_headers()
        try: s.wfile.write(b)
        except OSError: pass
    def go(s):
        raw = s.rfile.read(int(s.headers.get('Content-Length') or 0)); p, _, q = s.path.partition('?'); LOG.append((p, up.parse_qs(q), raw, s.headers.get('Authorization')))
        if S.get('slow'): time.sleep(S['slow'])
        if S.get('fail'): return s.out(dict(error=dict(code=S.get('code', 'X'))), S['fail'])
        if p.endswith('available-dates'): return s.out(dict(data=S['dates']))
        if p.endswith('causelist/search'): return s.out(dict(data=dict(results=S['lists'].get(up.parse_qs(q)['advocate'][0], []))))
        if p.endswith('v2/search'): return s.out(dict(data=dict(results=S['found'], hasNextPage=False)))
        if p.endswith('/refresh'): return s.out(dict(data=dict(status='QUEUED')), 202)
        if p.endswith('bulk-refresh-status'): return s.out(dict(data=dict(results=[dict(status='COMPLETED')])))
        if '/order-ai/' in p: return s.out(dict(data=dict(aiAnalysis=S['ai'])))
        if '/case/' in p: return s.out(dict(data=dict(courtCaseData=S['case'], entityInfo={})))
        s.out({}, 404)
    do_GET = do_POST = go


def xlsx(sheets):
    """A small workbook as Excel writes it, with shared words, dates as numbers and gaps."""
    from html import escape
    words = []; z = io.BytesIO(); f = zipfile.ZipFile(z, 'w'); idx = lambda w: words.index(w) if w in words else (words.append(w), len(words) - 1)[1]
    f.writestr('xl/workbook.xml', '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>' + ''.join(f'<sheet name="{n}" sheetId="{i}" r:id="r{i}"/>' for i, (n, _) in enumerate(sheets, 1)) + '</sheets></workbook>')
    f.writestr('xl/_rels/workbook.xml.rels', '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + ''.join(f'<Relationship Id="r{i}" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1)) + '</Relationships>')
    for i, (_, R) in enumerate(sheets, 1):
        f.writestr(f'xl/worksheets/sheet{i}.xml', '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>' + ''.join(f'<row r="{y}">' + ''.join(f'<c r="{chr(65 + x)}{y}"><v>{v}</v></c>' if isinstance(v, int) else f'<c r="{chr(65 + x)}{y}" t="s"><v>{idx(v)}</v></c>' for x, v in enumerate(r) if v != '') + '</row>' for y, r in enumerate(R, 1)) + '</sheetData></worksheet>')
    f.writestr('xl/sharedStrings.xml', '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' + ''.join(f'<si><t>{escape(w)}</t></si>' for w in words) + '</sst>'); f.close(); return z.getvalue()
HEADS = ['Case record (CNR)', 'Court', 'Subject', 'Kind of record', 'Appeared for', 'Status', 'Filed on', 'Next or last date', 'Registration no.', 'Filing no.', 'Petitioner', 'Respondent', 'Judge', 'Type code (source)']
num = lambda d: (dt.date.fromisoformat(d) - dt.date(1899, 12, 30)).days
def row(n, **k): r = dict(cnr=CNR(n), court='High Court, Jaipur', subject='Criminal', kind='Case', side='Petitioner', status='Pending', filed=num('2024-02-01'), next=num(T(9)), reg=f'{n}/2024', fil='', pet=f'Party {n} Sample', res='State', judge='', type='CRL_MA'); r.update(k); return list(r.values())


class Diary(unittest.TestCase):
    @classmethod
    def setUpClass(k):
        os.makedirs(store.UPLOADS, exist_ok=True); store.setup(); k.sv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=k.sv.serve_forever, daemon=True).start()
        ecourts.API = f'http://127.0.0.1:{k.sv.server_address[1]}/api/partner'; ecourts.WAIT = .2; k.o = Client(); k.v = Client('10.0.0.7', 'site.test')
        if k.o.a('setup', dict(name='Asha', email='a@example.com', password=PW))[0] != 200: wipe('hits'); assert k.o.a('login', dict(email='a@example.com', password=PW))[0] == 200
    @classmethod
    def tearDownClass(k): k.sv.shutdown(); k.sv.server_close(); base.shutil.rmtree(base.TMP, ignore_errors=True)
    def setUp(s):
        wipe('hits', 'resets', 'cases', 'listings', 'runs', 'spend', 'emails', "users WHERE email<>'a@example.com'", "settings WHERE k IN ('court','mail','chat','court_new','court_last','chat_seen','chat_last')"); LOG.clear(); S.clear(); S.update(dates=[T(1), T()], lists={}, found=[], case={}, ai=None); c = store.connect(); c.execute("UPDATE users SET alerts=0,reach_mail='',reach_phone=''"); c.close()
    def key(s, **k): c = store.connect(); store.put(c, 'court', {**store.get(c, 'court'), 'key': 'k' * 40, 'names': ['Asha Sample'], **k}); c.close()
    def sql(s, q, *a): c = store.connect(); r = [dict(x) for x in c.execute(q, a)]; c.close(); return r
    def person(s, role, sid=None, **k):
        sid = sid or role + '.one'; r = s.o.a('users', dict(name=role.title() + ' Sample', email=sid, role=role, password=PW, **k)); s.assertEqual(r[0], 200, r); p = Client('10.1.0.' + str(len(sid))); s.assertEqual(p.a('login', dict(email=sid, password=PW))[0], 200)
        p.uid = next(u['id'] for u in r[1]['users'] if u['email'] == sid); s.assertEqual(p.a('password', dict(old=PW, password=PW + ' new'))[0], 200); return p
    def case(s, n=1, by=None, **k): r = (by or s.o).a('diary/case', {**dict(cnr=CNR(n), number=f'CRLMA {n}/2024', court='High Court, Jaipur', petitioner='Meena Sample', respondent='State of Rajasthan', next=T(1)), **k}); s.assertEqual(r[0], 200, r); return r[1]['id']
    def act(s, i, by=None, **f): return (by or s.o).a(f'diary/case/{i}', f)

    # ---------- team ----------
    ALL = [('GET', x) for x in ('requests', 'slots', 'messages', 'content', 'versions', 'insights', 'news', 'news.csv', 'booking', 'diary', 'users', 'mail', 'launch', 'backup', 'translate', 'google', 'chat', 'search', 'court', 'something/new')] + [('PUT', x) for x in ('content', 'booking', 'news', 'mail', 'launch', 'translate', 'google', 'chat', 'search', 'court')] + [('POST', x) for x in ('requests/YA-1', 'messages/1', 'publish', 'hindi', 'hindi/keep', 'discard', 'versions/1/restore', 'news/send', 'news/1/delete', 'mail/test', 'mail/1/send', 'upload', 'import', 'users', 'users/1', 'court', 'diary/case', 'diary/import', 'diary/save', 'diary/cnr', 'diary/found', 'diary/listing/1')]
    def test_every_route_and_role(s):
        no = lambda who: {f'{m} {p}' for m, p in s.ALL if who.a(p, None if m == 'GET' else {}, m)[0] == 403}; every = {f'{m} {p}' for m, p in s.ALL}
        meet = {'GET requests', 'GET slots', 'GET messages', 'GET booking', 'POST requests/YA-1', 'POST messages/1'}; web_ = {'GET content', 'GET versions', 'PUT content', 'POST hindi', 'POST hindi/keep', 'POST discard', 'POST versions/1/restore', 'POST upload'}; news = {'GET news', 'GET news.csv', 'PUT news', 'POST news/send', 'POST news/1/delete'}
        s.assertEqual(every - no(s.person('junior')), meet | {'GET diary', 'POST diary/case'}); s.assertEqual(every - no(s.person('clerk')), {'GET diary'}); s.assertEqual(every - no(s.person('helper')), web_ | news)
        s.assertEqual(every - no(s.person('clerk', 'c.two', areas=['times', 'publish', 'nonsense', 'setup'])), {'GET booking', 'PUT booking', 'POST publish'} | web_); s.assertEqual(s.person('main', 'm.two').a('users')[0], 200)
        s.assertFalse([p for m, p in s.ALL if m == 'GET' and Client('10.9.9.9').a(p)[0] != 401], 'nothing without a sign-in')
    def test_home_shows_only_their_numbers(s):
        c = s.person('clerk').a('home')[1]; s.assertEqual(set(c), {'live', 'temporary', 'diary'}); h = s.person('helper').a('home')[1]; s.assertNotIn('messages', h); s.assertTrue(all(x['to'].startswith('content') for x in h['needs'])); s.assertIn('check', s.o.a('home')[1]['diary']); s.assertNotIn('check', c['diary'])
    def test_first_password_and_drafts(s):
        s.o.a('users', dict(name='Ravi', email='ravi.clerk', role='clerk', password=PW)); r = Client('10.2.0.1'); s.assertEqual(r.a('login', dict(email='RAVI.clerk', password=PW))[0], 200); x = r.a('diary'); s.assertEqual((x[0], x[1].get('fresh')), (403, True)); s.assertEqual(r.a('state')[1]['user']['fresh'], 1)
        s.assertEqual(r.a('password', dict(old=PW, password=PW))[0], 422); s.assertEqual(r.a('password', dict(old=PW, password=PW + '!'))[0], 200); s.assertEqual(r.a('diary')[0], 200)
        c = store.connect(); d, rev, _ = store.draft(c); d['site']['name'][0] = 'Secret draft name'; store.save_draft(c, d, rev, 'x'); c.close(); s.assertNotIn(b'Secret draft name', r('/?draft=1')[1]); s.assertIn(b'Secret draft name', s.person('helper')('/?draft=1')[1]); wipe('draft')
    def test_changes_sign_out_and_one_main_stays(s):
        j = s.person('junior'); U = {u['email']: u for u in s.o.a('users')[1]['users']}; me = U['a@example.com']['id']; go = lambda i, **f: s.o.a(f'users/{i}', f)[0]; base_ = dict(name='J', email='junior.one', role='clerk')
        s.assertNotIn('pass', U['junior.one']); s.assertEqual(go(j.uid, act='edit', **{**base_, 'name': 'Ju'}), 200); s.assertEqual(j.a('diary')[0], 401)
        for a in ('remove', 'pause', 'password'): s.assertEqual(go(me, act=a, password=PW), 422)
        s.assertEqual(go(me, act='edit', name='Asha', email='a@example.com', role='clerk'), 422); s.assertEqual(go(j.uid, act='edit', name='Ju', email='a@example.com', role='clerk'), 422); s.assertEqual(go(j.uid, act='nonsense'), 422); s.assertEqual(go(999, act='remove'), 422)
        s.assertEqual(go(j.uid, act='pause'), 200); s.assertEqual(j.a('login', dict(email='junior.one', password=PW + ' new'))[0], 403); s.assertEqual(go(j.uid, act='resume'), 200); s.assertEqual(j.a('login', dict(email='junior.one', password=PW + ' new'))[0], 200)
        s.assertEqual(go(j.uid, act='password', password='short'), 422); s.assertEqual(go(j.uid, act='password', password=PW), 200); s.assertEqual(j.a('state')[1]['user'], None); s.assertEqual(go(j.uid, act='remove'), 200)
        m = s.person('main', 'm.two'); s.assertEqual(m.a(f'users/{me}', dict(act='pause'))[0], 200)
        s.assertEqual(m.a(f'users/{m.uid}', dict(act='edit', name='Mm', email='m.two', role='junior'))[0], 422, 'the last one stays'); s.assertEqual(m.a(f'users/{me}', dict(act='resume'))[0], 200); s.assertEqual(s.o.a('login', dict(email='a@example.com', password=PW))[0], 200)
        for bad in (dict(name='X', email='ok.id', role='clerk'), dict(name='Xy', email='a b', role='clerk'), dict(name='Xy', email='ok.id', role='boss'), dict(name='Xy', email='ok.id', role='clerk', reach_phone='12')): s.assertEqual(s.o.a('users', {**bad, 'password': PW})[0], 422)

    def test_forgotten_password(s):
        st = Client('10.5.0.1'); s.assertFalse(st.a('state')[1]['reset']); s.assertEqual(st.a('forgot', dict(email='a@example.com'))[0], 409); s.reader(); s.assertTrue(st.a('state')[1]['reset']); sent = []
        j = s.person('junior', reach_mail='j@example.com'); s.person('clerk'); NEW = 'a brand new one'
        def code(sid, ip='10.5.0.2'):
            n = len(sent); r = Client(ip).a('forgot', dict(email=sid)); end = time.time() + 3
            while len(sent) == n and time.time() < end and sid == 'junior.one': time.sleep(.02)
            return r, sent[-1] if len(sent) > n else None
        with mock.patch.object(mail, 'deliver', lambda m, to, sub, body, *a: sent.append((to, sub, body))):
            r, m = code('junior.one'); s.assertEqual((r[0], m[0]), (200, 'j@example.com')); c1 = re.search(r'\b(\d{6})\b', m[2])[1]; A = [code(x, f'10.5.1.{i}')[0] for i, x in enumerate(('nobody.here', 'clerk.one'))]; s.assertEqual([a[:2] for a in A], [(200, dict(ok=True))] * 2, 'the same answer for everyone'); time.sleep(.2); s.assertEqual(len(sent), 1)
            time.sleep(.1); s.assertNotIn(c1, json.dumps(s.sql('SELECT * FROM emails') + s.sql('SELECT * FROM resets')), 'the code is not kept anywhere')
            go = lambda code, pw=NEW, sid='junior.one', ip='10.5.2.1': (lambda k: (k.a('reset', dict(email=sid, code=code, password=pw)), k))(Client(ip))
            c2 = re.search(r'\b(\d{6})\b', code('junior.one')[1][2])[1]
            if c1 != c2: s.assertEqual(go(c1)[0][0], 403, 'only the newest code works')
            s.assertEqual(go(c2, 'short')[0][0], 422); s.assertEqual(go(c2, sid='clerk.one')[0][0], 403); r, k = go(f'{c2[:3]} {c2[3:]}'); s.assertEqual(r[0], 200, r); s.assertEqual(k.a('diary')[0], 200); s.assertEqual(j.a('diary')[0], 401, 'other devices are signed out'); s.assertEqual(go(c2)[0][0], 403, 'it works once')
            s.assertEqual(j.a('login', dict(email='junior.one', password=PW + ' new'))[0], 403); s.assertEqual(j.a('login', dict(email='junior.one', password=NEW))[0], 200)
            c3 = re.search(r'\b(\d{6})\b', code('junior.one')[1][2])[1]; bad = '000000' if c3 != '000000' else '111111'; s.assertEqual([go(bad, ip=f'10.5.3.{i}')[0][0] for i in range(5)], [403] * 5); s.assertEqual(go(c3, ip='10.5.3.9')[0][0], 403, 'five tries only'); s.assertEqual(code('junior.one', '10.5.4.1')[0][0], 429)
            wipe('hits'); c4 = re.search(r'\b(\d{6})\b', code('junior.one')[1][2])[1]; s.sql('UPDATE resets SET expires=1'); s.assertEqual(go(c4)[0][0], 403, 'it expires'); wipe('hits'); s.assertEqual([go('1', ip='10.5.6.1')[0][0] for _ in range(16)][-1], 429)
            wipe('hits'); s.o.a(f'users/{j.uid}', dict(act='pause')); n = len(sent); code('nobody'); Client('10.5.7.1').a('forgot', dict(email='junior.one')); time.sleep(.3); s.assertEqual(len(sent), n, 'nothing for a paused person')

    # ---------- diary ----------
    def test_own_cases_only(s):
        a, b = s.case(1), s.case(2); j = s.person('junior', cases='own'); s.assertEqual(j.a('diary')[1]['cases'], []); s.assertEqual(s.act(a, act='people', people=[j.uid])[0], 200)
        d = j.a('diary')[1]; s.assertEqual([x['id'] for x in d['cases']], [a]); s.assertEqual({h['case_id'] for h in d['hearings']}, {a}); s.assertEqual(j.a('home')[1]['diary']['tomorrow'], 1); s.assertNotIn('court', d)
        s.assertEqual(j.a(f'diary/case/{b}')[0], 422); s.assertEqual(s.act(b, j, act='save', number='X')[0], 422); s.assertEqual(s.act(a, j, act='people', people=[])[0], 403); s.assertEqual(s.act(a, j, act='delete')[0], 403); s.assertEqual(s.act(a, j, act='check')[0], 403)
        n = s.case(3, j); s.assertEqual({x['id'] for x in j.a('diary')[1]['cases']}, {a, n}); s.assertEqual(s.act(a, act='people', people=[])[0], 200); s.assertEqual(j.a(f'diary/case/{a}')[0], 422)
    def test_clerk_sees_and_does_little(s):
        i = s.case(1, client='Meena Sample', phone='98765 43210', notes='Private words'); k = s.person('clerk'); r = k.a(f'diary/case/{i}')[1]; t = json.dumps([r, k.a('diary')[1]]); s.assertNotIn('9876543210', t); s.assertNotIn('Private words', t); s.assertNotIn('client', r['case'])
        for a in ('save', 'archive', 'people', 'delete', 'check', 'order'): s.assertEqual(s.act(i, k, act=a)[0], 403, a)
        s.assertEqual(s.act(i, k, act='result', day=T(), result='Adjourned', next=T(8), purpose='Arguments')[0], 200); x = s.o.a(f'diary/case/{i}')[1]['case']; s.assertEqual((x['next'], x['stage'], x['last'], x['notes']), (T(8), 'Arguments', T(), 'Private words'))
    def test_dates(s):
        i = s.case(1); H = lambda: {h['day']: h['result'] for h in s.o.a(f'diary/case/{i}')[1]['hearings']}; s.assertEqual(H(), {T(1): ''}); s.act(i, act='next', next=T(5)); s.assertEqual(H(), {T(5): ''}, 'a date that has not come is replaced')
        s.sql("UPDATE cases SET next=?", T(-3)); s.sql("UPDATE hearings SET day=?", T(-3)); s.assertEqual(s.o.a('home')[1]['diary']['missing'], 1); s.act(i, act='next', next=T(6)); s.assertEqual(H(), {T(6): '', T(-3): ''}, 'one that has passed stays')
        s.assertEqual(s.act(i, act='result', day=T(-3), result='Heard')[1]['case']['next'], T(6)); s.assertEqual(s.o.a('home')[1]['diary']['missing'], 0)
        for bad in (dict(act='next', next=T(-1)), dict(act='next', next='2027-02-31'), dict(act='result', day=T(1), result='x'), dict(act='result', day=T(), result=''), dict(act='result', day=T(), result='x', next=T()), dict(act='result', result='x')): s.assertEqual(s.act(i, **bad)[0], 422, bad)
        r = s.act(i, act='result', day=T(), result='Dismissed', decided=True)[1]['case']; s.assertEqual((r['status'], r['next'], r['decided']), ('decided', '', T())); s.assertEqual(s.act(i, act='archive')[1]['case']['archived'], 1); s.assertEqual(s.act(i, act='delete')[0], 200); s.assertEqual(s.sql('SELECT * FROM hearings'), [])
    def test_new_case_checks(s):
        s.case(1); go = lambda **f: s.o.a('diary/case', f)[0]; s.assertEqual(go(cnr=CNR(1)), 422); s.assertEqual(go(petitioner='A'), 422); s.assertEqual(go(cnr='RJ12'), 422); s.assertEqual(go(number='1/2024', phone='123'), 422); s.assertEqual(go(number='1/2024', next='x'), 422); s.assertEqual(go(cnr=CNR(2).lower()), 200); s.assertEqual(go(number='5/2024'), 200); s.assertEqual(go(number='6/2024'), 200)
        i = s.case(9); s.assertEqual(s.act(i, act='save', cnr=CNR(1))[0], 422); s.assertEqual(s.act(i, act='save', cnr='', number='')[0], 422); s.assertEqual(s.act(i, act='save', stage='Evidence')[1]['case']['number'], 'CRLMA 9/2024'); s.assertEqual(s.o.a('diary/case', b'[1]')[0], 400)

    # ---------- import ----------
    def test_import(s):
        s.case(1); f = xlsx([('Read first', [['Hello']]), ('Asha', [HEADS, row(1), row(2), row(3, status='Disposed', next=num('2020-01-01')), row(4, kind='Application'), row(2), row(5, reg='', fil='77/2024'), row(6, next='')]), ('Same person - check', [HEADS, row(7)])])
        r = s.o.a('diary/import', f); s.assertEqual(r[0], 200, r); A, B = r[1]['sheets']; s.assertEqual((A['name'], A['check'], B['check']), ('Asha', False, True)); R = A['rows']; s.assertEqual([x['have'] for x in R], [True, False, False, False, True, False, False]); s.assertEqual([x['part'] for x in R][3], True)
        s.assertEqual((R[1]['next'], R[1]['filed'], R[1]['number'], R[2]['status'], R[5]['number']), (T(9), '2024-02-01', 'CRL MA 2/2024', 'decided', 'CRL MA filing 77/2024'))
        s.assertEqual(s.o.a('diary/save', dict(rows=R))[1], dict(added=5, had=2, bad=0)); s.assertEqual(s.o.a('diary/save', dict(rows=R))[1], dict(added=0, had=7, bad=0)); x = {c['cnr']: c for c in s.o.a('diary')[1]['cases']}; s.assertEqual(x[CNR(2)]['next'], T(9)); s.assertNotIn('next', x[CNR(3)]); s.assertEqual(x[CNR(3)]['last'], '2020-01-01'); s.assertEqual(s.o.a('home')[1]['diary']['missing'], 0)
        s.assertEqual(s.o.a('diary/save', dict(rows=[dict(cnr='bad', number='x')]))[1]['bad'], 1); s.assertEqual(s.o.a('diary/save', dict(rows='x'))[0], 422)
    def test_import_files(s):
        c = 'CNR,Case number,Court,Petitioner,Next date\n,12/2025,"District Court, Jaipur",Ravi Sample,05/03/2031\n'; r = s.o.a('diary/import', c.encode())[1]['sheets'][0]['rows'][0]; s.assertEqual((r['number'], r['court'], r['next']), ('12/2025', 'District Court, Jaipur', '2031-03-05'))
        good = xlsx([('A', [HEADS, row(1)])]); evil = io.BytesIO(); z = zipfile.ZipFile(evil, 'w'); [z.writestr(n, b'<!DOCTYPE x [<!ENTITY a "b">]><x/>') for n in ('xl/workbook.xml', 'xl/_rels/workbook.xml.rels')]; z.close()
        for bad in (b'', b'\xff\xd8\xff\xe0' + b'\0' * 50, good[:300], b'PK\x03\x04junk', evil.getvalue(), b'Hello,World\n1,2', b'\xd0\xcf\x11\xe0old', xlsx([('A', [['CNR', 'Court', 'Judge']])])): s.assertEqual(s.o.a('diary/import', bad)[0], 422, bad[:20])
        t = time.time(); big = s.o.a('diary/import', xlsx([('A', [HEADS] + [row(i) for i in range(3000)])]))[1]['sheets'][0]['rows']; s.assertEqual(len(big), 3000); [s.assertEqual(s.o.a('diary/save', dict(rows=big[i:i + 1000]))[1]['added'], 1000) for i in (0, 1000, 2000)]; s.assertEqual(len(s.o.a('diary')[1]['cases']), 3000); s.assertLess(time.time() - t, 25)
    def test_trial_address(s):
        with mock.patch.object(web, 'RENDER', True):
            for p, b in (('diary/import', b'x'), ('diary/save', dict(rows=[])), ('diary/cnr', dict(cnr=CNR(1)))): r = s.o.a(p, b); s.assertEqual((r[0], 'trial' in r[1]['error']), (422, True))
            s.assertTrue(s.o.a('diary')[1]['trial']); C = s.o.a('court')[1]; s.assertEqual(s.o.a('court', {**C['court'], 'key': 'k' * 40}, 'PUT')[0], 422)

    # ---------- money ----------
    def paid(s): c = store.connect(); u = ecourts.used(c); c.close(); return u['month']
    def test_key_stays_here(s):
        C = s.o.a('court')[1]['court']; r = s.o.a('court', {**C, 'key': 'secret-key-1234567890', 'names': ['Asha Sample', ' ']}, 'PUT'); s.assertEqual(r[0], 200, r); s.assertTrue(r[1]['saved']); s.assertNotIn('secret-key', json.dumps(r[1])); s.assertEqual(r[1]['court']['names'], ['Asha Sample'])
        s.o.a('court', {**r[1]['court'], 'month': 300}, 'PUT'); x = s.o.a('court', dict(act='test'))[1]; s.assertIn('The key works', x['said']); s.assertEqual(LOG[-1][3], 'Bearer secret-key-1234567890'); s.assertEqual((s.paid(), x['court']['month']), (0, 300))
        for bad in (dict(month='x'), dict(day=-1), dict(at='23:00'), dict(at='x'), dict(names=['Al']), dict(key='short'), dict(state='R'), dict(prices=dict(list=0))): s.assertEqual(s.o.a('court', {**C, **bad}, 'PUT')[0], 422, bad)
        s.assertFalse(s.o.a('court', dict(act='forget'))[1]['saved']); s.assertEqual(s.o.a('court', dict(act='test'))[0], 422)
    def test_limits_hold_at_the_same_moment(s):
        s.key(day=20, month=500); i = s.case(1); o = [s.sql('INSERT INTO orders(case_id,file,at) VALUES(?,?,1) RETURNING id', i, f'o-{n}.pdf')[0]['id'] for n in range(12)]; S.update(ai=dict(summary='All good'), slow=.2)
        with cf.ThreadPoolExecutor(12) as e: R = [r[0] for r in e.map(lambda x: s.act(i, act='order', id=x), o)]
        s.assertEqual((R.count(200), R.count(422)), (2, 10)); s.assertEqual(s.paid(), 1500); s.assertEqual(len(LOG), 2); S['slow'] = 0
        done = next(x for x in s.o.a(f'diary/case/{i}')[1]['orders'] if x['summary']); s.assertIn('All good', done['summary']); n = len(LOG); s.assertEqual(s.act(i, act='order', id=done['id'])[0], 200); s.assertEqual(len(LOG), n, 'never paid for twice')
        s.key(month=1, day=50); r = s.act(i, act='check'); s.assertEqual(r[0], 422); s.assertIn('limit', r[1]['error']); s.assertEqual(len(LOG), n)
    def test_what_costs_nothing(s):
        s.key(); i = s.case(1); o = s.sql("INSERT INTO orders(case_id,file,at) VALUES(?,'a.pdf',1) RETURNING id", i)[0]['id']
        s.assertIn('cost nothing', s.act(i, act='order', id=o)[1]['error']); s.assertEqual(s.paid(), 0)
        for code, word in ((401, 'key'), (402, 'credit'), (403, 'paused'), (429, 'minute'), (500, 'error 500'), (524, 'cost nothing')): S['fail'] = code; r = s.act(i, act='order', id=o); s.assertEqual(r[0], 422); s.assertIn(word, r[1]['error'])
        s.assertEqual(s.paid(), 0); s.assertEqual(s.o.a('court')[1]['last']['error'], r[1]['error']); S['fail'] = 0; S['slow'] = 1.2; c = store.connect()
        with s.assertRaises(ecourts.No): ecourts.pay(c, 'list', 'x', 'me', 'causelist/search', dict(advocate='A'), timeout=.3)
        c.close(); s.assertEqual(s.paid(), 300, 'no answer in time: counted, to be safe'); s.assertEqual(s.sql('SELECT state FROM spend ORDER BY id DESC LIMIT 1')[0]['state'], 'spent')
    def test_check_one_case(s):
        s.key(); i = s.case(1, next=T(3), judge=''); S['case'] = dict(cnr=CNR(1), caseStatus='PENDING', nextHearingDate=T(7), judges=['Justice Sample'], purpose='Final hearing', courtName='Another name', interimOrders=[dict(orderDate='2024-05-01', description='COPY OF ORDER', orderUrl='order-1.pdf'), dict(orderUrl='../../x')])
        r = s.act(i, act='check')[1]; s.assertEqual((r['case']['next'], r['case']['court_next'], r['case']['judge'], r['case']['court']), (T(3), T(7), 'Justice Sample', 'High Court, Jaipur')); s.assertEqual([x['file'] for x in r['orders']], ['order-1.pdf']); s.assertEqual(s.paid(), 165); s.act(i, act='check'); s.assertEqual(s.paid(), 315, 'a fresh copy is asked once an hour')
        s.assertEqual(s.act(i, act='keep')[1]['case']['court_next'], ''); s.act(i, act='check'); r = s.act(i, act='take')[1]['case']; s.assertEqual((r['next'], r['next_by'], r['court_next']), (T(7), 'court', '')); S['case'].update(nextHearingDate=T(9)); s.assertEqual(s.act(i, act='check')[1]['case']['next'], T(9), 'a date of the court follows the court')
        S['case'].update(caseStatus='DISPOSED', decisionDate=T(-1)); s.assertEqual(s.act(i, act='check')[1]['case']['status'], 'decided')
        S['case'] = dict(caseStatus='PENDING', nextHearingDate=T(4), petitioners=['A Sample'], respondents=['B', 'C'], registrationNumber='7/2024', caseTypeRaw='CRLMA', courtName='High Court'); n = s.o.a('diary/cnr', dict(cnr=CNR(7)))[1]['id']; x = s.o.a(f'diary/case/{n}')[1]['case']; s.assertEqual((x['number'], x['respondent'], x['next']), ('CRLMA 7/2024', 'B, C', T(4))); p = s.paid(); s.assertEqual(s.o.a('diary/cnr', dict(cnr=CNR(7)))[0], 422); s.assertEqual(s.paid(), p)
    def test_weekly_update(s):
        s.key(weekly=True); a, b, d = s.case(1, next=''), s.case(2), s.case(3); S['found'] = [dict(cnr=CNR(n), caseStatus='PENDING', nextHearingDate=T(n + 3), caseType='CRLMA', registrationNumber=f'{n}/2024', petitioners=['P']) for n in (1, 2, 8)]; r = s.o.a('court', dict(act='update'))[1]; s.assertIn('2 cases updated. 1 pending', r['said']); s.assertEqual(s.paid(), 60)
        x = {c['id']: c for c in s.o.a('diary')[1]['cases']}; s.assertEqual((x[a]['next'], x[b]['next'], x[b]['court_next']), (T(4), T(1), T(5))); s.assertFalse(any(c.get('gone') for c in x.values()))
        F = s.o.a('diary/found', {})[1]['sheets'][0]['rows']; s.assertEqual([(q['cnr'], q['have']) for q in F], [(CNR(8), False)]); s.assertEqual(s.o.a('diary/save', dict(rows=F))[1]['added'], 1)
        time.sleep(1.1); S['found'].pop(1); c = store.connect(); now = dt.datetime.combine(store.today(), dt.time(9), store.IST); diary.weekly(c, now); diary.weekly(c, now); c.close(); s.assertEqual(s.paid(), 120, 'once a week'); s.assertEqual([q['id'] for q in s.o.a('diary')[1]['cases'] if q.get('gone')], [b])

    # ---------- the evening list ----------
    def run_at(s, h, m=0, day=0): c = store.connect(); diary.evening(c, dt.datetime.combine(store.today() + dt.timedelta(day), dt.time(h, m), store.IST), 'https://x.test'); c.close()
    def reader(s, **k): u = s.sql("UPDATE users SET alerts=1,reach_mail='a@example.com' WHERE email='a@example.com' RETURNING id")[0]['id']; c = store.connect(); store.put(c, 'mail', {**store.get(c, 'mail'), 'host': '127.0.0.1', 'port': 1, 'sender': 'o@example.com'}); c.close(); return u
    def mails(s): return s.sql("SELECT to_addr,subject,body FROM emails WHERE ref='diary' ORDER BY id")
    def test_evening(s):
        s.key(alert=True, search=True); s.reader(); a, b = s.case(1), s.case(2, next=T(4), petitioner='Someone Else'); s.case(3, next=T(6), petitioner='Unrelated Person'); j = s.person('junior', cases='own', alerts=True, reach_mail='j@example.com'); s.act(b, act='people', people=[j.uid])
        S['lists'] = {'Asha Sample': [entry(1), entry(2, cnr=CNR(2)), entry(3), entry(99, party='Nobody Known Vs. X'), entry(98, date=T(2))]}; s.run_at(18, 59); s.assertEqual(LOG, []); s.run_at(19); s.run_at(19, 5); s.run_at(20)
        M = s.mails(); s.assertEqual([m['to_addr'] for m in M], ['a@example.com', 'j@example.com']); s.assertEqual(s.paid(), 300); A, J = M[0]['body'], M[1]['body']; s.assertIn('CRLMA 1/2024', A); s.assertIn('room 5, item 14', A); s.assertIn('please check', A); s.assertIn('2 more entries', A); s.assertNotIn('CRLMA 1/2024', J); s.assertIn('CRLMA 2/2024', J); s.assertNotIn('more entr', J); s.assertNotIn('Meena', A, 'no names of parties')
        D = s.o.a('diary')[1]; s.assertEqual(len([x for x in D['listings'] if not x['case_id']]), 2); s.assertEqual(next(c for c in D['cases'] if c['id'] == b)['court_next'], T(1)); s.assertEqual(j.a('diary')[1]['listings'][0]['case_id'], b); s.assertEqual(len(j.a('diary')[1]['listings']), 1)
        x = {l['number']: l['id'] for l in D['listings'] if not l['case_id']}; s.assertEqual(s.o.a(f"diary/listing/{x['CRLMA/3/2024']}", dict(act='no'))[0], 200); n = s.o.a(f"diary/listing/{x['CRLMA/99/2024']}", dict(act='add'))[1]['id']; q = s.o.a(f'diary/case/{n}')[1]['case']; s.assertEqual((q['petitioner'], q['respondent'], q['next']), ('Nobody Known', 'X', T(1)))
    def test_evening_lists_come_late(s):
        s.key(alert=True, search=True); s.reader(); s.case(1); S['dates'] = [T()]; s.run_at(19); s.assertEqual((s.paid(), s.mails()), (0, [])); s.run_at(19, 5); s.assertEqual(len(LOG), 1, 'not again within half an hour'); s.sql('UPDATE runs SET at=at-1900'); S['dates'].append(T(1)); s.run_at(19, 40); s.assertEqual((s.paid(), len(s.mails())), (300, 1))
    def test_evening_without_lists_or_key(s):
        s.key(alert=True, search=True); s.reader(); s.case(1); S['fail'] = 500; s.run_at(21, 40); s.assertIn('the diary only', s.mails()[0]['body']); s.assertIn('CRLMA 1/2024', s.mails()[0]['body'])
    def test_evening_catches_up(s):
        s.key(alert=True); s.reader(); s.run_at(12); s.assertEqual(s.mails(), []); i = s.case(1, next=T()); s.run_at(8); s.run_at(9); s.assertEqual(len(s.mails()), 1); s.assertIn('CRLMA 1/2024', s.mails()[0]['body']); s.sql('DELETE FROM cases'); s.run_at(20); s.assertRegex(s.mails()[1]['body'], r'None found at \d+:\d\d [ap]m')
    def test_evening_claimed_once(s):
        def go(_): c = store.connect(); r = diary.claim(c, 'evening', T(1)); c.close(); return r
        with cf.ThreadPoolExecutor(8) as e: s.assertEqual(sum(e.map(go, range(16))), 1)
        s.sql('UPDATE runs SET at=at-1300'); s.assertTrue(go(0), 'a run that broke off is taken up again')
    def test_whatsapp_list_gives_no_rights(s):
        W = dict(on=True, phone_id='1', token='t', people=[], secret='s'); sent = []; c = store.connect(); store.put(c, 'chat', {**store.get(c, 'chat'), **W}); c.close(); s.key(alert=True); s.sql("UPDATE users SET alerts=1,reach_phone='9876500000' WHERE email='a@example.com'"); s.case(1)
        with mock.patch.object(chat, 'call', lambda W, p, b=None: sent.append(b)):
            s.run_at(19); end = time.time() + 5
            while not sent and time.time() < end: time.sleep(.05)
            P = [x['text'] for x in sent[0]['template']['components'][0]['parameters']]; s.assertEqual((sent[0]['to'], sent[0]['template']['name'], P[1]), ('+919876500000', 'office_hearings', '1')); s.assertIn('CRLMA 1/2024', P[2]); s.assertFalse(any('\n' in x for x in P)); s.assertNotIn('Meena', str(sent)); sent.clear()
            c = store.connect(); chat.incoming(c, dict(entry=[dict(changes=[dict(value=dict(metadata=dict(phone_number_id='1'), messages=[{'id': 'm1', 'from': '919876500000', 'text': dict(body='hi')}]))])]), '', web.decide); c.close(); s.assertEqual(sent, [])

    # ---------- clients ----------
    def test_client_page(s):
        s.assertEqual(s.v('/case')[0], 404); s.assertNotIn(b'href="/case"', s.v('/')[1]); i = s.case(1, phone='+91 98765 43210', client='Meena Sample', notes='Private words', stage='Arguments', side='Petitioner'); s.case(2, phone='9876511111'); s.assertEqual(s.v('/case')[0], 200); s.assertEqual(s.v('/hi/case')[0], 200); s.assertIn(b'href="/case"', s.v('/')[1])
        go = lambda no, ph='9876543210', ip='10.3.0.1': Client(ip, 'site.test')('/api/case', dict(no=no, phone=ph)); r = go('crlma 1 / 2024'); s.assertEqual(r[0], 200, r); s.assertEqual(set(r[1]['cases'][0]), {'number', 'court', 'decided', 'next', 'stage', 'at'}); s.assertEqual(r[1]['cases'][0]['next'], T(1)); s.assertNotIn('Meena', json.dumps(r[1]))
        for k, no in enumerate((CNR(1), CNR(1).lower(), '1/2024', 'CRLMA/1/2024', 'crlma 1 of 2024')): s.assertEqual(go(no, ip=f'10.3.1.{k}')[0], 200, no)
        A = [go('1/2024', '9876511111', '10.3.2.1'), go('77/2024', ip='10.3.2.2'), go('', ip='10.3.2.3'), go('1/2024', '', '10.3.2.4'), go('2/2024', ip='10.3.2.5'), go('2024', ip='10.3.2.6'), go('%', ip='10.3.2.7')]; s.assertEqual({(a[0], json.dumps(a[1])) for a in A}, {(404, '{"error": "nocase"}')}, 'one answer for every mistake')
        s.act(i, act='save', share=False); s.assertEqual(go('1/2024', ip='10.3.4.1')[0], 404); s.act(i, act='save', share=True); C = s.o.a('court')[1]['court']; s.o.a('court', {**C, 'page': False}, 'PUT'); s.assertEqual(go('1/2024', ip='10.3.4.2')[0], 404); s.assertEqual(s.v('/case')[0], 404)
    def test_client_page_tries(s):
        s.case(1, phone='9876543210'); R = [Client('10.4.0.1', 'site.test')('/api/case', dict(no=f'{n}/2024', phone='9876599999'))[0] for n in range(2, 14)]; s.assertEqual(R, [404] * 10 + [429] * 2); R = [Client(f'10.4.1.{n}', 'site.test')('/api/case', dict(no=f'{n}/2023', phone='9876543210'))[0] for n in range(22)]; s.assertEqual(R[-1], 429, 'one mobile number cannot be tried from many places')

    def test_older_data_keeps_its_sign_ins(s):
        import sqlite3, tempfile
        d = tempfile.mkdtemp(); c = sqlite3.connect(os.path.join(d, 'site.db')); c.executescript("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL COLLATE NOCASE, pass TEXT NOT NULL, at INTEGER NOT NULL); INSERT INTO users(name,email,pass,at) VALUES('Old','old@example.com','x:y',1)"); c.commit(); c.close()
        with mock.patch.object(store, 'DATA', d), mock.patch.object(store, 'UPLOADS', os.path.join(d, 'uploads')): store.setup(); store.setup(); c = store.connect(); r = staff.show(c.execute('SELECT * FROM users').fetchone()); c.close()
        s.assertEqual((r['role'], r['off'], r['fresh'], r['cases']), ('main', False, False, 'all')); base.shutil.rmtree(d, ignore_errors=True)


if __name__ == '__main__': unittest.main()
