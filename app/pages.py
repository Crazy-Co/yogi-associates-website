"""Builds the public pages. All words come from the content document; fixed interface words are in UI below."""
import os, re, json, hashlib, datetime as dt
from html import escape
from . import store, booking

PUB = os.path.join(store.ROOT, 'public')
_v = {}


def asset(p):
    f = os.path.join(PUB, p.lstrip('/')); m = os.stat(f).st_mtime_ns
    if _v.get(p, (0,))[0] != m: _v[p] = (m, hashlib.sha256(open(f, 'rb').read()).hexdigest()[:10])
    return f'{p}?v={_v[p][1]}'


UI = {k: v for k, v in dict(
    home=('Home', 'मुखपृष्ठ'), about=('Advocates', 'अधिवक्ता'), practice=('Practice areas', 'कार्यक्षेत्र'), experience=('Experience', 'अनुभव'), resources=('Useful links', 'उपयोगी लिंक'), articles=('Articles', 'लेख'), contact=('Contact', 'संपर्क'), approach=('How we work', 'कार्यशैली'),
    request=('Request a meeting', 'मुलाकात का अनुरोध'), call=('Call', 'फ़ोन करें'), other=('हिंदी', 'English'), menu=('Open menu', 'मेन्यू खोलें'), close=('Close menu', 'मेन्यू बंद करें'), main=('Main', 'मुख्य'), skip=('Skip to the content', 'सीधे सामग्री पर जाएँ'), skipwalk=('Skip the walk', 'सीधे आगे बढ़ें'),
    meet=('Meet the advocates', 'अधिवक्ताओं का परिचय'), choose=('Choose an advocate', 'अधिवक्ता चुनें'), portrait=('Portrait of {}', '{} का चित्र'), soon=('Portrait to follow', 'चित्र शीघ्र'), more=('Read more', 'और पढ़ें'), less=('Show less', 'कम दिखाएँ'), moreart=('More articles', 'और लेख'), go=('Continue', 'आगे बढ़ें'), back=('Change the time', 'समय बदलें'), step=('Step {} of 2', 'चरण {} / 2'), career=('Career', 'कार्य-यात्रा'),
    sample=('Preview. The details on this website are samples until the office enters the real ones.', 'पूर्वावलोकन। कार्यालय द्वारा वास्तविक विवरण भरे जाने तक इस वेबसाइट के विवरण नमूना हैं।'), draft=('Draft preview. Visitors do not see these changes yet.', 'मसौदा पूर्वावलोकन। आगंतुकों को ये बदलाव अभी नहीं दिखते।'),
    newst=('New articles by email', 'नए लेख ईमेल पर'), newsp=('Hear from us when a new article is posted. You can stop at any time.', 'नया लेख आने पर सूचना पाएँ। आप इसे कभी भी बंद कर सकते हैं।'), newsb=('Sign up', 'सूचना पाएँ'), newsok=('Your address is used only for this. See the', 'आपका पता केवल इसी काम आता है। देखें'),
    updt=('Emails from our office', 'हमारे कार्यालय के ईमेल'), updq=('Would you like an email when we post a new article?', 'क्या आप नया लेख आने पर ईमेल पाना चाहेंगे?'), updyes=('Yes, confirm', 'हाँ, पुष्टि करें'), updon=('You are signed up. You will hear from us when there is a new article.', 'आप जुड़ गए हैं। नया लेख आने पर आपको सूचना मिलेगी।'), updstop=('Stop these emails', 'ये ईमेल बंद करें'), updgone=('This address is not on our list. You will get no emails.', 'यह पता हमारी सूची में नहीं है। आपको कोई ईमेल नहीं आएगा।'), artp=('Plain explanations of common legal questions.', 'आम कानूनी सवालों की सरल जानकारी।'),
    related=('Useful links', 'उपयोगी लिंक'), minread=('{} min read', '{} मिनट'), all=('All articles', 'सभी लेख'), category=('Category', 'श्रेणी'), date=('Published', 'प्रकाशित'), time=('Reading time', 'पढ़ने का समय'), reviewer=('Reviewed by', 'समीक्षा'), newtab=('opens the official website', 'आधिकारिक वेबसाइट खुलेगी'),
    general=('General information only, not advice on your matter. Time limits depend on the facts of each case.', 'केवल सामान्य जानकारी, आपके मामले पर सलाह नहीं। समय-सीमा हर मामले के तथ्यों पर निर्भर करती है।'),
    step1=('You choose a preferred time and send the request.', 'आप पसंदीदा समय चुनकर अनुरोध भेजते हैं।'), step2=('The office checks the diary and replies.', 'कार्यालय समय देखकर उत्तर देता है।'), step3=('The meeting is fixed only when the office confirms it.', 'कार्यालय की पुष्टि के बाद ही मुलाकात तय होती है।'), prefer=('Prefer to call?', 'फ़ोन करना चाहेंगे?'), have=('Already sent a request? Check it here', 'अनुरोध भेज चुके हैं? यहाँ देखें'),
    how=('How would you like to meet?', 'आप कैसे मिलना चाहेंगे?'), chamber=('At the chamber', 'चैंबर में'), video=('Video call', 'वीडियो कॉल'), phone=('Telephone', 'टेलीफ़ोन'), when=('Choose a day and time', 'दिन और समय चुनें'), prevm=('Previous month', 'पिछला महीना'), nextm=('Next month', 'अगला महीना'), ist=('Indian Standard Time', 'भारतीय मानक समय'),
    details=('Your details', 'आपका विवरण'), name=('Full name', 'पूरा नाम'), mobile=('Mobile number', 'मोबाइल नंबर'), email=('Email address', 'ईमेल पता'), language=('Preferred language', 'पसंदीदा भाषा'), who=('Who would you like to meet?', 'आप किनसे मिलना चाहेंगे?'), either=('Either advocate', 'कोई भी अधिवक्ता'), subject=('General nature of the enquiry', 'पूछताछ का सामान्य विषय'), inperson=('Prefer to explain in person', 'मिलकर बताना चाहेंगे'), note=('Brief description of the matter', 'मामले का संक्षिप्त विवरण'), optional=('optional', 'वैकल्पिक'),
    agree=('I agree to my details being used to answer this request. They are deleted after {}. See the', 'मैं इस अनुरोध के उत्तर हेतु अपनी जानकारी के उपयोग से सहमत हूँ। यह {} बाद हटा दी जाती है। देखें'), months=('{} months', '{} माह'), privacy=('privacy policy', 'गोपनीयता नीति'), send=('Send request', 'अनुरोध भेजें'), nojs=('Please turn on JavaScript to choose a time, or call the office.', 'समय चुनने के लिए कृपया JavaScript चालू करें, या कार्यालय को फ़ोन करें।'), closed=('Online requests are paused. Please call the office.', 'ऑनलाइन अनुरोध अभी बंद हैं। कृपया कार्यालय को फ़ोन करें।'),
    address=('Address', 'पता'), telephone=('Telephone', 'फ़ोन'), emaill=('Email', 'ईमेल'), hours=('Office hours', 'कार्यालय समय'), directions=('Get directions', 'रास्ता देखें'), map=('Map to the office', 'कार्यालय का मानचित्र'), short=('Send a short message', 'संक्षिप्त संदेश भेजें'), reach=('Phone or email', 'फ़ोन या ईमेल'), message=('Message', 'संदेश'), noconf=('Please leave out confidential or sensitive details.', 'कृपया गोपनीय या संवेदनशील जानकारी न लिखें।'), sendm=('Send message', 'संदेश भेजें'),
    pages=('Pages', 'पृष्ठ'), official=('Official sites', 'आधिकारिक वेबसाइटें'), notices=('Notices', 'सूचनाएँ'), tapopen=('Tap to open', 'खोलने के लिए छुएँ'), privacyt=('Privacy policy', 'गोपनीयता नीति'), terms=('Terms and conditions', 'नियम एवं शर्तें'), disclaimer=('Disclaimer', 'अस्वीकरण'), prev=('Previous', 'पिछला'), next=('Next', 'अगला'), total=('Total', 'कुल'),
    notfound=('This page does not exist', 'यह पृष्ठ उपलब्ध नहीं है'), notfoundt=('The address may have changed. The home page links to everything on the website.', 'पता बदल गया होगा। मुखपृष्ठ से पूरी वेबसाइट के लिंक मिलेंगे।'), gohome=('Go to the home page', 'मुखपृष्ठ पर जाएँ'),
    ctitle=('Next date of your case', 'आपके मामले की अगली तारीख'), cintro=('Enter the case number or CNR, and the mobile number that the office has for this case.', 'मामला संख्या या CNR, और वह मोबाइल नंबर लिखें जो इस मामले के लिए कार्यालय में दर्ज है।'), cno=('Case number or CNR', 'मामला संख्या या CNR'), cfind=('Show the next date', 'अगली तारीख देखें'), clink=('Already a client? See your next date', 'पहले से मुवक्किल हैं? अगली तारीख देखें'),
    cnote=('Dates can change at short notice. Please confirm with the office before you travel to court.', 'तारीख कम समय में बदल सकती है। न्यायालय जाने से पहले कृपया कार्यालय से पुष्टि करें।'),
    mtitle=('Your meeting request', 'आपका मुलाकात अनुरोध'), mintro=('Enter the reference number and the mobile number you used.', 'संदर्भ संख्या और वही मोबाइल नंबर लिखें जो आपने दिया था।'), ref=('Reference number', 'संदर्भ संख्या'), find=('Find my request', 'मेरा अनुरोध खोजें'), prevp=('Go back', 'पीछे जाएँ'), nextp=('Go forward', 'आगे बढ़ें'), nextw=('Next', 'आगे'), hintm=('Swipe up to walk in', 'अंदर चलने के लिए ऊपर स्वाइप करें'), hintd=('Scroll to walk in', 'अंदर चलने के लिए स्क्रॉल करें'), hintb=('or press Next', 'या “आगे” दबाएँ'), saved=('Saved on this device', 'इस डिवाइस पर सहेजे गए'), chapters=('Chapters', 'अध्याय'), privacyl=('Notices', 'सूचनाएँ')).items()}

