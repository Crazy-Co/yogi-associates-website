"""Server tests. Run: python -m unittest tests.test_server    (uses a temporary data folder, never the real one)"""
import os, re, sys, io, json, tempfile, shutil, threading, socketserver, time, zipfile, unittest, concurrent.futures as cf, datetime as dt
TMP = tempfile.mkdtemp(prefix='ya-unit-'); os.environ['YA_DATA'] = TMP
from app import web, store, booking, content, pages, diary, backup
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
        for x in ('--navy:#14271F', 'class="logo"', 'object-position:10% 20%;transform:scale(2)', 'object-position:12% 34%;transform:scale(1.5)', '--s:0.8', 's5-indian-plain.', '--r:10px'): s.assertIn(x, h)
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
    def test_menu(s):
        """The top menu can be ordered, renamed and added to, and everything added in the panel reaches the sitemap by itself."""
        def put(f): g = s.o.a('content')[1]; f(g['content']); return s.o.a('content', dict(content=g['content'], rev=g['rev']), 'PUT')
        own = lambda u, n='Own link': dict(auto='', show=True, name=[n, 'अपनी कड़ी'], url=u); top = lambda p='/': re.findall('<a href="([^"]*)">([^<]*)</a>', s.o(p + '?draft=1')[1].decode().split('<nav class="links"')[1].split('</nav>')[0])
        s.assertEqual([h for h, _ in top()][:2], ['/#top', '/#about'])
        for bad in ('javascript:alert(1)', '//evil.test', 'example.in'): s.assertEqual(put(lambda d: d['menu']['items'].append(own(bad)))[0], 422, bad)
        s.assertEqual(put(lambda d: d['menu']['items'].extend([own('/articles')] * 31))[0], 422)
        def good(d):
            d['menu']['follow'] = False
            d['custom'].append(dict(id='section-9', title=['Office holidays', 'अवकाश'], text=['Closed.', ''], image=None, table=None)); d['layout'].append(dict(id='section-9', show=True))
            I = d['menu']['items']; I.insert(0, I.pop(next(i for i, x in enumerate(I) if x['auto'] == 'contact'))); I[0]['name'] = ['Reach <us>', '']; next(x for x in I if x['auto'] == 'about')['show'] = False
            I += [dict(auto='section-9', show=True, name=['', ''], url=''), dict(auto='nowhere', show=True, name=['Gone', ''], url=''), own('https://example.in/court'), own('+91 98765 43210', 'Ring')]
            d['menu']['ask'] = dict(show=True, name=['Book a visit', '']); d['links'].append({**d['links'][0], 'name': ['New court link', ''], 'url': 'https://new.example.in/'})
        s.assertEqual(put(good)[0], 200); T = top(); s.assertEqual(T[0], ('/#contact', 'Reach &lt;us&gt;')); s.assertIn(('/#section-9', 'Office holidays'), T); s.assertIn(('tel:+919876543210', 'Ring'), T); s.assertIn(('https://example.in/court', 'अपनी कड़ी'), top('/hi/'))
        s.assertNotIn('/#about', [h for h, _ in T]); s.assertNotIn('Gone', [n for _, n in T]); s.assertIn('Book a visit</a><button class="burger"', s.o('/?draft=1')[1].decode())
        M = s.o('/sitemap?draft=1')[1].decode().split('class="smap"')[1].split('</main>')[0]
        for x in ('/#section-9">Office holidays', 'https://new.example.in/">New court link', 'https://example.in/court">Own link'): s.assertIn(x, M)
        s.assertNotIn('tel:', M); s.assertEqual(len(set(re.findall('href="([^"]*)"', M))), len(re.findall('href="', M)))
        def hide(d): next(x for x in d['layout'] if x['id'] == 'section-9')['show'] = False; d['menu']['ask']['show'] = False
        s.assertEqual(put(hide)[0], 200); s.assertNotIn('section-9', str(top())); s.assertNotIn('Office holidays', s.o('/sitemap?draft=1')[1].decode()); s.assertNotIn('Book a visit</a><button', s.o('/?draft=1')[1].decode())
        def drop(d):
            I = d['menu']['items']; I += [dict(auto='', show=True, name=['For <clients>', ''], url='/x', list='list', into='list'), dict(auto='', show=True, name=['Empty', ''], url='', list='list-2', into=''), dict(auto='', show=True, name=['Bad', ''], url='', list='<x>', into='')]
            for x in I:
                if x['auto'] in ('articles', 'resources'): x['into'] = 'list'
                if x['auto'] == 'approach': x['into'] = 'nowhere'
        s.assertEqual(put(drop)[0], 200); h = s.o('/?draft=1')[1].decode(); n = h.split('<nav class="links"')[1].split('</nav>')[0]; D = n.split('<details class="drop" name="top"><summary>For &lt;clients&gt;</summary><div>')[1].split('</details>')[0]
        s.assertEqual(re.findall('href="([^"]*)"', D), ['/#resources', '/#articles']); s.assertEqual(n.count('<details'), 1); s.assertNotIn('Empty', n); s.assertEqual(n.count('/#articles'), 1); s.assertIn('/#approach', n); s.assertIn('name="side"', h)
        def hidden(d): next(x for x in d['menu']['items'] if x.get('list') == 'list')['show'] = False
        s.assertEqual(put(hidden)[0], 200); s.assertNotIn('<details', s.o('/?draft=1')[1].decode().split('<nav class="links"')[1].split('</nav>')[0]); s.assertIn('/#articles', str(top()))
        c = store.connect(); d = store.published(c); d.pop('menu'); d = content.clean(d); s.assertEqual([x['auto'] for x in d['menu']['items'] if x['show']], ['home', 'about', 'practice', 'approach', 'resources', 'help', 'articles', 'contact']); c.close(); s.o.a('discard', {})
    def test_own_page(s):
        """A section can leave the home page and keep a page of its own, and every link follows it."""
        def put(f): g = s.o.a('content')[1]; f(g['content']); return s.o.a('content', dict(content=g['content'], rev=g['rev']), 'PUT')
        c = store.connect(); S, first = store.get(c, 'site'), store.published(c); set1 = lambda k, **v: store.put(c, k, {**store.get(c, k), **v})
        get = lambda p: s.o(p + ('&' if '?' in p else '?') + 'draft=1'); text = lambda p: get(p)[1].decode()
        r = get('/about'); s.assertEqual((r[0], s.o.head['Location']), (303, '/?draft=1#about')); s.assertEqual(get('/nothing-here')[0], 404)
        def f(d):
            d['custom'].append(dict(id='bail', title=['Bail <help>', 'जमानत'], text=['Ask early.', ''], image=None, table=None)); d['layout'].append(dict(id='bail', show=True, page=True)); d['menu']['items'].append(dict(auto='bail', show=True, name=['', ''], url=''))
            for x in d['layout']:
                if x['id'] in ('about', 'consult', 'questions', 'help', 'articles', 'resources'): x['page'] = True
        s.assertEqual(put(f)[0], 200); h = text('/')
        for i in ('about', 'consult', 'questions', 'help', 'articles', 'resources', 'bail'): s.assertNotIn(f' id="{i}"', h)
        s.assertIn(' id="practice"', h); s.assertNotIn('href="#consult"', h); s.assertNotIn('#about"', h); s.assertIn('href="/page/bail?draft=1">Bail &lt;help&gt;</a>', h.split('class="links"')[1].split('</nav>')[0]); s.assertIn('<a class="btn gold small" href="/consult?draft=1">', h); s.assertIn('class="more" href="/resources?draft=1"', h)
        for r in ('', '/hi'):
            for p in ('/about', '/consult', '/questions', '/resources', '/page/bail'):
                x = text(r + p); s.assertEqual(x.count('<h1'), 1, p); s.assertIn('class="crumbs', x); s.assertIn(f' id="{p.split("/")[-1]}"', x); s.assertIn('</h1>', x); s.assertNotIn('href="#', x.split('</header>')[1].split('<footer')[0])
        s.assertIn('href="/consult?draft=1&amp;about=land-or-house"', text('/help/land-or-house')); s.assertIn('id="ask"', text('/consult')); s.assertEqual(get('/bail')[0], 404); s.assertEqual(get('/page/about')[0], 404)
        M = text('/sitemap').split('class="smap"')[1].split('</main>')[0]; A = re.findall('href="([^"]*)"', M); s.assertEqual(len(set(A)), len(A)); s.assertIn('/page/bail?draft=1', A); s.assertIn('/about?draft=1', A)
        for x in A:
            if x.startswith('/') and '#' not in x: s.assertEqual(s.o(x)[0], 200, x)
        s.o.a('publish', {}); set1('site', live=True, address='https://x.test'); m = s.v('/sitemap.xml')[1].decode()
        for x in ('/about', '/hi/page/bail', '/consult'): s.assertIn(f'<loc>https://x.test{x}</loc>', m)
        s.assertNotIn('/questions<', m); s.assertEqual(s.v('/questions')[0], 404); s.assertEqual(s.v('/about')[0], 200) # answers about the law wait for the confirmation
        set1('compliance', help=dict(by='x', at=1)); q = s.v('/questions')[1].decode(); s.assertIn('"FAQPage"', q); s.assertIn('"BreadcrumbList"', q); s.assertNotIn('"FAQPage"', s.v('/')[1].decode())
        def g(d): next(x for x in d['layout'] if x['id'] == 'bail').update(show=False)
        s.assertEqual(put(g)[0], 200); s.assertEqual(get('/page/bail')[0], 404); s.assertNotIn('/page/bail', text('/') + text('/sitemap')); s.assertFalse(next(x for x in s.o.a('content')[1]['content']['layout'] if x['id'] == 'bail')['page'])
        store.put(c, 'site', S); store.put(c, 'compliance', {}); c.execute('DELETE FROM draft'); c.execute('INSERT INTO versions(body,by_user,at) VALUES(?,?,?)', (json.dumps(first, ensure_ascii=False), 'test', store.now())); c.close()
    def test_help(s):
        """Problem pages, urgent numbers, papers, questions and the WhatsApp button: shown, changed in the panel, hidden, and held back on the live website until confirmed."""
        def put(f): g = s.o.a('content')[1]; f(g['content']); return s.o.a('content', dict(content=g['content'], rev=g['rev']), 'PUT')
        P = json.load(open('content/help.json', encoding='utf8'))['help']['problems']; s.assertEqual(len(P), 8)
        both = lambda o: all(x.strip() for x in o) if isinstance(o, list) and len(o) == 2 and all(isinstance(x, str) for x in o) else all(map(both, o.values() if isinstance(o, dict) else o)) if isinstance(o, (list, dict)) else True
        for p in P: s.assertTrue(both(p), p['id'] + ' in both languages')
        for r in ('', '/hi'):
            for x in ('/help', '/urgent', '/papers', *('/help/' + p['id'] for p in P)): s.assertEqual(s.v(r + x)[0], 200, r + x)
        s.assertEqual(s.v('/help/nothing')[0], 404); h = s.v('/')[1].decode(); s.assertEqual(h.count('href="/help/'), 8); s.assertIn('href="tel:1930"', h); s.assertIn('https://wa.me/919414056579?text=', h); s.assertIn('id="questions"', h); m = s.v('/sitemap')[1].decode(); s.assertIn('/help/online-fraud', m)
        x = s.v('/help/land-or-house')[1].decode(); s.assertIn('about=land-or-house#consult', x); s.assertIn('house', x.split('wa.me/')[1][:200]); s.assertIn('&quot;land-or-house&quot;: 5', h)
        bad = lambda f: s.assertEqual(put(f)[0], 422); bad(lambda d: d['contact']['whatsapp'].update(number='12')); bad(lambda d: d['help']['numbers'][0].update(number='javascript:1')); bad(lambda d: d['help']['problems'][1].update(id='legal-notice')); bad(lambda d: d['help']['problems'][1].update(id='a/b'))
        def f(d): d['contact']['whatsapp']['on'] = False; d['help']['problems'][0].update(title=['A <b>new</b> title', ''], show=True); d['help']['problems'][1]['show'] = False
        s.assertEqual(put(f)[0], 200); h = s.o('/?draft=1')[1].decode(); s.assertNotIn('wa.me', h); s.assertIn('A &lt;b&gt;new&lt;/b&gt; title', h); s.assertEqual(h.count('href="/help/'), 7); s.assertNotIn('police-or-arrest?', s.o('/sitemap?draft=1')[1].decode())
        def g(d): next(x for x in d['layout'] if x['id'] == 'help')['show'] = False
        s.assertEqual(put(g)[0], 200); s.assertEqual(s.o('/help?draft=1')[0], 404); s.o.a('discard', {})
        c = store.connect(); d = store.published(c); cfg = content.config(c); cfg = {**cfg, 'site': {**cfg['site'], 'live': True}, 'compliance': {}}; v = lambda: pages.Page(d, 'en', cfg); s.assertEqual([v().has('help'), v().has('questions'), v().help_paths()], [False, False, []]); cfg['compliance'] = {'help': 1}; s.assertEqual([v().has('help'), v().has('questions'), len(v().help_paths())], [True, True, 11])
        for k in ('help',): d.pop(k)
        d['contact'].pop('whatsapp'); d['layout'] = [x for x in d['layout'] if x['id'] not in ('help', 'questions')]; d = content.clean(d); s.assertEqual([x['id'] for x in d['layout']][:5], ['about', 'practice', 'statistics', 'approach', 'resources']); s.assertEqual(d['layout'][5]['id'], 'help'); c.close()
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
        s.assertEqual(show(True), ''); next(x for x in d['layout'] if x['id'] == 'testimonials')['show'] = True; h = show(True, ['testimonials']); s.assertIn('Another real client', h); s.assertNotIn('A real client wrote', h); s.assertNotIn(Q[2]['text'][0], h)
        Q.pop(); next(x for x in d['layout'] if x['id'] == 'testimonials')['show'] = False; s.assertEqual(show(False), '')
    def test_sent_twice(s):  # the same form again gets the first answer; a changed form counts as new
        f = ask(s.slots[0], 60, once='a' * 24); a = s.v('/api/requests', f); b = s.v('/api/requests', f); s.assertEqual((a[0], a), (200, b)); s.assertEqual(len(s.o.a('requests')[1]['requests']), 1)
        s.assertEqual(s.v('/api/requests', {**f, 'once': 'b' * 24})[0], 422); s.assertEqual(s.v('/api/requests', {**f, 'slot': s.slots[1]})[0], 200); s.assertEqual(s.v('/api/requests', ask(s.slots[2], 61, once='short'))[0], 200)
        m = dict(name='Test', reach='a@example.com', body='When is the office open?', once='c' * 24)
        with cf.ThreadPoolExecutor(4) as e: R = list(e.map(lambda i: Client('10.0.0.6', 'site.test')('/api/messages', m), range(4)))
        s.assertEqual({r[0] for r in R}, {200}); s.assertEqual(len(s.o.a('messages')[1]['messages']), 1)
        bad = {**m, 'once': 'd' * 24, 'body': ''}; s.assertEqual(s.v('/api/messages', bad)[0], 422); s.assertEqual(s.v('/api/messages', bad)[0], 422)
    def test_daily_copy(s):
        c = store.connect(); c.execute("DELETE FROM runs WHERE kind='backup'"); d = tempfile.mkdtemp()
        try:
            for bad in ('relative', os.path.join(d, 'missing'), pages.PUB, store.ROOT): s.assertEqual(s.o.a('copies', dict(folder=bad), 'PUT')[0], 422, bad)
            s.assertEqual(s.v.a('copies')[0], 401); code, r = s.o.a('copies', dict(folder=d), 'PUT'); s.assertEqual((code, r['folder']), (200, d))
            for i in range(20): open(os.path.join(d, f'website-daily-2020-01-{i + 1:02d}.zip'), 'w').close()
            open(os.path.join(d, 'my own file.zip'), 'w').close(); diary.tick(); L = sorted(os.listdir(d)); s.assertEqual(len(L), backup.KEEP + 1); s.assertIn('my own file.zip', L); s.assertIn('website-daily-2020-01-20.zip', L)
            f = os.path.join(d, f'website-daily-{store.today().isoformat()}.zip'); s.assertIn('data/site.db', zipfile.ZipFile(f).namelist()); at = os.stat(f).st_mtime_ns; diary.tick(); s.assertEqual(os.stat(f).st_mtime_ns, at)
            store.put(c, 'backup', dict(on=True, folder=os.path.join(d, 'gone'))); s.assertFalse(backup.save(c)); s.assertIn('could not be saved', s.o.a('copies')[1]['last']['why'])
        finally: store.put(c, 'backup', dict(on=True, folder='')); c.close(); shutil.rmtree(d)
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
        for p in ['/', '/sitemap', '/privacy', '/terms', '/disclaimer', '/meeting'] + ['/articles/' + a['id'] for a in d['articles']]:
            for l in ('', '/hi'): c, h = s.v(l + p); s.assertEqual(c, 200, l + p); s.assertIn(b'lang="hi"' if l else b'lang="en"', h[:200])
        s.assertEqual(s.v('/nothing')[0], 404); s.assertEqual(s.v('/hi/nothing')[0], 404); s.assertEqual(s.v('/hi')[0], 308); s.assertEqual(s.v('/', b'x')[0], 405); s.assertEqual(s.v('/css/../../server.py')[0], 404); s.assertEqual(s.o('/admin')[0], 200); s.assertNotIn(b'{{', s.o('/admin')[1])


if __name__ == '__main__': unittest.main()
