"""Fills an empty data folder with clearly labelled sample data for the pictures in the manual. Never run it on real data.   YA_DATA=folder python docs/sample.py SITE_FOLDER"""
import sys, os, re, json, datetime as dt
sys.path.insert(0, sys.argv[1])
if not os.environ.get('YA_DATA'): sys.exit('Set YA_DATA to a test folder first.')
from app import store, content, booking
c = store.connect()
if c.execute('SELECT 1 FROM requests').fetchone(): sys.exit('That folder is already in use.')
t = json.dumps(store.published(c), ensure_ascii=False); d = json.loads(t)
for i, (en, hi) in enumerate((('Asha Sample', 'आशा नमूना'), ('Ravi Sample', 'रवि नमूना'))):  # no real names, numbers or addresses in the pictures
    if i < len(d['advocates']):
        a = d['advocates'][i]
        for old, new in ((a['name'][0], en), (a['name'][1], hi), (a['id'], f'sample-{i + 1}')): t = t.replace(old, new)
for k in d['contact']['phones']: t = t.replace(k, '+91 98765 43210')
t = t.replace(d['contact']['email'], 'office@example.com'); t = re.sub(r'240, A-Block', 'Sample Chamber 12', t); t = t.replace('240, ए-ब्लॉक', 'नमूना चैंबर 12')
d = content.clean(json.loads(t))
now = store.now(); add = lambda at: c.execute('INSERT INTO versions(body,by_user,at) VALUES(?,?,?)', (json.dumps(d, ensure_ascii=False), 'Asha Sample', at))
c.execute('DELETE FROM versions')
for h in (170, 98, 26, 3): add(now - h * 3600)
if not c.execute('SELECT 1 FROM users WHERE email=?', ('ravi@example.com',)).fetchone(): c.execute('INSERT INTO users(name,email,pass,at) VALUES(?,?,?,?)', ('Ravi Sample', 'ravi@example.com', 'x:x', now))
store.put(c, 'compliance', {'practice': dict(by='Asha Sample', at=now - 90000)})
b = json.loads(json.dumps(store.DEFAULTS['booking'])); b['closed'] = [dict(date=str(store.today() + dt.timedelta(20)), reason='Court holiday (sample)'), dict(date=str(store.today() + dt.timedelta(33)), reason='Travel (sample)')]; store.put(c, 'booking', b)
days = [k for k in booking.open_slots(c) if dt.date.fromisoformat(k).isoweekday() < 6]; past = store.today() - dt.timedelta(7)
R = [('Meena Sample', 'new', f'{days[2]}T10:30', 'chamber', 'Property', 'My brother and I need help reading a sale deed. (Sample text)', ''),
     ('Karan Sample', 'new', f'{days[3]}T14:00', 'phone', 'Consumer matter', 'A question about a refund. (Sample text)', ''),
     ('Leela Sample', 'proposed', f'{days[4]}T11:30', 'video', 'Family matter', '', 'We are in court that morning. Would this time suit you?'),
     ('Dev Sample', 'confirmed', f'{days[1]}T15:00', 'chamber', 'Property', 'I would like to show some papers. (Sample text)', 'Please bring the original papers.'),
     ('Tara Sample', 'declined', f'{past}T10:30', 'phone', 'Other', '', ''), ('Om Sample', 'completed', f'{past}T14:00', 'chamber', 'Documentation', '', '')]
