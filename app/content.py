"""Checks the content document before it is saved, and lists what still has to be done before launch."""
import re, json, datetime as dt
from . import pages, store, chat, diary

SECTIONS = ['about', 'help', 'practice', 'statistics', 'approach', 'resources', 'articles', 'testimonials', 'questions', 'consult', 'contact']
ID = re.compile(r'[a-z0-9][a-z0-9-]{0,59}$')


class Bad(Exception): pass


def pair(v, where, n=400):
    if isinstance(v, str): v = [v, v]
    if not (isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) for x in v)): raise Bad(f'{where}: text is missing')
    v = [x.replace('\r', '').strip('\x00') for x in v]
    for x, n in zip(v, (n, n * 8 // 5)):  # the same words are often longer in Hindi
        if len(x) > n: raise Bad(f'{where}: please keep this under {n} characters')
    return v


def ident(v, where, seen):
    if not isinstance(v, str) or not ID.match(v): raise Bad(f'{where}: the page address may use small letters, numbers and hyphens only')
    if v in seen: raise Bad(f'{where}: two items share the address "{v}"')
    seen.add(v); return v


def picture(p, keep=False):
    """{src, x, y, zoom, size}: which part of a picture is shown, how far it is enlarged and how large its frame is.
    keep: a section picture may have no file of its own and still be moved. Older content has a plain path or {src, pos}."""
    if not p: return None
    if isinstance(p, str): p = {'src': p}
    src = pages.upload(p.get('src'))
    if not src and not keep: return None
    num = lambda k, lo, hi, d: max(lo, min(hi, round(float(p.get(k, d)), 2)))
    return {'src': src, 'x': num('x', 0, 100, 50), 'y': num('y', 0, 100, p.get('pos', 30)), 'zoom': num('zoom', 1, 4, 1), 'size': num('size', 50, 100, 100)}


def brand(b):
    o = {k: pages.upload(b.get(k)) for k in ('logo', 'logoLight', 'icon', 'share')}; c = b['colors']; o['colors'] = {}
    for k in ('dark', 'light', 'accent'):
        if not re.fullmatch(r'#[0-9a-fA-F]{6}', str(c.get(k))): raise Bad('Brand: choose a color such as #101D2B')
        o['colors'][k] = c[k].upper()
    if pages.contrast(o['colors']['dark'], o['colors']['light']) < 7: raise Bad('Brand: the dark and light colors are too close, so text would be hard to read. Make one darker or the other lighter')
    if pages.contrast(o['colors']['dark'], o['colors']['accent']) < 3: raise Bad('Brand: the accent color is too close to the dark color. Choose a lighter accent')
    return o | {'height': max(24, min(64, int(b.get('height', 40)))), 'name': bool(b.get('name', True)), 'heading': 'sans' if b.get('heading') == 'sans' else 'serif', 'corners': 'soft' if b.get('corners') == 'soft' else 'square'}


def table(T, where):
    cols = [pair(c, where + ', column heading', 80) for c in T['columns']]
    if not 1 <= len(cols) <= 8: raise Bad(where + ': use between 1 and 8 columns')
    if len(T['rows']) > 100: raise Bad(where + ': use up to 100 rows')
    return dict(columns=cols, rows=[[pair(v, where, 300) for v in (r + [['', '']] * len(cols))[:len(cols)]] for r in T['rows']])


def few(x, n, where):
    if not isinstance(x, list): raise Bad(where + ' is missing')
    if len(x) > n: raise Bad(f'{where}: use up to {n}')
    return x


def clean(d):
    try: return _clean(d)
    except Bad: raise
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as e: raise Bad(f'The content could not be read ({type(e).__name__}: {e})')


def _clean(d):
    store.upgrade(d); o = {'brand': brand(d['brand']), 'pictures': {k: picture(d['pictures'].get(k), True) for k in ('home', 'practice', 'approach', 'consult', 'contact') if d['pictures'].get(k)}}; s = d['site']; seen = set(SECTIONS) | {'top', 'main', 'menu', 'stage', 'track', 'view', 'ask', 'msg', 'days', 'times', 'sent', 'foot'}
    icon = lambda i: i if i in pages.ICON else 'scroll'
    o['site'] = {k: pair(s[k], 'Home page') for k in ('name', 'title', 'tagline', 'headline', 'place', 'intro', 'description')} | {'style': 'classical' if s.get('style') == 'classical' else 'indian'}
    if not o['site']['name'][0].strip(): raise Bad('Home page: the office name is empty')
    o['headings'] = {k: {'title': pair(d['headings'][k]['title'], 'Section heading'), 'text': pair(d['headings'][k]['text'], 'Section introduction', 800)} for k in SECTIONS}
    ds = set(); o['details'] = [{'id': ident(x['id'], 'Advocate details', ds), 'label': pair(x['label'], 'Advocate details', 80)} for x in few(d['details'], 20, 'Advocate details')]
    o['advocates'] = []
    for a in few(d['advocates'], 24, 'Advocates'):
        n = pair(a['name'], 'Advocate name', 80)
        if not n[0].strip(): raise Bad('An advocate has no name in English')
        o['advocates'].append(dict(id=ident(a['id'], 'Advocate', seen), name=n, show=bool(a.get('show', True)), walk=bool(a.get('walk', True)), designation=pair(a['designation'], n[0]), portrait=picture(a.get('portrait')), short=pair(a['short'], n[0] + ', short introduction', 260), bio=pair(a['bio'], n[0] + ', biography', 3000),
            facts={k: pair(v, n[0]) for k, v in a['facts'].items() if k in ds}, timeline=[dict(year=pair(x['year'], 'Timeline', 20), title=pair(x['title'], 'Timeline', 120), place=pair(x['place'], 'Timeline', 160)) for x in few(a['timeline'], 20, 'Timeline')]))
    if not any(a['show'] for a in o['advocates']): raise Bad('Keep at least one advocate')
    o['practice'] = [dict(show=bool(p.get('show', True)), icon=icon(p['icon']), name=pair(p['name'], 'Practice area', 80), text=pair(p['text'], 'Practice area'), matters=[pair(m, 'Practice area', 80) for m in few(p['matters'], 12, 'Matters in one area')]) for p in few(d['practice'], 16, 'Practice areas')]
    o['principles'] = [dict(show=bool(p.get('show', True)), name=pair(p['name'], 'Principle', 90), text=pair(p['text'], 'Principle')) for p in few(d['principles'], 12, 'Principles')]
    o['links'] = []
    for l in few(d['links'], 40, 'Official links'):
        if not pages.weburl(l['url']): raise Bad(f'Official links: "{l["name"][0]}" needs a full address that starts with https://')
        o['links'].append(dict(show=bool(l.get('show', True)), icon=icon(l['icon']), name=pair(l['name'], 'Official links', 100), text=pair(l['text'], 'Official links'), url=l['url'].strip()))
    ar = set(); o['articles'] = []
    for a in few(d['articles'], 200, 'Articles'):
        dt.date.fromisoformat(a['date'])
        o['articles'].append(dict(id=ident(a['id'], 'Article', ar), show=bool(a.get('show')), title=pair(a['title'], 'Article title', 160), category=pair(a['category'], 'Article category', 60), date=a['date'], reviewer=pair(a.get('reviewer') or '', 'Article reviewer', 80), image=picture(a.get('image')), body=pair(a['body'], 'Article', 40000)))
    o['figures'] = [dict(show=bool(f.get('show', True)), value=pair(f['value'], 'Experience figures', 20), label=pair(f['label'], 'Experience figures', 80)) for f in few(d['figures'], 8, 'Experience figures')]
    o['matters'] = table(d['matters'], 'Experience table')
    o['testimonials'] = [dict(consent=bool(q.get('consent')), text=pair(q['text'], 'Client feedback', 600), name=pair(q['name'], 'Client feedback', 80), category=pair(q['category'], 'Client feedback', 60), date=pair(q['date'], 'Client feedback', 40)) for q in few(d['testimonials'], 40, 'Client feedback')]
    o['custom'] = [dict(id=ident(c['id'], 'Extra section', seen), title=pair(c['title'], 'Extra section', 160), text=pair(c['text'], 'Extra section', 20000), image=picture(c.get('image')), table=table(c['table'], c['title'][0] or 'Extra section') if c.get('table') else None) for c in few(d['custom'], 20, 'Extra sections')]
    C = d['contact']; o['contact'] = dict(address=pair(C['address'], 'Address'), phones=[str(p).strip()[:30] for p in few(C['phones'], 6, 'Telephone numbers') if str(p).strip()], email=str(C['email']).strip()[:120], hours=pair(C['hours'], 'Office hours'), map=str(C.get('map') or '')[:200])
    W = C['whatsapp']; o['contact']['whatsapp'] = dict(on=bool(W.get('on')), number=str(W.get('number') or '').strip()[:30], text=pair(W['text'], 'WhatsApp, first words', 300))
    if W.get('on') and not pages.wa(o['contact']['whatsapp']['number']): raise Bad('Contact: the WhatsApp number needs 10 digits, or the country code and the number')
    H = d['help']; hs = set(); lines = lambda A, what: [pair(x, what, 300) for x in few(A, 20, what)]; o['help'] = dict(problems=[], numbers=[], always=lines(H['always'], 'Papers for every meeting'))
    for p in few(H['problems'], 40, 'Common problems'):
        n = pair(p['title'], 'Common problems', 100)
        if not n[0].strip(): raise Bad('A common problem has no title in English')
        o['help']['problems'].append(dict(id=ident(p['id'], n[0], hs), show=bool(p.get('show')), icon=icon(p.get('icon')), subject=str(p.get('subject') or '')[:80], title=n, lead=pair(p['lead'], n[0], 300), first=lines(p['first'], n[0] + ', do this first'), papers=lines(p['papers'], n[0] + ', papers'), next=pair(p['next'], n[0], 6000)))
    for x in few(H['numbers'], 8, 'Urgent numbers'):
        if str(x['number']).strip() and not re.fullmatch(r'\+?[\d -]{2,20}', str(x['number']).strip()): raise Bad(f'Urgent numbers: "{x["number"]}" is not a telephone number')
        o['help']['numbers'].append(dict(number=str(x['number']).strip(), name=pair(x['name'], 'Urgent numbers', 60), text=pair(x['text'], 'Urgent numbers', 300)))
    o['help']['questions'] = [dict(show=bool(x.get('show', True)), q=pair(x['q'], 'Common questions', 200), a=pair(x['a'], 'Common questions', 2000)) for x in few(H['questions'], 40, 'Common questions')]
    o['notices'] = {k: pair(d['notices'][k], 'Notices', 20000) for k in ('form', 'disclaimer', 'conduct', 'privacy', 'terms')}
    F = d['footer']; fs = set(); o['footer'] = dict(text=pair(F['text'], 'Footer'), rights=pair(F['rights'], 'Footer', 200), cols=[])
    for x in few(F['cols'], 8, 'Footer columns'):
        kind = x.get('auto') if x.get('auto') in ('pages', 'links', 'policies', 'contact') else ''; L = []
        for l in few(x['links'], 12, 'Links in one footer column'):
            l = dict(name=pair(l['name'], 'Footer link', 100), url=str(l['url']).strip()[:500])
            if l['url'] and not pages.address(l['url']): raise Bad(f'Footer: "{l["name"][0] or l["url"]}" needs an address such as https://example.in, /articles, an email address or a telephone number')
            L.append(l)
        o['footer']['cols'].append(dict(id=ident(x['id'], 'Footer', fs), auto=kind, show=bool(x.get('show')) or kind == 'policies', title=pair(x['title'], 'Footer column', 60), count=max(1, min(12, int(x.get('count') or 4))), links=L))
    if not any(x['auto'] == 'policies' for x in o['footer']['cols']): raise Bad('Footer: keep the column with the policies')
    ok = SECTIONS + [c['id'] for c in o['custom']]; lay = []
    for x in d['layout']:
        if x['id'] in ok and x['id'] not in [y['id'] for y in lay]: lay.append(dict(id=x['id'], show=bool(x.get('show')), page=bool(x.get('show') and x.get('page'))))
    o['layout'] = lay + [dict(id=i, show=False, page=False) for i in ok if i not in [y['id'] for y in lay]]
    o['extras'] = {k: bool(d['extras'].get(k, True)) for k in store.EXTRAS}; o['words'] = {}
    for k, v in d['words'].items():
        if k not in pages.UI: continue
        v = [x.strip() for x in pair(v, 'Words on buttons', 300)]
        for x, usual in zip(v, pages.UI[k]):
            if x and (x.count('{}') != usual.count('{}') or re.search(r'[{}]', x.replace('{}', ''))): raise Bad(f'Words on buttons: keep the sign {{}} in "{usual}". The number or name is filled in there' if '{}' in usual else f'Words on buttons: please leave out {{ and }} in "{usual}"')
        if any(v): o['words'][k] = v
    o['react'] = {k: bool(d['react'].get(k)) for k in ('like', 'share')}
    M = d['menu']; items = []; own = 0; lists = {str(x.get('list')) for x in few(M['items'], 80, 'Top menu') if re.fullmatch(r'[a-z0-9-]{1,40}', str(x.get('list') or ''))}; used = set(); left = ['home'] + ok   # a removed section leaves the menu; a new one waits in it, hidden
    for x in M['items']:
        auto = x.get('auto') or ''
        if auto and auto not in left: continue
        head = x.get('list') if not auto and x.get('list') in lists - used else ''; used.add(head)
        x = dict(auto=auto, show=bool(x.get('show')), name=pair(x['name'], 'Top menu', 40), list=head, into=x.get('into') if not head and x.get('into') in lists else '', url='' if auto or head else str(x.get('url') or '').strip()[:500])
        if auto: left.remove(auto)
        elif not head:
            own += 1
            if own > 30: raise Bad('Top menu: please keep to 30 links of your own')
            if x['url'] and not pages.address(x['url']): raise Bad(f'Top menu: "{x["name"][0] or x["url"]}" needs an address such as https://example.in, /articles, an email address or a telephone number')
        items.append(x)
    o['menu'] = dict(items=items + [dict(auto=k, show=False, name=['', ''], list='', into='', url='') for k in left], follow=bool(M.get('follow', True)), ask=dict(show=bool(M['ask'].get('show')), name=pair(M['ask']['name'], 'Top menu', 40)))
    return store.in_order(o)


def reactions(c):
    """How many devices liked and shared each article: {article: {'like': 3, 'share': 1}}."""
    o = {}
    for r in c.execute('SELECT article, kind, COUNT(*) n FROM reactions GROUP BY article, kind'): o.setdefault(r['article'], {})[r['kind']] = r['n']
    return o


def config(c): return {'reactions': reactions(c), 'cases': bool(diary.status_on(c))} | {k: store.get(c, k) for k in ('site', 'booking', 'compliance', 'search', 'news')} | {'google': bool(store.get(c, 'google')['refresh']), 'chat': bool(store.get(c, 'chat')['on'])}


def try_all(d, cfg):
    """Builds every page once, so content that would break the website can never be saved."""
    for L in ('en', 'hi'):
        p = pages.Page(d, L, cfg, draft=True, every=True); p.homepage()
        for a in d['articles']: p.article(a['id'])
        p.article_list(); p.sitemap(); p.help_list(); p.urgent(); p.papers()
        for x in d['help']['problems']: p.problem(x['id'])
        for x in d['layout']: p.section(x['id'])
        for k in ('privacy', 'terms', 'disclaimer'): p.notice(k)


SAMPLE = re.compile(r'\bsample\b|नमूना|R/0000|\bdraft for the advocates|मसौदा है', re.I)   # admin.js marks the same words


def samples(d):
    """Where sample wording is still in the text: [(section, words)]."""
    names = dict(site='Home page', headings='Section titles', details='Advocates', advocates='Advocates', practice='Practice areas', principles='Our values', links='Useful links', articles='Articles', figures='Experience', matters='Experience', testimonials='Client reviews', custom='Extra sections', contact='Contact', notices='Policies', footer='Footer', menu='Top menu', help='Common problems')
    shown = {x['id'] for x in d['layout'] if x['show']}; out = []
    def walk(o, k):
        if isinstance(o, dict): [walk(v, k) for v in o.values()]
        elif isinstance(o, list): [walk(v, k) for v in o]
        elif isinstance(o, str) and SAMPLE.search(o): out.append((names.get(k, 'Home page'), o[:80]))
    for k, v in d.items():
        if (k in ('figures', 'matters') and 'statistics' not in shown) or (k == 'testimonials' and 'testimonials' not in shown) or k == 'layout': continue
        walk(v, k)
    return out


def untranslated(d):
    n = 0
    def walk(o):
        nonlocal n
        if isinstance(o, dict): [walk(v) for v in o.values()]
        elif isinstance(o, list):
            if len(o) == 2 and all(isinstance(x, str) for x in o): n += bool(re.search('[A-Za-z]{2}', o[0]) and not o[1].strip())
            else: [walk(v) for v in o]
    walk({k: v for k, v in d.items() if k != 'layout'}); return n


def checks(c, d, secure):
    """The launch list. `must` items block the launch."""
    S, ok, m = store.get(c, 'site'), store.get(c, 'compliance'), store.get(c, 'mail'); L = {x['id']: x['show'] for x in d['layout']}; sm = samples(d); out = []
    add = lambda done, must, text, where, more='': out.append(dict(done=bool(done), must=must, text=text, where=where, more=more))
    add(not sm, True, 'Replace the sample details with your real ones', 'advocates', 'Still in: ' + ', '.join(sorted({a for a, _ in sm})))
    add(S['privacy_reviewed'], True, 'An advocate has read the policies', 'notices')
    add(S['address'].startswith('https://'), True, 'Enter your website address, starting with https://', 'launch')
    miss = [a['name'][0] for a in d['advocates'] if a['show'] and not a['portrait']]; add(not miss, False, 'Add a photo of each advocate', 'photos', ', '.join(miss))
    n = untranslated(d); add(not n, False, 'Hindi is ready everywhere', 'hindi', f'{n} left' if n else '')
    for k, t in (('practice', 'practice areas'), ('statistics', 'experience numbers'), ('testimonials', 'client reviews')):
        if L.get(k): add(k in ok, False, f'Confirm that the {t} may be shown under the Bar Council rules. Visitors do not see them until then', 'launch')
    if S['address']: add(secure, False, 'Open this panel over https', 'launch')
    add(m['host'] and m['sender'], False, 'Connect email, so visitors get replies', 'email')
    return out


PAGE = dict(site='home', details='about', advocates='about', practice='practice', principles='approach', links='resources', articles='articles', figures='statistics', matters='statistics', testimonials='testimonials', contact='contact', notices='notices', footer='footer', menu='menu', help='help')


def needs(c, d, secure):
    """What is still missing, page by page, in the draft: [(page of the panel, where to go, text, must, show)]. The panel shows a mark at each of these pages."""
    S, ok, m = store.get(c, 'site'), store.get(c, 'compliance'), store.get(c, 'mail'); shown = {x['id'] for x in d['layout'] if x['show']}; n = {}; out = []
    add = lambda page, text, must=False, to='', show=False: out.append(dict(page=page, to=to or (page if page in ('launch', 'email', 'hindi', 'whatsapp', 'meet') else 'content/' + page), text=text, must=must, show=show))
    def walk(o, page):
        if isinstance(o, list) and len(o) == 2 and all(isinstance(x, str) for x in o): n[page] = n.get(page, 0) + any(SAMPLE.search(x) for x in o)
        elif isinstance(o, (dict, list)): [walk(v, page) for v in (o.values() if isinstance(o, dict) else o)]
        elif isinstance(o, str): n[page] = n.get(page, 0) + bool(SAMPLE.search(o))
    for k, v in d.items():
        if k == 'headings': [walk(x, p) for p, x in v.items()]
        elif k == 'custom': [walk(x, x['id']) for x in v]
        elif k in PAGE and (PAGE[k] not in ('statistics', 'testimonials') or PAGE[k] in shown): walk(v, PAGE[k])
    for p in ['home', 'menu', *(x['id'] for x in d['layout']), 'footer', 'notices']:
        if n.get(p): add(p, 'One box still has sample details.' if n[p] == 1 else f'{n[p]} boxes still have sample details.', True, show=True)
    if not any(n.values()) and samples(store.published(c)): add('home', 'Your real details are saved. Press Publish to show them.', True)
    K = d['contact']; gone = [t for t, v in (('the address', K['address'][0]), ('a telephone number', any(K['phones'])), ('the email address', K['email'])) if not v]
    if gone: add('contact', f"Enter {' and '.join(gone)}.")
    miss = [a['name'][0] for a in d['advocates'] if a['show'] and not a['portrait']]
    if miss: add('about', 'Photo missing: ' + ', '.join(miss) + '.', to='content/about/2')
    if not S['privacy_reviewed']: add('notices', 'An advocate has to approve the policies.', True, 'launch')
    if not S['address'].startswith('https://'): add('launch', 'Enter your website address.', True)
    for k in ('practice', 'help', 'statistics', 'testimonials'):
        if k in shown and k not in ok: add(k, 'Visitors do not see this until it is confirmed under the Bar Council rules.', to='launch')
    if not (m['host'] and m['sender']): add('email', 'Connect your email, so that clients get replies.')
    left = untranslated(d)
    if left: add('hindi', f"{left} {'text has' if left == 1 else 'texts have'} no Hindi yet.")
    if store.get(c, 'google')['error']: add('meet', 'Google needs to be connected again.')
    if t := chat.trouble(c): add('whatsapp', t)
    return out


def found(c, d):
    """How well search engines can find and show the website: [(done, text, where, more)]."""
    S, F, i = store.get(c, 'site'), store.get(c, 'search'), d['site']; t = i['title'][0] or f"{i['name'][0]}, {i['tagline'][0]}"; x = i['description'][0]; A = [a for a in d['articles'] if a['show']]; out = []
    add = lambda done, text, where, more: out.append(dict(done=bool(done), text=text, where=where, more=more))
    add(S['live'] and S['address'], 'The website is live', 'launch', 'Google cannot list it while it is in preview.')
    add(F['google'], 'Google knows the website is yours', 'search', 'Follow the steps for Google Search Console on this page.')
    add(25 <= len(t) <= 65, 'The title has a good length', 'home', f'It has {len(t)} letters. 25 to 65 is best.')
    add(70 <= len(x) <= 165, 'The description has a good length', 'home', f'It has {len(x)} letters. 70 to 165 is best.')
    add(all(a['portrait'] for a in d['advocates']), 'Every advocate has a photo', 'photos', 'Photos make the page more useful.')
    add(all(len(a['bio'][0]) >= 200 for a in d['advocates']), 'Every advocate has a full bio', 'photos', 'Write at least three or four sentences for each.')
    add(len(A) >= 5, 'At least five articles', 'articles', f'You have {len(A)}. Helpful articles are the best way to be found.')
    add(A and max(a['date'] for a in A) >= (store.today() - dt.timedelta(90)).isoformat(), 'A new article in the last three months', 'articles', 'Regular new articles bring people back.')
    add(not untranslated(d), 'Hindi pages are complete', 'hindi', 'People also search in Hindi.')
    return out
