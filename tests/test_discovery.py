"""Regression checks for server-rendered relationships in the public catalogue."""
import os
import re
import tempfile
import unittest
from html import unescape

_storage = tempfile.TemporaryDirectory(prefix='nav12-discovery-')
os.environ['DATA_DIR'] = _storage.name
os.environ['DATABASE_URL'] = os.environ.get('NAV12_TEST_DATABASE_URL', 'sqlite:///:memory:')
os.environ['APP_ENV'] = 'development'

from app import app
from collection import (ASSETS, BRANDS, BRAND_STORIES, BY_BRAND, BY_ENGINE, CARS, ENGINES,
                        GUIDES_BY_CAR, recommendations, related_guides)
from quotes import ENRICHED_QUOTES


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_model_and_photo_coverage(self):
        self.assertEqual((len(BRANDS), len(CARS)), (12, 24))
        for slug, models in BY_BRAND.items():
            with self.subTest(brand=slug):
                self.assertEqual(len(models), 2)
                html = self.client.get('/brands/' + slug).get_data(as_text=True)
                self.assertEqual(set(re.findall(r'class="nv-card-link" href="/cars/([^"]+)"', html)),
                                 {c['slug'] for c in models})
        photos = [key for car in CARS.values() for key in car['images']]
        self.assertEqual(len(photos), 98)
        self.assertEqual(len(set(photos)), len(photos))
        editorial = {story['hero'] for story in BRAND_STORIES.values()}
        editorial.update(item['image'] for story in BRAND_STORIES.values()
                         for item in story['milestones'])
        self.assertEqual(set(photos) | editorial, ASSETS.keys())
        self.assertEqual(len({a['source'] for a in ASSETS.values()}), len(ASSETS))

    def test_ferrari_history_renders_sources_before_script_enhancement(self):
        story = BRAND_STORIES['ferrari']
        page = self.client.get('/brands/ferrari').get_data(as_text=True)
        self.assertIn(ASSETS[story['hero']]['file'] + '-2560.webp', page)
        self.assertEqual([event['year'] for event in story['milestones']],
                         [1947, 1962, 1987, 2017, 2021])
        for event in story['milestones']:
            self.assertIn(f'id="year-{event["year"]}" data-panel>', page)
            self.assertIn(f'href="{event["source"]}"', page)
            self.assertIn(f'href="/collection/credits#{event["image"]}"', page)
        self.assertIn('125 S re-creation', page)
        quote = next(q for q in ENRICHED_QUOTES if q['id'] == 'enzo-ferrari-next-one')
        self.assertIn(quote['text'], page)
        self.assertIn(f'cite="{quote["source"]}"', page)
        self.assertIn('href="/quotes?brand=ferrari"', page)

    def test_engine_layouts_and_model_galleries(self):
        page = self.client.get('/brands/ferrari').get_data(as_text=True)
        self.assertEqual(page.count('class="ms-powertrain"'), 2)
        for layout in BRAND_STORIES['ferrari']['engineering']:
            car = CARS[layout['car']]
            self.assertIn(car, BY_BRAND['ferrari'])
            self.assertIn(car, BY_ENGINE[layout['guide']])
            self.assertIn(f'href="/engines/{layout["guide"]}"', page)
            self.assertIn(f'href="{layout["source"]}"', page)
            for key in car['images']:
                self.assertIn(ASSETS[key]['file'] + '-960.webp', page)
            self.assertIn(f'Log in to save {car["name"]} to your garage', page)

    def test_other_brands_retain_standard_template(self):
        for slug in BRANDS.keys() - BRAND_STORIES.keys():
            page = self.client.get('/brands/' + slug).get_data(as_text=True)
            self.assertIn('nv-brand-hero', page)
            self.assertNotIn('brand_story.', page)

    def test_direct_engine_links_match_filters_for_every_car(self):
        for slug, car in CARS.items():
            with self.subTest(car=slug):
                markup = self.client.get('/cars/' + slug).get_data(as_text=True)
                nav = markup.split('class="nv-engine-links"', 1)[1].split('</nav>', 1)[0]
                expected = {car['engine_layout'], car['induction']}
                if car['engine_layout'] == 'v12':
                    expected.add('na-v12' if car['turbo_count'] == 0 else 'twin-turbo-v12')
                self.assertCountEqual(re.findall(r'href="/engines/([^"]+)"', nav), expected)
                self.assertCountEqual(GUIDES_BY_CAR[slug], expected)
                for guide in expected:
                    self.assertIn(car, BY_ENGINE[guide])
                self.assertEqual('Explore the V12 engine study' in markup, 'na-v12' in expected)

    def test_recommendations_are_distinct_relevant_and_explained(self):
        for slug, car in CARS.items():
            with self.subTest(car=slug):
                matches = recommendations(car)
                self.assertEqual(matches, recommendations(car))
                self.assertEqual(len(matches), 3)
                self.assertEqual(len({c['slug'] for c, _ in matches} | {slug}), 4)
                self.assertTrue(any(c['brand'] == car['brand'] for c, _ in matches))
                self.assertTrue(any(c['engine_layout'] == car['engine_layout'] for c, _ in matches))
                html = self.client.get('/cars/' + slug).get_data(as_text=True)
                self.assertEqual(re.findall(r'class="nv-card-link" href="/cars/([^"]+)"', html),
                                 [other['slug'] for other, _ in matches])
                for other, reason in matches:
                    self.assertIn(f'class="nv-match-reason">{reason}</span>', unescape(html))
                    self.assertTrue(any(car[k] == other[k] for k in
                                        ('engine_layout', 'brand', 'character', 'induction', 'body')))

    def test_812_paths_and_single_twin_scroll_turbo(self):
        self.assertEqual([other['slug'] for other, _ in recommendations(CARS['ferrari-812-superfast'])],
                         ['lamborghini-revuelto', 'ferrari-296-gtb', 'aston-martin-vanquish'])
        self.assertEqual(CARS['lotus-emira-turbo-se']['turbo_count'], 1)

    def test_guides_link_only_to_other_guides_with_shared_cars(self):
        for slug in ENGINES:
            with self.subTest(guide=slug):
                choices = [guide['slug'] for guide in related_guides(slug)]
                self.assertTrue(1 <= len(choices) <= 3)
                self.assertNotIn(slug, choices)
                self.assertEqual(len(set(choices)), len(choices))
                for other in choices:
                    self.assertTrue(any(car in BY_ENGINE[slug] for car in BY_ENGINE[other]))
