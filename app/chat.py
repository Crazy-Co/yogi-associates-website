"""WhatsApp for the office, through Meta's WhatsApp Cloud API: alerts with buttons, and answers straight from the chat."""
import os, re, json, hmac, hashlib, threading, urllib.request, urllib.parse, urllib.error, datetime as dt
from . import store, booking, mail

API = os.environ.get('YA_GRAPH') or 'https://graph.facebook.com/v27.0'
WAY = {'chamber': 'At the chamber', 'video': 'Video call', 'phone': 'Telephone'}
TEMPLATES = [dict(name='office_new_request', category='UTILITY', language='en', components=[
    dict(type='BODY', text='New meeting request from {{1}}.\nTime: {{2}}\nHow: {{3}}\nAbout: {{4}}\nReference: {{5}}\nChoose an answer below.', example=dict(body_text=[['Meena Sample', 'Tuesday 5 January 2027, 10:30 am', 'Video call', 'Property', 'YA-270105-123']])),
    dict(type='BUTTONS', buttons=[dict(type='QUICK_REPLY', text=t) for t in ('Confirm', 'Other time', 'Decline')])]),
    dict(name='office_update', category='UTILITY', language='en', components=[
        dict(type='BODY', text='Website update: {{1}}\nFrom: {{2}}\nTap the button to see more.', example=dict(body_text=[['A visitor cancelled a meeting', 'Meena Sample, YA-270105-123']])), dict(type='BUTTONS', buttons=[dict(type='QUICK_REPLY', text='Show')])]),
    dict(name='office_hearings', category='UTILITY', language='en', components=[
        dict(type='BODY', text='Hearings on {{1}}.\nIn the diary: {{2}}\n{{3}}\nPlease look at the official cause list too.', example=dict(body_text=[['Tuesday 5 January 2027', '2', '1. CRLMA 123/2026, High Court, Jaipur, room 5, item 14']]))])]


def ready(W): return bool(W['on'] and W['phone_id'] and W['token'] and W['people'])
def linked(W): return bool(W['on'] and W['phone_id'] and W['token'])
def digits(s): d = re.sub(r'\D', '', s or ''); return '91' + d if len(d) == 10 else '91' + d[1:] if len(d) == 11 and d[0] == '0' else d


def call(W, path, body=None):
    """Sends body, or only reads when there is none."""
    r = urllib.request.Request(f'{API}/{path}', None if body is None else json.dumps(body).encode(), {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + W['token']})
    try:
        with urllib.request.urlopen(r, timeout=15) as f: return json.loads(f.read())
    except urllib.error.HTTPError as e:
        try: m = json.loads(e.read())['error']; m = (m.get('error_data') or {}).get('details') or m.get('error_user_msg') or m['message']
        except Exception: m = f'error {e.code}'
        raise RuntimeError(m[:300])


def note(c, error): store.put(c, 'chat_last', dict(at=store.now(), error=error))


def key_left(c):
    """Days until the access key stops working, when Meta has told us."""
    u = store.get(c, 'chat_until'); return None if not u else (u - store.now()) // 86400


def trouble(c):
    """One line for the Home page when alerts do not arrive, or soon will not."""
    if not ready(store.get(c, 'chat')): return ''
    if (store.get(c, 'chat_last') or {}).get('error'): return 'The last WhatsApp alert failed.'
    d = key_left(c); return '' if d is None or d > 10 else 'The WhatsApp access key has expired.' if d < 0 else 'The WhatsApp access key expires soon.'


def connect(W, pin):
    """The two steps that Meta's own pages do not offer: registering the number, and sending what happens on the account to this website."""
    if pin: call(W, W['phone_id'] + '/register', dict(messaging_product='whatsapp', pin=pin))
    call(W, W['account'] + '/subscribed_apps', {})