for i, (n, s, slot, mode, sub, note, reply) in enumerate(R):
    ref = f'YA-SAMPLE-{101 + i}'; at = now - (i + 2) * 5400; H = [[at, 'Request received']] + ([[at + 2400, {'proposed': f"Asha Sample suggested {booking.slot_text(slot, 'en')}", 'confirmed': 'Asha Sample confirmed', 'declined': 'Asha Sample declined', 'completed': 'Asha Sample marked it completed'}[s]]] if s != 'new' else [])
    c.execute('INSERT INTO requests(ref,token,slot,mode,name,phone,email,lang,page_lang,advocate,subject,note,status,reply,office_note,history,at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (ref, 'x', slot, mode, n, '+919876543210', n.split()[0].lower() + '@example.com', 'en', 'en', '', sub, note, s, reply, 'File 12. Ask for the 2019 papers. (Sample note)' if s == 'confirmed' else '', json.dumps(H), at))
for n, r, x, done in (('Nita Sample', '+91 98765 43210', 'Is the office open on Saturday afternoon? (Sample message)', 0), ('Arun Sample', 'arun@example.com', 'Which papers should I bring to a first meeting? (Sample message)', 0), ('Jaya Sample', 'jaya@example.com', 'Thank you for the reply. (Sample message)', 1)): c.execute('INSERT INTO messages(name,reach,body,lang,done,at) VALUES(?,?,?,?,?,?)', (n, r, x, 'en', done, now - 7200))
store.put(c, 'mail', dict(host='smtp.gmail.com', port=587, user='office@example.com', password='sample', sender='office@example.com', office='office@example.com'))
for i, (to, sub, st) in enumerate((('dev@example.com', 'Your meeting is confirmed, YA-SAMPLE-104', 'sent'), ('leela@example.com', 'Another time for your meeting, YA-SAMPLE-103', 'failed'), ('meena@example.com', 'We have your request YA-SAMPLE-101', 'not set up'))): c.execute('INSERT INTO emails(to_addr,subject,body,ref,status,error,at) VALUES(?,?,?,?,?,?,?)', (to, sub, 'Dear visitor,\n\nThis is the text of a sample email.\n\nReference: YA-SAMPLE-10' + str(4 - i) + '\n\nYogi Associates', '', st, 'TimeoutError: timed out (sample)' if st == 'failed' else '', now - 3600 * (i + 1)))
from app import visits
import random; random.seed(7)
for back in range(400):  # invented visitor numbers, only for the pictures
    day = store.today() - dt.timedelta(back); n = random.randint(9, 26) - back // 40
    for k, x, m in [('visitor', '', n), ('view', '', n * 2 + 3), ('source', 'google', n // 2), ('source', 'direct', n // 5), ('source', 'link', n // 6), ('source', 'site', n // 9), ('source', 'social', n // 8), ('from', 'google.co.in', n // 2), ('from', 'link:whatsapp', n // 6), ('from', 'example.org', n // 9), ('page', '/', n), ('page', '/articles/' + d['articles'][0]['id'], n // 2), ('page', '/articles/' + d['articles'][1]['id'], n // 3), ('device', 'phone', n * 3 // 4), ('device', 'computer', n // 4), ('lang', 'hi', n // 2), ('lang', 'en', n - n // 2), ('request', '', back % 4 == 0), ('message', '', back % 6 == 0), ('signup', '', back % 9 == 0)]:
        if m > 0: visits.add(c, k, x, int(m), str(day))
for i, (e, l, st) in enumerate((('meena@example.com', 'hi', 'on'), ('karan@example.com', 'en', 'on'), ('leela@example.com', 'en', 'waiting'), ('om@example.com', 'hi', 'on'))): c.execute('INSERT INTO subscribers(email,lang,token,status,at,asked) VALUES(?,?,?,?,?,?)', (e, l, f'sample{i}', st, now - 90000 * (i + 1), now))
store.put(c, 'google', dict(link='https://meet.google.com/abc-defg-hij')); store.put(c, 'chat', dict(people=[dict(name='Asha Sample', number='919876543210'), dict(name='Ravi Sample', number='919876543211')]))
from app import diary, staff
import json as J
U = dict(id=1, name='Asha Sample', role='main', areas=[], cases='all'); T = lambda n: str(store.today() + dt.timedelta(n))
for n, sid, role, own in (('Kiran Sample', 'kiran.junior', 'junior', 'all'), ('Mohan Sample', 'mohan.clerk', 'clerk', 'own')): c.execute('INSERT INTO users(name,email,pass,at,role,areas,cases) VALUES(?,?,?,?,?,?,?)', (n, sid, 'x:x', now, role, J.dumps(staff.ROLES[role]), own))
for i, (a, z, court, stage, day) in enumerate((('Meena Sample', 'State', 'High Court (sample)', 'Arguments', 0), ('Karan Sample', 'Leela Sample', 'District Court (sample)', 'Evidence', 1), ('Dev Sample', 'City Council (sample)', 'High Court (sample)', 'Reply', 1), ('Om Sample', 'Tara Sample', 'Family Court (sample)', 'First hearing', 4), ('Nita Sample', 'State', 'High Court (sample)', 'Orders', 9), ('Arun Sample', 'Jaya Sample', 'District Court (sample)', 'Arguments', 12))): diary.create(c, U, dict(number=f'SAMPLE {i + 11}/2026', court=court, petitioner=a, respondent=z, stage=stage, next=T(day), side='Petitioner', client=a, phone='+919876543210', subject='Sample subject', judge='Sample Judge'))
c.execute('INSERT INTO hearings(case_id,day,purpose,result,by_user,at) VALUES(2,?,?,?,?,?)', (T(-3), 'Evidence', '', 'Asha Sample', now)); c.execute('INSERT INTO hearings(case_id,day,purpose,result,by_user,at) VALUES(2,?,?,?,?,?)', (T(-30), 'First hearing', 'Heard in part. (Sample)', 'Asha Sample', now))
store.put(c, 'court', {**store.get(c, 'court'), 'names': ['Asha Sample', 'Ravi Sample'], 'alert': True})
print('sample data ready')