ICON = dict(menu='M4 7h16M4 12h16M4 17h16', close='M6 6l12 12M18 6L6 18', phone='M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a1 1 0 0 1-1 1A15 15 0 0 1 4 5a1 1 0 0 1 1-1z', pin='M12 21s7-6.2 7-11.5a7 7 0 0 0-14 0C5 14.8 12 21 12 21zM12 12a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z', out='M8 7h9v9M17 7L7 17', right='M5 12h14M13 6l6 6-6 6', left='M19 12H5M11 6l-6 6 6 6',
            court='M4 20h16M6 17V10M10 17V10M14 17V10M18 17V10M3 10h18L12 4z', scroll='M7 4h11v13a3 3 0 0 1-3 3H6a3 3 0 0 0 3-3V4M10 9h5M10 13h5', book='M4 5h6a2 2 0 0 1 2 2v13a2 2 0 0 0-2-2H4zM20 5h-6a2 2 0 0 0-2 2v13a2 2 0 0 1 2-2h6z', shield='M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z', home='M4 11l8-7 8 7M6 10v10h12V10M10 20v-6h4v6', brief='M4 8h16v11H4zM9 8V5h6v3M4 13h16', key='M8 15a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM12 11h9M18 11v3', card='M3 6h18v12H3zM3 10h18M6 15h4', people='M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM3 19c0-3 2.5-5 6-5s6 2 6 5M16 5.5a3 3 0 0 1 0 5M17 14c2.5.5 4 2.3 4 5', pen='M4 20l4-1L19 8l-3-3L5 16zM13 21h7', video='M3 7h12v10H3zM15 11l6-3v8l-6-3')
MONO = 'M369 0L631 0L594 159L144 159L107 0L369 0ZM369 205L586 205C606 360 660 516 738 671C575 846 494 1021 424 1196C417 1216 409 1230 399 1230C392 1230 388 1227 388 1221L388 868C399 864 408 856 413 845C419 835 420 822 418 811C415 799 408 789 399 782L399 684L505 502L442 502L369 632L296 502L233 502L339 684L339 782C330 789 323 799 320 811C318 822 319 835 325 845C330 856 339 864 350 868L350 1221C350 1227 346 1230 339 1230C329 1230 321 1216 314 1196C244 1021 163 846 0 671C78 516 132 360 152 205L369 205ZM369 369C363 380 346 388 346 401C346 411 356 414 356 422L356 434C274 427 257 468 187 470L175 467C172 462 168 459 163 458C159 456 153 457 149 460C145 463 143 468 142 473C142 478 143 482 147 486C151 490 155 491 160 491L106 641L99 645C94 648 96 654 98 658C111 684 140 697 171 697C201 697 230 684 243 658C246 652 247 648 242 645L236 641L182 502L189 494C241 490 271 467 317 467C343 468 343 494 369 496C395 494 395 468 421 467C467 467 497 490 549 494L556 502L502 641L496 645C491 648 492 652 495 658C508 684 537 697 567 697C598 697 627 684 640 658C642 654 644 648 639 645L632 641L578 491C583 491 587 490 591 486C595 482 596 478 596 473C595 468 593 463 589 460C585 457 579 456 575 458C570 459 566 462 563 467L551 470C481 468 464 427 382 434L382 422C382 414 392 411 392 401C392 388 375 380 369 369ZM566 512L621 642L515 642ZM172 512L223 642L117 642Z'
mono = lambda w: f'<svg class="mono" aria-hidden="true" width="{round(w * .6)}" height="{w}" viewBox="0 0 738 1230"><path fill="currentColor" d="{MONO}"/></svg>'
ico = lambda n, w=24: f'<svg class="ico" aria-hidden="true" width="{w}" height="{w}" viewBox="0 0 24 24"><path d="{ICON.get(n, ICON["scroll"])}"/></svg>'
upload = lambda s: s if isinstance(s, str) and re.fullmatch(r'/uploads/[a-f0-9]{24}\.(jpg|png|webp)', s) else None


