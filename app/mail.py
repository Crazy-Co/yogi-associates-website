"""Emails. Each one is stored first and then sent in the background, so the office can always read what was, or was not, sent."""
import smtplib, ssl, time, threading
from email.message import EmailMessage
from . import store, booking

MODE = {'chamber': ('At the chamber', 'चैंबर में'), 'video': ('Video call', 'वीडियो कॉल'), 'phone': ('Telephone', 'टेलीफ़ोन')}

TEXT = {
    'received': (('We have your request {ref}', 'Dear {name},\n\nYour meeting request has reached the office. It is not a confirmed appointment yet. We will reply to confirm this time or suggest another.\n\nReference: {ref}\nPreferred time: {slot} (IST)\nHow you will meet: {mode}\n{link}'),
                 ('आपका अनुरोध मिला {ref}', '{name} जी,\n\nमुलाकात का आपका अनुरोध कार्यालय को मिल गया है। यह अभी पक्की मुलाकात नहीं है। हम इस समय की पुष्टि करेंगे या दूसरा समय सुझाएँगे।\n\nसंदर्भ संख्या: {ref}\nपसंदीदा समय: {slot} (भारतीय समय)\nमुलाकात का तरीका: {mode}\n{link}')),
    'confirmed': (('Your meeting is confirmed, {ref}', 'Dear {name},\n\nThe office has confirmed your meeting.\n\nTime: {slot} (IST)\nHow you will meet: {mode}\n{place}\n{reply}\n{link}'),
                  ('आपकी मुलाकात तय हुई, {ref}', '{name} जी,\n\nकार्यालय ने आपकी मुलाकात की पुष्टि कर दी है।\n\nसमय: {slot} (भारतीय समय)\nमुलाकात का तरीका: {mode}\n{place}\n{reply}\n{link}')),
    'proposed': (('Another time for your meeting, {ref}', 'Dear {name},\n\nThe office cannot meet at the time you chose and suggests this one instead.\n\nSuggested time: {slot} (IST)\nHow you will meet: {mode}\n{reply}\nPlease accept or cancel it here, or call the office.\n{link}'),
                 ('मुलाकात के लिए दूसरा समय, {ref}', '{name} जी,\n\nआपके चुने समय पर मुलाकात संभव नहीं है। कार्यालय यह समय सुझाता है।\n\nसुझाया गया समय: {slot} (भारतीय समय)\nमुलाकात का तरीका: {mode}\n{reply}\nकृपया यहाँ स्वीकार या रद्द करें, या कार्यालय को फ़ोन करें।\n{link}')),
    'declined': (('About your request {ref}', 'Dear {name},\n\nThe office is unable to take up your meeting request. Please do not treat this as advice on your matter. If a deadline is near, please speak to another advocate soon.\n{reply}'),
                 ('आपके अनुरोध {ref} के बारे में', '{name} जी,\n\nकार्यालय आपके मुलाकात के अनुरोध को स्वीकार नहीं कर पा रहा है। इसे अपने मामले पर सलाह न समझें। यदि कोई समय-सीमा निकट है, तो कृपया शीघ्र किसी अन्य अधिवक्ता से मिलें।\n{reply}')),
    'cancelled': (('Your meeting {ref} is cancelled', 'Dear {name},\n\nThe meeting on {slot} (IST) is cancelled.\n{reply}'),
                  ('आपकी मुलाकात {ref} रद्द हुई', '{name} जी,\n\n{slot} (भारतीय समय) की मुलाकात रद्द कर दी गई है।\n{reply}')),
}


def ready(m): return bool(m['host'] and m['sender'])


def queue(c, to, subject, body, ref='', ics=''):
    m = store.get(c, 'mail')
    st = 'waiting' if ready(m) else 'not set up'
    i = c.execute('INSERT INTO emails(to_addr,subject,body,ics,ref,status,at) VALUES(?,?,?,?,?,?,?)', (to, subject.replace('\n', ' ')[:200], body, ics, ref, st, store.now())).lastrowid
    if st == 'waiting': threading.Thread(target=send, args=(i,), daemon=True).start()
    return st


