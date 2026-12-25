"""Fills an empty test folder with deliberately long details, for tests/screens.mjs. Never run it on real data.   YA_DATA=folder python tests/fill.py"""
import os, sys, json, zlib, struct, hashlib, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if not os.environ.get('YA_DATA'): sys.exit('Set YA_DATA to a test folder first.')
from app import store, auth, content
store.setup(); c = store.connect()
if c.execute('SELECT 1 FROM users').fetchone(): sys.exit('That folder is already in use.')
N = ['Venkatanarasimharajuvaripeta Subramaniam Chattopadhyay', 'वेंकटनरसिम्हाराजुवारिपेटा सुब्रमण्यम चट्टोपाध्याय']; M = 'a.very.long.mailbox.name.for.testing@district-court-association.example.in'
long = lambda p, n: [(p[0] + ' ' + ' '.join([p[0]] * 9))[:n].rsplit(' ', 1)[0], (p[1] + ' ' + ' '.join([p[1]] * 9))[:n].rsplit(' ', 1)[0]]
d = store.published(c); a = d['advocates'][0]; a['name'] = N; a['designation'] = ['Senior advocate and designated mediator, Rajasthan High Court', 'वरिष्ठ अधिवक्ता एवं नामित मध्यस्थ, राजस्थान उच्च न्यायालय']
a['short'] = long(a['short'], 230); a['bio'] = long(a['bio'], 900); a['facts']['courts'] = long(a['facts']['courts'], 190); a['facts']['qualifications'] = long(a['facts']['qualifications'], 110)
a['timeline'] = [{**t, 'title': long(t['title'], 70), 'place': long(t['place'], 90)} for t in a['timeline']]
chunk = lambda k, b: struct.pack('>I', len(b)) + k + b + struct.pack('>I', zlib.crc32(k + b))
png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 600, 800, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress((b'\0' + b'\x87\x91\x9b' * 600) * 800)) + chunk(b'IEND', b'')  # a plain grey portrait
name = hashlib.sha256(png).hexdigest()[:24] + '.png'; open(os.path.join(store.UPLOADS, name), 'wb').write(png); a['portrait'] = dict(src='/uploads/' + name, x=50, y=30, zoom=1, size=100)
for i in range(4): d['advocates'].append({**json.loads(json.dumps(d['advocates'][1])), 'id': f'sample-{i}', 'name': [f'Sample Colleague Number {i + 1}', f'नमूना सहयोगी क्रमांक {i + 1}'], 'walk': i < 1})
d['practice'][1]['name'] = ['Intellectual property and commercial arbitration', 'बौद्धिक संपदा एवं वाणिज्यिक मध्यस्थता']; d['practice'][1]['text'] = long(d['practice'][1]['text'], 330); d['practice'][1]['matters'] = (d['practice'][1]['matters'] * 3)[:10]
d['contact']['email'] = M; d['contact']['phones'] = (d['contact']['phones'] * 2)[:4]; d['matters']['rows'][0] = [long(x, 60) if len(x[0]) > 4 else x for x in d['matters']['rows'][0]]
for t in d['testimonials']: t['consent'] = True
F = d['footer']; F['text'] = long(['Meetings by request.', 'अनुरोध पर मुलाकात।'], 200); F['rights'] = ['All rights reserved.', 'सर्वाधिकार सुरक्षित।']; F['cols'][3]['show'] = True; F['cols'].append(dict(id='more', auto='', show=True, title=['More information', 'अधिक जानकारी'], count=4, links=[dict(name=N, url='/articles'), dict(name=[M, M], url=M), dict(name=['Closed on Sundays', 'रविवार को बंद'], url='')]))
for s in d['layout']: s['show'] = True
c.execute('INSERT INTO versions(body,by_user,at) VALUES(?,?,?)', (json.dumps(content.clean(d), ensure_ascii=False), N[0], store.now()))
store.put(c, 'compliance', {k: dict(by=N[0], at=store.now()) for k in store.RESTRICTED})
b = json.loads(json.dumps(store.DEFAULTS['booking'])); b['closed'] = [dict(date=str(store.today() + dt.timedelta(i)), reason='Holiday') for i in (20, 30)]; store.put(c, 'booking', b)
c.execute('INSERT INTO users(name,email,pass,at) VALUES(?,?,?,?)', (N[0], 'test@example.com', auth.make('a long test phrase'), store.now())); c.execute('INSERT INTO users(name,email,pass,at) VALUES(?,?,?,?)', ('Second Person', M, 'x', store.now()))
for i, s in enumerate(('new', 'proposed', 'confirmed', 'declined', 'cancelled', 'completed')):
    day = store.today() + dt.timedelta(3 + i)
    c.execute('INSERT INTO requests(ref,token,slot,mode,name,phone,email,lang,page_lang,advocate,subject,note,status,reply,office_note,at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
              (f'YA-LONG{i}', 'x', f'{day}T10:30', ('chamber', 'video', 'phone')[i % 3], N[i % 2], '+91 98765 43210', M, ('en', 'hi')[i % 2], 'en', N[0], d['practice'][1]['name'][0], 'A long note about papers and dates. ' * 12, s, 'Please bring the originals. ' * 6, 'https://example.in/' + 'a-long-address-without-spaces' * 4, store.now()))
