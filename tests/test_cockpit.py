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

REFERENCES = {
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
        for slug in REFERENCES:
            with self.subTest(car=slug):
                car = CARS[slug]
                page = self.public_page(f'/cars/{slug}/cockpit')
                self.assertIn(f'data-cockpit="{car["brand"]}"', page)
                config = re.search(r'data-spec="([^"]+)"', page)
                self.assertIsNotNone(config)
                self.assertEqual(json.loads(unescape(config[1])), COCKPITS[slug])
                for target in REFERENCES:
                    self.assertIn(f'href="/cars/{target}/cockpit"', page)
                for marker in ('data-start', 'data-shift="-1"', 'data-shift="1"', 'data-pedal="throttle"',
                               'data-pedal="brake"', 'data-scope', 'data-voice="A"', 'data-voice="B"',
                               'data-tel-plot', 'data-tel-action="replay"', 'data-tel-scrub'):
                    self.assertIn(marker, page)
                for script in ('model', 'engine', 'road', 'instruments', 'telemetry', 'cockpit'):
                    self.assertIn(f'src="/static/cockpit/{script}.js"', page)

    def test_model_and_studio_links_only_offer_available_cockpits(self):
        for slug in CARS:
            for suffix in ('', '/wind-tunnel', '/x-ray'):
                path = f'/cars/{slug}{suffix}'
                with self.subTest(path=path):
                    page = self.public_page(path)
                    self.assertEqual(f'href="/cars/{slug}/cockpit"' in page, slug in REFERENCES)

    def test_unavailable_car_and_unknown_slug_have_catalogue_recovery(self):
        for slug in ('lamborghini-revuelto', 'not-a-model'):
            with self.subTest(car=slug):
                page = self.public_page(f'/cars/{slug}/cockpit', 404)
                self.assertIn('Explore the collection', page)
                self.assertNotIn('data-cockpit=', page)

    def test_calibration_has_a_reachable_seven_speed_range(self):
        self.assertEqual(COCKPITS.keys(), REFERENCES.keys())
        for slug, voice in REFERENCES.items():
            with self.subTest(car=slug):
                spec = COCKPITS[slug]
                gears = spec['gears']
                self.assertEqual(spec['voice'], voice)
                self.assertTrue(0 < spec['idle'] < 3500 < spec['limit'])
                self.assertEqual(len(gears), 7)
                self.assertTrue(all(a < b for a, b in zip([0] + gears, gears)))
                self.assertTrue(gears[-2] < spec['vmax'] <= gears[-1])
                for key in ('shift', 'launch', 'power'):
                    self.assertGreater(spec[key], 0)