def send(i):
    c = store.connect()
    try:
        r = c.execute('SELECT * FROM emails WHERE id=?', (i,)).fetchone(); m = store.get(c, 'mail')
        try:
            deliver(m, r['to_addr'], r['subject'], r['body'], r['ics'], r['stop'] or ''); c.execute("UPDATE emails SET status='sent',error='' WHERE id=?", (i,))
        except Exception as e:
            c.execute("UPDATE emails SET status='failed',error=? WHERE id=?", (f'{type(e).__name__}: {e}'[:300], i))
    finally:
        c.close()


def secret(to, subject, body):
    """Sends something that must not be readable in the list of emails, such as a code. The list only shows that it went out."""
    def go():
        c = store.connect(); st, err = 'sent', ''
        try:
            try: deliver(store.get(c, 'mail'), to, subject, body)
            except Exception as e: st, err = 'failed', f'{type(e).__name__}: {e}'[:300]
            c.execute("INSERT INTO emails(to_addr,subject,body,ics,ref,status,error,at) VALUES(?,?,'The words of this email are not kept, because it carried a code.','','code',?,?,?)", (to, subject, st, err, store.now()))
        finally: c.close()
    threading.Thread(target=go, daemon=True).start()


def each(ids):
    """One after the other, with a short pause, so that the mail account is not blocked for sending too fast."""
    for i in ids: send(i); time.sleep(1)


def deliver(m, to, subject, body, ics='', stop=''):
    e = EmailMessage(); e['From'] = m['sender']; e['To'] = to; e['Subject'] = subject; e.set_content(body)
    if stop: e['List-Unsubscribe'] = f'<{stop}>'; e['List-Unsubscribe-Post'] = 'List-Unsubscribe=One-Click'
    if ics: e.add_attachment(ics.encode(), maintype='text', subtype='calendar', filename='meeting.ics')
    port = int(m['port']); ctx = ssl.create_default_context()
    with (smtplib.SMTP_SSL(m['host'], port, timeout=20, context=ctx) if port == 465 else smtplib.SMTP(m['host'], port, timeout=20)) as s:
        if port != 465:
            s.ehlo()
            if s.has_extn('starttls'): s.starttls(context=ctx); s.ehlo()
            elif m['user'] and m['host'] not in ('127.0.0.1', 'localhost'): raise RuntimeError('This mail server does not offer a secure connection')
        if m['user']: s.login(m['user'], m['password'])
        s.send_message(e)


def visitor(c, kind, r, site, base):
    L = r['lang']; k = 1 if L == 'hi' else 0; subj, body = TEXT[kind][k]; g = store.get(c, 'booking')
    addr = site['contact']['address'][k]; ph = site['contact']['phones'][0] if site['contact']['phones'] else ''
    link = f"\n{('See or cancel this request', 'यह अनुरोध देखें या रद्द करें')[k]}: {base}{'/hi' if k else ''}/meeting?ref={r['ref']}&key={r['token']}\n" if base else ''
    v = dict(name=r['name'], ref=r['ref'], slot=booking.slot_text(r['slot'], L), mode=MODE[r['mode']][k], place=f"{('Address', 'पता')[k]}: {addr}" if r['mode'] == 'chamber' else f"{('Join here', 'यहाँ जुड़ें')[k]}: {r['meet']}" if r['meet'] else '', reply=('\n' + r['reply'] + '\n') if r['reply'] else '', link=link)
    text = subj.format(**v), body.format(**v).rstrip() + f"\n\n{site['site']['name'][k]}\n{ph}\n\n{site['notices']['disclaimer'][k]}\n"
    ics = booking.ics(r, g['length'], site) if kind == 'confirmed' else ''
    return queue(c, r['email'], *text, ref=r['ref'], ics=ics)


def office(c, r, line, base):
    m = store.get(c, 'mail')
    if not m['office']: return
    queue(c, m['office'], f"{line} {r['ref']}", f"{line}.\n\n{r['ref']}\n{booking.slot_text(r['slot'], 'en')} (IST)\n{MODE[r['mode']][0]}\n\nOpen it here: {base or 'your website address'}/admin#requests/{r['ref']}\n", ref=r['ref'])