for i in range(34): c.execute("INSERT INTO requests(ref,token,slot,mode,name,phone,email,lang,page_lang,advocate,subject,status,at) VALUES(?,'x',?,'phone',?,'+919876543210','a@example.com','en','en','','Property','new',?)", (f'YA-MANY{i}', f'2027-0{i % 9 + 1}-1{i % 9}T1{i % 8}:{i // 9}0', f'Client {i}', store.now() - 9000 - i))
for i in range(3): c.execute('INSERT INTO messages(name,reach,body,lang,at) VALUES(?,?,?,?,?)', (N[i % 2], M, 'When is the office open? https://example.in/' + 'path' * 30 + ' ' + 'I have several papers to show. ' * 8, 'en', store.now()))
for i, s in enumerate(('sent', 'failed', 'waiting')): c.execute('INSERT INTO emails(to_addr,subject,body,ref,status,error,at) VALUES(?,?,?,?,?,?,?)', (M, 'Your meeting request with a rather long subject line YA-LONG0', 'Dear visitor,\n' + 'We have your request. ' * 20 + '\nhttps://example.in/' + 'x' * 160, 'YA-LONG0', s, 'The mail server refused the connection' if s == 'failed' else '', store.now()))
for i in range(3): c.execute('INSERT INTO subscribers(email,lang,token,status,at,asked) VALUES(?,?,?,?,?,?)', (f'{i}.{M}', 'en', 'waiting' if i == 1 else f'k{i}', ('on', 'waiting', 'waiting')[i], store.now(), 1 if i == 1 else None))
from app import visits
for i in range(500):
    day = store.today() - dt.timedelta(i); n = (i * 37 % 41 + 5) * (3 if i % 7 else 1)
    if str(day)[5:7] == '02' and i % 3: continue
    for k, x, m in [('visitor', '', n), ('view', '', n * 3), ('source', 'google', n // 2), ('source', 'direct', n // 4), ('source', 'link', n // 6), ('source', 'site', n // 8), ('source', 'social', n // 9), ('source', 'ai', 1), ('from', 'google.co.in', n // 2), ('from', 'link:whatsapp', n // 6), ('from', 'a-rather-long-website-name-for-testing.district-court-association.example.in', n // 8), ('page', '/', n * 2), ('page', '/articles/' + d['articles'][0]['id'], n), ('device', 'phone', n * 3 // 4), ('device', 'computer', n // 4), ('lang', 'hi', n // 3), ('lang', 'en', n * 2 // 3), ('request', '', i % 3), ('message', '', i % 2)]:
        if m: visits.add(c, k, x, m, str(day))
store.put(c, 'google', dict(link='https://meet.google.com/abc-defg-hij', error='Google no longer accepts the connection. Press Connect again.')); store.put(c, 'chat', dict(people=[dict(name=N[0], number='919876543210'), dict(name='Asha', number='919876500000')], phone_id='123456789012345', account='123456789012345')); store.put(c, 'chat_last', dict(at=store.now(), error='(#131030) Recipient phone number not in allowed list'))
c.execute("UPDATE requests SET meet='https://meet.google.com/abc-defg-hij' WHERE ref='YA-LONG2'")
print('filled')
