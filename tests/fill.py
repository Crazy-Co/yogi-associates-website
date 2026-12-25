"""Fills an empty test folder with deliberately long details, for tests/screens.mjs. Never run it on real data.   YA_DATA=folder python tests/fill.py"""
import os, sys, json, datetime as dt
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
for i in range(4): d['advocates'].append({**json.loads(json.dumps(d['advocates'][1])), 'id': f'sample-{i}', 'name': [f'Sample Colleague Number {i + 1}', f'नमूना सहयोगी क्रमांक {i + 1}'], 'walk': i < 1})
d['practice'][1]['name'] = ['Intellectual property and commercial arbitration', 'बौद्धिक संपदा एवं वाणिज्यिक मध्यस्थता']; d['practice'][1]['text'] = long(d['practice'][1]['text'], 330); d['practice'][1]['matters'] = (d['practice'][1]['matters'] * 3)[:10]
d['contact']['email'] = M; d['contact']['phones'] = (d['contact']['phones'] * 2)[:4]; d['matters']['rows'][0] = [long(x, 60) if len(x[0]) > 4 else x for x in d['matters']['rows'][0]]
for t in d['testimonials']: t['consent'] = True
for s in d['layout']: s['show'] = True
c.execute('INSERT INTO versions(body,by_user,at) VALUES(?,?,?)', (json.dumps(content.clean(d), ensure_ascii=False), N[0], store.now()))
store.put(c, 'compliance', {k: dict(by=N[0], at=store.now()) for k in store.RESTRICTED})
b = json.loads(json.dumps(store.DEFAULTS['booking'])); b['closed'] = [dict(date=str(store.today() + dt.timedelta(i)), reason='Holiday') for i in (20, 30)]; store.put(c, 'booking', b)
c.execute('INSERT INTO users(name,email,pass,at) VALUES(?,?,?,?)', (N[0], 'test@example.com', auth.make('a long test phrase'), store.now())); c.execute('INSERT INTO users(name,email,pass,at) VALUES(?,?,?,?)', ('Second Person', M, 'x', store.now()))
for i, s in enumerate(('new', 'proposed', 'confirmed', 'declined', 'cancelled', 'completed')):
    day = store.today() + dt.timedelta(3 + i)
    c.execute('INSERT INTO requests(ref,token,slot,mode,name,phone,email,lang,page_lang,advocate,subject,note,status,reply,office_note,at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
              (f'YA-LONG{i}', 'x', f'{day}T10:30', ('chamber', 'video', 'phone')[i % 3], N[i % 2], '+91 98765 43210', M, ('en', 'hi')[i % 2], 'en', N[0], d['practice'][1]['name'][0], 'A long note about papers and dates. ' * 12, s, 'Please bring the originals. ' * 6, 'https://example.in/' + 'a-long-address-without-spaces' * 4, store.now()))
for i in range(3): c.execute('INSERT INTO messages(name,reach,body,lang,at) VALUES(?,?,?,?,?)', (N[i % 2], M, 'When is the office open? https://example.in/' + 'path' * 30 + ' ' + 'I have several papers to show. ' * 8, 'en', store.now()))
for i, s in enumerate(('sent', 'failed', 'waiting')): c.execute('INSERT INTO emails(to_addr,subject,body,ref,status,error,at) VALUES(?,?,?,?,?,?,?)', (M, 'Your meeting request with a rather long subject line YA-LONG0', 'Dear visitor,\n' + 'We have your request. ' * 20 + '\nhttps://example.in/' + 'x' * 160, 'YA-LONG0', s, 'The mail server refused the connection' if s == 'failed' else '', store.now()))
print('filled')
