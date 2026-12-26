"""Court data from eCourtsIndia, a paid private service. Nothing is asked without first setting the money aside under the limits of the office."""
import os, re, json, time, socket, urllib.request, urllib.parse, urllib.error
from . import store

API = os.environ.get('YA_COURTS') or 'https://webapi.ecourtsindia.com/api/partner'
WHAT = {'list': 'Hearing list', 'search': 'Update by name', 'refresh': 'Fresh copy from the court', 'case': 'Case details', 'order': 'Order summary'}
CNR = re.compile(r'[A-Z]{4}[A-Z0-9]\d{11}$')
WAIT = 25  # seconds to wait for a fresh copy from the court


class No(Exception):
    """Something the office has to know, in plain words."""


def ready(C): return bool(C['key'])
def rs(p): return f'₹{p / 100:,.2f}'.removesuffix('.00')
def cost(C, kind): return round(C['prices'][kind] * 100)


def used(c):
    t = store.today().isoformat(); q = lambda d: c.execute("SELECT COALESCE(SUM(paise),0) FROM spend WHERE state<>'free' AND day LIKE ?", (d + '%',)).fetchone()[0]
    return dict(month=q(t[:7]), day=q(t))


def note(c, error): store.put(c, 'court_last', dict(at=store.now(), error=error))


def ask(C, path, query=None, body=None, timeout=30):
    """One question to the service. Raises No with .charged = False when the service refused, so that it cost nothing."""
    r = urllib.request.Request(API + '/' + path + ('?' + urllib.parse.urlencode(query, doseq=True) if query else ''), json.dumps(body).encode() if body is not None else None, {'Authorization': 'Bearer ' + C['key'], 'Accept': 'application/json', 'User-Agent': 'office-diary/1.0', **({'Content-Type': 'application/json'} if body is not None else {})})
    def no(t, charged=False, code=0): e = No(t); e.charged, e.code = charged, code; return e
    try:
        with urllib.request.urlopen(r, timeout=timeout) as f: d = json.loads(f.read())
        if not isinstance(d, dict): raise ValueError
        return d.get('data')
    except urllib.error.HTTPError as e:
        try: x = json.loads(e.read()).get('error') or {}; code = str(x.get('code') or '')
        except Exception: code = ''
        raise no({401: 'The key was refused. Paste a new one under Setup, Court data.', 402: 'The credit at eCourtsIndia is used up. Add credit in your account there.', 403: 'eCourtsIndia has paused this account. Sign in there to see why.', 404: 'eCourtsIndia has no record of this.', 429: 'Too many questions at once. Try again in a minute.', 524: 'eCourtsIndia is still working on it. Press again in a minute. It cost nothing.'}.get(e.code, 'The CNR number is not right.' if code == 'INVALID_CNR' else f'eCourtsIndia could not answer now (error {e.code}). Try again later.'), code=e.code)
    except (TimeoutError, socket.timeout): raise no('eCourtsIndia took too long to answer.', True)
    except urllib.error.URLError as e: raise no('eCourtsIndia took too long to answer.' if isinstance(e.reason, TimeoutError) else 'eCourtsIndia cannot be reached. Check the internet connection.', isinstance(e.reason, TimeoutError))
    except (ValueError, OSError): raise no('eCourtsIndia gave an answer that could not be read.', True)


def pay(c, kind, item, who, path, query=None, body=None, timeout=30):
    """Sets the price aside in one step, asks, and gives the money back only when it is certain that nothing was charged."""
    C = store.get(c, 'court'); p = cost(C, kind)
    if not ready(C): raise No('Add the key first, under Setup, Court data.')
    c.execute('BEGIN IMMEDIATE')
    try:
        u = used(c)
        if u['month'] + p > C['month'] * 100: raise No(f"This would pass your limit of {rs(C['month'] * 100)} a month. Nothing was asked. The main advocate can change the limit under Setup, Court data.")
        if u['day'] + p > C['day'] * 100: raise No(f"This would pass your limit of {rs(C['day'] * 100)} a day. Nothing was asked. Try again tomorrow, or change the limit under Setup, Court data.")
        i = c.execute("INSERT INTO spend(day,kind,item,paise,state,by_user,at) VALUES(?,?,?,?,'held',?,?)", (store.today().isoformat(), kind, item[:120], p, who, store.now())).lastrowid; c.execute('COMMIT')
    except BaseException: c.execute('ROLLBACK'); raise
    state = 'spent'
    try: d = ask(C, path, query, body, timeout); state = 'free' if kind == 'order' and not (d or {}).get('aiAnalysis') else 'spent'; note(c, ''); return d
    except No as e:
        if not e.charged or kind == 'order': state = 'free'   # a slow order is not charged, the guide of the service says
        note(c, str(e)); raise
    finally: c.execute('UPDATE spend SET state=? WHERE id=?', (state, i))


