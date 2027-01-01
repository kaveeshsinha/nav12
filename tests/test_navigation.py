"""Navigation and engine discovery regressions; only disposable account storage.

Run with the existing suite: python -m unittest discover -s tests -v
"""
import os
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

_storage = tempfile.TemporaryDirectory(prefix='nav12-navigation-test-')
os.environ['DATA_DIR'] = _storage.name
os.environ['DATABASE_URL'] = os.environ.get('NAV12_TEST_DATABASE_URL', 'sqlite:///' + str(Path(_storage.name) / 'test.sqlite3'))
os.environ['APP_ENV'] = 'development'

from app import app, account
from collection import ASSETS, BRANDS, BY_ENGINE, CARS, CYLINDERS, ENGINES, ENGINE_STORIES


class Markup(HTMLParser):
    """Collect semantic hooks without requiring an HTML parsing dependency."""

    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def with_class(self, class_name):
        return [(tag, attrs) for tag, attrs in self.tags
                if class_name in attrs.get('class', '').split()]

    def card_slugs(self):
        return {attrs['href'].removeprefix('/cars/') for _, attrs in
                self.with_class('nv-card-link')}


EXPECTED = {
    'na-v12': {'ferrari-812-superfast', 'lamborghini-revuelto', 'mclaren-f1'},
    'twin-turbo-v12': {'aston-martin-vanquish', 'mercedes-sl-65-amg'},
    'v12': {'ferrari-812-superfast', 'lamborghini-revuelto', 'mclaren-f1',
            'aston-martin-vanquish', 'mercedes-sl-65-amg'},
    'v10': {'audi-r8-performance', 'lamborghini-huracan-sto'},
    'v8': {'mercedes-amg-gt-63', 'mclaren-750s', 'aston-martin-db12',
           'audi-rs6-avant', 'jaguar-f-type-r'},
    'v6': {'ferrari-296-gtb', 'lotus-emira-v6-se'},
    'flat-six': {'porsche-911-gt3', 'porsche-911-turbo-s'},
    'inline-six': {'bmw-m4-competition', 'jaguar-e-type'},
    'inline-four': {'bmw-m3-e30', 'lotus-emira-turbo-se'},
    'w12': {'bentley-continental-gt-speed', 'bentley-flying-spur-speed'},
    'w16': {'bugatti-chiron', 'bugatti-veyron-16-4'},
    'naturally-aspirated': {'ferrari-812-superfast', 'lamborghini-revuelto',
                            'porsche-911-gt3', 'audi-r8-performance', 'mclaren-f1',
                            'jaguar-e-type', 'lamborghini-huracan-sto', 'bmw-m3-e30'},
    'turbocharged': {'mercedes-amg-gt-63', 'bmw-m4-competition', 'mclaren-750s',
                     'aston-martin-db12', 'bentley-continental-gt-speed', 'bugatti-chiron',
                     'mercedes-sl-65-amg', 'audi-rs6-avant', 'bentley-flying-spur-speed',
                     'bugatti-veyron-16-4', 'lotus-emira-turbo-se', 'aston-martin-vanquish',
                     'ferrari-296-gtb', 'porsche-911-turbo-s'},
    'supercharged': {'jaguar-f-type-r', 'lotus-emira-v6-se'},
}


class NavigationTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        self.client = app.test_client()

    def member(self):
        account('NavigationTestDriver', 'Test-password-2026')
        with self.client.session_transaction() as session:
            session['username'] = 'NavigationTestDriver'
            session['auth_version'] = app.extensions['recovery'].snapshot('NavigationTestDriver')['version']

    def markup(self, route):
        response = self.client.get(route)
        self.assertEqual(response.status_code, 200, route)
        return response, Markup(response.get_data(as_text=True))

    def header(self, route, current):
        response, _ = self.markup(route)
        html = response.get_data(as_text=True).split('</header>', 1)[0]
        links = [attrs for tag, attrs in Markup(html).tags if tag == 'a']
        self.assertEqual([a['href'] for a in links if a.get('aria-current') == 'page'], [current])
        self.assertTrue({'/collection', '/engines', '/quotes'} <= {a['href'] for a in links})
        return response, html

    def test_guest_navigation_distinguishes_engines_from_collection(self):
        for path, active in (('/', '/'), ('/brands/ferrari', '/collection'),
                             ('/engines/w16', '/engines'), ('/quotes', '/quotes')):
            with self.subTest(path=path):
                response, header = self.header(path, active)
                self.assertNotIn('Set-Cookie', response.headers)
                self.assertNotIn('nv-profile', header)
                self.assertNotIn('csrf_token', header)
                self.assertNotIn(b'/static/navigation.js', response.data)
        self.assertIn(b'href="/engine"', self.client.get('/engines').data)

    def test_profile_links_and_logout_work_with_the_page_script_policy(self):
        self.member()
        for path, enhanced in (('/dashboard', True), ('/garage', True),
                               ('/account/security', False), ('/quotes', False)):
            with self.subTest(path=path):
                response, header = self.header(path, path)
                panel = header.split('<details class="nv-profile">', 1)[1].split('</details>', 1)[0]
                self.assertIn('<summary>', panel)
                self.assertIn('Profile', panel)
                self.assertIn('href="/dashboard"', panel)
                self.assertIn('href="/account/security"', panel)
                self.assertIn('<form method="post" action="/logout">', panel)
                self.assertIn('name="csrf_token"', panel)
                self.assertNotIn('href="/garage"', panel)
                self.assertIn('href="/garage"', header)
                self.assertEqual(b'/static/navigation.js' in response.data, enhanced)
                policy = "script-src 'self'" if enhanced else "script-src 'none'"
                self.assertIn(policy, response.headers['Content-Security-Policy'])

    def test_all_engine_routes_are_public_with_strict_csp(self):
        for route in ['/engines'] + [f'/engines/{slug}' for slug in ENGINES]:
            with self.subTest(route=route):
                response = self.client.get(route)
                self.assertEqual(response.status_code, 200)
                directives = {item.strip() for item in response.headers['Content-Security-Policy'].split(';')}
                for directive in ("script-src 'self'", "object-src 'none'",
                                  "frame-ancestors 'none'", "form-action 'self'"):
                    self.assertIn(directive, directives)

    def test_engine_stories_use_distinct_matching_cars_and_rendered_posters(self):
        self.assertEqual(set(ENGINE_STORIES), set(ENGINES))
        for key in ('car', 'heading', 'photo', 'pitch', 'exploded', 'cutaway'):
            self.assertEqual(len({item[key] for item in ENGINE_STORIES.values()}), len(ENGINES))
        page, markup = self.markup('/engines')
        self.assertEqual(len(markup.with_class('eg-display')), len(ENGINES))
        self.assertNotIn(b'/engine/guide.js', page.data)
        posters = set()
        for slug, story in ENGINE_STORIES.items():
            with self.subTest(slug=slug):
                car = CARS[story['car']]
                self.assertIn(car, BY_ENGINE[slug])
                self.assertIn(story['photo'], car['images'])
                self.assertTrue(story['source'].startswith('https://'))
                self.assertTrue(3000 < story['rpm'] <= 10000)
                self.assertEqual(story['rpm'] % 50, 0)
                path = f'engine/posters/{slug}.webp'
                self.assertIn(('/static/' + path).encode(), page.data)
                data = (Path(app.static_folder) / path).read_bytes()
                self.assertEqual(data[8:12], b'WEBP')
                self.assertGreater(len(data), 5000)
                posters.add(data)
        self.assertEqual(len(posters), len(ENGINES))

    def test_every_guide_has_its_own_controls_and_readable_fallback(self):
        for slug, story in ENGINE_STORIES.items():
            with self.subTest(slug=slug):
                response, markup = self.markup(f'/engines/{slug}')
                sources = [a.get('src') for tag, a in markup.tags if tag == 'script']
                self.assertTrue(all(src and src.startswith('/static/') for src in sources))
                self.assertIn('/static/engine/guide.js', sources)
                self.assertIn(b'/static/engine/guide.css', response.data)
                self.assertEqual(markup.card_slugs(), EXPECTED[slug])
                self.assertNotIn(b'<dd>Not verified</dd>', response.data)
                views = [a['data-view'] for tag, a in markup.tags if 'data-view' in a]
                strokes = [a['data-name'] for tag, a in markup.tags if 'data-stroke' in a]
                self.assertEqual(views, ['assembled', 'cutaway', 'exploded'])
                self.assertEqual(strokes, ['Intake', 'Compression', 'Power', 'Exhaust'])
                self.assertTrue(markup.with_class('eg-section'))
                self.assertIn('hidden', markup.with_class('eg-controls')[0][1])
                poster = markup.with_class('eg-poster')[0][1]
                self.assertNotIn('hidden', poster)
                self.assertEqual(poster['src'], f'/static/engine/posters/{slug}.webp')
                car = CARS[story['car']]
                count = CYLINDERS[car['engine_layout']]
                throttle = next(a for tag, a in markup.tags if a.get('id') == 'eg-rpm')
                self.assertEqual(int(throttle['max']), story['rpm'])
                rate = int(throttle['value']) * count // 120
                for text in (f'data-guide="{slug}"', f'data-rate>{rate}<',
                             f'Across all {count} cylinders', 'href="#cycle"',
                             f'href="/cars/{car["slug"]}"', 'Each cylinder fires once every two turns',
                             ASSETS[story['photo']]['license']):
                    self.assertIn(text.encode(), response.data)

    def test_v12_study_and_guide_have_separate_scripts(self):
        page, _ = self.markup('/engines/na-v12')
        for text in [b'Ferrari 812 Superfast', b'8,500 rpm', b'800 PS', b'CC BY-SA 4.0']:
            self.assertIn(text, page.data)
        self.assertNotIn(b'/static/engine/guide.js', self.client.get('/engine').data)

    def test_taxonomy_and_vehicle_engine_fields_are_complete(self):
        self.assertEqual(set(ENGINES), set(EXPECTED))
        for slug, engine in ENGINES.items():
            with self.subTest(engine=slug):
                self.assertEqual(engine['slug'], slug)
                for field in ('name', 'group', 'description'):
                    self.assertTrue(engine[field], field)
        for slug, car in CARS.items():
            with self.subTest(car=slug):
                self.assertTrue(car['engine_layout'])
                self.assertTrue(car['induction'])

    def test_each_brand_filter_shows_both_models(self):
        for brand in BRANDS:
            with self.subTest(brand=brand):
                expected = {slug for slug, car in CARS.items() if car['brand'] == brand}
                self.assertEqual(len(expected), 2)
                _, markup = self.markup('/collection?' + urlencode({'brand': brand}))
                self.assertEqual(markup.card_slugs(), expected)

    def test_all_engine_guides_render_matching_cars(self):
        self.member()
        _, index = self.markup('/engines')
        index_links = {attrs.get('href') for tag, attrs in index.tags if tag == 'a'}
        for slug, expected in EXPECTED.items():
            with self.subTest(engine=slug):
                self.assertIn(f'/engines/{slug}', index_links)
                response, markup = self.markup(f'/engines/{slug}')
                self.assertEqual(markup.card_slugs(), expected)
                self.assertIn(ENGINES[slug]['name'], response.get_data(as_text=True))
                self.assertTrue(expected)
                self.assertFalse(markup.with_class('nv-empty'))

    def test_empty_engine_guide_still_offers_navigation(self):
        # All current guides are populated. Exercise the fallback independently.
        with patch.dict(BY_ENGINE, {'v6': []}):
            response, markup = self.markup('/engines/v6')
        self.assertFalse(markup.card_slugs())
        self.assertTrue(markup.with_class('nv-empty'))
        self.assertIn(b'href="/engines"', response.data)
        self.assertIn(b'href="/collection', response.data)

    def test_engine_filter_has_exact_membership_and_persists_selection(self):
        self.member()
        for slug, expected in EXPECTED.items():
            with self.subTest(engine=slug):
                response, markup = self.markup('/collection?' + urlencode({'engine': slug}))
                self.assertEqual(markup.card_slugs(), expected)
                self.assertIn(f'{len(expected)} of {len(CARS)} cars', response.get_data(as_text=True))
                self.assertTrue(any(tag == 'option' and attrs.get('value') == slug
                                    and 'selected' in attrs for tag, attrs in markup.tags))
                self.assertTrue(any(tag == 'select' and attrs.get('id') == 'engine-filter'
                                    and attrs.get('name') == 'engine' for tag, attrs in markup.tags))

    def test_engine_filter_composes_with_existing_filters(self):
        self.member()
        cases = [
            ({'engine': 'v8', 'character': 'Grand tourer'},
             {'mercedes-amg-gt-63', 'aston-martin-db12', 'audi-rs6-avant'}),
            ({'engine': 'na-v12', 'powertrain': 'Plug-in hybrid'}, {'lamborghini-revuelto'}),
            ({'engine': 'turbocharged', 'brand': 'bmw', 'q': 'M4'}, {'bmw-m4-competition'}),
            ({'engine': 'v8', 'brand': 'porsche'}, set()),
            ({'engine': 'v6', 'brand': 'lotus'}, {'lotus-emira-v6-se'}),
            ({'engine': 'v6', 'powertrain': 'Plug-in hybrid'}, {'ferrari-296-gtb'}),
            ({'engine': 'v8', 'powertrain': 'Mild hybrid'}, {'audi-rs6-avant'}),
        ]
        for filters, expected in cases:
            with self.subTest(filters=filters):
                _, markup = self.markup('/collection?' + urlencode(filters))
                self.assertEqual(markup.card_slugs(), expected)

    def test_unknown_engine_returns_empty_filter_and_404_guide_safely(self):
        self.member()
        attack = '<script>alert(1)</script>'
        for slug in ('unknown-engine', attack):
            with self.subTest(engine=slug):
                response, markup = self.markup('/collection?' + urlencode({'engine': slug}))
                self.assertEqual(markup.card_slugs(), set())
                self.assertIn(b'No cars match', response.data)
                self.assertNotIn(attack.encode(), response.data)
        response = self.client.get('/engines/unknown-engine')
        self.assertEqual(response.status_code, 404)
        self.assertIn(b'Explore the collection', response.data)

    def test_navigation_sections_and_search_shared_across_member_pages(self):
        self.member()
        routes = ['/dashboard', '/collection', '/engines', '/collection/credits']
        routes += [f'/brands/{slug}' for slug in BRANDS]
        routes += [f'/cars/{slug}' for slug in CARS]
        routes += [f'/engines/{slug}' for slug in ENGINES]
        for route in routes:
            with self.subTest(route=route):
                response, markup = self.markup(route)
                self.assertEqual(len(markup.with_class('nv-explore-nav')), 1)
                self.assertEqual(len(markup.with_class('nv-profile')), 1)
                self.assertEqual(len(markup.with_class('nv-garage-link')), 1)
                self.assertNotIn(b'href="/dashboard">Your garage</a>', response.data)
                self.assertEqual(len(markup.with_class('nv-nav-track')), 1)
                menus = [(tag, attrs) for tag, attrs in markup.tags if 'data-explore-menu' in attrs]
                self.assertEqual(len(menus), 5)
                self.assertTrue(all(tag == 'details' and attrs.get('name') == 'explore'
                                    for tag, attrs in menus))
                self.assertIn('data-click-only', menus[-1][1])
                self.assertTrue(any(tag == 'input' and attrs.get('type') == 'search'
                                    and attrs.get('name') == 'q' for tag, attrs in markup.tags))
                self.assertEqual(len(markup.with_class('nv-brands')), 1)
                self.assertIn("script-src 'self'", response.headers['Content-Security-Policy'])


if __name__ == '__main__':
    unittest.main()
