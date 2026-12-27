"""Builds the public pages. All words come from the content document; fixed interface words are in UI below."""
import os, re, json, hashlib, datetime as dt
from html import escape
from urllib.parse import quote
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
    meet=('Meet the advocates', 'अधिवक्ताओं का परिचय'), choose=('Choose an advocate', 'अधिवक्ता चुनें'), portrait=('Portrait of {}', '{} का चित्र'), soon=('Portrait to follow', 'चित्र शीघ्र'), more=('Read more', 'और पढ़ें'), moremenu=('More', 'और'), like=('Helpful', 'उपयोगी लगा'), sharea=('Share', 'साझा करें'), copyl=('Copy link', 'लिंक कॉपी करें'), shared1=('Shared once', '1 बार साझा किया गया'), sharedn=('Shared {} times', '{} बार साझा किया गया'), wasit=('Was this article helpful?', 'क्या यह लेख उपयोगी लगा?'), keepr=('Keep reading', 'आगे पढ़ें'), less=('Show less', 'कम दिखाएँ'), moreart=('More articles', 'और लेख'), go=('Continue', 'आगे बढ़ें'), back=('Change the time', 'समय बदलें'), step=('Step {} of 2', 'चरण {} / 2'), career=('Career', 'कार्य-यात्रा'),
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
    way=('You are here', 'आप यहाँ हैं'), smap=('Sitemap', 'साइटमैप'), forclients=('For clients', 'मुवक्किलों के लिए'), ownpages=('Other pages', 'अन्य पृष्ठ'), later=('This page is being prepared. Please come back later, or contact the office.', 'यह पृष्ठ तैयार किया जा रहा है। कृपया बाद में देखें या कार्यालय से संपर्क करें।'), onhome=('Home page', 'मुखपृष्ठ'), morelinks=('More links', 'अन्य लिंक'), policies=('Policies', 'नीतियाँ'),
    help=('Get help', 'सहायता'), questions=('Questions', 'सवाल'), happened=('What has happened?', 'क्या हुआ है?'), urgent=('Urgent help', 'तुरंत सहायता'), papers=('Papers to bring', 'कौन से कागज़ लाएँ'), allprob=('All problems', 'सभी समस्याएँ'), dofirst=('Do this first', 'पहले यह करें'), nexts=('What usually comes next', 'आगे प्रायः क्या होता है'),
    urgentp=('Numbers for the first hour. Press one to call.', 'पहले घंटे के लिए नंबर। कॉल करने के लिए दबाएँ।'), danger=('If anyone is in danger, call 112 now.', 'किसी को खतरा हो तो अभी 112 पर कॉल करें।'), ouroff=('Our office', 'हमारा कार्यालय'), offhours=('The office does not answer day and night. Outside these hours, call the numbers above.', 'कार्यालय दिन-रात फ़ोन नहीं उठाता। इस समय के बाहर ऊपर दिए नंबरों पर कॉल करें।'),
    papersp=('Choose the matter, tick what you have, then print the list or send it to yourself.', 'मामला चुनें, जो आपके पास है उस पर निशान लगाएँ, फिर सूची प्रिंट करें या स्वयं को भेजें।'), every=('For every meeting', 'हर मुलाकात के लिए'), matter=('What is it about?', 'मामला किस बारे में है?'), nopapers=('Bring originals to show, and copies to leave. If something is missing, come anyway and say so.', 'दिखाने के लिए मूल कागज़ और देने के लिए प्रतियाँ लाएँ। कुछ न मिले तो भी आएँ और बता दें।'), noticks=('Your ticks are not saved or sent to us.', 'आपके निशान न सहेजे जाते हैं, न हमें भेजे जाते हैं।'),
    print=('Print', 'प्रिंट करें'), towa=('Send to myself on WhatsApp', 'स्वयं को WhatsApp पर भेजें'), wachat=('Write to us on WhatsApp', 'WhatsApp पर लिखें'), talk=('Talk to an advocate', 'अधिवक्ता से बात करें'), others=('Something else has happened', 'कुछ और हुआ है'), waabout=('It is about: {}', 'विषय: {}'),
    ctitle=('Next date of your case', 'आपके मामले की अगली तारीख'), cintro=('Enter the case number or CNR, and the mobile number that the office has for this case.', 'मामला संख्या या CNR, और वह मोबाइल नंबर लिखें जो इस मामले के लिए कार्यालय में दर्ज है।'), cno=('Case number or CNR', 'मामला संख्या या CNR'), cfind=('Show the next date', 'अगली तारीख देखें'), clink=('Already a client? See your next date', 'पहले से मुवक्किल हैं? अगली तारीख देखें'),
    cnote=('Dates can change at short notice. Please confirm with the office before you travel to court.', 'तारीख कम समय में बदल सकती है। न्यायालय जाने से पहले कृपया कार्यालय से पुष्टि करें।'),
    mtitle=('Your meeting request', 'आपका मुलाकात अनुरोध'), mintro=('Enter the reference number and the mobile number you used.', 'संदर्भ संख्या और वही मोबाइल नंबर लिखें जो आपने दिया था।'), ref=('Reference number', 'संदर्भ संख्या'), find=('Find my request', 'मेरा अनुरोध खोजें'), prevp=('Go back', 'पीछे जाएँ'), nextp=('Go forward', 'आगे बढ़ें'), nextw=('Next', 'आगे'), hintm=('Swipe up to walk in', 'अंदर चलने के लिए ऊपर स्वाइप करें'), hintd=('Scroll to walk in', 'अंदर चलने के लिए स्क्रॉल करें'), hintb=('or press Next', 'या “आगे” दबाएँ'), saved=('Saved on this device', 'इस डिवाइस पर सहेजे गए'), chapters=('Chapters', 'अध्याय'), privacyl=('Notices', 'सूचनाएँ')).items()}