def test(c):
    """A free question, to see whether the key works."""
    C = store.get(c, 'court'); d = ask(C, 'causelist/available-dates', dict(state=C['state'])); note(c, ''); return sorted(str(x)[:10] for x in d or [])[-1:]


def dates(c): C = store.get(c, 'court'); return {str(x)[:10] for x in ask(C, 'causelist/available-dates', dict(state=C['state'])) or []}


def lists(c, name, day, who):
    """Every entry with this advocate in the hearing lists of one day. Each page is paid for."""
    C = store.get(c, 'court'); out = []; k = 0
    while True:
        d = pay(c, 'list', f'{name}, {day}', who, 'causelist/search', dict(advocate=name, date=day, state=C['state'], limit=200, offset=k)) or {}; L = d.get('results') or []; out += L; k += 200
        if len(L) < 200 or k >= 1000: return out


def pending(c, names, who):
    """Every pending case under these names, 200 for each payment, and whether that was all of them."""
    out = []; k = 1
    while True:
        d = pay(c, 'search', ', '.join(names) + (f', page {k}' if k > 1 else ''), who, 'v2/search', dict(advocates=names, caseStatuses='PENDING', sortBy='filingDate desc', pageSize=200, page=k)) or {}; out += d.get('results') or []
        if not d.get('hasNextPage'): return out, True
        if k >= 20: return out, False
        k += 1


def case(c, cnr, who, fresh=True):
    """The whole record. First asks the court for a fresh copy, when that is wanted, and waits a little for it."""
    if fresh:
        C = store.get(c, 'court'); u = used(c); need = cost(C, 'refresh') + cost(C, 'case')
        if u['month'] + need > C['month'] * 100 or u['day'] + need > C['day'] * 100: raise No(f'A full check costs {rs(need)}, which would pass your limit. Nothing was asked. The main advocate can change the limit under Setup, Court data.')
        try:
            pay(c, 'refresh', cnr, who, f'case/{cnr}/refresh', body={}); end = time.time() + WAIT
            while time.time() < end:
                time.sleep(min(3, WAIT / 5)); r = ((ask(C, 'case/bulk-refresh-status', body=dict(cnrs=[cnr])) or {}).get('results') or [{}])[0]
                if r.get('status') not in ('PENDING', 'QUEUED', 'PROCESSING'): break
        except No as e:
            if getattr(e, 'code', 0) in (401, 402, 403): raise
    return pay(c, 'case', cnr, who, 'case/' + cnr, timeout=60) or {}


def order(c, cnr, file, who): return (pay(c, 'order', f'{cnr}, {file}', who, f'case/{cnr}/order-ai/' + urllib.parse.quote(file, safe=''), timeout=130) or {}).get('aiAnalysis')


def digest(a):
    """The useful lines of the long analysis, as plain text."""
    if isinstance(a, str): return a.strip()[:6000]
    get = lambda *k: _dig(a, k); out = []
    P = get('foundational_metadata', 'procedural_details_from_order') or {}
    line = lambda t, v: v and out.append(f"{t}: {v if isinstance(v, str) else '; '.join(str(x) for x in v)}")
    for k in ('summary', 'plain_language_summary', 'executive_summary'):
        for v in _find(a, k): line('In short', v); break
    line('Outcome', ', '.join(str(x) for x in (P.get('disposition_status_indicated'), P.get('disposition_outcome_if_disposed')) if x)); line('Directions', P.get('specific_directions_given_by_court')); line('Next date in the order', get('foundational_metadata', 'core_case_identifiers', 'next_hearing_date_specified'))
    R = get('deep_legal_substance_context', 'arguments_and_reasoning_analysis') or {}; line('Reasons', R.get('court_reasoning_for_decision'))
    line('Issues', get('deep_legal_substance_context', 'core_legal_content_analysis', 'primary_legal_issues_identified')); line('Laws', [f"{x.get('act_name')}, {x.get('section_article_rule')}" for x in get('deep_legal_substance_context', 'core_legal_content_analysis', 'statutes_cited_and_applied') or [] if isinstance(x, dict)][:10])
    return '\n'.join(out)[:6000] or 'The service gave no summary for this order.'


def _dig(a, K):
    for k in K: a = a.get(k) if isinstance(a, dict) else None
    return a
def _find(a, k):
    if isinstance(a, dict):
        if isinstance(a.get(k), str) and a[k]: yield a[k]
        for v in a.values(): yield from _find(v, k)
