"""Regression checks for server-rendered relationships in the public catalogue."""
import os
import re
import tempfile
import unittest
from urllib.parse import parse_qs, urlsplit
from html import unescape
from pathlib import Path
from unittest.mock import patch

_storage = tempfile.TemporaryDirectory(prefix='nav12-discovery-')
os.environ['DATA_DIR'] = _storage.name
os.environ['DATABASE_URL'] = os.environ.get('NAV12_TEST_DATABASE_URL', 'sqlite:///:memory:')
os.environ['APP_ENV'] = 'development'

from app import app
from collection import (ASSETS, BRANDS, BRAND_STORIES, BY_BRAND, BY_ENGINE, CARS, ENGINES,
                        FEATURE_TEMPLATES, GUIDES_BY_CAR, MODEL_STORIES, recommendations, related_guides)
from model_layouts import LAYOUTS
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
        self.assertEqual(len(photos), 100)
        self.assertEqual(len(set(photos)), len(photos))
        editorial = {story['hero'] for story in BRAND_STORIES.values()}
        editorial.update(item['image'] for story in BRAND_STORIES.values()
                         for item in story['milestones'])
        self.assertEqual(set(photos) | editorial, ASSETS.keys())
        self.assertEqual(len({a['source'] for a in ASSETS.values()}), len(ASSETS))

    def test_all_edited_models_have_a_distinct_identity_and_sourced_photos(self):
        self.assertEqual(set(MODEL_STORIES), CARS.keys() - FEATURE_TEMPLATES.keys())
        self.assertEqual(LAYOUTS.keys(), MODEL_STORIES.keys())
        for field in ('headline', 'subtitle', 'mask'):
            self.assertEqual(len({s[field] for s in MODEL_STORIES.values()}), len(MODEL_STORIES))
        for slug, story in MODEL_STORIES.items():
            with self.subTest(car=slug):
                car = CARS[slug]
                self.assertEqual(' '.join(story['title']), car['name'])
                page = unescape(self.client.get('/cars/' + slug).get_data(as_text=True))
                self.assertIn(f'model-{slug} cover-{story["composition"]}', page)
                self.assertIn(story['subtitle'], page)
                self.assertIn(story['headline'], page)
                self.assertIn(story['roof'], page)
                self.assertIn(story['mask'], page)
                self.assertNotIn('-2560.webp', page)
                self.assertEqual(re.findall(r'data-gallery-image[^>]*data-key="([^"]+)"', page),
                                 car['images'])
                self.assertNotEqual(story['design'][0], story['detail'][0])
                for chapter in ('design', 'detail'):
                    image, heading, description = story[chapter]
                    self.assertIn(image, car['images'][1:])
                    self.assertIn(f'data-open="{image}"', page)
                    self.assertIn(heading, page)
                    self.assertIn(description, page)
                for label, url in story['sources']:
                    self.assertTrue(url.startswith('https://'))
                    self.assertIn(label, page)
                    self.assertIn(f'href="{url}"', page)
                for key in car['images']:
                    self.assertIn(f'href="/collection/credits#{key}"', page)
                self.assertIn(f'href="{car["source"]}"', page)

    def test_powertrain_and_member_actions_are_readable_without_script(self):
        for slug, story in MODEL_STORIES.items():
            with self.subTest(car=slug):
                path = '/cars/' + slug
                page = unescape(self.client.get(path).get_data(as_text=True))
                components = ['engine', 'transmission', 'drive']
                for attribute in ('data-part', 'data-component'):
                    self.assertCountEqual(re.findall(attribute + r'="([^"]+)"', page), components)
                for key in components:
                    self.assertIn(f'aria-controls="component-{key}"', page)
                    self.assertIn(f'id="component-{key}" class="rv-detail">', page)
                    self.assertIn(story[key][1], page)
                self.assertEqual(page.count('href="#md-axle"'), 2 if CARS[slug]['drive'] == 'All-wheel drive' else 1)
                self.assertNotIn('action="/garage/', page)
                self.assertIn(f'href="/login?next={path}"', page)
                target = urlsplit(re.search(r'id="compare".*?href="([^"]+)"', page, re.S)[1])
                self.assertEqual(target.path, '/login')
                self.assertEqual(parse_qs(target.query), {'next': [path + '#compare']})

    def test_performance_animations_only_receive_numbers(self):
        for slug, car in CARS.items():
            with self.subTest(car=slug):
                page = unescape(self.client.get('/cars/' + slug).get_data(as_text=True))
                stats = page.split('class="sf-stats"', 1)[1].split('</dl>', 1)[0]
                values = re.findall(r'data-value="([^"]+)"', stats)
                torque = car['torque'].split()[0].replace(',', '')
                expected = [str(car['power']), torque, car['acceleration'], car['speed']]
                self.assertEqual(values, [n for n in expected if n != 'Not verified'])
                for value in values:
                    self.assertRegex(value, r'^>?\d+(?:\.\d+)?$')
                if car['acceleration'] == 'Not verified':
                    self.assertIn('<dd class="sf-unknown">Not verified</dd>', stats)

    def test_future_models_without_editorial_data_keep_basic_gallery(self):
        with patch.dict(MODEL_STORIES, clear=True):
            page = self.client.get('/cars/porsche-911-gt3').get_data(as_text=True)
            self.assertIn('nv-model-hero', page)
            self.assertIn('nv-gallery-grid', page)
            self.assertNotIn('model_story.js', page)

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

    def test_every_brand_has_a_sourced_history_and_its_own_cover(self):
        self.assertEqual(BRAND_STORIES.keys(), BRANDS.keys())
        for field in ('hero', 'headline', 'engine_title', 'description'):
            self.assertEqual(len({s[field] for s in BRAND_STORIES.values()}), len(BRANDS))
        for slug, story in BRAND_STORIES.items():
            with self.subTest(brand=slug):
                page = unescape(self.client.get('/brands/' + slug).get_data(as_text=True))
                self.assertIn('marque-' + slug, page)
                self.assertIn(story['headline'], page)
                self.assertIn(story['engine_title'], page)
                years = [m['year'] for m in story['milestones']]
                self.assertEqual(len(years), 5)
                self.assertEqual(years, sorted(set(years)))
                self.assertLessEqual(story['since'], years[0])
                self.assertIn(story['hero_year'], years)
                self.assertIn(f'href="#year-{story["hero_year"]}"', page)
                cover = ASSETS[story['hero']]['file']
                self.assertIn(cover + '-1600.jpg', page)
                if story.get('large_hero'):
                    self.assertIn(cover + '-2560.webp', page)
                    self.assertTrue((Path(app.static_folder) / (cover + '-2560.webp')).is_file())
                quote = next(q for q in ENRICHED_QUOTES if q['brand'] == slug)
                self.assertIn(quote['text'], page)
                self.assertIn(quote['role'], page)
                self.assertIn(f'cite="{quote["source"]}"', page)
                for entry in story['milestones']:
                    self.assertIn(f'id="year-{entry["year"]}" data-panel>', page)
                    self.assertTrue(entry['source'].startswith('https://'))
                    self.assertIn(f'href="{entry["source"]}"', page)
                    self.assertIn(f'href="/collection/credits#{entry["image"]}"', page)
                    self.assertIn(ASSETS[entry['image']]['creator'], page)

    def test_engine_layouts_and_model_galleries(self):
        for slug, story in BRAND_STORIES.items():
            page = unescape(self.client.get('/brands/' + slug).get_data(as_text=True))
            self.assertEqual(page.count('class="ms-powertrain"'), 2)
            self.assertCountEqual([e['car'] for e in story['engineering']],
                                  [car['slug'] for car in BY_BRAND[slug]])
            for layout in story['engineering']:
                with self.subTest(car=layout['car']):
                    car = CARS[layout['car']]
                    self.assertIn(car, BY_ENGINE[layout['guide']])
                    self.assertIn(f'href="/engines/{layout["guide"]}"', page)
                    self.assertIn(f'href="{layout["source"]}"', page)
                    self.assertIn(layout['position'], ('front', 'mid', 'rear'))
                    self.assertIn(f'data-engine="{car["engine_layout"]}"', page)
                    self.assertIn(car['drive'], page)
                    for key in car['images']:
                        self.assertIn(ASSETS[key]['file'] + '-960.webp', page)
                    self.assertIn(f'Log in to save {car["name"]} to your garage', page)

    def test_drivetrains_use_the_correct_axles_and_motors(self):
        for slug, position, awd, motors in (
                ('lamborghini-revuelto', 'mid', True, 3), ('lamborghini-huracan-sto', 'mid', False, 0),
                ('ferrari-296-gtb', 'mid', False, 1), ('bmw-m4-competition', 'front', False, 0),
                ('porsche-911-turbo-s', 'rear', True, 0), ('porsche-911-gt3', 'rear', False, 0),
                ('audi-rs6-avant', 'front', True, 0), ('audi-r8-performance', 'mid', True, 0),
                ('lotus-emira-turbo-se', 'mid', False, 0)):
            with self.subTest(car=slug):
                page = self.client.get('/brands/' + CARS[slug]['brand']).get_data(as_text=True)
                panel = page.split(f'id="layout-{slug}"', 1)[1].split('</figure>', 1)[0]
                self.assertIn(f'data-position="{position}"', panel)
                self.assertIn('translate(581 175)', panel)
                self.assertEqual('translate(161 175)' in panel, awd)
                self.assertEqual(panel.count(f'href="#ms-{slug}-motor"'), motors)
                self.assertEqual('rotate(90)' in panel, slug.startswith('lotus-'))

    def test_future_brands_without_a_story_keep_standard_template(self):
        with patch.dict(BRAND_STORIES, clear=True):
            page = self.client.get('/brands/lotus').get_data(as_text=True)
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