ICON = dict(scales='M12 4v16M8 20h8M5 7h14M5 7l-2.500 6h5zM19 7l-2.500 6h5z', gavel='M13 4l6 6M10 7l6 6M11.500 5.500l6 6-3.500 3.500-6-6zM10.500 11.500L4 18l2 2 6.500-6.500M13 21h8', family='M8 9a2.500 2.500 0 1 0 0-5 2.500 2.500 0 0 0 0 5zM16 9a2.500 2.500 0 1 0 0-5 2.500 2.500 0 0 0 0 5zM4 20v-5a4 4 0 0 1 8 0M20 20v-5a4 4 0 0 0-8 0M12 17.500a1.500 1.500 0 1 0 0-3 1.500 1.500 0 0 0 0 3zM9.500 21a2.500 2.500 0 0 1 5 0', car='M4 16v-4l2-5h12l2 5v4zM4 12h16M6 16v3M18 16v3M7.500 14h.01M16.500 14h.01', rupee='M7 4h10M7 8h10M9 4c7 0 7 8 0 8H7l8 8', land='M3 19l6-10 4 6 3-4 5 8zM17 7a2 2 0 1 0 0-4 2 2 0 0 0 0 4z', factory='M4 20V9l5 4V9l5 4V4h4v16zM8 17h.01M12 17h.01', globe='M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18', clock='M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2', mail='M3 6h18v13H3zM3 7l9 7 9-7', hand='M4 12l4-5 4 2 4-2 4 5M4 12l6 6 2-1 2 1 6-6M9 13l2 2', lock='M6 11h12v9H6zM8 11V8a4 4 0 0 1 8 0v3M12 14v3',
            heart='M12 20s-7.5-4.600-9-9.300C2 7.300 4.200 5 6.900 5 9 5 10.900 6.200 12 8c1.100-1.800 3-3 5.100-3C19.800 5 22 7.300 21 10.700 19.500 15.400 12 20 12 20z', share='M12 15V4M8 8l4-4 4 4M5 12v8h14v-8', link='M10 14a4 4 0 0 0 5.700 0l3-3a4 4 0 0 0-5.700-5.700l-1 1M14 10a4 4 0 0 0-5.700 0l-3 3a4 4 0 0 0 5.700 5.700l1-1', chat='M4 20l1.2-4.1A8 8 0 1 1 8.1 18.800zM9 8.300c-.4 3.600 3 7 6.700 6.700l.6-1.900-2-1-.9.9c-1.100-.5-1.900-1.300-2.400-2.400l.9-.9-1-2z', print='M7 9V4h10v5M7 17H4V9h16v8h-3M7 14h10v6H7z', menu='M4 7h16M4 12h16M4 17h16', close='M6 6l12 12M18 6L6 18', phone='M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a1 1 0 0 1-1 1A15 15 0 0 1 4 5a1 1 0 0 1 1-1z', pin='M12 21s7-6.2 7-11.5a7 7 0 0 0-14 0C5 14.8 12 21 12 21zM12 12a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z', out='M8 7h9v9M17 7L7 17', right='M5 12h14M13 6l6 6-6 6', left='M19 12H5M11 6l-6 6 6 6',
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


def cursor_css(B):
    """The mouse pointer of the public website: the nib in outline, filled over anything that can be pressed. Text boxes keep the usual text pointer."""
    c = B['colors']; d = c['dark']
    nib = lambda fill: 'url("data:image/svg+xml,' + quote(f'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><g transform="translate(2 2) rotate(-45)" fill="none" stroke="{d}" stroke-width="1.9" stroke-linejoin="round" stroke-linecap="round"><path d="M-4 28.5H4" stroke="{c["light"]}" stroke-width="4.6"/><path d="M0 0C2 6 7 10 6.500 16.500 6.200 19.500 4.500 22 4 24H-4C-4.500 22-6.200 19.500-6.500 16.500-7 10-2 6 0 0Z" stroke="{c["light"]}" stroke-width="4"/><path d="M0 0C2 6 7 10 6.500 16.500 6.200 19.500 4.500 22 4 24H-4C-4.500 22-6.200 19.500-6.500 16.500-7 10-2 6 0 0Z" fill="{fill}"/><path d="M-4 28.5H4" stroke-width="2.2"/><path d="M0 4V13" stroke-width="1.3"/><circle cy="15.2" r="2" stroke-width="1.4"/></g></svg>') + '") 2 2,'
    return '@media(hover:hover) and (pointer:fine){html{cursor:' + nib(c['light']) + 'auto}a,button:enabled,summary,select,.file,label:has([type=checkbox],[type=radio]),[type=checkbox],[type=radio]{cursor:' + nib(c['accent']) + 'pointer}}'


def framed(p, x=50, y=50):
    """Style for a picture that has been moved or enlarged inside its frame."""
    p = p or {}; x, y, z = p.get('x', x), p.get('y', p.get('pos', y)), p.get('zoom', 1)
    return f'object-position:{x:g}% {y:g}%' + (f';transform:scale({z:g});transform-origin:{x:g}% {y:g}%' if z != 1 else '')


weburl = lambda u: u if re.match(r'https?://[^\s"<>]+$', u or '') else ''
def wa(n):
    """A number as WhatsApp wants it: digits with the country code. Empty if it cannot be one."""
    d = re.sub(r'\D', '', n or '').lstrip('0'); d = '91' + d if len(d) == 10 else d; return d if 11 <= len(d) <= 15 else ''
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
    'react': ('## Liking and sharing articles\nWhen you mark an article as helpful or share it, we count it and show the total. Your device makes up a random number, so that it is counted once. We do not know your name or with whom you share.', '## लेख पसंद करना और साझा करना\nजब आप किसी लेख को उपयोगी बताते हैं या साझा करते हैं, तो हम उसे गिनते हैं और कुल संख्या दिखाते हैं। आपका डिवाइस एक यादृच्छिक संख्या बनाता है ताकि गिनती एक ही बार हो। हमें आपका नाम या आपने किसे भेजा, यह पता नहीं चलता।'),
    'map': ('## Map\nThe contact section shows a map from Google. When it loads, Google receives your internet address and may set its own cookies.', '## मानचित्र\nसंपर्क अनुभाग में Google का मानचित्र दिखता है। इसके खुलने पर Google को आपका इंटरनेट पता मिलता है और वह अपनी कुकी रख सकता है।'),
    'visits': ('## Counting visits\nWe count how many people visit, how they found the website and which pages they open. No cookies are used for this, and only daily totals are kept. The scrambled mark that tells two visitors apart is deleted the next day.', '## आगंतुकों की गिनती\nहम गिनते हैं कि कितने लोग आए, वेबसाइट कैसे मिली और कौन से पृष्ठ खोले गए। इसके लिए कुकी का उपयोग नहीं होता और केवल दैनिक योग रखे जाते हैं। दो आगंतुकों में अंतर करने वाला कूट-चिह्न अगले दिन हटा दिया जाता है।'),
    'news': ('## Emails about new articles\nIf you sign up, we keep your email address and language only to tell you about new articles. We write to you only after you confirm. Every email has a link to stop, which deletes your address.', '## नए लेखों के ईमेल\nयदि आप सूचना पाना चुनते हैं, तो हम आपका ईमेल पता और भाषा केवल नए लेखों की जानकारी देने के लिए रखते हैं। आपकी पुष्टि के बाद ही ईमेल भेजे जाते हैं। हर ईमेल में बंद करने का लिंक होता है, जिससे आपका पता हटा दिया जाता है।'),
    'google': ('## Google Calendar and Meet\nConfirmed meetings are added to the office calendar at Google with your name, the time and the reference number, and your phone number for telephone meetings. Video meetings use Google Meet.', '## Google कैलेंडर और Meet\nतय मुलाकातें आपके नाम, समय और संदर्भ संख्या के साथ कार्यालय के Google कैलेंडर में जोड़ी जाती हैं। टेलीफ़ोन मुलाकात के लिए आपका फ़ोन नंबर भी जोड़ा जाता है। वीडियो मुलाकात Google Meet पर होती है।'),
    'cases': ('## Case dates\nClients of the office can look up the next date of their own case with the case number and the mobile number the office has for it. We keep the mobile number with the case for this purpose.', '## मामले की तारीख\nकार्यालय के मुवक्किल मामला संख्या और कार्यालय में दर्ज अपने मोबाइल नंबर से अपने मामले की अगली तारीख देख सकते हैं। इसी काम के लिए मोबाइल नंबर मामले के साथ रखा जाता है।'),
    'wa': ('## Writing to us on WhatsApp\nIf you press a WhatsApp button, the chat opens in WhatsApp, which belongs to Meta and has its own terms. Nothing is sent until you send it. Please do not send confidential details there.', '## WhatsApp पर लिखना\nWhatsApp का बटन दबाने पर बातचीत WhatsApp में खुलती है, जो Meta का है और जिसकी अपनी शर्तें हैं। जब तक आप न भेजें, कुछ नहीं भेजा जाता। कृपया वहाँ गोपनीय जानकारी न भेजें।'),
    'chat': ('## WhatsApp alerts\nThe office is told about new requests and messages on WhatsApp. These alerts carry your name, contact number, preferred time and subject. Your description of the matter is not included.', '## WhatsApp सूचनाएँ\nनए अनुरोधों और संदेशों की सूचना कार्यालय को WhatsApp पर मिलती है। इसमें आपका नाम, संपर्क नंबर, पसंदीदा समय और विषय होता है। मामले का विवरण इसमें नहीं भेजा जाता।'),
}


SAMPLES = {q['text'][0] for q in json.load(open(os.path.join(store.ROOT, 'content', 'default.json'), encoding='utf8'))['testimonials']}
OWN = ('about', 'practice', 'statistics', 'approach', 'resources', 'articles', 'testimonials', 'consult', 'contact', 'help', 'questions') # the built-in sections; as pages: /about, and /page/… for the office's own

# the fixed words by place, for the panel: any of them can be replaced there
WORDS = [
    ('Menu and buttons', 'home about practice resources articles contact approach help questions request call more moremenu less menu close skip meet related prev next'),
    ('Top of the home page', 'skipwalk hintm hintd hintb nextw prevp nextp chapters'),
    ('Meeting form', 'step1 step2 step3 prefer have clink step how chamber video phone when prevm nextm ist go back details name mobile email language who either subject inperson note optional agree months privacy send closed nojs'),
    ('Contact and messages', 'address telephone emaill hours directions map short reach message noconf sendm wachat waabout'),
    ('Advocates, feedback and numbers', 'choose portrait soon career tapopen total newtab'),
    ('Articles and newsletter', 'moreart all artp minread category date time reviewer general wasit like sharea copyl shared1 sharedn keepr newst newsp newsb newsok updt updq updyes updon updstop updgone'),
    ('Help pages', 'happened urgent urgentp danger ouroff offhours papers papersp every matter nopapers noticks print towa allprob dofirst nexts talk others'),
    ('Checking a meeting or a case', 'mtitle mintro ref find ctitle cintro cno cfind cnote'),
    ('Foot of the page and other pages', 'smap forclients ownpages onhome morelinks policies privacyt terms disclaimer way later notfound notfoundt gohome'),
]
WORDS = [(n, k.split()) for n, k in WORDS]


def visible(D):
    """The content without the entries that are switched off."""
    on = lambda A: [x for x in A if x.get('show', True)]
    return {**D, **{k: on(D[k]) for k in ('advocates', 'practice', 'links', 'principles', 'figures')}, 'help': {**D['help'], 'questions': on(D['help']['questions'])}}


