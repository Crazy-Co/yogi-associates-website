"""Newsletter: visitors sign up, confirm by email, and hear about new articles."""
import re, secrets, threading, time
from . import store, mail, pages

TEXT = {
    'join': (('Please confirm: updates from {office}', 'Hello,\n\nSomeone, we hope you, asked for new articles from {office} by email. Open this page and press Confirm:\n\n{link}\n\nIf it was not you, do nothing. You will not hear from us again.\n\n{office}\n'),
             ('कृपया पुष्टि करें: {office} से नई जानकारी', 'नमस्ते,\n\nइस पते पर {office} के नए लेख ईमेल से पाने का अनुरोध किया गया है। यह पृष्ठ खोलें और पुष्टि करें:\n\n{link}\n\nयदि यह आपने नहीं किया, तो कुछ न करें। आपको आगे कोई ईमेल नहीं आएगा।\n\n{office}\n')),
    'post': (('{title}', 'There is a new article on our website:\n\n{title}\n\n{start}\n\nRead it here:\n{url}\n\nThis is general information, not advice on your matter.\n\n{office}\n\nStop these emails: {link}\n'),
             ('{title}', 'हमारी वेबसाइट पर नया लेख है:\n\n{title}\n\n{start}\n\nयहाँ पढ़ें:\n{url}\n\nयह सामान्य जानकारी है, आपके मामले पर सलाह नहीं।\n\n{office}\n\nये ईमेल बंद करें: {link}\n')),
}
page = lambda base, r: f"{base}{'/hi' if r['lang'] == 'hi' else ''}/updates?key={r['token']}"


def join(c, email, lang, site, base):
    """The answer is the same for every address, so nobody can find out who has signed up."""
    r = c.execute('SELECT * FROM subscribers WHERE email=?', (email,)).fetchone()
    if r and r['status'] == 'on': return
    if not r: c.execute("INSERT INTO subscribers(email,lang,token,status,at) VALUES(?,?,?,'waiting',?)", (email, lang, secrets.token_urlsafe(18), store.now())); r = c.execute('SELECT * FROM subscribers WHERE email=?', (email,)).fetchone()
    ask(c, r, site, base)


def ask(c, r, site, base):
    if not base or not mail.ready(store.get(c, 'mail')): return False   # asked later, from the panel, once email works
    k = r['lang'] == 'hi'; v = dict(office=site['site']['name'][k] or site['site']['name'][0], link=page(base, r)); s, b = TEXT['join'][k]
    mail.queue(c, r['email'], s.format(**v), b.format(**v), ref='news'); c.execute('UPDATE subscribers SET asked=? WHERE id=?', (store.now(), r['id'])); return True


def send(c, a, site, base, who):
    """One email for each person who confirmed, one after the other. Returns how many, or None when it was already sent."""
    n = c.execute('INSERT OR IGNORE INTO posts(id,at,by_user) VALUES(?,?,?)', (a['id'], store.now(), who)).rowcount
    if not n: return None
    ids = []
    for r in c.execute("SELECT * FROM subscribers WHERE status='on'").fetchall():
        k = r['lang'] == 'hi'; t = lambda p: p[k] or p[0]; w = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', re.sub(r'^(## |- )|\*\*', '', t(a['body']), flags=re.M)); w = re.sub(r'\s+', ' ', w).strip()
        v = dict(office=t(site['site']['name']), title=t(a['title']), start=w if len(w) < 260 else w[:260].rsplit(' ', 1)[0] + ' …', url=f"{base}{'/hi' if k else ''}/articles/{a['id']}?from=newsletter", link=page(base, r)); s, b = TEXT['post'][k]
        ids.append(c.execute("INSERT INTO emails(to_addr,subject,body,ics,ref,status,at,stop) VALUES(?,?,?,'',?,'waiting',?,?)", (r['email'], s.format(**v)[:200], b.format(**v), 'post:' + a['id'], store.now(), f"{base}/api/unsubscribe?key={r['token']}")).lastrowid)
    threading.Thread(target=mail.each, args=(ids,), daemon=True).start(); return len(ids)
