"""Server tests. Run: python -m unittest tests.test_server    (uses a temporary data folder, never the real one)"""
import os, sys, io, json, tempfile, shutil, threading, socketserver, time, zipfile, unittest, concurrent.futures as cf, datetime as dt
TMP = tempfile.mkdtemp(prefix='ya-unit-'); os.environ['YA_DATA'] = TMP
from app import web, store, booking, content, pages
JPG = b'\xff\xd8\xff\xe0' + b'0' * 200
PW = 'correct horse 9'


class Client:
    def __init__(s, ip='127.0.0.1', host='localhost:8080'): s.cookie, s.ip, s.host = '', ip, host
    def __call__(s, path, body=None, method=None, **h):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode() if body is not None else b''
        p, _, q = path.partition('?'); out = {}
        env = dict(PATH_INFO=p.encode().decode('latin1'), QUERY_STRING=q, REQUEST_METHOD=method or ('POST' if body is not None else 'GET'), REMOTE_ADDR=s.ip, HTTP_HOST=s.host, CONTENT_LENGTH=str(len(raw)), CONTENT_TYPE='application/json', HTTP_COOKIE=s.cookie, HTTP_X_YA='1', **{'wsgi.input': io.BytesIO(raw), 'wsgi.url_scheme': 'http'}); env.update(h)
        r = b''.join(web.application(env, lambda st, H: out.update(code=int(st[:3]), head=H)))
        for k, v in out['head']:
            if k == 'Set-Cookie': s.cookie = v.split(';')[0]
        s.head = dict(out['head'])
        try: return out['code'], json.loads(r)
        except ValueError: return out['code'], r
    def a(s, p, body=None, method=None, **h): return s('/api/admin/' + p, body, method, **h)


def wipe(*t):
    c = store.connect(); [c.execute('DELETE FROM ' + x) for x in t]; c.close()
def ask(slot, n=1, **k): return {**dict(name='Test Visitor', phone=f'98765{n:05d}', email=f'v{n}@example.com', mode='chamber', lang='en', slot=slot, ok=True), **k}