# ---------- brand ----------
rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
def mix(a, b, t): return '#' + ''.join(f'{round(x + (y - x) * t):02X}' for x, y in zip(rgb(a), rgb(b)))
def light(h): r, g, b = ((v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for v in (x / 255 for x in rgb(h))); return .2126 * r + .7152 * g + .0722 * b
def contrast(a, b): a, b = sorted((light(a), light(b)), reverse=True); return (a + .05) / (b + .05)
def until(c, to, on, least):
    """Moves a color towards another until it can be read on its background."""
    for i in range(21):
        x = mix(c, to, i / 20)
        if contrast(x, on) >= least: return x
    return to


def palette(B):
    """Every shade the website uses, worked out from the three chosen colors."""
    c = B['colors']; d, l, a = c['dark'], c['light'], c['accent']
    if c == store.BRAND['colors']: q = dict(mid='#172A3A', deep='#0B1520', slate='#87919B', beige='#E8DFD0', mute='#56616C', deepgold='#7A5F2E', line='#D8CDB9', tint='#FBF8F2', books=['#172A3A', '#4A2426', '#2B3A3A'])
    else: q = dict(mid=mix(d, l, .06), deep=mix(d, '#000000', .3), slate=mix(d, l, .52), beige=mix(mix(l, a, .16), d, .04), mute=until(mix(d, l, .36), d, l, 5.2), deepgold=until(a, d, l, 4.8), line=mix(mix(l, a, .3), d, .06), tint=mix(l, '#FFFFFF', .5), books=[mix(d, l, .06), mix(a, d, .72), mix(mix(d, a, .16), l, .06)])
    q.update(folder=mix(a, '#FFFFFF', .24), folderin=mix(a, '#FFFFFF', .5), folderedge=mix(a, d, .1)); q['onfolder'] = max((d, l), key=lambda x: contrast(x, q['folder']))
    return dict(q, navy=d, ivory=l, gold=a, lit=until(a, l, d, 4.6), ongold=max((d, l, '#FFFFFF'), key=lambda x: contrast(x, a)))


def theme_css(B):
    P = palette(B); trip = lambda h: ' '.join(map(str, rgb(h))); sans = B['heading'] == 'sans'
    return ':root{' + ''.join(f'--{k}:{v};' for k, v in P.items() if k != 'books') + f'--nrgb:{trip(P["navy"])};--irgb:{trip(P["ivory"])};--hair:rgb({trip(P["gold"])}/.5);--logo:{B["height"]}px;--r:{"10px" if B["corners"] == "soft" else "0px"}' + (';--serif:var(--sans);--hw:600' if sans else '') + '}' + ('html[lang=hi]{--serif:var(--sans)}' if sans else '')


def framed(p, x=50, y=50):
    """Style for a picture that has been moved or enlarged inside its frame."""
    p = p or {}; x, y, z = p.get('x', x), p.get('y', p.get('pos', y)), p.get('zoom', 1)
    return f'object-position:{x:g}% {y:g}%' + (f';transform:scale({z:g});transform-origin:{x:g}% {y:g}%' if z != 1 else '')


weburl = lambda u: u if re.match(r'https?://[^\s"<>]+$', u or '') else ''
def address(u):
    """Where a footer link leads: a website, a page or section of this one, an email address or a telephone number. Empty if it is none of these."""
    u = (u or '').strip()
    if weburl(u): return u
    if re.match(r'(/(?![/\\])[^\s"<>\\]*|#[a-z0-9-]+)$', u): return u
    if re.match(r'(mailto:)?[^@\s"<>:/]+@[^@\s"<>:/]+\.[a-zA-Z]{2,}$', u): return 'mailto:' + u.removeprefix('mailto:')
    if re.match(r'(tel:)?\+?[\d ()-]{8,20}$', u): return 'tel:' + re.sub(r'[^\d+]', '', u)
    return ''




def md(s):
    """The few marks the editor offers: ## heading, - list, **bold**, [words](https://address)."""
    def inline(x):
        x = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', escape(x))
        return re.sub(r'\[([^\]]+)\]\((https?://[^\s)]+)\)', r'<a href="\2" rel="noopener">\1</a>', x)
    out = []
    for b in re.split(r'\n\s*\n', s.replace('\r', '').strip()):
        rows, para, items = b.split('\n'), [], []
        def flush():
            if items: out.append('<ul>' + ''.join(f'<li>{i}</li>' for i in items) + '</ul>'); items.clear()
            if para: out.append('<p>' + '<br>'.join(para) + '</p>'); para.clear()
        for r in rows:
            if r.startswith('## '): flush(); out.append(f'<h2>{inline(r[3:])}</h2>')
            elif r.startswith('- '):
                if para: flush()
                items.append(inline(r[2:]))
            elif r.strip():
                if items: flush()
                para.append(inline(r))
        flush()
    return ''.join(out)


def icons(B): return f'<link rel="icon" href="{B["icon"]}"><link rel="apple-touch-icon" href="{B["icon"]}">' if upload(B['icon']) else '<link rel="icon" href="/img/favicon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/img/apple-touch-icon.png">'


# added to the privacy policy for the features that are switched on, so that it always matches what the website does
PRIVACY = {
    'map': ('## Map\nThe contact section shows a map from Google. When it loads, Google receives your internet address and may set its own cookies.', '## मानचित्र\nसंपर्क अनुभाग में Google का मानचित्र दिखता है। इसके खुलने पर Google को आपका इंटरनेट पता मिलता है और वह अपनी कुकी रख सकता है।'),
    'visits': ('## Counting visits\nWe count how many people visit, how they found the website and which pages they open. No cookies are used for this, and only daily totals are kept. The scrambled mark that tells two visitors apart is deleted the next day.', '## आगंतुकों की गिनती\nहम गिनते हैं कि कितने लोग आए, वेबसाइट कैसे मिली और कौन से पृष्ठ खोले गए। इसके लिए कुकी का उपयोग नहीं होता और केवल दैनिक योग रखे जाते हैं। दो आगंतुकों में अंतर करने वाला कूट-चिह्न अगले दिन हटा दिया जाता है।'),
    'news': ('## Emails about new articles\nIf you sign up, we keep your email address and language only to tell you about new articles. We write to you only after you confirm. Every email has a link to stop, which deletes your address.', '## नए लेखों के ईमेल\nयदि आप सूचना पाना चुनते हैं, तो हम आपका ईमेल पता और भाषा केवल नए लेखों की जानकारी देने के लिए रखते हैं। आपकी पुष्टि के बाद ही ईमेल भेजे जाते हैं। हर ईमेल में बंद करने का लिंक होता है, जिससे आपका पता हटा दिया जाता है।'),
    'google': ('## Google Calendar and Meet\nConfirmed meetings are added to the office calendar at Google with your name, the time and the reference number, and your phone number for telephone meetings. Video meetings use Google Meet.', '## Google कैलेंडर और Meet\nतय मुलाकातें आपके नाम, समय और संदर्भ संख्या के साथ कार्यालय के Google कैलेंडर में जोड़ी जाती हैं। टेलीफ़ोन मुलाकात के लिए आपका फ़ोन नंबर भी जोड़ा जाता है। वीडियो मुलाकात Google Meet पर होती है।'),
    'cases': ('## Case dates\nClients of the office can look up the next date of their own case with the case number and the mobile number the office has for it. We keep the mobile number with the case for this purpose.', '## मामले की तारीख\nकार्यालय के मुवक्किल मामला संख्या और कार्यालय में दर्ज अपने मोबाइल नंबर से अपने मामले की अगली तारीख देख सकते हैं। इसी काम के लिए मोबाइल नंबर मामले के साथ रखा जाता है।'),
    'chat': ('## WhatsApp alerts\nThe office is told about new requests and messages on WhatsApp. These alerts carry your name, contact number, preferred time and subject. Your description of the matter is not included.', '## WhatsApp सूचनाएँ\nनए अनुरोधों और संदेशों की सूचना कार्यालय को WhatsApp पर मिलती है। इसमें आपका नाम, संपर्क नंबर, पसंदीदा समय और विषय होता है। मामले का विवरण इसमें नहीं भेजा जाता।'),
}


SAMPLES = {q['text'][0] for q in json.load(open(os.path.join(store.ROOT, 'content', 'default.json'), encoding='utf8'))['testimonials']}

class Page:
    def __init__(s, D, L, cfg, draft=False, every=False, style=None):
        s.D, s.L, s.cfg, s.draft = D, L, cfg, draft
        s.k = 1 if L == 'hi' else 0; s.root = '/hi' if s.k else ''; s.home = (s.root or '') + '/'
        s.style = style if style in ('indian', 'classical') else D['site'].get('style', 'indian')
        live, ok = cfg['site']['live'], cfg['compliance']
        def shown(x):
            if every: return True
            if not x.get('show'): return False
            if x['id'] in ('statistics', 'testimonials') and x['id'] not in ok: return False
            return not (live and x['id'] == 'practice' and 'practice' not in ok)
        s.layout = [x['id'] for x in D['layout'] if shown(x)]
        # before the website is live, the untouched sample comments show how the section looks; a real comment never appears this way
        s.trial = not live and 'testimonials' not in s.layout and any(q['text'][0] in SAMPLES for q in D['testimonials'])
        if s.trial: s.layout = [x['id'] for x in D['layout'] if x['id'] == 'testimonials' or x['id'] in s.layout]
        s.qs = '?draft=1' if draft else ''; s.B = D['brand']; s.walkers = [a for a in D['advocates'] if a.get('walk', True)]

    def t(s, p): # the chosen language, or English while a translation is missing
        if isinstance(p, str): return escape(p)
        return escape((p[s.k] or p[0]) if p else '')
    def raw(s, p): return (p[s.k] or p[0]) if isinstance(p, list) else p
    def u(s, k, *a): return escape(UI[k][s.k].format(*a))
    def img(s, k): # with an own logo, the pictures that would show the built-in one are replaced by views without it
        return asset(f'/img/{k}-{s.style}{"-plain" if s.B["logo"] and k in ("s5", "s6", "s7") else ""}.jpg')
    def pic(s, k, name, x, y, cls=''): # a section picture: the office's own or the built-in view, moved and enlarged as chosen
        p = s.D['pictures'].get(k) or {}; return f'<img{f' class="{cls}"' if cls else ''} src="{upload(p.get("src")) or s.img(name)}" alt="" loading="lazy" style="{framed(p, x, y)}">'
    def logo(s, w, light=False):
        src = upload((s.B['logoLight'] if light else None) or s.B['logo']); return f'<img class="logo" src="{src}" alt="">' if src else mono(w)
    def names(s): return (' एवं ' if s.k else ' and ').join(filter(None, [', '.join(s.t(a['name']) for a in s.walkers[:-1]), s.t(s.walkers[-1]['name'])] if s.walkers else []))
    def has(s, i): return i in s.layout
    def path(s, p): return s.root + p + s.qs

    def shell(s, title, body, path='/', kind='page', desc=None, extra='', noindex=False, ld=None, image=None):
        D, u = s.D, s.u; site = s.cfg['site']; base = site['address'].rstrip('/')
        nav = [(s.home + '#top', 'home')] + [(s.home + '#' + a, b) for a, b in [('about', 'about'), ('practice', 'practice'), ('approach', 'approach'), ('resources', 'resources'), ('articles', 'articles'), ('contact', 'contact')] if s.has(a)]
        links = ''.join(f'<a href="{h}">{u(k)}</a>' for h, k in nav)
        other = ('' if s.k else '/hi') + (path if path != '/' or not s.k else '/'); desc = escape(desc or s.raw(D['site']['description'])); find = s.cfg['search']
        tel = D['contact']['phones'][0] if D['contact']['phones'] else ''
        head = f'<title>{title}</title><meta name="description" content="{desc}">'
        if not site['live'] or noindex or s.draft: head += '<meta name="robots" content="noindex">'
        if base and site['live']:
            en, hi = base + path, base + '/hi' + path
            head += f'<link rel="canonical" href="{hi if s.k else en}"><link rel="alternate" hreflang="en-IN" href="{en}"><link rel="alternate" hreflang="hi-IN" href="{hi}"><link rel="alternate" hreflang="x-default" href="{en}"><meta property="og:url" content="{hi if s.k else en}"><meta property="og:image" content="{base}{image or upload(s.B["share"]) or "/img/share.png"}"><meta name="twitter:card" content="summary_large_image">'
        head += f'<meta property="og:title" content="{title}"><meta property="og:type" content="{"article" if kind == "article" else "website"}"><meta property="og:description" content="{desc}"><meta property="og:site_name" content="{s.t(D["site"]["name"])}"><meta property="og:locale" content="{"hi_IN" if s.k else "en_IN"}">'
        head += ''.join(f'<meta name="{n}" content="{escape(find[k])}">' for n, k in (('google-site-verification', 'google'), ('msvalidate.01', 'bing')) if find[k])
        if ld and base and site['live'] and not s.draft and not noindex: extra += f'<script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@graph": ld}, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script>'
        strip = '' if site['live'] and not s.draft else f'<p class="strip">{u("draft" if s.draft else "sample")}</p>'
        ask = f'<a class="btn gold small" href="{s.home}#consult">{u("request")}</a>' if s.has('consult') else ''
        quick = f'<div class="quick" hidden>' + (f'<a class="btn line" href="tel:{escape(re.sub(r"[^0-9+]", "", tel))}">{ico("phone", 20)}{u("call")}</a>' if tel else '') + ask.replace(' small', '') + '</div>' if ask and kind in ('home', 'article', 'page') and path != '/meeting' else ''
        return f'''<!doctype html>
<html lang="{'hi' if s.k else 'en'}"{' class="over"' if kind == 'home' else ''}>
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{head}
<meta name="theme-color" content="{s.B["colors"]["dark"]}">{icons(s.B)}
<link rel="stylesheet" href="{asset('/fonts/fonts.css')}"><link rel="stylesheet" href="{asset('/css/site.css')}"><style>{theme_css(s.B)}</style>{extra}</head>
<body><a class="skip" href="#main">{u('skip')}</a>
<header class="bar" id="top"><a class="brand" href="{s.home}">{s.logo(44)}<span{'' if s.B['name'] or not s.B['logo'] else ' class="vh"'}>{s.t(D['site']['name'])}</span></a>
<nav class="links" aria-label="{u('main')}">{links}</nav>
<div class="tools"><a class="lang" lang="{'en' if s.k else 'hi'}" href="{other}{s.qs}">{u('other')}</a>{ask}<button class="burger" aria-expanded="false" aria-controls="menu" aria-label="{u('menu')}" data-close="{u('close')}">{ico('menu', 28)}</button></div></header>
<div class="menu" id="menu" hidden><nav aria-label="{u('main')}">{links}</nav><div class="menufoot">{ask.replace(' small', '')}<div>{f'<a class="btn line" href="tel:{escape(re.sub(r"[^0-9+]", "", tel))}">{ico("phone", 20)}{u("call")}</a>' if tel else ''}<a class="btn line lang" lang="{'en' if s.k else 'hi'}" href="{other}{s.qs}">{u('other')}</a></div></div></div>
{strip}{body}{s.footer(kind)}{quick}
<script src="{asset('/js/site.js')}" defer></script></body></html>'''

    def join(s):
        u = s.u
        return f'''<form class="news" novalidate><div><h2>{u('newst')}</h2><p>{u('newsp')}</p></div><div class="nfield"><label class="vh" for="news-email">{u('email')}</label><input id="news-email" name="email" type="email" autocomplete="email" maxlength="120" placeholder="{u('email')}" aria-describedby="news-err"><label class="trap" aria-hidden="true">Website<input name="website" tabindex="-1" autocomplete="off"></label><button class="btn gold">{u('newsb')}</button><span class="err" id="news-err" role="alert" hidden></span><p class="done" role="status" hidden></p><small>{u('newsok')} <a href="{s.path('/privacy')}">{u('privacy')}</a>.</small></div></form>''' if s.cfg['news']['on'] else ''

    def footer(s, kind=''):
        D, u, t = s.D, s.u, s.t; F, C = D['footer'], D['contact']; cols = []
        def href(v):
            v = address(v); return escape(s.home + v if v[:1] == '#' else s.path(v) if v[:1] == '/' and not re.match(r'/hi(/|$)', v) else v)
        for x in F['cols']:
            if not x['show']: continue
            if x['auto'] == 'pages': L = [(u(k), s.home + '#' + k) for k in ('about', 'practice', 'approach', 'resources', 'articles', 'contact') if s.has(k)]
            elif x['auto'] == 'links': L = [(t(l['name']), escape(weburl(l['url']))) for l in D['links'][:x['count']] if weburl(l['url'])]
            elif x['auto'] == 'policies': L = [(u('privacyt'), s.path('/privacy')), (u('terms'), s.path('/terms')), (u('disclaimer'), s.path('/disclaimer'))] + ([(u('ctitle'), s.path('/case'))] if s.cfg['cases'] else [])
            elif x['auto'] == 'contact': L = [(t(C['address']), '')] + [(escape(p), href(p)) for p in C['phones'][:2]] + [(escape(C['email']), href(C['email'])), (t(C['hours']), '')]
            else: L = []
            L = [(n, h) for n, h in L + [(t(l['name']) or escape(l['url']), href(l['url'])) for l in x['links']] if n.strip()]
            if L: cols.append(f'<div><h2>{t(x["title"])}</h2>' + ''.join(f'<a href="{h}">{n}</a>' if h else f'<p>{n}</p>' for n, h in L) + '</div>')
        text = lambda v: f'<p>{v}</p>' if v.strip() else ''
        return f'''<footer id="foot"><div class="wrap">{'' if kind == 'updates' else s.join()}<div class="fgrid{' many' if len(cols) > 3 else ''}" style="--c:{max(1, len(cols))}"><div class="fbrand">{s.logo(58)}<p class="serif">{t(D['site']['name'])}</p><p>{t(D['site']['tagline'])}</p>{text(t(F['text']))}</div>{''.join(cols)}</div>
{text(t(D['notices']['disclaimer']))}<p>© {store.today().year} {t(D['site']['name'])}. {' '.join(filter(None, (t(F['rights']).strip(), t(D['notices']['conduct']))))}</p></div></footer>'''

    # ---------- sections ----------
    def head(s, i, cls=''):
        h = s.D['headings'].get(i, {'title': ['', ''], 'text': ['', '']}); x = s.t(h.get('text'))
        return f'<div class="sechead {cls}"><h2 id="h-{i}">{s.t(h["title"])}</h2>{f"<p>{x}</p>" if x else ""}</div>'

    def about(s):
        D, t = s.D, s.t; many = len(D['advocates']) > 1; out = []
        tabs = f'<div class="tabs" role="tablist" aria-label="{s.u("choose")}">' + ''.join(f'<button role="tab" id="tab-{a["id"]}" aria-controls="{a["id"]}" aria-selected="{"true" if i == 0 else "false"}">{t(a["name"])}</button>' for i, a in enumerate(D['advocates'])) + '</div>' if many else ''
        for a in D['advocates']:
            p = a.get('portrait') or {}; src = upload(p.get('src'))
            pic = f'<img src="{src}" alt="{s.u("portrait", s.raw(a["name"]))}" loading="lazy" style="{framed(p, 50, 30)}">' if src else f'<div class="noimg">{s.logo(90, True)}<span>{s.u("soon")}</span></div>'
            facts = ''.join(f'<div><dt>{t(d["label"])}</dt><dd>{t(a["facts"][d["id"]])}</dd></div>' for d in D['details'] if s.raw(a['facts'].get(d['id']) or ''))
            line = ''.join(f'<li><p class="year">{t(x["year"])}</p><p class="b">{t(x["title"])}</p><p>{t(x["place"])}</p></li>' for x in a['timeline'])
            out.append(f'''<article class="person" id="{a['id']}"{f' role="tabpanel" aria-labelledby="tab-{a["id"]}"' if many else ''}><div class="pgrid"><div class="arch reveal" style="--s:{p.get('size', 100) / 100:g}"><div>{pic}</div></div><div class="ptext reveal"><h3>{t(a['name'])}</h3><p class="b">{t(a['designation'])}</p><p class="mute bio" data-more="{s.u('more')}" data-less="{s.u('less')}">{t(a['bio'])}</p><dl class="facts">{facts}</dl></div></div>{f'<ol class="timeline reveal" style="--n:{min(len(a["timeline"]), 6)}" aria-label="{s.u("career")}">{line}</ol>' if line else ''}</article>''')
        return f'<section class="ivory fit" id="about" aria-labelledby="h-about"><div class="wrap"><div class="topline">{s.head("about")}{tabs}</div>{"".join(out)}</div></section>'

    def practice(s):
        t = s.t
        rows = ''.join(f'<details name="practice"{" open" if i == 0 else ""}><summary>{ico(p["icon"], 30)}<h3>{t(p["name"])}</h3><i class="plus"></i></summary><div class="inner"><p>{t(p["text"])}</p><ul class="chips">{"".join(f"<li>{t(m)}</li>" for m in p["matters"])}</ul>{f"""<a class="more" href="#resources">{s.u("related")} {ico("right", 18)}</a>""" if s.has("resources") else ""}</div></details>' for i, p in enumerate(s.D['practice']))
        return f'<section class="white fit" id="practice" aria-labelledby="h-practice"><div class="wrap split58"><div class="lead-col reveal">{s.head("practice", "stack")}<div class="mask">{s.pic("practice", "s7", 14, 50)}</div></div><div class="list">{rows}</div></div></section>'

    def table(s, T, total=False):
        t, raw = s.t, s.raw; cols = T['columns']; num = lambda x: int(x.replace(',', '')) if re.fullmatch(r'[\d,]+', x or '') else None
        rows = T['rows']; body = ''
        for r in rows: body += '<tr>' + ''.join(f'<{"th scope=row" if j == 0 else "td"} data-label="{t(cols[j])}">{t(v)}</{"th" if j == 0 else "td"}>' for j, v in enumerate(r[:len(cols)])) + '</tr>'
        foot = ''
        if total and len(rows) > 1:
            sums = [[num(raw(r[j])) for r in rows] for j in range(1, len(cols))]
            if sums and all(all(x is not None for x in c) for c in sums): foot = f'<tfoot><tr><th scope="row">{s.u("total")}</th>' + ''.join(f'<td data-label="{t(cols[j + 1])}">{sum(c):,}</td>' for j, c in enumerate(sums)) + '</tr></tfoot>'
        return f'<table class="data"><thead><tr>{"".join(f"<th scope=col>{t(c)}</th>" for c in cols)}</tr></thead><tbody>{body}</tbody>{foot}</table>'

    def statistics(s):
        D, t = s.D, s.t; M = D['matters']; num = lambda r: int(re.sub(r'\D', '', s.raw(r[1])) or 0) if len(r) > 1 else 0; top = max([num(r) for r in M['rows']] or [1]) or 1
        figs = ''.join(f'<div><p class="big" data-count>{t(f["value"])}</p><p class="b">{t(f["label"])}</p></div>' for f in D['figures'])
        bars = ''.join(f'<li><span>{t(r[0])}</span><i style="--w:{num(r) / top * 100:.1f}%"></i><b>{t(r[1])}</b></li>' for r in M['rows'] if len(r) > 1)
        return f'<section class="ivory fit" id="statistics" aria-labelledby="h-statistics"><div class="wrap"><div class="sechead"><h2 id="h-statistics">{t(D["headings"]["statistics"]["title"])}</h2></div><div class="statgrid"><div><div class="figs">{figs}</div><ul class="bars reveal" aria-hidden="true">{bars}</ul></div><div>{s.table(M, True)}</div></div><p class="mute">{t(D["headings"]["statistics"]["text"])}</p></div></section>'

    def approach(s):
        t = s.t
        li = ''.join(f'<li><button aria-pressed="{"true" if i == 0 else "false"}">{t(p["name"])}</button><p>{t(p["text"])}</p></li>' for i, p in enumerate(s.D['principles']))
        return f'<section class="navy fit backed" id="approach" aria-labelledby="h-approach"><div class="backdrop">{s.pic("approach", "hero", 100, 60)}</div><div class="wrap"><h2 id="h-approach">{t(s.D["headings"]["approach"]["title"])}</h2><div class="split75"><ul class="principles">{li}</ul><div class="say" aria-live="polite">{s.logo(56)}<div></div></div></div></div></section>'

    def resources(s):
        t = s.t
        c = ''.join(f'<a href="{escape(weburl(l["url"]))}" target="_blank" rel="noopener">{ico(l["icon"], 30)}<span><b class="serif">{t(l["name"])}</b><span>{t(l["text"])}</span><u>{escape(re.sub(r"^https?://(www.)?|/$", "", l["url"]))}</u></span>{ico("out", 20)}<span class="vh">({s.u("newtab")})</span></a>' for l in s.D['links'] if weburl(l['url']))
        return f'<section class="ivory fit" id="resources" aria-labelledby="h-resources"><div class="wrap">{s.head("resources", "two")}<div class="sites">{c}</div></div></section>'

    def list_articles(s): return sorted((a for a in s.D['articles'] if a.get('show')), key=lambda a: a['date'], reverse=True)
    def minutes(s, a): return max(1, round(len(re.findall(r'\S+', s.raw(a['body']))) / 180))
    def meta(s, a): return f'{s.t(a["category"])}, {s.u("minread", s.minutes(a))}, {booking.day_text(a["date"], s.L)}'

    def apic(s, a):
        p = a.get('image'); p = {'src': p, 'x': 40, 'y': 55} if isinstance(p, str) else p or {}
        return f'<img src="{upload(p.get("src")) or s.img("s7")}" alt="" loading="lazy" style="{framed(p, 40, 55)}">'

    def articles(s):
        A = s.list_articles(); t = s.t
        if not A: return ''
        link = lambda a: s.path('/articles/' + a['id'])
        lead = f'<a class="lead-card reveal" href="{link(A[0])}"><i class="shot">{s.apic(A[0])}</i><span><small>{s.meta(A[0])}</small><b class="serif">{t(A[0]["title"])}</b></span></a>'
        rest = ''.join(f'<a{" class=later" if i > 4 else ""} href="{link(a)}"><small>{s.meta(a)}</small><b class="serif">{t(a["title"])}</b></a>' for i, a in enumerate(A[1:])) + (f'<button type="button" class="btn ink small" id="morearticles">{s.u("moreart")}</button>' if len(A) > 6 else '')
        every = f'<a class="more" href="{s.path("/articles")}">{s.u("all")} {ico("right", 18)}</a>'
        note = t(s.D['headings']['articles']['text'])
        return f'<section class="tint fit" id="articles" aria-labelledby="h-articles"><div class="wrap"><div class="sechead"><h2 id="h-articles">{t(s.D["headings"]["articles"]["title"])}</h2></div><div class="split75">{lead}<div class="artlist">{rest}</div></div><p class="mute artnote"><span>{note}</span>{every}</p></div></section>'

    def testimonials(s):
        t = s.t; Q = [q for q in s.D['testimonials'] if (q['text'][0] in SAMPLES if s.trial else q.get('consent') or s.draft)]
        if not Q: return ''
        def file(q):  # a case file: the cover swings open and shows the comment
            text, name, kind, date = (t(q[k]) for k in ('text', 'name', 'category', 'date')); size = ' long' if len(text) > 320 else ' mid' if len(text) > 150 else ''
            label = f'<b class="serif">{kind or name}</b>' + (f'<span>{name}</span>' if kind else '') + (f'<small>{date}</small>' if date else '')
            return f'<figure class="file{size}"><div class="sheet"><blockquote class="serif">{text}</blockquote><figcaption><b>{name}</b><span>{", ".join(x for x in (kind, date) if x)}</span></figcaption></div><button type="button" class="cover" aria-expanded="false"><span class="face"><span class="plate">{label}</span><span class="foot"><span>{t(s.D["site"]["name"])}</span><span class="tap">{s.u("tapopen")}</span></span></span></button></figure>'
        c = ''.join(map(file, Q))
        return f'<section class="ivory fit" id="testimonials" aria-labelledby="h-testimonials"><div class="wrap"><div class="sechead row"><h2 id="h-testimonials">{t(s.D["headings"]["testimonials"]["title"])}</h2><div class="arrows"><button data-go="-1" aria-label="{s.u("prev")}">{ico("left")}</button><button data-go="1" aria-label="{s.u("next")}">{ico("right")}</button></div></div><div class="quotes">{c}</div></div></section>'

    def consult(s):
        D, t, u = s.D, s.t, s.u; b = s.cfg['booking']; ph = D['contact']['phones']; tel = f'<p>{u("prefer")}<br><a class="big-link" href="tel:{escape(re.sub(r"[^0-9+]", "", ph[0]))}">{escape(ph[0])}</a></p>' if ph else ''
        f = lambda k, l, typ, auto, n: f'<label>{l}<input name="{k}" type="{typ}" autocomplete="{auto}" maxlength="{n}" required aria-describedby="e-{k}"><span class="err" id="e-{k}" hidden></span></label>'
        modes = ''.join(f'<label class="pick"><input type="radio" name="mode" value="{m}"{" checked" if i == 0 else ""}><span>{ico({"chamber": "people"}.get(m, m), 26)}{u(m)}</span></label>' for i, m in enumerate(b['modes']))
        subj = [u('inperson')] + ([t(p['name']) for p in D['practice']] if s.has('practice') else [])
        who = f'<label>{u("who")}<select name="advocate"><option value="">{u("either")}</option>{"".join(f"""<option value="{a["id"]}">{t(a["name"])}</option>""" for a in D["advocates"])}</select></label>' if len(D['advocates']) > 1 else ''
        langs = [('hi', 'हिंदी'), ('en', 'English')] if s.k else [('en', 'English'), ('hi', 'हिंदी')]
        months = UI['months'][s.k].format(s.cfg['site']['retention'])
        form = f'''<form id="ask" novalidate><div class="step" data-step="1"><p class="count">{u('step', 1)}</p><fieldset><legend>{u('how')}</legend><div class="picks">{modes}</div></fieldset>
<fieldset><legend>{u('when')}</legend><div class="cal"><div><div class="calhead"><strong id="month" aria-live="polite"></strong><span><button type="button" id="pm" aria-label="{u('prevm')}">{ico('left', 20)}</button><button type="button" id="nm" aria-label="{u('nextm')}">{ico('right', 20)}</button></span></div><div class="grid7" id="days"></div></div><div class="times"><strong id="dayname" aria-live="polite"></strong><div id="times"></div><small>{u('ist')}</small></div></div><span class="err" id="e-slot" hidden></span></fieldset><button type="button" class="btn navy" id="tostep2">{u('go')} {ico('right', 18)}</button></div>
<div class="step" data-step="2" hidden><p class="count">{u('step', 2)}</p><p class="chosen"><strong id="chosen"></strong><button type="button" class="textbtn" id="tostep1">{ico('left', 18)}{u('back')}</button></p><fieldset><legend>{u('details')}</legend><div class="two">{f('name', u('name'), 'text', 'name', 80)}{f('phone', u('mobile'), 'tel', 'tel', 30)}{f('email', u('email'), 'email', 'email', 120)}<label>{u('language')}<select name="lang">{''.join(f'<option value="{a}">{x}</option>' for a, x in langs)}</select></label>{who}<label>{u('subject')}<select name="subject">{''.join(f'<option>{x}</option>' for x in subj)}</select></label></div>
<div class="pair"><label>{u('note')} ({u('optional')})<textarea name="note" rows="2" maxlength="1000"></textarea></label><label class="trap" aria-hidden="true">Website<input name="website" tabindex="-1" autocomplete="off"></label><p class="notice">{t(D['notices']['form'])}</p></div></fieldset>
<label class="agree"><input type="checkbox" name="ok" aria-describedby="e-ok"><span>{u('agree', months)} <a href="{s.path('/privacy')}">{u('privacy')}</a>.</span></label><span class="err" id="e-ok" hidden></span><span class="err" id="e-form" role="alert" hidden></span>
<button class="btn navy wide">{u('send')}</button></div></form><noscript><p>{u('nojs')}</p></noscript><div id="sent" tabindex="-1" hidden></div>''' if b['on'] and b['modes'] else f'<p class="notice">{u("closed")}</p>'
        return f'''<section class="consult fit" id="consult" aria-labelledby="h-consult"><div class="side"><div class="shot">{s.pic('consult', 's5', 38, 60)}</div><div><h2 id="h-consult">{t(D['headings']['consult']['title'])}</h2><ol><li>{u('step1')}</li><li>{u('step2')}</li><li>{u('step3')}</li></ol>{tel}<p><a href="{s.path('/meeting')}">{u('have')}</a></p>{f'<p><a href="{s.path("/case")}">{u("clink")}</a></p>' if s.cfg['cases'] else ''}</div></div><div class="formside">{form}</div></section>'''

    def contact(s):
        D, t, u = s.D, s.t, s.u; C = D['contact']; import urllib.parse as up; q = up.quote_plus(C.get('map') or s.raw(C['address']))
        rows = [(u('address'), t(C['address'])), (u('telephone'), '<br>'.join(f'<a href="tel:{escape(re.sub(r"[^0-9+]", "", p))}">{escape(p)}</a>' for p in C['phones'])), (u('emaill'), f'<a href="mailto:{escape(C["email"])}">{escape(C["email"])}</a>' if C['email'] else ''), (u('hours'), t(C['hours']))]
        return f'''<section class="navy contact fit backed" id="contact" aria-labelledby="h-contact"><div class="backdrop">{s.pic('contact', 's6', 50, 24)}</div><div class="wrap cgrid"><div><h2 id="h-contact">{t(D['headings']['contact']['title'])}</h2><p class="b">{s.names()}</p><dl class="rows">{''.join(f'<div><dt>{a}</dt><dd>{b}</dd></div>' for a, b in rows if b)}</dl><div class="btns">{f'<a class="btn gold" href="#consult">{u("request")}</a>' if s.has('consult') else ''}<a class="btn line" href="https://www.google.com/maps/dir/?api=1&amp;destination={q}" target="_blank" rel="noopener">{u('directions')}</a></div></div>
<div class="map"><iframe src="https://www.google.com/maps?q={q}&amp;hl={s.L}&amp;output=embed" title="{u('map')}" loading="lazy" referrerpolicy="no-referrer-when-downgrade"></iframe></div>
<form class="card" id="msg" novalidate><h3>{u('short')}</h3><label>{u('name')}<input name="name" autocomplete="name" maxlength="80" aria-describedby="m-name"><span class="err" id="m-name" hidden></span></label><label>{u('reach')}<input name="reach" maxlength="120" aria-describedby="m-reach"><span class="err" id="m-reach" hidden></span></label><label>{u('message')}<textarea name="body" rows="3" maxlength="2000" aria-describedby="m-body"></textarea><span class="err" id="m-body" hidden></span></label><label class="trap" aria-hidden="true">Website<input name="website" tabindex="-1" autocomplete="off"></label><p>{u('noconf')}</p><button class="btn gold wide">{u('sendm')}</button><p class="done" role="status" hidden></p></form></div></section>'''

    def custom(s, c):
        t = s.t; p = c.get('image') or {}; p = {'src': p} if isinstance(p, str) else p; im = upload(p.get('src')); T = c.get('table')
        return f'<section class="white fit" id="{c["id"]}" aria-labelledby="h-{c["id"]}"><div class="wrap"><div class="sechead"><h2 id="h-{c["id"]}">{t(c["title"])}</h2></div><div class="{"split75" if im else ""}"><div class="prose">{md(s.raw(c["text"]))}</div>{f"""<div class="mask own" style="--s:{p.get("size", 100) / 100:g}"><img src="{im}" alt="" loading="lazy" style="{framed(p)}"></div>""" if im else ""}</div>{s.table(T) if T and T["rows"] else ""}</div></section>'

    # ---------- pages ----------
    def homepage(s):
        D, t, u = s.D, s.t, s.u; names = s.names(); C = D['contact']; P = palette(s.B)
        custom = {c['id']: c for c in D['custom']}; secs = ''
        for i in s.layout:
            secs += s.custom(custom[i]) if i in custom else getattr(s, i)() if i in ('about', 'practice', 'statistics', 'approach', 'resources', 'articles', 'testimonials', 'consult', 'contact') else ''
        pr = s.has('practice')
        scene = dict(theme={k: P[k] for k in ('navy', 'mid', 'gold', 'lit', 'deepgold', 'books')}, logo=upload(s.B['logo']), logoLight=upload(s.B['logoLight'] or s.B['logo']), sans=s.B['heading'] == 'sans', L=s.k, style=s.style, sample=not s.cfg['site']['live'], name=D['site']['name'], practiceOn=pr, details=D['details'], practice=[dict(name=p['name'], text=p['text'], matters=p['matters']) for p in D['practice']] if pr else [],
                     advocates=[dict(name=a['name'], designation=a['designation'], short=a['short'], facts=a['facts'], timeline=a['timeline'], portrait=(lambda p: dict(src=upload(p['src']), x=p.get('x', 50), y=p.get('y', p.get('pos', 30)), zoom=p.get('zoom', 1)) if p and upload(p.get('src')) else None)(a.get('portrait'))) for a in s.walkers],
                     files=[asset('/js/scene/' + f) for f in ('three.min.js', 'pages.js', 'books.js', 'indian.js', 'scene.js')])
        ask = f'<a class="btn gold" href="#consult">{u("request")}</a>' if s.has('consult') else ''
        tel = ' &nbsp; '.join(f'<a href="tel:{escape(re.sub(r"[^0-9+]", "", p))}">{escape(p)}</a>' for p in C['phones'])
        modes = ''.join(f'<li>{u(m)}</li>' for m in s.cfg['booking']['modes'])
        hero = f'''<div id="track"><div id="stage" style="--poster:url({s.img('hero')});--posterm:url({s.img('m1')})"><canvas id="view" aria-hidden="true"></canvas><div class="edge"></div><div class="shade"></div>
<div class="scene on" data-scene="hero"><h1>{t(D['site']['headline'])}</h1><i class="rule"></i>{f'<p class="who">{names}</p>' if names else ''}<p>{t(D['site']['place'])}</p><p class="intro">{t(D['site']['intro'])}</p><div class="btns">{ask}<a class="btn line" href="#about">{u('meet')}</a></div></div>
{f'<div class="scene" data-scene="consult"><h2>{t(D["headings"]["consult"]["title"])}</h2><p>{u("step3")}</p><ul class="modes">{modes}</ul><div class="btns">{ask}</div></div>' if s.has('consult') else ''}
<div class="scene" data-scene="office"><h2>{t(D['site']['name'])}</h2><p>{t(C['address'])}<br>{tel}<br>{t(C['hours'])}</p></div>
<div class="hint" aria-hidden="true"><i class="finger"></i><i class="wheel"></i><b class="ht">{u('hintm')}</b><b class="hw">{u('hintd')}</b><span>{u('hintb')}</span></div>
<div class="steer"><a class="skipwalk" href="#main">{u('skipwalk')}</a><button class="turn" id="prev" aria-label="{u('prevp')}">{ico('left', 22)}</button><button class="turn" id="next" aria-label="{u('nextp')}"><span>{u('nextw')}</span>{ico('right', 22)}</button></div><nav class="chapters" aria-label="{u('chapters')}"></nav></div></div>'''
        data = json.dumps(scene, ensure_ascii=False).replace('<', '\\u003c')
        extra = f'<link rel="preload" as="image" href="{s.img("hero")}" media="(min-width:701px)"><link rel="preload" as="image" href="{s.img("m1")}" media="(max-width:700px)">'
        body = f'{hero}<main id="main">{secs}</main><script type="application/json" id="scene-data">{data}</script><script src="{asset("/js/hero.js")}" defer></script>'
        return s.shell(t(D['site'].get('title')) or f'{t(D["site"]["name"])}, {t(D["site"]["tagline"])}', body, '/', 'home', extra=extra, ld=[s.office(), {'@type': 'WebSite', '@id': s.web('/') + '#site', 'url': s.web('/'), 'name': s.raw(D['site']['name']), 'inLanguage': ['en-IN', 'hi-IN'], 'publisher': {'@id': s.web('/', True) + '#office'}}])

    # ---------- facts for search engines (schema.org). Only what the page itself says ----------
    def web(s, p='/', main=False): return s.cfg['site']['address'].rstrip('/') + ('' if main else s.root) + p

    def office(s):
        D, C, raw, top = s.D, s.D['contact'], s.raw, s.web('/', True); base = s.cfg['site']['address'].rstrip('/')
        o = {'@type': 'LegalService', '@id': top + '#office', 'name': raw(D['site']['name']), 'url': top, 'description': raw(D['site']['description']), 'image': base + (upload(s.B['share']) or '/img/share.png'), 'logo': base + (upload(s.B['logoLight'] or s.B['logo']) or '/img/apple-touch-icon.png'), 'address': raw(C['address']), 'telephone': C['phones'], 'email': C['email'], 'sameAs': s.cfg['search']['profiles'], 'knowsLanguage': ['en', 'hi'],
             'employee': [{k: v for k, v in {'@type': 'Person', '@id': f'{top}#{a["id"]}', 'name': raw(a['name']), 'jobTitle': raw(a['designation']), 'image': base + a['portrait']['src'] if a.get('portrait') and upload(a['portrait'].get('src')) else '', 'worksFor': {'@id': top + '#office'}}.items() if v} for a in D['advocates']]}
        if s.has('practice'): o['knowsAbout'] = [raw(p['name']) for p in D['practice']]
        return {k: v for k, v in o.items() if v}

    def trail(s, *P): return {'@type': 'BreadcrumbList', 'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': s.web(p)} for i, (n, p) in enumerate([(s.raw(s.D['site']['name']), '/'), *P])]}

    def article_list(s, n=1):
        t, u = s.t, s.u; A = s.list_articles(); last = max(1, -(-len(A) // 12))
        if not 1 <= n <= last: return None
        A = A[12 * n - 12:12 * n]; at = lambda i: s.root + '/articles' + ('?' + '&amp;'.join(x for x in ('draft=1' if s.draft else '', f'page={i}' if i > 1 else '') if x)).rstrip('?')
        turn = f'<nav class="pager" aria-label="{u("articles")}">' + (f'<a class="btn ink" rel="prev" href="{at(n - 1)}">{ico("left", 18)}{u("prev")}</a>' if n > 1 else '') + f'<span>{n} / {last}</span>' + (f'<a class="btn ink" rel="next" href="{at(n + 1)}">{u("next")}{ico("right", 18)}</a>' if n < last else '') + '</nav>' if last > 1 else ''; link = lambda a: s.path('/articles/' + a['id'])
        body = f'''<main id="main" class="ivory"><div class="wrap read"><a class="back" href="{s.home}">{ico('left', 20)} {u('home')}</a><h1>{u('articles')}</h1><p class="lead">{t(s.D['headings']['articles']['text']) or u('artp')}</p><div class="artlist all">{''.join(f'<a href="{link(a)}"><small>{s.meta(a)}</small><b class="serif">{t(a["title"])}</b><span>{escape(s.start(a))}</span></a>' for a in A)}</div>{turn}</div></main>'''
        return s.shell(f'{u("articles")}{f" ({n})" if n > 1 else ""} | {t(s.D["site"]["name"])}', body, '/articles' + (f'?page={n}' if n > 1 else ''), desc=s.raw(s.D['headings']['articles']['text']) or UI['artp'][s.k], ld=[s.trail((UI['articles'][s.k], '/articles'))])

    def start(s, a):  # the first words of an article, without the editor's marks
        x = re.sub(r'\s+', ' ', re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', re.sub(r'^(## .*|- )|\*\*', '', s.raw(a['body']), flags=re.M))).strip(); return x if len(x) < 158 else x[:156].rsplit(' ', 1)[0] + '…'

    def updates(s):
        u = s.u
        return s.shell(f'{u("updt")} | {s.t(s.D["site"]["name"])}', f'''<main id="main" class="ivory"><div class="wrap read" id="updates"><h1>{u('updt')}</h1><p class="lead" role="status" data-waiting="{u('updq')}" data-on="{u('updon')}" data-gone="{u('updgone')}">{u('updgone')}</p><div class="btns"><button class="btn navy" data-act="confirm" hidden>{u('updyes')}</button><button class="btn ink" data-act="stop" hidden>{u('updstop')}</button><a class="btn ink" href="{s.home}">{u('gohome')}</a></div></div></main>''', '/updates', 'updates', noindex=True)

    def article(s, aid):
        a = next((x for x in s.D['articles'] if x['id'] == aid and (x.get('show') or s.draft)), None)
        if not a: return None
        t, u = s.t, s.u; rows = [(u('category'), t(a['category'])), (u('date'), booking.day_text(a['date'], s.L)), (u('time'), u('minread', s.minutes(a)))] + ([(u('reviewer'), t(a['reviewer']))] if s.raw(a.get('reviewer') or '') else [])
        body = f'''<main id="main" class="ivory"><article class="wrap read"><a class="back" href="{s.path('/articles')}">{ico('left', 20)} {u('all')}</a><h1>{t(a['title'])}</h1><div class="wide-pic">{s.apic(a)}</div><div class="readgrid"><dl>{''.join(f'<div><dt>{x}</dt><dd>{y}</dd></div>' for x, y in rows)}</dl><div><div class="prose">{md(s.raw(a['body']))}</div><p class="general">{u('general')}</p></div></div></article></main>'''
        return s.shell(f'{t(a["title"])} | {t(s.D["site"]["name"])}', body, '/articles/' + aid, 'article', desc=s.start(a), image=upload((a.get('image') or {}).get('src') if isinstance(a.get('image'), dict) else a.get('image')), ld=[s.trail((UI['articles'][s.k], '/articles'), (s.raw(a['title']), '/articles/' + aid)),
            {k: v for k, v in {'@type': 'Article', 'headline': s.raw(a['title'])[:110], 'description': s.start(a), 'datePublished': a['date'], 'inLanguage': 'hi-IN' if s.k else 'en-IN', 'mainEntityOfPage': s.web('/articles/' + aid), 'articleSection': s.raw(a['category']), 'reviewedBy': {'@type': 'Person', 'name': s.raw(a['reviewer'])} if s.raw(a.get('reviewer') or '') else '', 'author': {'@type': 'LegalService', '@id': s.web('/', True) + '#office', 'name': s.raw(s.D['site']['name']), 'url': s.web('/', True)}, 'publisher': {'@id': s.web('/', True) + '#office'}, 'image': s.cfg['site']['address'].rstrip('/') + (upload((a.get('image') or {}).get('src') if isinstance(a.get('image'), dict) else a.get('image')) or f'/img/hero-{s.style}.jpg')}.items() if v}])

    def notice(s, k):
        title = {'privacy': 'privacyt', 'terms': 'terms', 'disclaimer': 'disclaimer'}[k]; x = s.raw(s.D['notices'][k])
        x = x.replace('{retention}', UI['months'][s.k].format(s.cfg['site']['retention'])).replace('{email}', s.D['contact']['email'])
        if k == 'privacy': x += '\n\n' + '\n\n'.join(v[s.k] for on, v in ((True, PRIVACY['visits']), (s.has('contact'), PRIVACY['map']), (s.cfg['news']['on'], PRIVACY['news']), (s.cfg['cases'], PRIVACY['cases']), (s.cfg['google'], PRIVACY['google']), (s.cfg['chat'], PRIVACY['chat'])) if on)
        if k == 'disclaimer': x += '\n\n' + s.raw(s.D['notices']['conduct'])
        return s.shell(f'{s.u(title)} | {s.t(s.D["site"]["name"])}', f'<main id="main" class="ivory"><div class="wrap read"><h1>{s.u(title)}</h1><div class="prose">{md(x)}</div></div></main>', '/' + k)

    def meeting(s):
        u = s.u
        return s.shell(f'{u("mtitle")} | {s.t(s.D["site"]["name"])}', f'''<main id="main" class="ivory"><div class="wrap read" id="meeting"><h1>{u('mtitle')}</h1><form id="find" novalidate><p class="lead">{u('mintro')}</p><label>{u('ref')}<input name="ref" autocomplete="off" maxlength="24" required placeholder="YA-270105-123"></label><label>{u('mobile')}<input name="phone" type="tel" autocomplete="tel" maxlength="30" required></label><span class="err" role="alert" hidden></span><button class="btn navy">{u('find')}</button></form><div id="found" tabindex="-1" hidden></div><section id="kept" hidden><h2>{u('saved')}</h2><ul></ul></section></div></main>''', '/meeting', noindex=True)

    def case(s):
        u = s.u; tel = (s.D['contact']['phones'] or [''])[0]
        return s.shell(f'{u("ctitle")} | {s.t(s.D["site"]["name"])}', f'''<main id="main" class="ivory"><div class="wrap read" id="meeting"><h1>{u('ctitle')}</h1><form id="cases" novalidate><p class="lead">{u('cintro')}</p><label>{u('cno')}<input name="no" autocomplete="off" autocapitalize="characters" spellcheck="false" maxlength="60" required></label><label>{u('mobile')}<input name="phone" type="tel" autocomplete="tel" maxlength="30" required></label><label class="trap" aria-hidden="true">Website<input name="website" tabindex="-1" autocomplete="off"></label><span class="err" role="alert" hidden></span><button class="btn navy">{u('cfind')}</button></form><div id="found" tabindex="-1" hidden></div><p>{u('cnote')}{f' <a href="tel:{escape(re.sub(r"[^0-9+]", "", tel))}">{u("call")}</a>' if tel else ''}</p></div></main>''', '/case', noindex=True)

    def missing(s): return s.shell(f'{s.u("notfound")} | {s.t(s.D["site"]["name"])}', f'<main id="main" class="ivory"><div class="wrap read"><h1>{s.u("notfound")}</h1><p class="lead">{s.u("notfoundt")}</p><p><a class="btn navy" href="{s.home}">{s.u("gohome")}</a></p></div></main>', '/', noindex=True)
