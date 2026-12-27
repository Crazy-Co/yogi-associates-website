"""Tests for Hindi, newsletter, visitors, Google Meet and WhatsApp, against stand-in servers on this computer. Nothing is sent to the real services."""
import os, sys, json, hmac, hashlib, tempfile, shutil, threading, time, unittest, urllib.parse as up, http.server, datetime as dt
from tests import test_server as base
from tests.test_server import Client, ask, wipe, PW
from app import web, store, hindi, meet, chat, news, visits, content
from unittest import mock

LOG = []; STATE = dict(google=True, wa=200, full=False)


class H(http.server.BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def out(s, o, code=200): b = json.dumps(o).encode(); s.send_response(code); s.send_header('Content-Length', str(len(b))); s.end_headers(); s.wfile.write(b)
    def go(s):
        n = int(s.headers.get('Content-Length') or 0); raw = s.rfile.read(n); p, _, q = s.path.partition('?'); q = dict(up.parse_qsl(q)); body = json.loads(raw) if raw[:1] in b'{[' and raw else dict(up.parse_qsl(raw.decode())); LOG.append((s.command, p, body, dict(s.headers)))
        if p == '/get': return s.out(dict(responseStatus=429, responseData=dict(translatedText='MYMEMORY WARNING'), quotaFinished=True) if STATE['full'] else dict(responseStatus=200, responseData=dict(translatedText='हिंदी ' + q['q'])))
        if p == '/token': return s.out(dict(access_token='at', refresh_token='rt', scope=meet.SCOPE)) if STATE['google'] else s.out(dict(error='invalid_grant'), 400)
        if p.startswith('/cal'): return s.out(dict(id='ev1', **({'hangoutLink': 'https://meet.google.com/abc-defg-hij'} if 'conferenceData' in body else {})))
        if p.startswith('/graph') and STATE['wa'] == 200 and s.command == 'GET':
            A = STATE['meta']; k = p.rsplit('/', 1)[1]; return s.out(dict(data=A['key']) if k == 'debug_token' else dict(data=[dict(whatsapp_business_api_data=dict(id='app1'))] if A['linked'] else []) if k == 'subscribed_apps' else dict(data=[dict(name=t['name'], status=A['look']) for t in chat.TEMPLATES]) if k == 'message_templates' else dict(display_phone_number='+91 98', status=A['number']))
        if p.startswith('/graph'): return s.out(dict(messages=[1]) if STATE['wa'] == 200 else dict(error=dict(message='Token expired')), STATE['wa'])
        s.out({}, 404)
    do_GET = do_POST = do_DELETE = go


def until(f, t=6):
    end = time.time() + t
    while time.time() < end:
        if (x := f()): return x
        time.sleep(.05)
    return f()


class Links(unittest.TestCase):
    @classmethod
    def setUpClass(k):
        os.makedirs(store.UPLOADS, exist_ok=True); store.setup()
        k.sv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=k.sv.serve_forever, daemon=True).start(); u = f'http://127.0.0.1:{k.sv.server_address[1]}'
        hindi.FREE, meet.TOKEN, meet.API, chat.API = u + '/get', u + '/token', u + '/cal', u + '/graph'
        k.o = Client(); k.v = Client('10.0.0.5', 'site.test')
        if k.o.a('setup', dict(name='Asha', email='a@example.com', password=PW))[0] != 200: assert k.o.a('login', dict(email='a@example.com', password=PW))[0] == 200
    @classmethod
    def tearDownClass(k): k.sv.shutdown(); k.sv.server_close(); shutil.rmtree(base.TMP, ignore_errors=True)
    def setUp(s):
        wipe('hits', 'requests', 'emails', 'messages', 'draft', 'subscribers', 'posts', 'visits', 'seen'); LOG.clear(); STATE.update(google=True, wa=200, full=False); c = store.connect(); [c.execute('DELETE FROM settings WHERE k=?', (x,)) for x in ('google', 'chat', 'site', 'mail', 'news', 'search', 'translate', 'chat_seen', 'chat_last', 'chat_ids', 'chat_heard', 'chat_until')]; c.close()
        s.slots = [f'{d}T{t}' for d, T in s.v('/api/slots')[1]['days'].items() for t in T]
    def put(s, k, **v): c = store.connect(); store.put(c, k, {**store.get(c, k), **v}); c.close()
    def get(s, k): c = store.connect(); v = store.get(c, k); c.close(); return v
    def save(s, f): g = s.o.a('content')[1]; f(g['content']); r = s.o.a('content', dict(content=g['content'], rev=g['rev']), 'PUT'); s.assertEqual(r[0], 200, r); return r[1]

    # ---------- Hindi ----------
    def test_marks(s):
        T = dict(by='free', key='', region=''); got = hindi.translate(T, ['## A heading\n\n- **Bold** item [words](https://x.test/a)\nKeep {retention} here\n25'])[0]
        s.assertEqual(got, '## हिंदी A heading\n\n- हिंदी **Bold** item [words](https://x.test/a)\nहिंदी Keep {retention} here\n25')
        long = 'One sentence here. ' * 80; s.assertTrue(all(len(x.encode()) <= 430 for x in hindi.pieces(long))); s.assertEqual(''.join(hindi.pieces(long)), long); s.assertEqual(''.join(hindi.pieces('x' * 999)), 'x' * 999)
    def test_hindi_follows_english(s):
        s.save(lambda d: d['site']['tagline'].__setitem__(1, d['site']['tagline'][1] or 'नमूना'))  # a new site may start without a Hindi tagline
        g = s.o.a('content')[1]; s.assertEqual((g['todo'], g['check']), ([], []), 'the text that came with the website is complete')
        r = s.save(lambda d: d['site']['intro'].__setitem__(0, 'A new line of English.')); s.assertEqual([x[0] for x in r['todo']], ['A new line of English.']); s.assertEqual(s.o.a('content')[1]['content']['site']['intro'][1], '', 'outdated Hindi is never shown')
        t = s.o.a('hindi', dict(texts=['A new line of English.']))[1]; s.assertEqual(t, dict(done={'A new line of English.': 'हिंदी A new line of English.'}, why='', need=[])); n = len(LOG); s.o.a('hindi', dict(texts=['A new line of English.'])); s.assertEqual(len(LOG), n, 'translated once only')
        r = s.save(lambda d: d['site'].update(intro=['A new line of English.', 'हिंदी A new line of English.'])); s.assertEqual((r['todo'], r['check']), ([], []))
        s.save(lambda d: d['site']['intro'].__setitem__(1, 'मेरा अपना वाक्य')); r = s.save(lambda d: d['site']['intro'].__setitem__(0, 'Changed again.')); s.assertEqual(r['check'], [['Changed again.', 'मेरा अपना वाक्य']]); s.assertEqual(s.o.a('content')[1]['content']['site']['intro'][1], 'मेरा अपना वाक्य', 'a person\'s Hindi is kept')
        s.o.a('hindi/keep', dict(en='Changed again.', hi='मेरा अपना वाक्य')); s.assertEqual(s.o.a('content')[1]['check'], [])
        STATE['full'] = True; s.assertEqual(s.o.a('hindi', dict(texts=['Something else entirely']))[1], dict(done={}, why='full', need=[])); s.assertEqual(s.v.a('hindi', dict(texts=['x']))[0], 401)
    def test_hindi_from_the_browser(s):
        """The browser translates the sentences that the server names, and the server puts them together."""
        t = 'First new sentence. Write to {email}.\n\n- **Bold** point about papers'; r = s.o.a('hindi', dict(texts=[t], got={}))[1]; s.assertEqual((r['done'], r['why'], len(r['need'])), ({}, '', 2)); s.assertEqual([l for l in LOG if l[1] == '/get'], [], 'no service is asked from the server')
        r = s.o.a('hindi', dict(texts=[t], got={x: 'हिंदी ' + x for x in r['need']}))[1]; s.assertEqual(r['done'][t], 'हिंदी First new sentence. Write to {email}.\n\n- हिंदी **Bold** point about papers'); s.assertEqual(r['need'], [])
        u = 'Another line for {email} here'; n = s.o.a('hindi', dict(texts=[u], got={}))[1]['need']; s.assertEqual(s.o.a('hindi', dict(texts=[u], got={n[0]: 'यहाँ कुछ खो गया'}))[1]['done'], {}, 'a lost {email} is refused'); s.assertEqual(s.o.a('hindi', dict(texts=[u], got={'a': 5}))[0], 400); s.assertEqual(s.v.a('hindi', dict(texts=[u], got={}))[0], 401)
    def test_long_text_keeps_known_lines(s):
        d = s.o.a('content')[1]['content']; en, hi = d['notices']['privacy']; L = en.split('\n'); L[0] += ' Extra words.'; got = s.o.a('hindi', dict(texts=['\n'.join(L)]))[1]['done']['\n'.join(L)]
        if len(en.split('\n')) == len(hi.split('\n')): s.assertEqual(got.split('\n')[1:], hi.split('\n')[1:]); s.assertLess(len(LOG), 6)
    def test_hindi_settings(s):
        s.assertEqual(s.o.a('translate', dict(on=True, by='azure'), 'PUT')[0], 422); r = s.o.a('translate', dict(on=True, by='azure', key='k1', region='centralindia'), 'PUT')[1]; s.assertEqual((r['translate']['key'], r['saved']), ('', True)); s.assertEqual(s.o.a('translate', dict(on=True, by='azure', region='x'), 'PUT')[0], 200); s.assertEqual(s.get('translate')['key'], 'k1')

    # ---------- newsletter ----------
    def test_newsletter(s):
        s.assertEqual(s.v('/api/newsletter', dict(email='nope'))[0], 422); s.assertEqual(s.v('/api/newsletter', dict(email='r@example.com', lang='hi')), (200, dict(ok=True))); s.assertEqual(s.o.a('news')[1]['people'][0]['on'], False); s.assertEqual(s.o.a('news', {})[0], 422)
        got = []
        with mock.patch.object(news.mail, 'deliver', lambda *a: got.append(a)), mock.patch.object(news.mail.time, 'sleep', lambda x: None):
            s.put('mail', host='h', sender='o@example.com'); s.put('site', address='https://x.test', live=True); s.assertEqual(s.o.a('news', {})[1]['asked'], 1); until(lambda: got); s.assertIn('/hi/updates?key=', got[0][3]); key = got[0][3].split('key=')[1].split()[0]
            s.assertIn('Nobody', s.o.a('news')[1]['why']); s.assertEqual(s.v('/api/updates', dict(key='bad'))[1]['status'], 'gone'); s.assertEqual(s.v('/api/updates', dict(key=key))[1]['status'], 'waiting'); s.assertEqual(s.v('/api/updates', dict(key=key, act='confirm'))[1]['status'], 'on')
            s.assertEqual(s.v('/api/newsletter', dict(email='R@example.com'))[0], 200); s.assertEqual(len(s.o.a('news')[1]['people']), 1)
            a = s.o.a('news')[1]['articles'][0]['id']; got.clear(); s.assertEqual(s.o.a('news/send', dict(id=a))[1]['sent'], 1); s.assertEqual(s.o.a('news/send', dict(id=a))[0], 409, 'never twice'); until(lambda: got); s.assertIn('from=newsletter', got[0][3]); s.assertIn('/api/unsubscribe?key=' + key, got[0][5])
            s.save(lambda d: d['articles'].append({**d['articles'][0], 'id': 'brand-new', 'show': True, 'title': ['Brand new', 'नया']})); r = s.o.a('publish', {})[1]; s.assertEqual([x['id'] for x in r['fresh']], ['brand-new']); s.assertEqual(r['readers'], 1)
            s.o.a('news', dict(on=True, auto=True), 'PUT'); got.clear(); s.save(lambda d: d['articles'].append({**d['articles'][0], 'id': 'second-new', 'show': True, 'title': ['Second', 'दूसरा']})); r = s.o.a('publish', {})[1]; s.assertEqual((r['sent'], r['fresh']), (1, [])); until(lambda: got); s.assertEqual(got[0][2], 'दूसरा')
        s.assertIn(b'r@example.com', s.o.a('news.csv')[1]); s.assertEqual(s.v('/api/unsubscribe?key=' + key, {}, HTTP_ORIGIN='https://mail.test')[0], 200); s.assertEqual(s.o.a('news')[1]['people'], [])
        s.o.a('news', dict(on=False), 'PUT'); s.assertNotIn('class="news"', s.v('/')[1].decode()); s.assertEqual(s.v('/api/newsletter', dict(email='x@example.com'))[0], 409); s.assertEqual(s.v.a('news')[0], 401)

    # ---------- visitors and search engines ----------
    def test_visitors(s):
        A = 'Mozilla/5.0 (Windows NT 10.0) Chrome/140'; P = 'Mozilla/5.0 (iPhone) Mobile Safari'; hit = lambda ip, ua=A, path='/', ref='', frm='', who=None: (who or Client(ip, 'site.test'))('/api/visit', {'path': path, 'ref': ref, 'from': frm}, HTTP_USER_AGENT=ua)
        hit('1.1.1.1', ref='https://www.google.co.in/'); hit('1.1.1.1', path='/privacy', ref='https://site.test/'); hit('1.1.1.2', P, '/hi/', 'https://l.facebook.com/x'); hit('1.1.1.3', frm='card'); hit('1.1.1.4', ref='https://www.lawyers.example.in/list'); hit('1.1.1.5'); hit('1.1.1.6', ref='https://www.bing.com/'); hit('1.1.1.7', ref='https://chatgpt.com/')
        hit('1.1.1.8', 'Googlebot/2.1'); hit('1.1.1.9', path='/made-up<script>'); hit('', who=s.o)   # robots, invented pages and the office itself
        r = s.o.a('insights')[1]; s.assertEqual((r['total']['visitor'], r['total']['view']), (7, 8)); s.assertEqual(dict(map(tuple, r['source'])), dict(google=1, social=1, link=1, site=1, direct=1, search=1, ai=1)); s.assertIn(['lawyers.example.in', 1], r['sites']); s.assertEqual(dict(map(tuple, r['device'])), dict(computer=6, phone=1)); s.assertEqual(dict(map(tuple, r['lang'])), dict(en=7, hi=1)); s.assertEqual(sum(b[1] for b in r['bars']), 7)
        c = store.connect(); s.assertNotIn('1.1.1.1', ''.join(c.iterdump())); visits.add(c, 'visitor', n=5, day=f'{store.today().year - 1}-03-04'); c.close(); y = s.o.a(f'insights?at={store.today().year}')[1]; s.assertEqual((len(y['bars']), y['before']['visitor'], y['old'], y['new']), (12, 5, str(store.today().year - 1), '')); s.assertEqual(s.o.a('insights?at=junk')[0], 200); s.assertEqual(s.o.a('home')[1]['visitors'], 7)
        for h, k in (('https://news.google.com/x', 'google'), ('https://mail.google.com/', 'site'), ('android-app://com.google.android.googlequicksearchbox/', 'google'), ('https://notgoogle.com/', 'site'), ('https://t.co/x', 'social'), ('::bad', 'direct')): s.assertEqual(visits.source(h, '', 'site.test')[0], k, h)
    def test_search_engines(s):
        s.assertNotIn('ld+json', s.v('/')[1].decode()); s.assertEqual(s.o.a('search', dict(google='<meta name="google-site-verification" content="AbC_1-2" />', profiles='https://www.linkedin.com/in/x\n'), 'PUT')[1]['search'], dict(google='AbC_1-2', bing='', profiles=['https://www.linkedin.com/in/x'])); s.assertEqual(s.o.a('search', dict(google='"><script>'), 'PUT')[0], 422); s.assertEqual(s.o.a('search', dict(profiles='javascript:x'), 'PUT')[0], 422)
        s.put('site', live=True, address='https://x.test'); h = s.v('/')[1].decode(); s.assertIn('google-site-verification" content="AbC_1-2"', h); ld = lambda h: json.loads(h.split('application/ld+json">')[1].split('</script>')[0])['@graph']; o = ld(h)[0]; s.assertEqual((o['@type'], o['sameAs']), ('LegalService', ['https://www.linkedin.com/in/x'])); s.assertNotIn('knowsAbout', o, 'practice areas wait for the Bar Council confirmation'); s.assertIn('hreflang="x-default" href="https://x.test/"', h)
        a = s.o.a('content')[1]['content']['articles'][0]['id']; h = s.v('/hi/articles/' + a)[1].decode(); s.assertEqual([x['@type'] for x in ld(h)], ['BreadcrumbList', 'Article']); s.assertEqual(ld(h)[1]['inLanguage'], 'hi-IN'); s.assertEqual(s.v('/articles')[0], 200); m = s.v('/sitemap.xml')[1].decode(); s.assertIn('<loc>https://x.test/hi/articles/' + a, m); s.assertIn('<lastmod>', m); import xml.dom.minidom; xml.dom.minidom.parseString(m.encode()); s.assertTrue(len(s.o.a('search')[1]['checks']) >= 8)

    def test_react(s):
        """An article is marked helpful once by each device, shares are counted, and more articles are offered at its end."""
        A = [a for a in s.o.a('content')[1]['content']['articles'] if a['show']]; i = A[0]['id']; p = '/articles/' + i; r = lambda key='a' * 24, **k: s.v('/api/react', dict(dict(article=i, kind='like', key=key), **k))
        s.assertEqual(r(), (200, dict(like=1, share=0))); s.assertEqual(r()[1]['like'], 1); s.assertEqual(r('b' * 24)[1]['like'], 2); s.assertEqual(r('b' * 24, on=False)[1]['like'], 1); s.assertEqual(r(kind='share')[1], dict(like=1, share=1))
        for bad in (dict(kind='x'), dict(key='1'), dict(key=None)): s.assertEqual(r(**bad)[0], 422)
        s.assertEqual(r(article='nothing')[0], 404); h = s.v(p)[1].decode(); s.assertIn('<b>1</b></button>', h); s.assertIn('Shared once', h); f = h.split('class="further')[1].split('</section>')[0]; s.assertNotIn(p + '"', f); s.assertEqual(f.count('class="shot"'), min(3, len(A) - 1)); s.assertIn('Liking and sharing', s.v('/privacy')[1].decode())
        s.save(lambda d: d.update(react=dict(like=False, share=True))); s.o.a('publish', {}); s.assertEqual(r()[0], 422); h = s.v(p)[1].decode(); s.assertNotIn('data-like', h); s.assertIn('data-share', h)
        s.save(lambda d: d.update(react=dict(like=True, share=True))); s.o.a('publish', {})
    def test_breadcrumbs(s):
        """The way shown on a page and the one told to search engines are the same, and every step opens."""
        import re, html; s.put('site', live=True, address='https://x.test'); s.put('compliance', help=dict(by='x', at=1)); a = s.o.a('content')[1]['content']['articles'][0]['id']
        for p in ('/help', '/help/land-or-house', '/urgent', '/papers', '/articles', '/articles/' + a, '/privacy', '/terms', '/disclaimer', '/sitemap'):
            for r in ('', '/hi'):
                h = s.v(r + p)[1].decode(); G = [x for x in json.loads(h.split('application/ld+json">')[1].split('</script>')[0])['@graph'] if x['@type'] == 'BreadcrumbList']; s.assertEqual(len(G), 1, p); L = G[0]['itemListElement']; nav = h.split('<nav class="crumbs')[1].split('</nav>')[0]
                s.assertEqual([x['name'] for x in L], [html.unescape(re.sub('<[^>]+>', '', x)) for x in re.findall('<li[^>]*>(.*?)</li>', nav)]); s.assertEqual([x['position'] for x in L], list(range(1, len(L) + 1))); s.assertEqual(['https://x.test' + x for x in re.findall('href="([^"]*)"', nav)], [x['item'] for x in L[:-1]]); s.assertEqual(L[-1]['item'], 'https://x.test' + r + p)
                for x in L: s.assertEqual(s.v(x['item'][14:])[0], 200, x)
        s.assertNotIn('class="crumbs', s.v('/')[1].decode())

    # ---------- Google Meet ----------
    def test_meet(s):
        s.assertEqual(s.o.a('google', dict(link='meet.google.com/x'), 'PUT')[0], 422); s.o.a('google', dict(link='https://meet.google.com/fix-ed'), 'PUT'); r = s.v('/api/requests', ask(s.slots[0], mode='video'))[1]; s.assertEqual(r['meet'], ''); x = s.o.a('requests/' + r['ref'], dict(act='confirm'))[1]['request']; s.assertEqual(x['meet'], 'https://meet.google.com/fix-ed'); s.assertEqual(s.v('/api/find', dict(ref=r['ref'], key=r['key']))[1]['meet'], x['meet']); s.assertIn('meet.google.com', up.unquote(x['wa'])); s.assertIn('wa.me/919876500001', x['wa']); s.assertIn(b'meet.google.com/fix-ed', s.o.a(f"requests/{r['ref']}.ics")[1].replace(b'\r\n ', b''))
        s.assertEqual(s.o.a('google', dict(act='on'))[0], 422); s.o.a('google', dict(link='https://meet.google.com/fix-ed', client_id='cid', secret='sec'), 'PUT'); g = s.o.a('google')[1]; s.assertNotIn('sec', json.dumps(g['google'])); u = s.o.a('google', dict(act='on'))[1]['url']; q = dict(up.parse_qsl(up.urlsplit(u).query)); s.assertEqual(q['redirect_uri'], 'http://localhost:8080/admin/google')
        s.assertEqual(s.v('/admin/google?code=1&state=wrong')[0], 303); s.assertFalse(s.o.a('google')[1]['connected']); u = s.o.a('google', dict(act='on'))[1]['url']; st = dict(up.parse_qsl(up.urlsplit(u).query))['state']; s.assertEqual(s.v('/admin/google?code=1&state=' + st)[0], 303); s.assertTrue(s.o.a('google')[1]['connected']); s.assertFalse(s.o.a('google')[1]['google']['error'])
        r = s.v('/api/requests', ask(s.slots[1], 2, mode='video'))[1]; x = s.o.a('requests/' + r['ref'], dict(act='confirm'))[1]['request']; s.assertEqual(x['meet'], 'https://meet.google.com/abc-defg-hij'); LOG.clear(); s.assertEqual(s.o.a('requests/' + r['ref'], dict(act='propose', slot=s.slots[5]))[1]['request']['meet'], ''); s.assertTrue(until(lambda: any(l[:2] == ('DELETE', '/cal/ev1') for l in LOG)), 'the old calendar entry goes away'); s.assertTrue(s.v('/api/act', dict(ref=r['ref'], key=r['key'], act='accept'))[1]['meet'])
        STATE['google'] = False; r = s.v('/api/requests', ask(s.slots[2], 3, mode='video'))[1]; x = s.o.a('requests/' + r['ref'], dict(act='confirm'))[1]['request']; s.assertEqual((x['status'], x['meet']), ('confirmed', 'https://meet.google.com/fix-ed'), 'a Google problem never stops a confirmation'); s.assertIn('Connect again', s.o.a('google')[1]['google']['error'])
        s.assertEqual(s.v.a('google')[0], 401)

    # ---------- WhatsApp ----------
    def say(s, text=None, press=None, frm='919811111111', sign='app', id=None, pid='55'):
        m = dict(id=id or f'm{time.time_ns()}', **{'from': frm}, **(dict(type='text', text=dict(body=text)) if text else dict(type='interactive', interactive=dict(button_reply=dict(id=press))))); raw = json.dumps(dict(entry=[dict(changes=[dict(value=dict(metadata=dict(phone_number_id=pid), messages=[m]))])])).encode()
        return Client('31.13.1.1', 'site.test')('/api/whatsapp', raw, HTTP_X_HUB_SIGNATURE_256='sha256=' + hmac.new(sign.encode(), raw, hashlib.sha256).hexdigest())[0]
    def sent(s, n=1): until(lambda: len([l for l in LOG if l[1].endswith('/messages')]) >= n); return [l[2] for l in LOG if l[1].endswith('/messages')]
    def test_whatsapp(s):
        W = s.o.a('chat')[1]['chat']; s.assertEqual(s.o.a('chat', dict(on=True), 'PUT')[0], 422); r = s.o.a('chat', dict(on=True, phone_id='55', account='77', token='tok', secret='app', people=[dict(name='Asha', number='98111 11111')]), 'PUT')[1]; s.assertTrue(r['ready']); s.assertEqual((r['chat']['token'], r['chat']['secret']), ('', '')); s.assertEqual(r['chat']['people'][0]['number'], '919811111111')
        s.assertEqual(s.v(f"/api/whatsapp?hub.mode=subscribe&hub.challenge=123&hub.verify_token={W['verify']}")[1], 123); s.assertEqual(s.v('/api/whatsapp?hub.challenge=123&hub.verify_token=x')[0], 403)
        s.assertEqual(s.o.a('chat', dict(act='templates'))[0], 200); s.assertEqual(len([l for l in LOG if l[1].endswith('message_templates')]), 3); LOG.clear()
        r = s.v('/api/requests', ask(s.slots[0], mode='video', note='My very private story'))[1]; ref = r['ref']; m = s.sent()[0]; s.assertEqual((m['type'], m['template']['name'], m['to']), ('template', 'office_new_request', '+919811111111')); s.assertNotIn('private story', json.dumps(LOG[-1][2])); B = [x['parameters'][0]['payload'] for x in m['template']['components'][1:]]; s.assertEqual(LOG[-1][3]['Authorization'], 'Bearer tok')
        st = lambda: s.o.a('requests')[1]['requests'][0]['status']
        s.assertEqual(s.say(press=B[0], sign='wrong'), 403); s.assertEqual(s.say(press=B[0], frm='919999999999'), 200); s.assertEqual(s.say(press=B[0], pid='9'), 200); time.sleep(.4); s.assertEqual(st(), 'new', 'only listed phones can answer'); LOG.clear()
        s.put('google', link='https://meet.google.com/fix-ed'); s.assertEqual(s.say(press=B[0], id='same'), 200); until(lambda: st() == 'confirmed'); m = s.sent()[0]; s.assertEqual(st(), 'confirmed'); s.assertIn('wa.me/919876500001', m['interactive']['action']['parameters']['url']); s.assertIn('meet.google.com', m['interactive']['body']['text']); s.assertIn('Asha (WhatsApp)', json.dumps(s.o.a('requests')[1]['requests'][0]['history']))
        n = len(s.sent()); s.say(press=B[0], id='same'); time.sleep(.4); s.assertEqual(len(s.sent()), n, 'a repeated delivery is ignored'); s.say(press=B[2]); s.assertIn('This has changed', s.sent(n + 1)[-1]['interactive']['body']['text']); s.assertEqual(st(), 'confirmed')
        LOG.clear(); s.say(press='other|' + B[0].split('|', 1)[1]); m = s.sent()[0]; rows = m['interactive']['action']['sections'][0]['rows']; s.assertTrue(1 <= len(rows) <= 10); s.assertTrue(all(len(x['title']) <= 24 and len(x['id']) <= 200 for x in rows)); s.assertGreater(len({x['id'].split('|')[3][:10] for x in rows}), 2); s.say(press=rows[-1]['id']); s.assertTrue(until(lambda: st() == 'proposed')); s.assertIn('New time offered', s.sent(2)[1]['interactive']['body']['text'])
        LOG.clear(); s.v('/api/act', dict(ref=ref, key=r['key'], act='accept')); m = s.sent()[0]; s.assertEqual(m['type'], 'interactive', 'free wording within a day of the last message'); k = m['interactive']['action']['buttons'][1]['reply']['id']; s.assertTrue(k.startswith('askcancel')); s.say(press=k); m = s.sent(2)[1]; s.assertEqual(st(), 'confirmed', 'asks first'); s.say(press=m['interactive']['action']['buttons'][0]['reply']['id']); s.assertTrue(until(lambda: st() == 'cancelled'))
        s.v('/api/messages', dict(name='Mohan', reach='a@b.co', body='Hello there')); s.v('/api/requests', ask(s.slots[3], 4)); s.sent(5); time.sleep(.4); LOG.clear(); s.say('hi'); m = s.sent()[0]; s.assertIn('1 waiting', m['interactive']['body']['text']); s.say('messages'); s.assertIn('Hello there', s.sent(2)[1]['text']['body']); s.say('Today'); s.assertIn('No confirmed', s.sent(3)[2]['text']['body'])
        STATE['wa'] = 401; s.v('/api/requests', ask(s.slots[4], 5)); s.assertTrue(until(lambda: 'Token expired' in ((s.o.a('chat')[1]['last'] or {}).get('error') or '')), 'the panel shows why alerts fail'); s.assertEqual(s.o.a('chat', dict(act='test'))[0], 422)
        s.assertEqual(s.o.a('chat', dict(on=True, phone_id='55', people=[dict(number='12')]), 'PUT')[0], 422); s.assertEqual(s.v.a('chat')[0], 401)

    def test_whatsapp_steps(s):
        """The steps at Meta, reports of alerts that did not arrive, and people who have a WhatsApp username."""
        s.assertEqual(s.o.a('chat', dict(act='check'))[0], 422); s.o.a('chat', dict(on=True, phone_id='55', account='77', token='tok', secret='app', people=[dict(name='Asha', number='9811111111')]), 'PUT')
        bad = STATE['meta'] = dict(number='PENDING', linked=False, look='PENDING', key=dict(app_id='app1', is_valid=True, expires_at=store.now() + 5 * 86400 + 60, scopes=['whatsapp_business_messaging']))
        L = s.o.a('chat', dict(act='check'))[1]['steps']; s.assertEqual([x[0] for x in L], [False] * 7); s.assertIn('whatsapp_business_management', L[1][2]); s.assertIn('expires soon', s.o.a('home')[1]['trouble']); s.assertEqual(s.o.a('chat')[1]['left'], 5)
        s.assertEqual(s.o.a('chat', dict(act='connect', pin='12'))[0], 422); LOG.clear(); STATE['meta'] = dict(number='CONNECTED', linked=True, look='APPROVED', key=dict(app_id='app1', expires_at=0, scopes=['whatsapp_business_messaging', 'whatsapp_business_management']))
        r = s.o.a('chat', dict(act='connect', pin='123456'))[1]; P = [l[1:3] for l in LOG if l[0] == 'POST']; s.assertEqual(P, [('/graph/55/register', dict(messaging_product='whatsapp', pin='123456')), ('/graph/77/subscribed_apps', {})]); s.assertEqual([x[0] for x in r['steps']], [True] * 6 + [False]); s.assertEqual(s.o.a('home')[1]['trouble'], ''); s.assertNotIn('123456', json.dumps(s.get('chat')))
        LOG.clear(); s.o.a('chat', dict(act='connect', pin='')); s.assertFalse([l for l in LOG if l[1].endswith('/register')], 'the test number is not registered')
        def hook(**v): raw = json.dumps(dict(entry=[dict(changes=[dict(value=dict(metadata=dict(phone_number_id='55'), **v))])])).encode(); return Client('31.13.1.1', 'site.test')('/api/whatsapp', raw, HTTP_X_HUB_SIGNATURE_256='sha256=' + hmac.new(b'app', raw, hashlib.sha256).hexdigest())[0]
        hi = lambda i, **v: hook(messages=[dict(id=i, type='text', text=dict(body='today'), **v)])
        LOG.clear(); hi('u1', from_user_id='IN.1'); time.sleep(.4); s.assertEqual(s.sent(0), [], 'an unknown username gets no answer'); hi('u2', from_user_id='IN.1', **{'from': '919811111111'}); s.sent(1); hi('u3', from_user_id='IN.1'); s.assertEqual(len(s.sent(2)), 2, 'known from the message before'); s.assertEqual(s.sent(2)[1]['to'], '+919811111111'); hi('u4', from_user_id='IN.2'); time.sleep(.4); s.assertEqual(len(s.sent(2)), 2)
        s.assertTrue(s.o.a('chat', dict(act='check'))[1]['steps'][-1][0]); time.sleep(.2); hook(statuses=[dict(id='w', status='failed', errors=[dict(code=131042, title='Payment issue', error_data=dict(details='Add a payment method'))])]); s.assertTrue(until(lambda: 'Add a payment method' == (s.o.a('chat')[1]['last'] or {}).get('error'))); s.assertIn('failed', s.o.a('home')[1]['trouble'])
        s.o.a('chat', dict(on=True, phone_id='55', account='77', people=[dict(number='9822222222')]), 'PUT'); LOG.clear(); hi('u5', from_user_id='IN.1'); time.sleep(.4); s.assertEqual(s.sent(0), [], 'a removed phone loses its access')

    def test_older_database(s):
        """A data folder from before these features gets the new columns, tables and Hindi list."""
        import sqlite3; d = tempfile.mkdtemp(prefix='ya-old-'); c = sqlite3.connect(os.path.join(d, 'site.db')); c.executescript("CREATE TABLE requests(id INTEGER PRIMARY KEY, ref TEXT UNIQUE NOT NULL, token TEXT NOT NULL, slot TEXT NOT NULL, mode TEXT NOT NULL,name TEXT NOT NULL, phone TEXT NOT NULL, email TEXT NOT NULL, lang TEXT NOT NULL, page_lang TEXT NOT NULL, advocate TEXT, subject TEXT, note TEXT,status TEXT NOT NULL, reply TEXT DEFAULT '', office_note TEXT DEFAULT '', history TEXT NOT NULL DEFAULT '[]', at INTEGER NOT NULL);CREATE TABLE emails(id INTEGER PRIMARY KEY, to_addr TEXT, subject TEXT, body TEXT, ics TEXT, ref TEXT, status TEXT, error TEXT DEFAULT '', at INTEGER NOT NULL);INSERT INTO requests(ref,token,slot,mode,name,phone,email,lang,page_lang,status,at) VALUES('YA-1','t','2027-01-05T10:30','video','A','+919876543210','a@b.co','en','en','new',1)"); c.close()
        with mock.patch.object(store, 'DATA', d), mock.patch.object(store, 'UPLOADS', os.path.join(d, 'uploads')): store.setup(); store.setup(); c = store.connect(); r = c.execute('SELECT * FROM requests').fetchone(); s.assertEqual((r['meet'], r['event']), ('', '')); s.assertGreater(c.execute('SELECT COUNT(*) FROM hindi').fetchone()[0], 100); c.close()
        shutil.rmtree(d, ignore_errors=True)


if __name__ == '__main__': unittest.main()