def check(c, W):
    """Asks Meta about every step. Returns [done, what, what to do] for each. None means that Meta did not say."""
    out = []; app = ''
    def ask(path):
        try: return call(W, path), ''
        except RuntimeError as e: return None, str(e)
    r, e = ask(W['phone_id'] + '?fields=display_phone_number,verified_name,status')
    if r is None: out.append([False, 'Phone number', f'Check the phone number ID and the access token. Meta said: {e}'])
    else:
        ok = r.get('status') == 'CONNECTED'; out.append([ok, f"Phone number {r.get('display_phone_number') or ''}".strip(), '' if ok else 'Not registered yet. Enter a PIN and press Connect the number.'])
    k, e = ask('debug_token?input_token=' + urllib.parse.quote(W['token'], safe='')); k = (k or {}).get('data') or {}
    if k:
        app = str(k.get('app_id') or ''); end = k.get('expires_at') or 0; store.put(c, 'chat_until', end); miss = [x for x in ('whatsapp_business_messaging', 'whatsapp_business_management') if x not in (k.get('scopes') or [])]; live = k.get('is_valid', True) and (not end or end > store.now())
        out.append([bool(live and not miss), 'Access token' + (' works until ' + dt.datetime.fromtimestamp(end, dt.timezone(dt.timedelta(hours=5.5))).strftime('%d %B %Y').lstrip('0') if live and end else ' does not expire' if live else ''), 'It has expired. Make a new one and paste it here.' if not live else 'Make a new one with this permission: ' + ', '.join(miss) if miss else ''])
    else: store.put(c, 'chat_until', 0); out.append([None, 'Access token', 'Meta did not say when it expires. Look at Meta, under System users.'])
    r, e = ask(W['account'] + '/subscribed_apps'); A = [str((x.get('whatsapp_business_api_data') or {}).get('id') or '') for x in (r or {}).get('data') or []]; ok = bool(A) and (not app or app in A)
    out.append([ok, 'Account linked to your Meta app', '' if ok else 'Press Connect the number.' if r is not None else f'Check the business account ID. Meta said: {e}'])
    r, e = ask(W['account'] + '/message_templates?fields=name,status&limit=200'); S = {x.get('name'): x.get('status') for x in (r or {}).get('data') or []}
    for t in TEMPLATES:
        v = S.get(t['name']); out.append([v == 'APPROVED', f"Alert message “{t['name']}”", '' if v == 'APPROVED' else 'Meta is still looking at it. Check again later.' if v in ('PENDING', 'IN_APPEAL') else f'Meta answered: {v.lower()}. Open WhatsApp Manager to see why.' if v else 'Press Create the messages at Meta.'])
    h = store.get(c, 'chat_heard'); out.append([bool(h), 'Answers reach this website', '' if h else 'Nothing has arrived yet. Write “hi” from an office phone to the number that sends the alerts. If this stays, check the callback address, the word messages, and that the app is published.'])
    return out


def post(W, to, kind, x): return call(W, W['phone_id'] + '/messages', {'messaging_product': 'whatsapp', 'to': '+' + to, 'type': kind, kind: x})
def text(W, to, s): post(W, to, 'text', dict(body=s[:4000], preview_url=False))
def buttons(W, to, s, B): post(W, to, 'interactive', dict(type='button', body=dict(text=s[:1000]), action=dict(buttons=[dict(type='reply', reply=dict(id=i[:250], title=t[:20])) for i, t in B[:3]])))
def link(W, to, s, label, url): post(W, to, 'interactive', dict(type='cta_url', body=dict(text=s[:1000]), action=dict(name='cta_url', parameters=dict(display_text=label[:20], url=url))))
def choices(W, to, s, label, R): post(W, to, 'interactive', dict(type='list', body=dict(text=s[:1000]), action=dict(button=label[:20], sections=[dict(title=label[:24], rows=[dict(id=i[:200], title=t[:24], description=d[:72]) for i, t, d in R[:10]])])))


