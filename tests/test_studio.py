"""Public studio pages use catalogue facts, reviewed photos and no account storage."""
import os
import re
import tempfile
import unittest
from html import unescape

from sqlalchemy import event

_storage = tempfile.TemporaryDirectory(prefix='nav12-studio-')
os.environ['DATA_DIR'] = _storage.name
os.environ['DATABASE_URL'] = os.environ.get('NAV12_TEST_DATABASE_URL', 'sqlite:///:memory:')
os.environ['APP_ENV'] = 'development'

from app import app
from collection import ASSETS, BRANDS, BRAND_STORIES, BY_BRAND, CARS, CYLINDERS, SHOWROOMS
from model_layouts import STUDIO_LAYOUTS
from vehicle_art import vehicle_art


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        engine = app.extensions['garage'].engine

        def reject_checkout(*_):
            self.fail('Guest opened a database connection')

        event.listen(engine, 'checkout', reject_checkout)
        self.addCleanup(event.remove, engine, 'checkout', reject_checkout)

    def public_page(self, route, status=200):
        response = self.client.get(route)
        self.assertEqual(response.status_code, status)
        self.assertNotIn('Set-Cookie', response.headers)
        self.assertNotIn(b'name="csrf_token"', response.data)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertEqual(response.headers['X-Frame-Options'], 'DENY')
        directives = {d.strip() for d in response.headers['Content-Security-Policy'].split(';')}
        self.assertIn("script-src 'self'", directives)
        self.assertIn("frame-ancestors 'none'", directives)
        return unescape(response.get_data(as_text=True))

    def test_timelines_keep_archive_sources_and_link_to_both_cars(self):
        self.assertEqual(len(BRANDS), 12)
        self.assertIn('href="/time-machine"', self.client.get('/').get_data(as_text=True))
        self.assertIn('href="/time-machine"', self.public_page('/collection'))
        self.assertIn('125 S', self.public_page('/time-machine'))
        for slug in BRANDS:
            with self.subTest(brand=slug):
                brand = self.public_page('/brands/' + slug)
                page = self.public_page('/time-machine/' + slug)
                entries = BRAND_STORIES[slug]['milestones']
                self.assertEqual(len(entries), 5)
                self.assertEqual(re.findall(r'id="year-(\d+)"', page), [str(m['year']) for m in entries])
                for entry in entries:
                    self.assertIn(f'/time-machine/{slug}#year-{entry["year"]}', brand)
                    self.assertIn(entry['model'], page)
                    self.assertIn(entry['source'], page)
                    self.assertIn(ASSETS[entry['image']]['file'], page)
                    self.assertIn('/collection/credits#' + entry['image'], page)
                for car in BY_BRAND[slug]:
                    for mode in ('wind-tunnel', 'x-ray'):
                        self.assertIn(f'/cars/{car["slug"]}/{mode}', page)
                for other in BRANDS:
                    self.assertIn(f'href="/time-machine/{other}"', page)

    def test_each_mode_keeps_car_geometry_and_links_to_the_right_milestone(self):
        self.assertEqual(len(CARS), 24)
        self.assertEqual(STUDIO_LAYOUTS.keys(), CARS.keys())
        for slug, car in CARS.items():
            with self.subTest(car=slug):
                path = '/cars/' + slug
                profile = vehicle_art(car, STUDIO_LAYOUTS[slug])
                story = BRAND_STORIES[car['brand']]
                year = next(m['year'] for m in story['milestones'] if m['model'] == car['name'])
                back = f'/time-machine/{car["brand"]}#year-{year}'
                detail = self.public_page(path)
                self.assertIn(back, detail)
                for mode in ('wind-tunnel', 'x-ray'):
                    self.assertIn(f'href="{path}/{mode}"', detail)
                    page = self.public_page(f'{path}/{mode}')
                    self.assertIn(back, page)
                    self.assertIn(f'data-roof d="{profile["roof"]}"', page)
                    self.assertIn(SHOWROOMS[slug]['tone'], page)
                    for other in CARS:
                        self.assertIn(f'href="/cars/{other}/{mode}"', page)
                    if mode == 'wind-tunnel':
                        self.assertIn(f'href="{path}/x-ray"', page)
                        self.assertIn('Illustrative airflow', page)
                        for view in ('side', 'overhead', 'rear'):
                            self.assertIn(f'data-wind-view="{view}"', page)
                    else:
                        self.assertIn(f'href="{path}/wind-tunnel"', page)
                        self.assertIn(car['drive'], page)
                        self.assertEqual(page.count('data-driven='), 2 if car['drive'] == 'All-wheel drive' else 1)
                        self.assertIn(car['transmission'], page)
                        self.assertIn('Illustrative cutaway', page)
                        self.assertIn('data-xr-view="exploded"', page)
                        self.assertEqual(page.count('data-xr-select='), 5)
                        self.assertEqual(page.count('data-cylinder'), CYLINDERS[car['engine_layout']])

    def test_unknown_subjects_have_catalogue_recovery(self):
        for path in ('/time-machine/unknown', '/cars/missing/wind-tunnel', '/cars/missing/x-ray'):
            self.assertIn('Explore the collection', self.public_page(path, 404))