class Page:
    def __init__(s, D, L, cfg, draft=False, every=False, style=None):
        D = visible(D); s.X = {**store.EXTRAS, **(D.get('extras') or {})}
        s.D, s.L, s.cfg, s.draft = D, L, cfg, draft
        s.alone = ''; s.k = 1 if L == 'hi' else 0; s.root = '/hi' if s.k else ''; s.home = (s.root or '') + '/'
        s.style = style if style in ('indian', 'classical') else D['site'].get('style', 'indian')
        live, ok = cfg['site']['live'], cfg['compliance']
        def shown(x):
            if every: return True
            if not x.get('show'): return False
            if x['id'] in ('statistics', 'testimonials') and x['id'] not in ok: return False
            return not (live and x['id'] in ('practice', 'help', 'questions') and {'questions': 'help'}.get(x['id'], x['id']) not in ok)
        s.layout = [x['id'] for x in D['layout'] if shown(x)]
        # before the website is live, the untouched sample comments show how the section looks; a real comment never appears this way
        s.trial = not live and 'testimonials' not in s.layout and any(q['text'][0] in SAMPLES for q in D['testimonials'])
        if s.trial: s.layout = [x['id'] for x in D['layout'] if x['id'] == 'testimonials' or x['id'] in s.layout]
        s.apart = {x['id'] for x in D['layout'] if x.get('page') and x['show'] and x['id'] in s.layout} # shown on a page of its own, not on the home page
        s.qs = '?draft=1' if draft else ''; s.B = D['brand']; s.walkers = [a for a in D['advocates'] if a.get('walk', True)]

    def t(s, p): # the chosen language, or English while a translation is missing
        if isinstance(p, str): return escape(p)
        return escape((p[s.k] or p[0]) if p else '')
    def raw(s, p): return (p[s.k] or p[0]) if isinstance(p, list) else p
    def w(s, k): return (s.D.get('words') or {}).get(k, ('', ''))[s.k] or UI[k][s.k] # the office's own word, or the usual one
    def u(s, k, *a): return escape(s.w(k).format(*a))
    def img(s, k): # with an own logo, the pictures that would show the built-in one are replaced by views without it
        f = f'/img/{k}-{s.style}{"-plain" if s.B["logo"] and k in ("s5", "s6", "s7") else ""}'; return asset(f + ('.webp' if os.path.exists(PUB + f + '.webp') else '.jpg'))
    def pic(s, k, name, x, y, cls=''): # a section picture: the office's own or the built-in view, moved and enlarged as chosen
        p = s.D['pictures'].get(k) or {}; return f'<img{f' class="{cls}"' if cls else ''} src="{upload(p.get("src")) or s.img(name)}" alt="" loading="lazy" style="{framed(p, x, y)}">'
    def logo(s, w, light=False):
        src = upload((s.B['logoLight'] if light else None) or s.B['logo']); return f'<img class="logo" src="{src}" alt="">' if src else mono(w)
    def names(s): return (' एवं ' if s.k else ' and ').join(filter(None, [', '.join(s.t(a['name']) for a in s.walkers[:-1]), s.t(s.walkers[-1]['name'])] if s.walkers else []))
    def has(s, i): return i in s.layout
    def spot(s, i): return ('/' if i in OWN else '/page/') + i
    def at(s, i): return s.path(s.spot(i)) if i in s.apart else s.home + '#' + i # where a section is found
    def called(s, i): # what a section is called in the menu and the sitemap
        own = next((c['title'] for c in s.D['custom'] if c['id'] == i), None)
        return s.t(own) if own else s.u(i) if i in UI else s.t((s.D['headings'].get(i) or {}).get('title')) or i
    def chat(s, about=''): # opens WhatsApp with the first words ready
        W = s.D['contact']['whatsapp']; n = wa(W['number']) if W['on'] else ''; import urllib.parse as up
        return f'https://wa.me/{n}?text=' + up.quote(s.raw(W['text']) + (' ' + s.w('waabout').format(about) if about else '')) if n else ''
    def href(s, v):
        v = address(v); return escape(s.at(v[1:]) if v[:1] == '#' and v[1:] in s.apart else s.home + v if v[:1] == '#' else s.path(v) if v[:1] == '/' and not re.match(r'/hi(/|$)', v) else v)
    def nav(s):
        """The top menu: [(words, where, None)], and for a drop-down list [(words, '', [(words, where)])]. Sections that visitors do not see are left out, also in the preview that shows everything, and so is a list with nothing in it."""
        off = {x['id'] for x in s.D['layout'] if not x['show'] or x['id'] not in s.layout} - ({'testimonials'} if s.trial else set()); I = [x for x in s.D['menu']['items'] if x['show']]
        def link(x):
            i = x['auto'] or (x['url'][1:] if x['url'][:1] == '#' else '')
            if i in off or not (x['auto'] or address(x['url'])): return []
            return [(s.t(x['name']).strip() or (s.called(i) if x['auto'] else escape(x['url'])), s.at('top' if i == 'home' else i) if x['auto'] else s.href(x['url']))]
        out = []
        for x in I:
            if x.get('list'):
                kids = [k for y in I if y.get('into') == x['list'] for k in link(y)]
                if kids: out.append((s.t(x['name']).strip() or s.u('moremenu'), '', kids))
            elif x.get('into') not in {y['list'] for y in I if y.get('list')}: out += [(n, h, None) for n, h in link(x)] # a hidden list gives its links back
        return out
    def path(s, p): return s.root + p + s.qs

    def shell(s, title, body, path='/', kind='page', desc=None, extra='', noindex=False, ld=None, image=None, about='', way=()):
        if way: # the way here, seen by visitors and told to search engines from one list
            body = re.sub(r'<(?:div|article) class="wrap read"[^>]*>', lambda m: m[0] + s.crumbs(way), body, count=1); ld = [s.trail(*way), *(ld or [])]
        D, u = s.D, s.u; site = s.cfg['site']; base = site['address'].rstrip('/')
        links = ''.join(f'<details class="drop" name="@"><summary>{n}</summary><div>' + ''.join(f'<a href="{y}">{x}</a>' for x, y in kids) + '</div></details>' if kids else f'<a href="{h}">{n}</a>' for n, h, kids in s.nav())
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
        ask = f'<a class="btn gold small" href="{s.at("consult")}">{s.t(D["menu"]["ask"]["name"]) or u("request")}</a>' if s.has('consult') else ''; top = ask if D['menu']['ask']['show'] else ''
        chat = f'<a class="btn line wabtn" href="{s.chat(about)}" target="_blank" rel="noopener" aria-label="{u("wachat")}" title="{u("wachat")}">{ico("chat", 26)}<span>WhatsApp</span></a>' if s.chat() else ''
        quick = f'<div class="quick" hidden>' + (f'<a class="btn line" href="tel:{escape(re.sub(r"[^0-9+]", "", tel))}">{ico("phone", 20)}{u("call")}</a>' if tel else '') + chat + ask.replace(' small', '') + '</div>' if s.X['quick'] and (ask or chat) and kind in ('home', 'article', 'page') and path != '/meeting' else ''
        return f'''<!doctype html>
<html lang="{'hi' if s.k else 'en'}"{' class="over"' if kind == 'home' else ''}{f' data-off="{" ".join(off)}"' if (off := [k for k in ('walk', 'ink', 'dots') if not s.X[k]]) else ''}>
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{head}
<meta name="theme-color" content="{s.B["colors"]["dark"]}">{icons(s.B)}
<link rel="stylesheet" href="{asset('/fonts/fonts.css')}"><link rel="stylesheet" href="{asset('/css/site.css')}"><style>{theme_css(s.B)}{cursor_css(s.B) if s.X['cursor'] else ''}</style>{extra}</head>
<body><a class="skip" href="#main">{u('skip')}</a>
<header class="bar" id="top"><a class="brand" href="{s.home}">{s.logo(44)}<span{'' if s.B['name'] or not s.B['logo'] else ' class="vh"'}>{s.t(D['site']['name'])}</span></a>
<nav class="links" aria-label="{u('main')}">{links.replace('name="@"', 'name="top"')}</nav>
<div class="tools"><a class="lang" lang="{'en' if s.k else 'hi'}" href="{other}{s.qs}">{u('other')}</a>{top}<button class="burger" aria-expanded="false" aria-controls="menu" aria-label="{u('menu')}" data-close="{u('close')}">{ico('menu', 28)}</button></div></header>
<div class="menu" id="menu" hidden><nav aria-label="{u('main')}">{links.replace('name="@"', 'name="side"')}</nav><div class="menufoot">{top.replace(' small', '')}<div>{f'<a class="btn line" href="tel:{escape(re.sub(r"[^0-9+]", "", tel))}">{ico("phone", 20)}{u("call")}</a>' if tel else ''}<a class="btn line lang" lang="{'en' if s.k else 'hi'}" href="{other}{s.qs}">{u('other')}</a></div></div></div>
{strip}{body}{s.footer(kind)}{quick}
<script src="{asset('/js/site.js')}" defer></script></body></html>'''

    def join(s):
        u = s.u
        return f'''<form class="news" novalidate><div><h2>{u('newst')}</h2><p>{u('newsp')}</p></div><div class="nfield"><label class="vh" for="news-email">{u('email')}</label><input id="news-email" name="email" type="email" autocomplete="email" maxlength="120" placeholder="{u('email')}" aria-describedby="news-err"><label class="trap" aria-hidden="true">Website<input name="website" tabindex="-1" autocomplete="off"></label><button class="btn gold">{u('newsb')}</button><span class="err" id="news-err" role="alert" hidden></span><p class="done" role="status" hidden></p><small>{u('newsok')} <a href="{s.path('/privacy')}">{u('privacy')}</a>.</small></div></form>''' if s.cfg['news']['on'] else ''

    def footer(s, kind=''):
        D, u, t = s.D, s.u, s.t; F, C = D['footer'], D['contact']; cols = []
        href = s.href
        for x in F['cols']:
            if not x['show']: continue
            if x['auto'] == 'pages': L = [(u(k), s.at(k)) for k in s.layout if k in ('about', 'help', 'practice', 'approach', 'resources', 'articles', 'contact')]
            elif x['auto'] == 'links': L = [(t(l['name']), escape(weburl(l['url']))) for l in D['links'][:x['count']] if weburl(l['url'])]
            elif x['auto'] == 'policies': L = [(u('privacyt'), s.path('/privacy')), (u('terms'), s.path('/terms')), (u('disclaimer'), s.path('/disclaimer'))] + ([(u('ctitle'), s.path('/case'))] if s.cfg['cases'] else [])
            elif x['auto'] == 'contact': L = [(t(C['address']), '')] + [(escape(p), href(p)) for p in C['phones'][:2]] + [(escape(C['email']), href(C['email'])), (t(C['hours']), '')]
            else: L = []
            L = [(n, h) for n, h in L + [(t(l['name']) or escape(l['url']), href(l['url'])) for l in x['links']] if n.strip()]
            if L: cols.append(f'<div><h2>{t(x["title"])}</h2>' + ''.join(f'<a href="{h}">{n}</a>' if h else f'<p>{n}</p>' for n, h in L) + '</div>')
        text = lambda v: f'<p>{v}</p>' if v.strip() else ''
        return f'''<footer id="foot"><div class="wrap">{'' if kind == 'updates' else s.join()}<div class="fgrid{' many' if len(cols) > 3 else ''}" style="--c:{max(1, len(cols))}"><div class="fbrand">{s.logo(58)}<p class="serif">{t(D['site']['name'])}</p><p>{t(D['site']['tagline'])}</p>{text(t(F['text']))}</div>{''.join(cols)}</div>
{text(t(D['notices']['disclaimer']))}<p>© {store.today().year} {t(D['site']['name'])}. {' '.join(filter(None, (t(F['rights']).strip(), t(D['notices']['conduct']))))}</p>{f'<p><a href="{s.path("/sitemap")}">{u("smap")}</a></p>' if s.X['smap'] else ''}</div></footer>'''

    # ---------- sections ----------
    def head(s, i, cls=''):
        h = s.D['headings'].get(i, {'title': ['', ''], 'text': ['', '']}); x = s.t(h.get('text'))
        return f'<div class="sechead {cls}"><h2 id="h-{i}">{s.t(h["title"])}</h2>{f"<p>{x}</p>" if x else ""}</div>'

    def about(s):
        D, t = s.D, s.t; many = len(D['advocates']) > 1; out = []
        tabs = f'<div class="tabs" role="tablist" aria-label="{s.u("choose")}">' + ''.join(f'<button role="tab" id="tab-{a["id"]}" data-t="{t(a["name"])}" aria-controls="{a["id"]}" aria-selected="{"true" if i == 0 else "false"}">{t(a["name"])}</button>' for i, a in enumerate(D['advocates'])) + '</div>' if many else ''
        for a in D['advocates']:
            p = a.get('portrait') or {}; src = upload(p.get('src'))
            pic = f'<img src="{src}" alt="{s.u("portrait", s.raw(a["name"]))}" loading="lazy" style="{framed(p, 50, 30)}">' if src else f'<div class="noimg">{s.logo(90, True)}<span>{s.u("soon")}</span></div>'
            facts = ''.join(f'<div><dt>{t(d["label"])}</dt><dd>{t(a["facts"][d["id"]])}</dd></div>' for d in D['details'] if s.raw(a['facts'].get(d['id']) or ''))
            line = ''.join(f'<li><p class="year">{t(x["year"])}</p><p class="b">{t(x["title"])}</p><p>{t(x["place"])}</p></li>' for x in a['timeline'])
            out.append(f'''<article class="person" id="{a['id']}"{f' role="tabpanel" aria-labelledby="tab-{a["id"]}"' if many else ''}><div class="pgrid"><div class="arch reveal" style="--s:{p.get('size', 100) / 100:g}"><div>{pic}</div></div><div class="ptext reveal"><h3>{t(a['name'])}</h3><p class="b">{t(a['designation'])}</p><p class="mute bio" data-more="{s.u('more')}" data-less="{s.u('less')}">{t(a['bio'])}</p><dl class="facts">{facts}</dl></div></div>{f'<ol class="timeline reveal" style="--n:{min(len(a["timeline"]), 6)}" aria-label="{s.u("career")}">{line}</ol>' if line else ''}</article>''')
        return f'<section class="ivory fit" id="about" aria-labelledby="h-about"><div class="wrap"><div class="topline">{s.head("about")}{tabs}</div>{"".join(out)}</div></section>'

    def practice(s):
        t = s.t
        rows = ''.join(f'<details name="practice"{" open" if i == 0 else ""}><summary>{ico(p["icon"], 30)}<h3>{t(p["name"])}</h3><i class="plus"></i></summary><div class="inner"><p>{t(p["text"])}</p><ul class="chips">{"".join(f"<li>{t(m)}</li>" for m in p["matters"])}</ul>{f"""<a class="more" href="{s.near("resources")}">{s.u("related")} {ico("right", 18)}</a>""" if s.has("resources") else ""}</div></details>' for i, p in enumerate(s.D['practice']))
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
        months = s.w('months').format(s.cfg['site']['retention'])
        N = [p['name'][0] for p in D['practice']]; pre = escape(json.dumps({p['id']: N.index(p['subject']) + 1 for p in D['help']['problems'] if p['subject'] in N} if len(subj) > 1 else {}))
        form = f'''<form id="ask" data-about="{pre}" novalidate><div class="step" data-step="1"><p class="count">{u('step', 1)}</p><fieldset><legend>{u('how')}</legend><div class="picks">{modes}</div></fieldset>
<fieldset><legend>{u('when')}</legend><div class="cal"><div><div class="calhead"><strong id="month" aria-live="polite"></strong><span><button type="button" id="pm" aria-label="{u('prevm')}">{ico('left', 20)}</button><button type="button" id="nm" aria-label="{u('nextm')}">{ico('right', 20)}</button></span></div><div class="grid7" id="days"></div></div><div class="times"><strong id="dayname" aria-live="polite"></strong><div id="times"></div><small>{u('ist')}</small></div></div><span class="err" id="e-slot" hidden></span></fieldset><button type="button" class="btn navy" id="tostep2">{u('go')} {ico('right', 18)}</button></div>
<div class="step" data-step="2" hidden><p class="count">{u('step', 2)}</p><p class="chosen"><strong id="chosen"></strong><button type="button" class="textbtn" id="tostep1">{ico('left', 18)}{u('back')}</button></p><fieldset><legend>{u('details')}</legend><div class="two">{f('name', u('name'), 'text', 'name', 80)}{f('phone', u('mobile'), 'tel', 'tel', 30)}{f('email', u('email'), 'email', 'email', 120)}<label>{u('language')}<select name="lang">{''.join(f'<option value="{a}">{x}</option>' for a, x in langs)}</select></label>{who}<label>{u('subject')}<select name="subject">{''.join(f'<option>{x}</option>' for x in subj)}</select></label></div>
<div class="pair"><label>{u('note')} ({u('optional')})<textarea name="note" rows="2" maxlength="1000"></textarea></label><label class="trap" aria-hidden="true">Website<input name="website" tabindex="-1" autocomplete="off"></label><p class="notice">{t(D['notices']['form'])}</p></div></fieldset>
<label class="agree"><input type="checkbox" name="ok" aria-describedby="e-ok"><span>{u('agree', months)} <a href="{s.path('/privacy')}">{u('privacy')}</a>.</span></label><span class="err" id="e-ok" hidden></span><span class="err" id="e-form" role="alert" hidden></span>
<button class="btn navy wide">{u('send')}</button></div></form><noscript><p>{u('nojs')}</p></noscript><div id="sent" tabindex="-1" hidden></div>''' if b['on'] and b['modes'] else f'<p class="notice">{u("closed")}</p>'
        return f'''<section class="consult fit" id="consult" aria-labelledby="h-consult"><div class="side"><div class="shot">{s.pic('consult', 's5', 38, 60)}</div><div><h2 id="h-consult">{t(D['headings']['consult']['title'])}</h2><ol><li>{u('step1')}</li><li>{u('step2')}</li><li>{u('step3')}</li></ol>{tel}<p><a href="{s.path('/meeting')}">{u('have')}</a></p>{f'<p><a href="{s.path("/case")}">{u("clink")}</a></p>' if s.cfg['cases'] else ''}</div></div><div class="formside">{form}</div></section>'''

    def contact(s):
        D, t, u = s.D, s.t, s.u; C = D['contact']; import urllib.parse as up; q = up.quote_plus(C.get('map') or s.raw(C['address']))
        rows = [(u('address'), t(C['address'])), (u('telephone'), '<br>'.join(f'<a href="tel:{escape(re.sub(r"[^0-9+]", "", p))}">{escape(p)}</a>' for p in C['phones'])), ('WhatsApp', f'<a href="{s.chat()}" target="_blank" rel="noopener">{escape(C["whatsapp"]["number"])}</a>' if s.chat() else ''), (u('emaill'), f'<a href="mailto:{escape(C["email"])}">{escape(C["email"])}</a>' if C['email'] else ''), (u('hours'), t(C['hours']))]
        return f"""<section class="navy contact fit backed{'' if s.X['map'] and s.X['message'] else ' few'}" id="contact" aria-labelledby="h-contact"><div class="backdrop">{s.pic('contact', 's6', 50, 24)}</div><div class="wrap cgrid"><div><h2 id="h-contact">{t(D['headings']['contact']['title'])}</h2><p class="b">{s.names()}</p><dl class="rows">{''.join(f'<div><dt>{a}</dt><dd>{b}</dd></div>' for a, b in rows if b)}</dl><div class="btns">{f'<a class="btn gold" href="{s.near("consult")}">{u("request")}</a>' if s.has('consult') else ''}<a class="btn line" href="https://www.google.com/maps/dir/?api=1&amp;destination={q}" target="_blank" rel="noopener">{u('directions')}</a></div></div>
{'' if not s.X['map'] else f'<div class="map"><iframe src="https://www.google.com/maps?q={q}&amp;hl={s.L}&amp;output=embed" title="{u('map')}" loading="lazy" referrerpolicy="no-referrer-when-downgrade"></iframe></div>'}
{'' if not s.X['message'] else f'''<form class="card" id="msg" novalidate><h3>{u('short')}</h3><label>{u('name')}<input name="name" autocomplete="name" maxlength="80" aria-describedby="m-name"><span class="err" id="m-name" hidden></span></label><label>{u('reach')}<input name="reach" maxlength="120" aria-describedby="m-reach"><span class="err" id="m-reach" hidden></span></label><label>{u('message')}<textarea name="body" rows="3" maxlength="2000" aria-describedby="m-body"></textarea><span class="err" id="m-body" hidden></span></label><label class="trap" aria-hidden="true">Website<input name="website" tabindex="-1" autocomplete="off"></label><p>{u('noconf')}</p><button class="btn gold wide">{u('sendm')}</button><p class="done" role="status" hidden></p></form>'''}</div></section>"""

    # ---------- help: what has happened, urgent numbers, papers, questions ----------
    def problems(s): return [p for p in s.D['help']['problems'] if p['show']]
    def help_paths(s): return ['/help', '/urgent', '/papers'] + ['/help/' + p['id'] for p in s.problems()] if s.has('help') else []
    def numbers(s, full=False): return ''.join(f'<li><a href="tel:{escape(re.sub(r"[^0-9+]", "", n["number"]))}"><b class="serif">{escape(n["number"])}</b><span><strong>{s.t(n["name"])}</strong>{f"<span>{s.t(n["text"])}</span>" if full else ""}</span></a></li>' for n in s.D['help']['numbers'] if n['number'])
    def plist(s, full=False): return ''.join(f'<li><a href="{s.path("/help/" + p["id"])}">{ico(p["icon"], 26)}<span><b class="serif">{s.t(p["title"])}</b>{f"<span>{s.t(p["lead"])}</span>" if full else ""}</span>{ico("right", 18)}</a></li>' for p in s.problems())

    def help(s):
        u = s.u; nums = f'<aside class="urgent"><h3>{u("urgent")}</h3><ul>{s.numbers()}</ul><a class="more" href="{s.path("/urgent")}">{u("more")} {ico("right", 18)}</a></aside>' if s.D['help']['numbers'] else ''
        return f'<section class="white fit" id="help" aria-labelledby="h-help"><div class="wrap">{s.head("help", "two")}<div class="helpgrid"><div><ul class="plist">{s.plist()}</ul><p class="also"><a class="more" href="{s.path("/papers")}">{u("papers")} {ico("right", 18)}</a></p></div>{nums}</div></div></section>'

    def questions(s):
        t = s.t; Q = s.D['help']['questions']
        if not Q: return ''
        return f'<section class="tint fit" id="questions" aria-labelledby="h-questions"><div class="wrap faqgrid">{s.head("questions")}<div class="faq">' + ''.join(f'<details name="faq"{" open" if i == 0 else ""}><summary>{t(x["q"])}</summary><div class="prose"><p class="again serif" aria-hidden="true">{t(x["q"])}</p>{md(s.raw(x["a"]))}</div></details>' for i, x in enumerate(Q)) + '</div></div></section>'

    def act(s, p=None): # the ways to reach the office at the end of a help page
        u = s.u; tel = (s.D['contact']['phones'] or [''])[0]; to = (s.root + s.spot('consult') if 'consult' in s.apart else s.home) + ('?' + '&amp;'.join(x for x in ('draft=1' if s.draft else '', f'about={p["id"]}' if p else '') if x)).rstrip('?') + ('' if 'consult' in s.apart else '#consult'); about = s.raw(p['title']) if p else ''
        return f'<section class="act noprint"><h2>{u("talk")}</h2><div class="btns">' + (f'<a class="btn navy" href="{to}">{u("request")}</a>' if s.has('consult') else '') + (f'<a class="btn ink" href="{s.chat(about)}" target="_blank" rel="noopener">{ico("chat", 20)}{u("wachat")}</a>' if s.chat() else '') + (f'<a class="btn ink" href="tel:{escape(re.sub(r"[^0-9+]", "", tel))}">{ico("phone", 20)}{escape(tel)}</a>' if tel else '') + '</div></section>'

    def ticks(s, A): return '<ul class="ticks">' + ''.join(f'<li><label><input type="checkbox"><span>{s.t(x)}</span></label></li>' for x in A) + '</ul>'
    def tools(s): return f'<div class="btns needjs noprint"><button type="button" class="btn navy" data-print>{ico("print", 20)}{s.u("print")}</button><button type="button" class="btn ink" data-towa>{ico("chat", 20)}{s.u("towa")}</button></div><p class="mute small noprint">{s.u("noticks")}</p>'

    def hub(s): return s.raw(s.D['headings']['help']['title']) or s.w('happened'), '/help'
    def help_list(s):
        u, t = s.u, s.t; H = s.D['headings']['help']
        return s.shell(f'{t(H["title"])} | {t(s.D["site"]["name"])}', f'''<main id="main" class="ivory"><div class="wrap read"><h1>{t(H['title'])}</h1><p class="lead">{t(H['text'])}</p><ul class="plist full">{s.plist(True)}</ul><p class="btns"><a class="btn ink" href="{s.path('/urgent')}">{u('urgent')}</a><a class="btn ink" href="{s.path('/papers')}">{u('papers')}</a></p>{s.act()}<p class="general">{u('general')}</p></div></main>''', '/help', desc=s.raw(H['text']), way=[s.hub()])

    def problem(s, pid):
        p = next((x for x in s.D['help']['problems'] if x['id'] == pid and (x['show'] or s.draft)), None)
        if not p: return None
        t, u = s.t, s.u; line = lambda x: re.sub(r'^<p>|</p>$', '', md(s.raw(x))); rest = [x for x in s.problems() if x['id'] != pid]
        body = f'''<main id="main" class="ivory"><article class="wrap read"><h1>{t(p['title'])}</h1><p class="lead">{t(p['lead'])}</p><div class="probgrid"><div><section><h2>{u('dofirst')}</h2><ol class="first">{''.join(f'<li><span>{line(x)}</span></li>' for x in p['first'])}</ol></section><section><h2>{u('nexts')}</h2><div class="prose">{md(s.raw(p['next']))}</div></section></div>
<aside class="papers" data-title="{t(p['title'])}"><h2>{u('papers')}</h2>{s.ticks(p['papers'])}<p class="small">{u('nopapers')}</p>{s.tools()}</aside></div>{s.act(p)}<p class="general">{u('general')}</p>{f'<nav class="others noprint" aria-label="{u("others")}"><h2>{u("others")}</h2><ul>' + ''.join(f'<li><a href="{s.path("/help/" + x["id"])}">{t(x["title"])}</a></li>' for x in rest) + '</ul></nav>' if rest else ''}</article></main>'''
        return s.shell(f'{t(p["title"])} | {t(s.D["site"]["name"])}', body, '/help/' + pid, desc=s.raw(p['lead']), way=[s.hub(), (s.raw(p['title']), '/help/' + pid)], about=s.raw(p['title']))

    def urgent(s):
        u, t = s.u, s.t; C = s.D['contact']; tel = ''.join(f'<a class="big-link" href="tel:{escape(re.sub(r"[^0-9+]", "", p))}">{escape(p)}</a>' for p in C['phones'])
        return s.shell(f'{u("urgent")} | {t(s.D["site"]["name"])}', f'''<main id="main" class="ivory"><div class="wrap read"><h1>{u('urgent')}</h1><p class="lead">{u('urgentp')} <strong>{u('danger')}</strong></p><ul class="numbers">{s.numbers(True)}</ul><section class="ouroffice"><h2>{u('ouroff')}</h2><p>{tel}</p><p>{t(C['hours'])}</p><p class="mute">{u('offhours')}</p></section>{f'<nav class="others" aria-label="{u("happened")}"><h2>{u("happened")}</h2><ul>' + ''.join(f'<li><a href="{s.path("/help/" + x["id"])}">{t(x["title"])}</a></li>' for x in s.problems()) + '</ul></nav>' if s.problems() else ''}</div></main>''', '/urgent', desc=UI['urgentp'][s.k], way=[s.hub(), (UI['urgent'][s.k], '/urgent')])

    def papers(s):
        u, t = s.u, s.t; P = [p for p in s.problems() if p['papers']]
        return s.shell(f'{u("papers")} | {t(s.D["site"]["name"])}', f'''<main id="main" class="ivory"><div class="wrap read"><h1>{u('papers')}</h1><p class="lead noprint">{u('papersp')}</p><label class="matter needjs noprint">{u('matter')}<select id="matter">{''.join(f'<option value="{p["id"]}">{t(p["title"])}</option>' for p in P)}</select></label><div class="papers sheet2" data-title="{u('papers')}">{''.join(f'<section data-matter="{p["id"]}"><h2>{t(p["title"])}</h2>{s.ticks(p["papers"])}</section>' for p in P)}<section><h2>{u('every')}</h2>{s.ticks(s.D['help']['always'])}</section><p>{u('nopapers')}</p>{s.tools()}</div>{s.act()}</div></main>''', '/papers', desc=UI['papersp'][s.k], way=[s.hub(), (UI['papers'][s.k], '/papers')])

    def custom(s, c):
        t = s.t; p = c.get('image') or {}; p = {'src': p} if isinstance(p, str) else p; im = upload(p.get('src')); T = c.get('table')
        return f'<section class="white fit" id="{c["id"]}" aria-labelledby="h-{c["id"]}"><div class="wrap"><div class="sechead"><h2 id="h-{c["id"]}">{t(c["title"])}</h2></div><div class="{"split75" if im else ""}"><div class="prose">{md(s.raw(c["text"]))}</div>{f"""<div class="mask own" style="--s:{p.get("size", 100) / 100:g}"><img src="{im}" alt="" loading="lazy" style="{framed(p)}"></div>""" if im else ""}</div>{s.table(T) if T and T["rows"] else ""}</div></section>'

    def draw(s, i):
        own = next((c for c in s.D['custom'] if c['id'] == i), None); return s.custom(own) if own else getattr(s, i)() if i in OWN else ''
    def near(s, i): return s.at(i) if i in s.apart or s.alone and s.alone != i else '#' + i # the same, from inside a section

    # ---------- pages ----------
    def section(s, i):
        """One section on a page of its own."""
        s.alone = i; h = next((c['title'] for c in s.D['custom'] if c['id'] == i), None) or s.D['headings'][i]['title']; x = s.D['headings'].get(i, {}).get('text')
        body = re.sub(r'<h2 (id="h-[^"]*")>(.*?)</h2>', r'<h1 \1>\2</h1>', s.draw(i) or f'<section class="ivory fit" id="{i}"><div class="wrap"><h2 id="h-{i}">{s.t(h)}</h2><p>{s.u("later")}</p></div></section>', count=1, flags=re.S)
        return s.shell(f'{s.t(h) or s.called(i)} | {s.t(s.D["site"]["name"])}', f'<main id="main" class="ivory alone"><div class="wrap read" id="way"></div>{body}</main>', s.spot(i), desc=s.raw(x) if x else None, way=[(s.raw(s.crumb(i)), s.spot(i))], ld=[s.faq()] if i == 'questions' and s.D['help']['questions'] else None)
    def crumb(s, i): return next((c['title'] for c in s.D['custom'] if c['id'] == i), None) or (s.w(i) if i in UI else s.D['headings'][i]['title'])
    def faq(s): return {'@type': 'FAQPage', '@id': s.web('/questions' if 'questions' in s.apart else '/') + '#questions', 'mainEntity': [{'@type': 'Question', 'name': s.raw(x['q']), 'acceptedAnswer': {'@type': 'Answer', 'text': s.raw(x['a'])}} for x in s.D['help']['questions']]}
    def homepage(s):
        D, t, u = s.D, s.t, s.u; names = s.names(); C = D['contact']; P = palette(s.B)
        secs = ''.join(s.draw(i) for i in s.layout if i not in s.apart)
        pr = s.has('practice')
        scene = dict(theme={k: P[k] for k in ('navy', 'mid', 'gold', 'lit', 'deepgold', 'books')}, logo=upload(s.B['logo']), logoLight=upload(s.B['logoLight'] or s.B['logo']), sans=s.B['heading'] == 'sans', L=s.k, style=s.style, sample=not s.cfg['site']['live'], name=D['site']['name'], practiceOn=pr, details=D['details'], practice=[dict(name=p['name'], text=p['text'], matters=p['matters']) for p in D['practice']] if pr else [],
                     advocates=[dict(name=a['name'], designation=a['designation'], short=a['short'], facts=a['facts'], timeline=a['timeline'], portrait=(lambda p: dict(src=upload(p['src']), x=p.get('x', 50), y=p.get('y', p.get('pos', 30)), zoom=p.get('zoom', 1)) if p and upload(p.get('src')) else None)(a.get('portrait'))) for a in s.walkers],
                     files=[asset('/js/scene/' + f) for f in ('three.min.js', 'pages.js', 'books.js', 'indian.js', 'scene.js')])
        ask = f'<a class="btn gold" href="{s.near("consult")}">{u("request")}</a>' if s.has('consult') else ''
        tel = ' &nbsp; '.join(f'<a href="tel:{escape(re.sub(r"[^0-9+]", "", p))}">{escape(p)}</a>' for p in C['phones'])
        modes = ''.join(f'<li>{u(m)}</li>' for m in s.cfg['booking']['modes'])
        top = D['pictures'].get('home') or {}; own = f'<img class="top" src="{upload(top["src"])}" alt="" style="{framed(top, 50, 50)}">' if not s.X['walk'] and upload(top.get('src')) else '' # an own picture, when the walk is off
        hero = f'''<div id="track"><div id="stage" style="--poster:url({s.img('hero')});--posterm:url({s.img('m1')})">{own}<canvas id="view" aria-hidden="true"></canvas><div class="edge"></div><div class="shade"></div>
<div class="scene on" data-scene="hero"><h1{'' if s.draft else ' data-ink'}>{t(D['site']['headline'])}</h1><i class="rule"></i>{f'<p class="who">{names}</p>' if names else ''}<p>{t(D['site']['place'])}</p><p class="intro">{t(D['site']['intro'])}</p><div class="btns">{ask}{f'<a class="btn line" href="{s.near("about")}">{u("meet")}</a>' if s.has('about') else ''}</div></div>
{f'<div class="scene" data-scene="consult"><h2>{t(D["headings"]["consult"]["title"])}</h2><p>{u("step3")}</p><ul class="modes">{modes}</ul><div class="btns">{ask}</div></div>' if s.has('consult') else ''}
<div class="scene" data-scene="office"><h2>{t(D['site']['name'])}</h2><p>{t(C['address'])}<br>{tel}<br>{t(C['hours'])}</p></div>
<div class="hint" aria-hidden="true"><i class="finger"></i><i class="wheel"></i><b class="ht">{u('hintm')}</b><b class="hw">{u('hintd')}</b><span>{u('hintb')}</span></div>
<div class="steer"><a class="skipwalk" href="#main">{u('skipwalk')}</a><button class="turn" id="prev" aria-label="{u('prevp')}">{ico('left', 22)}</button><button class="turn" id="next" aria-label="{u('nextp')}"><span>{u('nextw')}</span>{ico('right', 22)}</button></div><nav class="chapters" aria-label="{u('chapters')}"></nav></div></div>'''
        data = json.dumps(scene, ensure_ascii=False).replace('<', '\\u003c')
        extra = f'<link rel="preload" as="image" href="{s.img("hero")}" media="(min-width:701px)"><link rel="preload" as="image" href="{s.img("m1")}" media="(max-width:700px)">'
        body = f'{hero}<main id="main">{secs}</main><script type="application/json" id="scene-data">{data}</script><script src="{asset("/js/ink.js")}" defer></script><script src="{asset("/js/hero.js")}" defer></script>'
        return s.shell(t(D['site'].get('title')) or f'{t(D["site"]["name"])}, {t(D["site"]["tagline"])}', body, '/', 'home', extra=extra, ld=[s.office(), {'@type': 'WebSite', '@id': s.web('/') + '#site', 'url': s.web('/'), 'name': s.raw(D['site']['name']), 'inLanguage': ['en-IN', 'hi-IN'], 'publisher': {'@id': s.web('/', True) + '#office'}}] + ([s.faq()] if s.has('questions') and 'questions' not in s.apart and D['help']['questions'] else []))

    # ---------- facts for search engines (schema.org). Only what the page itself says ----------
    def web(s, p='/', main=False): return s.cfg['site']['address'].rstrip('/') + ('' if main else s.root) + p

    def office(s):
        D, C, raw, top = s.D, s.D['contact'], s.raw, s.web('/', True); base = s.cfg['site']['address'].rstrip('/')
        o = {'@type': 'LegalService', '@id': top + '#office', 'name': raw(D['site']['name']), 'url': top, 'description': raw(D['site']['description']), 'image': base + (upload(s.B['share']) or '/img/share.png'), 'logo': base + (upload(s.B['logoLight'] or s.B['logo']) or '/img/apple-touch-icon.png'), 'address': raw(C['address']), 'telephone': C['phones'], 'email': C['email'], 'sameAs': s.cfg['search']['profiles'], 'knowsLanguage': ['en', 'hi'],
             'employee': [{k: v for k, v in {'@type': 'Person', '@id': f'{top}#{a["id"]}', 'name': raw(a['name']), 'jobTitle': raw(a['designation']), 'image': base + a['portrait']['src'] if a.get('portrait') and upload(a['portrait'].get('src')) else '', 'worksFor': {'@id': top + '#office'}}.items() if v} for a in D['advocates']]}
        if s.has('practice'): o['knowsAbout'] = [raw(p['name']) for p in D['practice']]
        return {k: v for k, v in o.items() if v}

    def crumbs(s, P):
        last = len(P) - 1; return f'<nav class="crumbs noprint" aria-label="{s.u("way")}"><ol><li><a href="{s.home}">{s.u("home")}</a></li>' + ''.join(f'<li><a href="{s.path(p)}">{escape(n)}</a></li>' if i < last else f'<li aria-current="page">{escape(n)}</li>' for i, (n, p) in enumerate(P)) + '</ol></nav>'
    def trail(s, *P): return {'@type': 'BreadcrumbList', 'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': s.web(p)} for i, (n, p) in enumerate([(s.w('home'), '/'), *P])]}

    def article_list(s, n=1):
        t, u = s.t, s.u; A = s.list_articles(); last = max(1, -(-len(A) // 12))
        if not 1 <= n <= last: return None
        A = A[12 * n - 12:12 * n]; at = lambda i: s.root + '/articles' + ('?' + '&amp;'.join(x for x in ('draft=1' if s.draft else '', f'page={i}' if i > 1 else '') if x)).rstrip('?')
        turn = f'<nav class="pager" aria-label="{u("articles")}">' + (f'<a class="btn ink" rel="prev" href="{at(n - 1)}">{ico("left", 18)}{u("prev")}</a>' if n > 1 else '') + f'<span>{n} / {last}</span>' + (f'<a class="btn ink" rel="next" href="{at(n + 1)}">{u("next")}{ico("right", 18)}</a>' if n < last else '') + '</nav>' if last > 1 else ''; link = lambda a: s.path('/articles/' + a['id'])
        body = f'''<main id="main" class="ivory"><div class="wrap read"><h1>{u('articles')}</h1><p class="lead">{t(s.D['headings']['articles']['text']) or u('artp')}</p><div class="artlist all">{''.join(f'<a href="{link(a)}"><small>{s.meta(a)}</small><b class="serif">{t(a["title"])}</b><span>{escape(s.start(a))}</span></a>' for a in A)}</div>{turn}</div></main>'''
        return s.shell(f'{u("articles")}{f" ({n})" if n > 1 else ""} | {t(s.D["site"]["name"])}', body, '/articles' + (f'?page={n}' if n > 1 else ''), desc=s.raw(s.D['headings']['articles']['text']) or UI['artp'][s.k], way=[(UI['articles'][s.k], '/articles')])

    def start(s, a):  # the first words of an article, without the editor's marks
        x = re.sub(r'\s+', ' ', re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', re.sub(r'^(## .*|- )|\*\*', '', s.raw(a['body']), flags=re.M))).strip(); return x if len(x) < 158 else x[:156].rsplit(' ', 1)[0] + '…'

    def updates(s):
        u = s.u
        return s.shell(f'{u("updt")} | {s.t(s.D["site"]["name"])}', f'''<main id="main" class="ivory"><div class="wrap read" id="updates"><h1>{u('updt')}</h1><p class="lead" role="status" data-waiting="{u('updq')}" data-on="{u('updon')}" data-gone="{u('updgone')}">{u('updgone')}</p><div class="btns"><button class="btn navy" data-act="confirm" hidden>{u('updyes')}</button><button class="btn ink" data-act="stop" hidden>{u('updstop')}</button><a class="btn ink" href="{s.home}">{u('gohome')}</a></div></div></main>''', '/updates', 'updates', noindex=True)

    def article(s, aid):
        a = next((x for x in s.D['articles'] if x['id'] == aid and (x.get('show') or s.draft)), None)
        if not a: return None
        t, u = s.t, s.u; rows = [(u('category'), t(a['category'])), (u('date'), booking.day_text(a['date'], s.L)), (u('time'), u('minread', s.minutes(a)))] + ([(u('reviewer'), t(a['reviewer']))] if s.raw(a.get('reviewer') or '') else [])
        body = f'''<main id="main" class="ivory"><article class="wrap read"><h1>{t(a['title'])}</h1><div class="wide-pic">{s.apic(a)}</div><div class="readgrid"><dl>{''.join(f'<div><dt>{x}</dt><dd>{y}</dd></div>' for x, y in rows)}</dl><div><div class="prose">{md(s.raw(a['body']))}</div>{s.react(a)}<p class="general">{u('general')}</p></div></div>{s.further(a)}</article></main>'''
        return s.shell(f'{t(a["title"])} | {t(s.D["site"]["name"])}', body, '/articles/' + aid, 'article', desc=s.start(a), image=upload((a.get('image') or {}).get('src') if isinstance(a.get('image'), dict) else a.get('image')), way=[(UI['articles'][s.k], '/articles'), (s.raw(a['title']), '/articles/' + aid)], ld=[
            {k: v for k, v in {'@type': 'Article', 'headline': s.raw(a['title'])[:110], 'description': s.start(a), 'datePublished': a['date'], 'inLanguage': 'hi-IN' if s.k else 'en-IN', 'mainEntityOfPage': s.web('/articles/' + aid), 'articleSection': s.raw(a['category']), 'reviewedBy': {'@type': 'Person', 'name': s.raw(a['reviewer'])} if s.raw(a.get('reviewer') or '') else '', 'author': {'@type': 'LegalService', '@id': s.web('/', True) + '#office', 'name': s.raw(s.D['site']['name']), 'url': s.web('/', True)}, 'publisher': {'@id': s.web('/', True) + '#office'}, 'image': s.cfg['site']['address'].rstrip('/') + (upload((a.get('image') or {}).get('src') if isinstance(a.get('image'), dict) else a.get('image')) or f'/img/hero-{s.style}.jpg')}.items() if v}])

    def react(s, a): # like and share, with the numbers so far
        u, R = s.u, s.D['react']; n = s.cfg['reactions'].get(a['id'], {}); k = n.get('share', 0)
        if not (R['like'] or R['share']): return ''
        like = f'<button type="button" class="btn ink" data-like aria-pressed="false">{ico("heart", 20)}<span>{u("like")}</span><b{"" if n.get("like") else " hidden"}>{n.get("like", 0)}</b></button>' if R['like'] else ''
        share = f'<button type="button" class="btn ink" data-share="more" hidden>{ico("share", 20)}{u("sharea")}</button><button type="button" class="btn ink" data-share="wa">{ico("chat", 20)}WhatsApp</button><button type="button" class="btn ink" data-share="copy">{ico("link", 20)}{u("copyl")}</button>' if R['share'] else ''
        count = f'<p class="mute small" data-shared data-one="{u("shared1")}" data-many="{u("sharedn", "{}")}">{(u("shared1") if k == 1 else u("sharedn", k)) if k else ""}</p>' if R['share'] else ''
        return f'<section class="react needjs noprint" data-article="{a["id"]}"><h2>{u("wasit" if like else "sharea")}</h2><div class="btns">{like}{share}</div>{count}</section>'
    def further(s, a): # up to three more: the same category first, then the newest
        A = sorted((x for x in s.list_articles() if x['id'] != a['id']), key=lambda x: s.raw(x['category']).strip().lower() != s.raw(a['category']).strip().lower())[:3]
        if not A: return ''
        return f'<section class="further noprint" aria-labelledby="h-further"><div class="ftop"><h2 id="h-further">{s.u("keepr")}</h2><a class="more" href="{s.path("/articles")}">{s.u("all")} {ico("right", 18)}</a></div><div class="fcards">' + ''.join(f'<a href="{s.path("/articles/" + x["id"])}"><i class="shot">{s.apic(x)}</i><small>{s.meta(x)}</small><b class="serif">{s.t(x["title"])}</b></a>' for x in A) + '</div></section>'

    def notice(s, k):
        title = {'privacy': 'privacyt', 'terms': 'terms', 'disclaimer': 'disclaimer'}[k]; x = s.raw(s.D['notices'][k])
        x = x.replace('{retention}', s.w('months').format(s.cfg['site']['retention'])).replace('{email}', s.D['contact']['email'])
        if k == 'privacy': x += '\n\n' + '\n\n'.join(v[s.k] for on, v in ((True, PRIVACY['visits']), (s.has('contact') and s.X['map'], PRIVACY['map']), (bool(s.chat()), PRIVACY['wa']), (s.has('articles') and any(s.D['react'].values()), PRIVACY['react']), (s.cfg['news']['on'], PRIVACY['news']), (s.cfg['cases'], PRIVACY['cases']), (s.cfg['google'], PRIVACY['google']), (s.cfg['chat'], PRIVACY['chat'])) if on)
        if k == 'disclaimer': x += '\n\n' + s.raw(s.D['notices']['conduct'])
        return s.shell(f'{s.u(title)} | {s.t(s.D["site"]["name"])}', f'<main id="main" class="ivory"><div class="wrap read"><h1>{s.u(title)}</h1><div class="prose">{md(x)}</div></div></main>', '/' + k, way=[(UI[title][s.k], '/' + k)])

    def sitemap(s):
        u, t = s.u, s.t; arts = [a for a in s.D['articles'] if a['show']] if s.has('articles') else []
        G = [(u('onhome'), [(u('home'), s.home)] + [(s.called(i), s.at(i)) for i in s.layout if i not in s.apart]),
             (u('ownpages'), [(s.called(i), s.at(i)) for i in s.layout if i in s.apart and i != 'help' and not (i == 'articles' and arts)]),
             (s.t(s.D['headings']['help']['title']), [(u('happened') if s.t(s.D['headings']['help']['title']) != u('happened') else u('allprob'), s.path('/help')), (u('urgent'), s.path('/urgent')), (u('papers'), s.path('/papers'))] + [(t(p['title']), s.path('/help/' + p['id'])) for p in s.problems()] if s.has('help') else []),
             (u('forclients'), [(u('mtitle'), s.path('/meeting'))] + ([(u('ctitle'), s.path('/case'))] if s.cfg['cases'] else [])),
             (u('articles'), [(u('all'), s.path('/articles'))] + [(t(a['title']), s.path('/articles/' + a['id'])) for a in arts] if arts else []),
             (u('policies'), [(u('privacyt'), s.path('/privacy')), (u('terms'), s.path('/terms')), (u('disclaimer'), s.path('/disclaimer'))]),
             (u('resources'), [(t(l['name']), escape(weburl(l['url']))) for l in s.D['links'] if weburl(l['url'])] if s.has('resources') else [])]
        # the office's own links in the menu and the footer that are not listed yet, but no telephone numbers, email addresses or hidden sections
        seen = {h for _, L in G for _, h in L} | {s.home + '#top', s.path('/'), s.path('/sitemap')}; gone = {x['id'] for x in s.D['layout']} - set(s.layout); more = []
        for l in [x for x in s.D['menu']['items'] if x['show'] and not x['auto']] + [l for c in s.D['footer']['cols'] if c['show'] for l in c['links']]:
            h = s.href(l['url'])
            if h and h not in seen and not h.startswith(('mailto:', 'tel:')) and l['url'].strip()[1:] not in gone: seen.add(h); more.append((t(l['name']).strip() or escape(l['url']), h))
        G.append((u('morelinks'), more))
        return s.shell(f'{u("smap")} | {t(s.D["site"]["name"])}', f'<main id="main" class="ivory"><div class="wrap read"><h1>{u("smap")}</h1><div class="smap">' + ''.join(f'<section><h2>{h}</h2><ul>' + ''.join(f'<li><a href="{a}">{n}</a></li>' for n, a in L) + '</ul></section>' for h, L in G if L) + '</div></div></main>', '/sitemap', way=[(UI['smap'][s.k], '/sitemap')])

    def meeting(s):
        u = s.u
        return s.shell(f'{u("mtitle")} | {s.t(s.D["site"]["name"])}', f'''<main id="main" class="ivory"><div class="wrap read" id="meeting"><h1>{u('mtitle')}</h1><form id="find" novalidate><p class="lead">{u('mintro')}</p><label>{u('ref')}<input name="ref" autocomplete="off" maxlength="24" required placeholder="YA-270105-123"></label><label>{u('mobile')}<input name="phone" type="tel" autocomplete="tel" maxlength="30" required></label><button class="btn navy">{u('find')}</button><span class="err" role="alert" hidden></span></form><div id="found" tabindex="-1" hidden></div><section id="kept" hidden><h2>{u('saved')}</h2><ul></ul></section></div></main>''', '/meeting', noindex=True, way=[(UI['mtitle'][s.k], '/meeting')])

    def case(s):
        u = s.u; tel = (s.D['contact']['phones'] or [''])[0]
        return s.shell(f'{u("ctitle")} | {s.t(s.D["site"]["name"])}', f'''<main id="main" class="ivory"><div class="wrap read" id="meeting"><h1>{u('ctitle')}</h1><form id="cases" novalidate><p class="lead">{u('cintro')}</p><label>{u('cno')}<input name="no" autocomplete="off" autocapitalize="characters" spellcheck="false" maxlength="60" required></label><label>{u('mobile')}<input name="phone" type="tel" autocomplete="tel" maxlength="30" required></label><label class="trap" aria-hidden="true">Website<input name="website" tabindex="-1" autocomplete="off"></label><button class="btn navy">{u('cfind')}</button><span class="err" role="alert" hidden></span></form><div id="found" tabindex="-1" hidden></div><p>{u('cnote')}{f' <a href="tel:{escape(re.sub(r"[^0-9+]", "", tel))}">{u("call")}</a>' if tel else ''}</p></div></main>''', '/case', noindex=True, way=[(UI['ctitle'][s.k], '/case')])

    def missing(s): return s.shell(f'{s.u("notfound")} | {s.t(s.D["site"]["name"])}', f'<main id="main" class="ivory"><div class="wrap read"><h1>{s.u("notfound")}</h1><p class="lead">{s.u("notfoundt")}</p><p><a class="btn navy" href="{s.home}">{s.u("gohome")}</a></p></div></main>', '/', noindex=True)