# ---------- words ----------
def card(r): return f"*{r['name']}*\n{booking.slot_text(r['slot'], 'en')}\n{WAY[r['mode']]}{', ' + r['subject'] if r['subject'] else ''}\n{r['phone']}\n{r['ref']}"
def acts(r):
    k = f"|{r['ref']}|{r['slot']}"
    return [('confirm' + k, 'Confirm'), ('other' + k, 'Other time'), ('askdecline' + k, 'Decline')] if r['status'] in ('new', 'proposed') else [('other' + k, 'Other time'), ('askcancel' + k, 'Cancel meeting')] if r['status'] == 'confirmed' else []


CLIENT = {'new': ('we have your meeting request {ref} for {slot}. It is not confirmed yet.', '{slot} के लिए मुलाकात का आपका अनुरोध {ref} मिल गया है। यह अभी पक्का नहीं है।'),
          'confirmed': ('your meeting is confirmed for {slot} (IST). {how}{meet}\nReference: {ref}', 'आपकी मुलाकात {slot} (भारतीय समय) पर तय है। {how}{meet}\nसंदर्भ: {ref}'),
          'proposed': ('we cannot meet at the time you chose. Would {slot} (IST) suit you?{link}\nReference: {ref}', 'आपके चुने समय पर मुलाकात संभव नहीं है। क्या {slot} (भारतीय समय) ठीक रहेगा?{link}\nसंदर्भ: {ref}'),
          'declined': ('we are unable to take up your meeting request {ref}. This is not advice on your matter. If a deadline is near, please speak to another advocate soon.', 'हम आपका अनुरोध {ref} स्वीकार नहीं कर पा रहे हैं। इसे सलाह न समझें। यदि कोई समय-सीमा निकट है, तो कृपया शीघ्र किसी अन्य अधिवक्ता से मिलें।'),
          'cancelled': ('the meeting on {slot} ({ref}) is cancelled.', '{slot} की मुलाकात ({ref}) रद्द कर दी गई है।'), 'completed': ('thank you for meeting us.', 'मिलने के लिए धन्यवाद।')}


def client(r, site, base):
    """A WhatsApp link that opens a chat with the visitor, with the right words already written. Nothing is sent until a person presses send."""
    k = r['lang'] == 'hi'; office = site['site']['name'][k] or site['site']['name'][0]
    v = dict(ref=r['ref'], slot=booking.slot_text(r['slot'], r['lang']), how=mail.MODE[r['mode']][k] + '.', meet=f"\n{r['meet']}" if r['meet'] else f"\n{site['contact']['address'][k]}" if r['mode'] == 'chamber' else '', link=f"\n{base}{'/hi' if k else ''}/meeting?ref={r['ref']}&key={r['token']}" if base else '')
    t = f"{r['name']} जी, {office} की ओर से: " if k else f"Dear {r['name']}, this is {office}: "
    return f"https://wa.me/{digits(r['phone'])}?text={urllib.parse.quote(t + CLIENT[r['status']][k].format(**v) + (chr(10) + r['reply'] if r['reply'] else ''))}"


# ---------- alerts ----------
def recent(c, n): return store.now() - (store.get(c, 'chat_seen') or {}).get(n, 0) < 23 * 3600   # Meta allows free wording for 24 hours after the last message from that number


def alert(c, r=None, line='', who='', more=''):
    """Tells everyone on the list, in the background. The visitor's description of the matter is left out on purpose."""
    W = store.get(c, 'chat')
    if not ready(W): return
    r = dict(r) if r else None
    def go():
        c = store.connect(); err = ''; t0 = store.now()
        try:
            for p in W['people']:
                n = p['number']
                try:
                    if recent(c, n):
                        if r: buttons(W, n, f"{line}\n\n{card(r)}", acts(r)) if acts(r) else text(W, n, f"{line}\n\n{card(r)}")
                        else: buttons(W, n, f'{line}\n\n{who}\n{more}'.strip(), [('messages', 'All messages')])
                    else:
                        one = lambda s: re.sub(r'\s+', ' ', s or '-').strip()[:200] or '-'
                        fresh = r and r['status'] == 'new'; v = [r['name'], booking.slot_text(r['slot'], 'en'), WAY[r['mode']], r['subject'], r['ref']] if fresh else [line, f"{r['name']}, {r['ref']}" if r else who]
                        B = [i for i, _ in acts(r)] if fresh else [f"show|{r['ref']}" if r else 'messages']
                        post(W, n, 'template', dict(name=TEMPLATES[0 if fresh else 1]['name'], language=dict(code='en'), components=[dict(type='body', parameters=[dict(type='text', text=one(x)) for x in v])] + [dict(type='button', sub_type='quick_reply', index=str(i), parameters=[dict(type='payload', payload=b)]) for i, b in enumerate(B)]))
                except Exception as e: err = str(e)
            L = store.get(c, 'chat_last') or {}
            if err or not (L.get('error') and L['at'] >= t0): note(c, err)   # Meta may already have reported that one could not be delivered
        finally: c.close()
    threading.Thread(target=go, daemon=True).start()


