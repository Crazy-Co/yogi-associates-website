"""What the office can change without the code."""
import json, os, unittest


def bare():
    from app import store
    return store.upgrade(json.load(open(os.path.join(store.ROOT, 'content', 'default.json'), encoding='utf8')))


class Choices(unittest.TestCase):
    """What the office can change without the code: words, extras, single entries, the order of the menu."""
    CFG = dict(site=dict(live=False, address='', retention=12), booking=dict(on=True, modes=['chamber'], days={}), compliance={}, search=dict(google='', bing='', profiles=[]), news=dict(on=True), google=False, chat=False, reactions={}, cases=True)
    def page(s, d, L='en'):
        from app import pages, content
        return pages.Page(content.clean(d), L, s.CFG)

    def test_menu_follows_the_page(s):
        import re
        d = bare(); order = lambda d: [re.sub('.*#', '', h) for _, h, _ in s.page(d).nav()][1:]; lay = lambda d: [x['id'] for x in d['layout']]
        s.assertEqual(order(d), sorted(order(d), key=lay(d).index)); d['layout'].insert(0, d['layout'].pop(lay(d).index('articles'))); s.assertEqual(order(d)[0], 'articles')
        d['menu']['follow'] = False; I = d['menu']['items']; I.append(I.pop([x['auto'] for x in I].index('about'))); s.assertEqual(order(d)[-1], 'about')

    def test_words(s):
        from app import content, pages
        d = bare(); d['words'] = dict(request=['Ask for a <time>', ''], step=['Part {} of 2', ''], nonsense=['x', 'y']); h = s.page(d).homepage(); s.assertIn('Ask for a &lt;time&gt;', h); s.assertIn('Part 1 of 2', h); s.assertIn(pages.UI['request'][1], s.page(d, 'hi').homepage()); s.assertNotIn('nonsense', content.clean(d)['words'])
        for bad in ('Part one', 'Part {} {}', 'Part {0}'): d['words'] = dict(step=[bad, '']); s.assertRaises(content.Bad, content.clean, d)
        keys = [k for _, K in pages.WORDS for k in K]; s.assertEqual(len(keys), len(set(keys))); s.assertFalse(set(keys) - set(pages.UI)); s.assertLessEqual(set(pages.UI) - set(keys), {'other', 'main', 'sample', 'draft', 'experience', 'pages', 'official', 'notices', 'saved', 'privacyl', 'news', 'choose'})

    def test_hidden_entries_and_extras(s):
        from app import content
        d = bare(); name = d['practice'][0]['name'][0]; s.assertIn(name, s.page(d).homepage())
        for A in (d['practice'], d['links'], d['principles'], d['figures'], d['help']['questions'], d['advocates'][1:]):
            for x in A: x['show'] = False
        d['extras'] = dict.fromkeys(d['extras'], False); content.try_all(content.clean(d), s.CFG); h = s.page(d).homepage()
        for x in (name, f'<article class="person" id="{d["advocates"][1]["id"]}"', 'output=embed', 'id="msg"', 'class="quick"', 'cursor:url', '/sitemap"'): s.assertNotIn(x, h)
        s.assertIn('data-off="walk ink dots"', h); d['advocates'][0]['show'] = False; s.assertRaises(content.Bad, content.clean, d)