class T(unittest.TestCase):
    @classmethod
    def setUpClass(k):
        k.o = Client(); k.v = Client('10.0.0.5', 'site.test')
        far = Client('9.9.9.9', 'site.test'); assert far.a('state')[1]['code'] is True
        assert far.a('setup', dict(name='Bad', email='b@example.com', password=PW, code='x'))[0] == 403
        assert k.o.a('setup', dict(name='Al', email='a@example.com', password='short'))[0] == 422
        assert k.o.a('setup', dict(name='Asha', email='a@example.com', password=PW))[0] == 200
        assert k.o.a('setup', dict(name='Two', email='c@example.com', password=PW))[0] == 409
    @classmethod
    def tearDownClass(k): shutil.rmtree(TMP, ignore_errors=True)
    def setUp(s): wipe('hits', 'requests', 'emails', 'messages', 'draft'); s.slots = [f'{d}T{t}' for d, T in s.v('/api/slots')[1]['days'].items() for t in T]

    def test_sign_in(s):
        c = Client(); s.assertEqual(c.a('requests')[0], 401); s.assertEqual(c.a('content', {}, 'PUT')[0], 401); s.assertEqual(c.a('backup')[0], 401)
        s.assertEqual(c.a('login', dict(email='a@example.com', password='wrong'))[0], 403); s.assertEqual(c.a('login', dict(email='A@example.com', password=PW))[0], 200)
        s.assertIn('Max-Age=604800', c.head['Set-Cookie']); d = Client(); d.a('login', dict(email='a@example.com', password=PW, keep=False)); s.assertNotIn('Max-Age', d.head['Set-Cookie']); s.assertEqual(d.a('requests')[0], 200)  # until the browser closes
        s.assertIn('HttpOnly', c.head['Set-Cookie']); s.assertIn('SameSite=Strict', c.head['Set-Cookie']); s.assertEqual(c.a('requests')[0], 200)
        s.assertEqual(c.a('logout', {})[0], 200); s.assertEqual(c.a('requests')[0], 401)
        for _ in range(12): r = c.a('login', dict(email='a@example.com', password='wrong'))
        s.assertEqual(r[0], 429)
    def test_other_websites_refused(s):
        s.assertEqual(s.o.a('publish', {}, HTTP_ORIGIN='https://evil.test')[0], 403); s.assertEqual(s.o.a('publish', {}, HTTP_X_YA='')[0], 403); s.assertEqual(s.v('/api/requests', ask(s.slots[0]), HTTP_ORIGIN='https://evil.test')[0], 403)
    def test_people(s):
        s.assertEqual(s.o.a('users', dict(name='Bo', email='bo@example.com', password=PW))[0], 422, 'a role has to be chosen'); s.assertEqual(s.o.a('users', dict(name='Bo', email='bo@example.com', role='junior', password=PW))[0], 200); b = Client(); b.a('login', dict(email='bo@example.com', password=PW)); s.assertEqual(b.a('requests')[0], 403, 'first their own password')
        s.assertEqual(b.a('password', dict(old='no', password=PW + 'x'))[0], 422); s.assertEqual(b.a('password', dict(old=PW, password=PW + 'x'))[0], 200); s.assertEqual(b.a('requests')[0], 200)
        U = s.o.a('users')[1]['users']; s.assertNotIn('pass', U[0]); s.assertEqual(s.o.a(f"users/{U[0]['id']}", dict(act='remove'))[0], 422); s.assertEqual(s.o.a(f"users/{U[1]['id']}", dict(act='remove'))[0], 200); s.assertEqual(b.a('requests')[0], 401)

    def test_booking_checks(s):
        c, r = s.v('/api/requests', ask('2020-01-01T10:30', name='', phone='123', email='x', ok=False)); s.assertEqual(c, 422); s.assertEqual(set(r['fields']), {'name', 'phone', 'email', 'ok', 'slot'})
        s.assertEqual(s.v('/api/requests', b'[1]')[0], 400); s.assertEqual(s.v('/api/requests', ask(s.slots[0], website='spam'))[1]['ref'], 'YA-000000-000'); s.assertEqual(s.o.a('requests')[1]['requests'], [])
        first = dt.datetime.fromisoformat(s.slots[0]).replace(tzinfo=store.IST); s.assertGreaterEqual(first, dt.datetime.now(store.IST) + dt.timedelta(hours=23, minutes=59))
    def test_booking_flow(s):
        a, b, d = s.slots[:3]; c, r = s.v('/api/requests', ask(a)); s.assertEqual((c, r['status']), (200, 'new')); ref = r['ref']
        s.assertEqual(s.v('/api/requests', ask(a, 2))[1]['fields'], {'slot': 'slot'}); s.assertEqual(s.v('/api/find', dict(ref=ref, phone='9999999999'))[0], 404); s.assertEqual(s.v('/api/find', dict(ref=ref.lower(), phone='+91 98765 00001'))[0], 200)
        s.assertEqual(s.v('/api/act', dict(ref=ref, key=r['key'], act='accept'))[0], 409); s.assertEqual(s.o.a('requests/' + ref, dict(act='propose', slot=a))[0], 422)
        s.assertEqual(s.o.a('requests/' + ref, dict(act='propose', slot=b, reply='In court'))[1]['request']['status'], 'proposed'); s.assertEqual(s.v('/api/act', dict(ref=ref, key=r['key'], act='accept'))[1]['status'], 'confirmed')
        s.assertEqual(s.v('/api/requests', ask(a, 2))[0], 200); s.assertEqual(s.v('/api/requests', ask(b, 3))[0], 422)
        s.assertIn(b'BEGIN:VEVENT', s.o.a(f'requests/{ref}.ics')[1]); s.assertNotIn('token', s.o.a('requests')[1]['requests'][0]); s.assertNotIn('office_note', s.v('/api/find', dict(ref=ref, key=r['key']))[1])
        s.assertEqual(s.v('/api/act', dict(ref=ref, key=r['key'], act='cancel'))[1]['status'], 'cancelled'); s.assertEqual(s.o.a('requests/' + ref, dict(act='confirm'))[0], 409); s.assertIn(b, [f'{x}T{t}' for x, T in s.v('/api/slots')[1]['days'].items() for t in T])
        s.assertEqual(s.o.a('requests/' + ref, dict(act='delete'))[0], 200); s.assertEqual(s.v('/api/find', dict(ref=ref, key=r['key']))[0], 404); s.assertFalse([e for e in s.o.a('mail')[1]['emails'] if e['ref'] == ref])
    def test_same_time_race(s):
        with cf.ThreadPoolExecutor(8) as ex: R = list(ex.map(lambda i: Client(f'10.0.1.{i}', 'site.test')('/api/requests', ask(s.slots[5], i)), range(16)))
        s.assertEqual(sorted(r[0] for r in R), [200] + [422] * 15)
    def test_limits(s):
        R = [s.v('/api/requests', ask(s.slots[i], 7))[0] for i in range(5)]; s.assertEqual(R, [200, 200, 200, 429, 429]); s.assertEqual([s.v('/api/messages', dict(name='Abc', reach='a@b.co', body='Hello there'))[0] for _ in range(6)], [200] * 5 + [429])
        s.assertEqual([s.v('/api/find', dict(ref='YA-1', phone='9876543210'))[0] for _ in range(21)][-1], 429)
    def test_messages(s):
        s.assertEqual(set(s.v('/api/messages', dict(name='', reach='zz', body=''))[1]['fields']), {'name', 'reach', 'body'}); s.v('/api/messages', dict(name='<b>Abc', reach='9876543210', body='Hello there')); m = s.o.a('messages')[1]['messages'][0]
        s.assertEqual(m['name'], '<b>Abc'); s.o.a(f"messages/{m['id']}", dict(act='done')); s.assertEqual(s.o.a('messages')[1]['messages'][0]['done'], 1); s.o.a(f"messages/{m['id']}", dict(act='delete')); s.assertEqual(s.o.a('messages')[1]['messages'], [])
    def test_opening_times(s):
        b = s.o.a('booking')[1]['booking']; keep = json.loads(json.dumps(b)); day = s.slots[0][:10]
        s.assertEqual(s.o.a('booking', {**b, 'closed': [dict(date=day, reason='Holiday')]}, 'PUT')[0], 200); s.assertNotIn(day, s.v('/api/slots')[1]['days'])
        s.assertEqual(s.o.a('booking', {**b, 'week': {'1': [['10:00', '12:00'], ['11:00', '13:00']]}}, 'PUT')[0], 422); s.assertEqual(s.o.a('booking', {**b, 'week': {'1': [['14:00', '12:00']]}}, 'PUT')[0], 422); s.assertEqual(s.o.a('booking', {**b, 'length': 'x'}, 'PUT')[0], 422); s.assertEqual(s.o.a('booking', {**b, 'closed': [dict(date='nope')]}, 'PUT')[0], 422)
        s.o.a('booking', {**b, 'on': False}, 'PUT'); s.assertEqual(s.v('/api/requests', ask(s.slots[0]))[1]['error'], 'closed'); s.assertEqual(s.o.a('booking', keep, 'PUT')[0], 200)

    def test_many_closed_days(s):
        g = s.o.a('booking')[1]; b = g['booking']; day, t = s.slots[0].split('T'); s.assertEqual(s.v('/api/requests', ask(s.slots[0]))[0], 200); s.assertEqual(s.o.a('booking')[1]['busy'], {day: 1}); s.assertRegex(g['today'], r'^\d{4}-\d\d-\d\d$')
        A = [dict(date='2031-03-08', reason='Holi'), dict(date='2031-01-26', reason='Republic Day'), dict(date='2031-03-08', reason='Holi again')]; s.assertEqual(s.o.a('booking', {**b, 'closed': A}, 'PUT')[0], 200); s.assertEqual([x['date'] for x in s.o.a('booking')[1]['booking']['closed']], ['2031-01-26', '2031-03-08'])
        s.assertEqual(s.o.a('booking', {**b, 'closed': A * 501}, 'PUT')[0], 422); s.assertEqual(s.o.a('booking', b, 'PUT')[0], 200)

    def test_article_pages(s):
        g = s.o.a('content')[1]; d = g['content']; a = d['articles'][0]; d['articles'] = [{**a, 'id': f'art-{i}', 'title': [f'Title {i:02d}', f'शीर्षक {i:02d}'], 'date': f'2026-01-{i:02d}'} for i in range(1, 28)]
        s.assertEqual(s.o.a('content', dict(content=d, rev=g['rev']), 'PUT')[0], 200); one, two, three = (s.o(f'/articles?draft=1&page={n}')[1].decode() for n in (1, 2, 3)); T = lambda h: __import__('re').findall(r'serif">Title (\d\d)', h)
        s.assertEqual([len(T(x)) for x in (one, two, three)], [12, 12, 3]); s.assertEqual(sorted(T(one) + T(two) + T(three)), [f'{i:02d}' for i in range(1, 28)]); s.assertIn('rel="next"', one); s.assertNotIn('rel="next"', three); s.assertEqual(s.o('/articles?draft=1&page=4')[0], 404); s.o.a('discard', {})

    def test_content(s):
        g = s.o.a('content')[1]; d = g['content']; old = d['site']['name'][0]
        c, up = s.o.a('upload', JPG); s.assertEqual(c, 200); s.assertEqual(s.o.a('upload', b'<svg onload=x>')[0], 422); s.assertEqual(s.v(up['src'])[1], JPG); s.assertEqual(s.v('/uploads/../site.db')[0], 404); s.assertEqual(s.o.a('upload', b'\xff\xd8\xff' + b'0' * 8_000_001)[0], 413)
        d['site']['name'] = ['Renamed <script>alert(1)</script>', 'नया']; a = d['advocates'][0]; a['portrait'] = dict(src=up['src'], pos=20); a['name'] = ['Real Name', 'असली नाम']
        d['details'].append(dict(id='extra', label=['Extra', 'अतिरिक्त'])); a['facts']['extra'] = ['Cell text', 'पाठ']; d['custom'].append(dict(id='more', title=['More', 'और'], text=['[x](javascript:alert(1)) **bold**', ''], image=None, table=dict(columns=[['A', 'A'], ['B', 'B']], rows=[[['1', '1']]]))); d['layout'].insert(0, dict(id='more', show=True))
        c, r = s.o.a('content', dict(content=d, rev=g['rev']), 'PUT'); s.assertEqual(c, 200, r); s.assertEqual(s.o.a('content', dict(content=d, rev=g['rev']), 'PUT')[0], 409)
        page = lambda x='/', w=s.v: w(x)[1].decode(); s.assertNotIn('Real Name', page()); s.assertNotIn('Real Name', page('/?draft=1')); s.assertIn('Real Name', page('/?draft=1', s.o))
        c, p = s.o.a('publish', {}); s.assertTrue(p['published']); h = page(); s.assertIn('Real Name', h); s.assertIn(up['src'], h); s.assertIn('Cell text', h); s.assertIn('<strong>bold</strong>', h); s.assertNotIn('<script>alert', h); s.assertNotIn('href="javascript', h); s.assertIn('असली नाम', page('/hi/'))
        c, r = s.o.a('content', dict(content=d, rev=p['rev']), 'PUT'); s.assertEqual(c, 200, 'saving right after a publish'); s.o.a('discard', {}); s.assertEqual(s.o.a('content', dict(content=d, rev=g['rev']), 'PUT')[0], 409, 'an editor opened before the publish')
        V = s.o.a('versions')[1]['versions']; s.assertEqual(s.o.a(f"versions/{V[-1]['id']}/restore", {})[0], 200); s.assertEqual(s.o.a('content')[1]['content']['site']['name'][0], old); s.o.a('publish', {}); s.assertNotIn('Real Name', page())
        z = zipfile.ZipFile(io.BytesIO(s.o.a('backup')[1])); s.assertIn('data/site.db', z.namelist()); s.assertIn('data' + up['src'], z.namelist())
    def test_bad_content(s):
        def tryit(f): g = s.o.a('content')[1]; f(g['content']); return s.o.a('content', dict(content=g['content'], rev=g['rev']), 'PUT')
        for f in (lambda d: d.pop('site'), lambda d: d.update(advocates=[]), lambda d: d['advocates'][0].update(id='practice'), lambda d: d['links'][0].update(url='javascript:alert(1)'), lambda d: d['articles'][0].update(date='yesterday'), lambda d: d['articles'][0].update(id='../x'), lambda d: d['site'].update(name=['x' * 401, ''])): c, r = tryit(f); s.assertEqual(c, 422, r); s.assertTrue(r['error'])
        s.assertEqual(s.o.a('content', dict(content=None, rev=0), 'PUT')[0], 422)
        g = s.o.a('content')[1]; d = g['content']; d['advocates'][0]['portrait'] = dict(src='https://evil.test/x.jpg', pos=1); s.o.a('content', dict(content=d, rev=g['rev']), 'PUT'); s.assertIsNone(s.o.a('content')[1]['content']['advocates'][0]['portrait'])
        for k in ('practice', 'principles', 'links', 'articles', 'figures', 'testimonials', 'custom', 'details'):  # emptied lists must not break the pages
            wipe('draft'); c, r = tryit(lambda d: d.update({k: []})); s.assertEqual(c, 200, (k, r)); s.assertEqual(s.o('/?draft=1&all=1')[0], 200)
    def test_brand_and_pictures(s):
        g = s.o.a('content')[1]; d = g['content']; up = s.o.a('upload', JPG)[1]['src']; B = d['brand']; second = d['advocates'][1]
        B.update(logo=up, icon=up, corners='soft', heading='sans', colors=dict(dark='#14271F', light='#F4F2E9', accent='#C2A15C')); second['walk'] = False; d['pictures']['consult'] = dict(src=None, x=10, y=20, zoom=2); d['advocates'][0]['portrait'] = dict(src=up, x=12, y=34, zoom=1.5, size=80)
        c, r = s.o.a('content', dict(content=d, rev=g['rev']), 'PUT'); s.assertEqual(c, 200, r); h = s.o('/?draft=1')[1].decode()
        for x in ('--navy:#14271F', 'class="logo"', 'object-position:10% 20%;transform:scale(2)', 'object-position:12% 34%;transform:scale(1.5)', '--s:0.8', 's5-indian-plain.jpg', '--r:10px'): s.assertIn(x, h)
        scene = json.loads(h.split('id="scene-data">')[1].split('</script>')[0]); s.assertEqual([a['name'] for a in scene['advocates']], [d['advocates'][0]['name']]); s.assertIn(f'id="{second["id"]}"', h); s.assertEqual(scene['logo'], up)
        for bad in (dict(dark='#777777'), dict(accent='#14271F'), dict(dark='red;}'), dict(light=None)):
            g = s.o.a('content')[1]; g['content']['brand']['colors'].update(bad); c, r = s.o.a('content', g, 'PUT'); s.assertEqual(c, 422); s.assertIn('Brand', r['error'])
        g = s.o.a('content')[1]; g['content']['brand']['logo'] = 'https://evil.test/x.png'; [a.update(walk=False) for a in g['content']['advocates']]; s.assertEqual(s.o.a('content', g, 'PUT')[0], 200); s.assertIsNone(s.o.a('content')[1]['content']['brand']['logo']); s.assertEqual(s.o('/?draft=1')[0], 200)
    def test_needs(s):
        """The panel names what is missing on each page, and the list shrinks while the draft is filled in."""
        N = lambda r: {(n['page'], n['must']) for n in r['needs']}; g = s.o.a('content')[1]; d = g['content']; c = store.connect(); c.execute("DELETE FROM settings WHERE k IN ('site','mail','compliance')"); c.close()
        d['contact']['hours'] = ['10 to 6 (sample)', '10 से 6']; d['contact']['email'] = ''; r = s.o.a('content', dict(content=d, rev=g['rev']), 'PUT')[1]; s.assertIn(('contact', True), N(r)); s.assertIn(('contact', False), N(r)); s.assertIn(('launch', True), N(r)); s.assertIn(('notices', True), N(r)); s.assertIn(('email', False), N(r)); s.assertIn(('practice', False), N(r))
        d['contact'].update(hours=['10 to 6', '10 से 6'], email='o@example.com'); r = s.o.a('content', dict(content=d, rev=r['rev']), 'PUT')[1]; s.assertNotIn('contact', {n['page'] for n in r['needs']}); s.assertEqual(s.o.a('home')[1]['needs'], r['needs'])
        s.o.a('launch', dict(act='settings', address='https://x.test', retention=12, privacy_reviewed=True), 'PUT'); s.assertNotIn('launch', {n['page'] for n in s.o.a('home')[1]['needs']}); s.assertEqual(s.v.a('home')[0], 401)
    def test_footer(s):
        def put(f): g = s.o.a('content')[1]; f(g['content']['footer']); return s.o.a('content', dict(content=g['content'], rev=g['rev']), 'PUT')
        link = lambda u, n='A link': dict(name=[n, 'कड़ी'], url=u); new = lambda *L: dict(id='more', auto='', show=True, title=['More', 'और'], count=4, links=list(L))
        for bad in ('javascript:alert(1)', 'data:text/html,x', '//evil.test', '/\\\\evil.test', 'example.in', '" onclick="x'): s.assertEqual(put(lambda F: F['cols'].__setitem__(slice(4, None), [new(link(bad))]))[0], 422, bad)
        def good(F): F['cols'][4:] = [new(link('https://example.in/a'), link('/articles'), link('#contact'), link('a@example.in'), link('+91 98765 43210'), link('', 'Plain <b>words</b>'))]; F['cols'][0]['title'] = ['Explore', 'देखें']; F['cols'][1]['count'] = 2; F['cols'][2]['show'] = False; F['cols'][3]['show'] = True; F['rights'] = ['All rights reserved.', '']
        s.assertEqual(put(good)[0], 200); E, H = (s.o(p + '?draft=1')[1].decode().split('<footer')[1] for p in ('/', '/hi/'))
        for x in ('href="https://example.in/a"', 'href="/articles?draft=1"', '#contact"', 'href="mailto:a@example.in"', 'href="tel:+919876543210"', '<p>Plain &lt;b&gt;words&lt;/b&gt;</p>', '<h2>Explore</h2>', 'href="/privacy?draft=1"', 'All rights reserved.', '<h2>Contact</h2>'): s.assertIn(x, E)
        for x in ('href="/hi/articles?draft=1"', 'href="/hi/', '<h2>देखें</h2>'): s.assertIn(x, H)
        links = s.o.a('content')[1]['content']['links']; s.assertEqual([l['url'] in E for l in links[:3]], [True, True, False]); s.assertEqual(put(lambda F: F['cols'].pop(2))[0], 422, 'the policies stay')
        c = store.connect(); d = store.published(c); d.pop('footer'); d = content.clean(d); s.assertEqual([x['auto'] for x in d['footer']['cols']], ['pages', 'links', 'policies', 'contact']); c.close(); s.o.a('discard', {})
    def test_older_content(s):
        """Content saved before brands and framing existed still opens, looks the same and can be saved."""
        c = store.connect(); d = store.published(c); [d.pop(k) for k in ('brand', 'pictures')]; up = s.o.a('upload', JPG)[1]['src']; d['advocates'][0].pop('walk', None); d['advocates'][0]['portrait'] = dict(src=up, pos=20); d['articles'][0]['image'] = up
        c.execute('INSERT INTO versions(body,by_user,at) VALUES(?,?,?)', (json.dumps(d), 'old', 1)); h = s.v('/')[1].decode(); s.assertIn('object-position:50% 20%', h); s.assertIn('--navy:#101D2B', h)
        g = s.o.a('content')[1]; s.assertEqual(s.o.a('content', g, 'PUT')[0], 200); n = s.o.a('content')[1]['content']; s.assertEqual((n['advocates'][0]['portrait']['y'], n['advocates'][0]['walk'], n['articles'][0]['image']['src']), (20, True, up)); c.execute("DELETE FROM versions WHERE by_user='old'"); c.close()
    def test_launch(s):
        L = s.o.a('launch')[1]; s.assertFalse(L['site']['live']); s.assertIn('noindex', s.v('/')[1].decode()); s.assertEqual(s.o.a('launch', dict(act='live', on=True), 'PUT')[0], 422); s.assertIn(b'Disallow: /\n', s.v('/robots.txt')[1])
        c = store.connect(); S = store.get(c, 'site'); store.put(c, 'site', {**S, 'live': True, 'address': 'https://x.test'}); h = s.v('/')[1].decode(); s.assertNotIn('id="practice"', h); s.assertNotIn('noindex', h); s.o.a('launch', dict(act='confirm', section='practice', on=True), 'PUT'); s.assertIn('id="practice"', s.v('/')[1].decode()); s.assertIn(b'https://x.test/hi/', s.v('/sitemap.xml')[1])
        store.put(c, 'site', S); store.put(c, 'compliance', {}); c.close()
    def test_sample_comments(s):  # only the untouched samples show before the website is live, never a real comment
        c = store.connect(); d = json.loads(json.dumps(store.published(c))); cfg = content.config(c); c.close(); Q = d['testimonials']
        for x in d['layout']: x['show'] = x['id'] != 'testimonials'
        Q[0].update(text=['A real client wrote this.', ''], consent=False); Q[1].update(text=['Another real client.', ''], consent=True)
        def show(live, ok=(), draft=False): p = pages.Page(d, 'en', {**cfg, 'site': {**cfg['site'], 'live': live}, 'compliance': dict.fromkeys(ok, {})}, draft=draft); return p.testimonials() if p.has('testimonials') else ''
        for h in (show(False), show(False, draft=True)): s.assertIn(Q[2]['text'][0], h); s.assertNotIn('real client', h)
        s.assertEqual(show(True), ''); d['layout'][6]['show'] = True; h = show(True, ['testimonials']); s.assertIn('Another real client', h); s.assertNotIn('A real client wrote', h); s.assertNotIn(Q[2]['text'][0], h)
        Q.pop(); d['layout'][6]['show'] = False; s.assertEqual(show(False), '')
    def test_retention(s):
        for i in range(3): s.v('/api/requests', ask(s.slots[i], i + 20))
        R = [r['ref'] for r in s.o.a('requests')[1]['requests']]; c = store.connect(); old = store.now() - 400 * 86400; c.execute('UPDATE requests SET at=? WHERE ref IN (?,?)', (old, *R[:2])); c.execute('UPDATE requests SET slot=? WHERE ref=?', ('2025-01-01T10:30', R[0])); c.execute('UPDATE emails SET at=?', (old,)); store.tidy(c); left = [r['ref'] for r in s.o.a('requests')[1]['requests']]; E = {e['ref'] for e in s.o.a('mail')[1]['emails']}; c.close(); s.assertEqual(sorted(left), sorted(R[1:])); s.assertEqual(E, set(R[1:]))
    def test_email(s):
        got = []
        class H(socketserver.StreamRequestHandler):
            def handle(h):
                w = lambda x: h.wfile.write(x + b'\r\n'); w(b'220 hi'); data = b''
                while (l := h.rfile.readline()):
                    if l[:4].upper() == b'DATA':
                        w(b'354 go')
                        while (l := h.rfile.readline()) != b'.\r\n': data += l
                        got.append(data); w(b'250 ok')
                    elif l[:4].upper() == b'QUIT': w(b'221 bye'); return
                    else: w(b'250 ok')
        sv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), H); threading.Thread(target=sv.serve_forever, daemon=True).start()
        s.v('/api/requests', ask(s.slots[0])); s.assertEqual(s.o.a('mail')[1]['emails'][0]['status'], 'not set up')
        s.o.a('mail', dict(host='127.0.0.1', port=sv.server_address[1], sender='office@example.com', office='office@example.com', password='secret'), 'PUT'); s.assertEqual(s.o.a('mail')[1]['mail']['password'], ''); s.assertEqual(s.o.a('mail/test', {})[0], 200)
        r = s.v('/api/requests', ask(s.slots[1], 2, lang='hi'))[1]; s.o.a('requests/' + r['ref'], dict(act='confirm', reply='Bring the papers'))
        for _ in range(50):
            time.sleep(.1); E = [e for e in s.o.a('mail')[1]['emails'] if e['ref'] == r['ref']]
            if len(E) == 3 and all(e['status'] == 'sent' for e in E): break
        s.assertEqual([e['status'] for e in E], ['sent'] * 3); s.assertTrue(any(b'text/calendar' in g for g in got)); sv.shutdown(); sv.server_close()
        s.o.a('mail', dict(host='127.0.0.1', port=1, sender='office@example.com'), 'PUT'); r = s.v('/api/requests', ask(s.slots[2], 3)); s.assertEqual(r[0], 200)
        for _ in range(80):
            time.sleep(.1); e = s.o.a('mail')[1]['emails'][0]
            if e['status'] == 'failed': break
        s.assertEqual(e['status'], 'failed'); s.o.a('mail', dict(host='', port=587), 'PUT')
    def test_import(s):
        code, d = s.o.a('content'); mine = d['content']; mine['site']['name'] = ['Moved Office', 'नया कार्यालय']; src = s.o.a('upload', JPG)[1]['src']; mine['pictures']['consult'] = {'src': src}
        assert s.o.a('content', dict(content=mine, rev=d['rev']), 'PUT')[0] == 200; _, z = s.o.a('backup'); os.remove(os.path.join(store.UPLOADS, src[9:])); wipe('draft')
        assert s.v.a('import', z)[0] == 401; assert s.o.a('import', z) == (200, dict(ok=True, pictures=1)); got = s.o.a('content')[1]; assert got['draft'] and got['content']['site']['name'][0] == 'Moved Office'; assert os.path.exists(os.path.join(store.UPLOADS, src[9:]))
        assert b'Moved Office' not in s.v('/')[1]; wipe('draft')
        b = io.BytesIO(); f = zipfile.ZipFile(b, 'w'); f.writestr('data/site.db', b'not a database'); f.writestr('data/uploads/../../x.jpg', JPG); f.close()
        for bad in (b'nonsense', b.getvalue(), z[:len(z) // 2]): assert s.o.a('import', bad)[0] == 422
        assert not s.o.a('content')[1]['draft'] and not [n for n in os.listdir(store.DATA) if n.startswith('import-')]
    def test_hosting(s):
        assert s.v('/healthz') == (200, b'ok'); old = web.PROXY, web.RENDER; web.PROXY = web.RENDER = True
        try:
            env = dict(PATH_INFO='/', REQUEST_METHOD='GET', REMOTE_ADDR='127.0.0.1', HTTP_HOST='localhost', HTTP_X_FORWARDED_FOR='1.1.1.1, 2.2.2.2', HTTP_X_FORWARDED_PROTO='https'); q = web.Req({**env, 'HTTP_CF_CONNECTING_IP': '7.7.7.7'}); assert (q.ip, q.secure, q.local) == ('7.7.7.7', True, False); assert web.Req(env).ip == '2.2.2.2'
            web.RENDER = False; assert web.Req({**env, 'HTTP_CF_CONNECTING_IP': '7.7.7.7'}).ip == '2.2.2.2'
        finally: web.PROXY, web.RENDER = old
    def test_pages(s):
        d = s.o.a('content')[1]['content']
        for p in ['/', '/privacy', '/terms', '/disclaimer', '/meeting'] + ['/articles/' + a['id'] for a in d['articles']]:
            for l in ('', '/hi'): c, h = s.v(l + p); s.assertEqual(c, 200, l + p); s.assertIn(b'lang="hi"' if l else b'lang="en"', h[:200])
        s.assertEqual(s.v('/nothing')[0], 404); s.assertEqual(s.v('/hi/nothing')[0], 404); s.assertEqual(s.v('/hi')[0], 308); s.assertEqual(s.v('/', b'x')[0], 405); s.assertEqual(s.v('/css/../../server.py')[0], 404); s.assertEqual(s.o('/admin')[0], 200); s.assertNotIn(b'{{', s.o('/admin')[1])


if __name__ == '__main__': unittest.main()