def hearings(c, number, day, lines, body):
    """The evening list for one person. It never carries names of clients, and it gives no right to answer meeting requests."""
    W = store.get(c, 'chat'); n = digits(number)
    def go():
        c = store.connect()
        try:
            one = re.sub(r'\s+', ' ', body).strip()
            if recent(c, n): text(W, n, f'*Hearings on {day}*\n\n{body}')
            else: post(W, n, 'template', dict(name='office_hearings', language=dict(code='en'), components=[dict(type='body', parameters=[dict(type='text', text=x) for x in (day, str(len(lines)), one if len(one) <= 700 else one[:660] + '... See the diary for all of them.')])]))
            note(c, '')
        except Exception as e: note(c, str(e)[:300])
        finally: c.close()
    threading.Thread(target=go, daemon=True).start()


# ---------- answers from the chat ----------
def genuine(W, raw, sig):
    """Meta signs every message with the app secret. Without the secret nothing is accepted."""
    return bool(W['secret']) and hmac.compare_digest('sha256=' + hmac.new(W['secret'].encode(), raw, hashlib.sha256).hexdigest(), sig or '')


def incoming(c, body, base, decide):
    W = store.get(c, 'chat')
    if not ready(W): return
    for e in body.get('entry') or []:
        for ch in e.get('changes') or []:
            v = ch.get('value') or {}
            if (v.get('metadata') or {}).get('phone_number_id') != W['phone_id']: continue
            store.put(c, 'chat_heard', store.now())
            for x in v.get('statuses') or []:   # "accepted" is not "delivered": Meta reports a failure later
                if x.get('status') == 'failed': e = (x.get('errors') or [{}])[0]; note(c, str((e.get('error_data') or {}).get('details') or e.get('message') or e.get('title') or 'not delivered')[:300])
            for m in v.get('messages') or []:
                ids = store.get(c, 'chat_ids') or {}; uid = str(m.get('from_user_id') or '')[:200]; frm = m.get('from') or ids.get(uid)   # people with a WhatsApp username can arrive without their number
                p = next((x for x in W['people'] if x['number'] == frm), None)
                if p and uid and ids.get(uid) != frm: store.put(c, 'chat_ids', {**{k: n for k, n in ids.items() if n != frm}, uid: frm})
                if not p or store.limited(c, 'wa:' + str(m.get('id'))[:120], 1, 86400): continue   # strangers get no answer, and a repeated delivery is ignored
                store.put(c, 'chat_seen', {**(store.get(c, 'chat_seen') or {}), p['number']: store.now()})
                i = m.get('interactive') or {}; said = (m.get('button') or {}).get('payload') or (i.get('button_reply') or i.get('list_reply') or {}).get('id') or (m.get('text') or {}).get('body') or ''
                try: answer(c, W, p, said.strip(), base, decide); note(c, '')
                except Exception as x: note(c, str(x)[:300])


