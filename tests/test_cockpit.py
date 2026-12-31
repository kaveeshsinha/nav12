"""Public cockpit routes and per-model simulator tuning."""
import json
import os
import re
import tempfile
import unittest
from html import unescape

from sqlalchemy import event

_storage = tempfile.TemporaryDirectory(prefix='nav12-cockpit-')
os.environ['DATA_DIR'] = _storage.name
os.environ['DATABASE_URL'] = os.environ.get('NAV12_TEST_DATABASE_URL', 'sqlite:///:memory:')
os.environ['APP_ENV'] = 'development'

from app import app
from cockpit import COCKPITS
from collection import CARS

ORIGINALS = {
    'ferrari-812-superfast': 'V12',
    'bugatti-chiron': 'W16',
    'porsche-911-gt3': 'Flat-six',
}


class CockpitTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        engine = app.extensions['garage'].engine

        def reject_checkout(*_):
            self.fail('Anonymous cockpit browsing opened a database connection')

        event.listen(engine, 'checkout', reject_checkout)
        self.addCleanup(event.remove, engine, 'checkout', reject_checkout)

    def public_page(self, path, status=200):
        response = self.client.get(path)
        self.assertEqual(response.status_code, status, path)
        self.assertNotIn('Set-Cookie', response.headers)
        self.assertNotIn(b'name="csrf_token"', response.data)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertEqual(response.headers['X-Frame-Options'], 'DENY')
        self.assertEqual(response.headers['X-Content-Type-Options'], 'nosniff')
        directives = {d.strip() for d in response.headers['Content-Security-Policy'].split(';')}
        for policy in ("script-src 'self'", "object-src 'none'", "frame-ancestors 'none'", "form-action 'self'"):
            self.assertIn(policy, directives)
        return response.get_data(as_text=True)

    def test_public_cockpits_render_the_right_car_controls_and_tuning(self):
        self.assertIn('href="/cockpit"', self.public_page('/collection'))
        self.assertIn('data-cockpit="ferrari"', self.public_page('/cockpit'))
        for slug in CARS:
            with self.subTest(car=slug):
                car = CARS[slug]
                page = self.public_page(f'/cars/{slug}/cockpit')
                self.assertIn(f'data-cockpit="{car["brand"]}"', page)
                self.assertIn(f'data-car="{slug}"', page)
                self.assertIn(f'<small>{len(COCKPITS[slug]["gears"])}-speed</small>', page)
                self.assertIn('data-picker', page)
                self.assertIn('data-ci-value="gear"', page)
                self.assertIn('data-ci-value="speed"', page)
                self.assertIn('data-ci-value="rpm"', page)
                self.assertIn('data-paddle="-1"', page)
                self.assertIn('data-paddle="1"', page)
                options = re.findall(r'<option value="([^"]+)"([^>]*)>', page)
                self.assertEqual(len(options), len(CARS) * 2)
                chosen = [key for key, attrs in options if 'selected' in attrs]
                self.assertEqual(len(set(chosen)), 2)
                self.assertEqual(chosen[0], slug)
                for target, attrs in options:
                    tuning = COCKPITS[target]
                    self.assertIn(f'data-idle="{tuning["idle"]}"', attrs)
                    self.assertIn(f'data-limit="{tuning["limit"]}"', attrs)
                config = re.search(r'data-spec="([^"]+)"', page)
                self.assertIsNotNone(config)
                self.assertEqual(json.loads(unescape(config[1])), COCKPITS[slug])
                for target in CARS:
                    self.assertIn(f'href="/cars/{target}/cockpit"', page)
                    self.assertEqual(sum(key == target for key, attrs in options), 2)
                for marker in ('data-start', 'data-shift="-1"', 'data-shift="1"', 'data-pedal="throttle"',
                               'data-pedal="brake"', 'data-scope', 'data-voice="A"', 'data-voice="B"',
                               'data-tel-plot', 'data-tel-action="replay"', 'data-tel-scrub'):
                    self.assertIn(marker, page)
                for script in ('model', 'engine', 'road', 'instruments', 'telemetry', 'cockpit'):
                    self.assertIn(f'src="/static/cockpit/{script}.js"', page)

    def test_every_model_and_studio_links_to_its_cockpit(self):
        for slug in CARS:
            for suffix in ('', '/wind-tunnel', '/x-ray'):
                path = f'/cars/{slug}{suffix}'
                with self.subTest(path=path):
                    page = self.public_page(path)
                    self.assertIn(f'href="/cars/{slug}/cockpit"', page)

    def test_unavailable_car_and_unknown_slug_have_catalogue_recovery(self):
        for slug in ('lamborghini', 'not-a-model'):
            with self.subTest(car=slug):
                page = self.public_page(f'/cars/{slug}/cockpit', 404)
                self.assertIn('Explore the collection', page)
                self.assertNotIn('data-cockpit=', page)

    def test_tuning_matches_the_catalogue_and_gear_count(self):
        self.assertEqual(COCKPITS.keys(), CARS.keys())
        for slug, voice in ORIGINALS.items():
            self.assertEqual(COCKPITS[slug]['voice'], voice)
        self.assertEqual(len({t['tone'] for t in COCKPITS.values()}), len(CARS))
        for slug, car in CARS.items():
            with self.subTest(car=slug):
                spec = COCKPITS[slug]
                gears = spec['gears']
                self.assertTrue(spec['voice'])
                if isinstance(car['speed'],int):
                    self.assertEqual(spec['vmax'],car['speed'])
                self.assertTrue(0 < spec['idle'] < 3500 < spec['limit'])
                self.assertEqual(len(gears), int(car["transmission"].split("-")[0]))
                self.assertTrue(all(a < b for a, b in zip([0] + gears, gears)))
                self.assertTrue(gears[-2] < spec['vmax'] <= gears[-1])
                for key in ('shift', 'launch', 'power'):
                    self.assertGreater(spec[key], 0)
