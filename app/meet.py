"""Google Meet: a new link for every confirmed video call, through the office's Google Calendar, or one fixed link."""
import json, time, secrets, threading, urllib.request, urllib.parse, urllib.error, datetime as dt
from . import store

AUTH, TOKEN, API = 'https://accounts.google.com/o/oauth2/v2/auth', 'https://oauth2.googleapis.com/token', 'https://www.googleapis.com/calendar/v3/calendars/primary/events'
SCOPE = 'https://www.googleapis.com/auth/calendar.events'


def call(url, method='GET', body=None, token=None, form=False):
    raw = urllib.parse.urlencode(body).encode() if form else json.dumps(body).encode() if body is not None else None
    h = {'Content-Type': 'application/x-www-form-urlencoded' if form else 'application/json', **({'Authorization': 'Bearer ' + token} if token else {})}
    with urllib.request.urlopen(urllib.request.Request(url, raw, h, method=method), timeout=12) as r: b = r.read(); return json.loads(b) if b else {}


def start(c, origin):
    """The address of Google's own sign-in page. The random state is checked, once, when Google sends the person back."""
    G = store.get(c, 'google'); st = secrets.token_urlsafe(24); store.put(c, 'google_state', dict(state=st, origin=origin, until=store.now() + 900))
    return AUTH + '?' + urllib.parse.urlencode(dict(client_id=G['client_id'], redirect_uri=origin + '/admin/google', response_type='code', scope=SCOPE, access_type='offline', prompt='consent', state=st))


def finish(c, q):
    s = store.get(c, 'google_state') or {}; store.put(c, 'google_state', {}); G = store.get(c, 'google')
    if not s or s['until'] < store.now() or not secrets.compare_digest(s['state'].encode(), q.get('state', '').encode()): return 'The sign-in took too long. Press Connect again.'
    if not q.get('code'): return 'Google did not give permission. Nothing was changed.'
    try: t = call(TOKEN, 'POST', dict(code=q['code'], client_id=G['client_id'], client_secret=G['secret'], redirect_uri=s['origin'] + '/admin/google', grant_type='authorization_code'), form=True)
    except urllib.error.HTTPError: return 'Google refused the client ID or secret. Check both and try again.'
    except Exception: return 'Google could not be reached. Try again.'
    if not t.get('refresh_token'): return 'Google did not give lasting access. Press Connect again.'
    if SCOPE not in t.get('scope', SCOPE): return 'Please tick the calendar permission on the Google page.'
    G.update(refresh=t['refresh_token'], error=''); store.put(c, 'google', G); return ''


def token(G): return call(TOKEN, 'POST', dict(refresh_token=G['refresh'], client_id=G['client_id'], client_secret=G['secret'], grant_type='refresh_token'), form=True)['access_token']


def create(c, r, site):
    """Returns (link, event id) for a confirmed meeting. A problem at Google never stops the confirmation: the fixed link is used instead."""
    G = store.get(c, 'google'); video = r['mode'] == 'video'; fixed = G['link'] if video else ''
    if not G['refresh'] or not (video or G['all']): return fixed, ''
    a = dt.datetime.fromisoformat(r['slot']); z = a + dt.timedelta(minutes=store.get(c, 'booking')['length']); at = lambda d: dict(dateTime=d.isoformat() + '+05:30', timeZone='Asia/Kolkata')
    e = dict(summary=f"{r['name']} ({r['ref']})", description='Confirmed on the website', start=at(a), end=at(z), location=site['contact']['address'][0] if r['mode'] == 'chamber' else r['phone'] if r['mode'] == 'phone' else '')
    if video: e['conferenceData'] = dict(createRequest=dict(requestId=secrets.token_hex(12), conferenceSolutionKey=dict(type='hangoutsMeet')))
    try:
        t = token(G); x = call(API + '?conferenceDataVersion=1&sendUpdates=none', 'POST', e, t)
        for _ in range(3):
            if not video or x.get('hangoutLink'): break
            time.sleep(1); x = call(f"{API}/{x['id']}", token=t)
        if G['error']: store.put(c, 'google', {**G, 'error': ''})
        return x.get('hangoutLink') or fixed, x['id']
    except Exception as x:
        code = getattr(x, 'code', 0); G['error'] = 'Google no longer accepts the connection. Press Connect again.' if code in (400, 401, 403) else 'Google could not be reached for the last meeting.'
        store.put(c, 'google', G); return fixed, ''


def attach(c, r, site):
    link, ev = create(c, r, site); c.execute('UPDATE requests SET meet=?,event=? WHERE id=?', (link, ev, r['id'])); return c.execute('SELECT * FROM requests WHERE id=?', (r['id'],)).fetchone()


def drop(c, r):
    """The meeting moved, was cancelled or deleted: takes it out of the calendar."""
    c.execute("UPDATE requests SET meet='',event='' WHERE id=?", (r['id'],)); G = store.get(c, 'google')
    if not r['event'] or not G['refresh']: return
    def go():
        try: call(f"{API}/{r['event']}?sendUpdates=none", 'DELETE', token=token(G))
        except Exception: pass
    threading.Thread(target=go, daemon=True).start()