def answer(c, W, p, said, base, decide):
    n = p['number']; a, _, rest = said.partition('|'); ref, _, slot = rest.partition('|'); slot, _, new = slot.partition('|'); site = store.published(c)
    get = lambda: c.execute('SELECT * FROM requests WHERE ref=?', (ref,)).fetchone()
    if a in ('show', 'confirm', 'other', 'to', 'askdecline', 'decline', 'askcancel', 'cancel') and ref:
        r = get()
        if not r: return text(W, n, 'This request no longer exists.')
        if a == 'show': return buttons(W, n, card(r), acts(r)) if acts(r) else text(W, n, f"{card(r)}\n{r['status'].capitalize()}")
        if r['slot'] != slot or not acts(r) or (a in ('confirm', 'decline', 'askdecline') and r['status'] not in ('new', 'proposed')) or (a in ('cancel', 'askcancel') and r['status'] != 'confirmed'):
            t = f"This has changed since. Now: {r['status']}.\n\n{card(r)}"; return buttons(W, n, t, acts(r)) if acts(r) else text(W, n, t)
        k = f'|{ref}|{slot}'
        if a == 'askdecline': return buttons(W, n, f"Decline {r['name']}'s request?", [('decline' + k, 'Yes, decline'), (f'show|{ref}', 'Go back')])
        if a == 'askcancel': return buttons(W, n, f"Cancel the meeting with {r['name']} on {booking.slot_text(slot, 'en')}?", [('cancel' + k, 'Yes, cancel it'), (f'show|{ref}', 'Keep it')])
        if a == 'other':
            S = [f'{d}T{t}' for d, T in booking.open_slots(c, r['id']).items() for t in T if f'{d}T{t}' != slot]; by = {}
            for s in S: by.setdefault(s[:10], []).append(s)
            few = sorted([s for T in by.values() for s in T[:3]])[:10]   # up to three times a day, so that several days are offered
            if not few: return text(W, n, 'No other time is open. Add some under Timings in the panel.')
            return choices(W, n, f"Choose another time for {r['name']}. They are asked whether it suits them.", 'Open times', [(f'to|{ref}|{slot}|{s}', dt.date.fromisoformat(s[:10]).strftime('%a %d %b, ') + booking.time_text(s[11:], 'en'), WAY[r['mode']]) for s in few])
        try: x = decide(c, dict(name=f"{p['name']} (WhatsApp)"), base, ref, dict(act={'to': 'propose'}.get(a, a), slot=new))
        except Exception as e:
            if hasattr(e, 'data'): return text(W, n, e.data['error'])
            raise
        r = get(); done = {'confirm': 'Confirmed', 'to': 'New time offered', 'decline': 'Declined', 'cancel': 'Cancelled'}[a]
        told = 'An email is on its way to them.' if x['mail'] == 'waiting' else 'Email is not set up, so please tell them.'
        return link(W, n, f"{done}: {r['name']}\n{booking.slot_text(r['slot'], 'en')}{chr(10) + r['meet'] if r['meet'] else ''}\n{told}", 'Message the client', client(r, site, base))
    if a == 'messages' or said.lower() in ('messages', 'message'):
        M = c.execute('SELECT * FROM messages WHERE done=0 ORDER BY id DESC LIMIT 5').fetchall()
        return text(W, n, '\n\n'.join(f"*{m['name']}*, {m['reach']}\n{m['body'][:500]}" for m in M) or 'No messages are waiting.')
    if said.lower() in ('today', 'tomorrow'):
        d = (store.today() + dt.timedelta(said.lower() == 'tomorrow')).isoformat(); R = c.execute("SELECT * FROM requests WHERE status='confirmed' AND slot LIKE ? ORDER BY slot", (d + '%',)).fetchall()
        return text(W, n, '\n\n'.join(card(r) + (f"\n{r['meet']}" if r['meet'] else '') for r in R) or f'No confirmed meetings {said.lower()}.')
    R = c.execute("SELECT * FROM requests WHERE status IN ('new','proposed') ORDER BY slot LIMIT 10").fetchall()
    if R: return choices(W, n, f"{len(R)} waiting. Choose one to answer. You can also write today, tomorrow or messages.", 'Open requests', [(f"show|{r['ref']}", r['name'], booking.slot_text(r['slot'], 'en')) for r in R])
    text(W, n, 'Nothing is waiting. You can write today, tomorrow or messages.')
