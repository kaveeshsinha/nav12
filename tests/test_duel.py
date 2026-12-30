"""Member comparison markup, published readings and garage isolation."""
import os
import tempfile
import unittest
from html.parser import HTMLParser
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from sqlalchemy import event

from accounts import AccountStore
from collection import ASSETS, CARS, SHOWROOMS
from garage import GarageStore

_storage = tempfile.TemporaryDirectory(prefix='nav12-duel-')
with patch.dict(os.environ, {'APP_ENV': 'development', 'DATA_DIR': _storage.name,
                             'DATABASE_URL': 'sqlite:///:memory:'}):
    from app import app


class DuelMarkup(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.contenders = []
        self.art = []
        self.photos = []
        self.links = []
        self.engine_pairs = []
        self.metric = None
        self.metrics = {}
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'data-contender' in attrs:
            self.contenders.append(attrs['data-contender'])
        if attrs.get('id', '').startswith('art-'):
            self.art.append(attrs['id'][4:])
        if tag == 'image':
            self.photos.append(attrs['href'])
        if tag == 'a' and 'href' in attrs:
            target = urlsplit(attrs['href'])
            self.links.append(target.path)
            if target.path == '/garage/compare-engines' and target.query:
                self.engine_pairs.append(parse_qs(target.query))
        if 'data-metric' in attrs:
            self.metric = attrs['data-metric']
            self.metrics.setdefault(self.metric, [])
        if 'data-reading' in attrs:
            self.metrics[self.metric].append((attrs['data-reading'], attrs['data-value']))


class DuelTests(unittest.TestCase):
    def setUp(self):
        accounts = AccountStore('sqlite:///:memory:')
        self.addCleanup(accounts.close)
        accounts.initialize()
        self.store = GarageStore(accounts)
        self.store.initialize()
        extensions = patch.dict(app.extensions, accounts=accounts, garage=self.store)
        extensions.start()
        self.addCleanup(extensions.stop)
        self.username = 'DuelDriver'
        accounts.create_account(self.username, 'Duel-test-password')
        self.client = app.test_client()
        with self.client.session_transaction() as session:
            session['username'] = self.username
            session['auth_version'] = app.extensions['recovery'].snapshot(self.username)['version']
        for slug in CARS:
            self.store.add(self.username, slug)

    def compare(self, slugs):
        response = self.client.get('/garage/compare', query_string=[('car', slug) for slug in slugs])
        self.assertEqual(response.status_code, 200)
        return response

    def test_all_cars_use_selected_artwork_order_and_published_figures(self):
        # Reverse the saved order to catch accidental sorting by garage rank.
        cars = list(reversed(CARS))
        for index in range(0, len(cars), 4):
            slugs = cars[index:index + 4]
            if len(slugs) == 1:
                slugs.append(cars[0])
            with self.subTest(cars=slugs):
                html = self.compare(slugs).get_data(as_text=True)
                page = DuelMarkup(html)
                self.assertEqual(page.contenders, slugs)
                self.assertCountEqual(page.art, slugs)
                self.assertEqual(len(page.photos), len(slugs))
                self.assertEqual(set(page.metrics), {'power', 'torque', 'acceleration', 'speed'})
                for readings in page.metrics.values():
                    self.assertEqual([slug for slug, _ in readings], slugs)
                figures = {key: dict(rows) for key, rows in page.metrics.items()}
                for slug in slugs:
                    car = CARS[slug]
                    photo = ASSETS[SHOWROOMS[slug]['photo']]['file']
                    self.assertTrue(any(src.startswith(f'/static/{photo}-') for src in page.photos))
                    self.assertIn(f'/cars/{slug}', page.links)
                    self.assertEqual(float(figures['power'][slug]), car['power'])
                    torque = int(car['torque'].split()[0].replace(',', ''))
                    self.assertEqual(float(figures['torque'][slug]), torque)
                    self.assertEqual(float(figures['speed'][slug]), int(car['speed'].lstrip('>')))
                    if car['speed'].startswith('>'):
                        self.assertIn('&gt;' + car['speed'][1:], html)
                    if car['acceleration'] == 'Not verified':
                        self.assertEqual(figures['acceleration'][slug], '')
                        self.assertIn('Not verified', html)
                    else:
                        self.assertEqual(float(figures['acceleration'][slug]), float(car['acceleration']))

    def test_comparison_is_private_read_only_and_uses_one_garage_query(self):
        queries = []

        def capture(conn, cursor, statement, parameters, context, executemany):
            if 'garage_favourites' in statement:
                queries.append(statement)

        event.listen(self.store.engine, 'before_cursor_execute', capture)
        try:
            response = self.compare(['bugatti-chiron', 'mclaren-f1', 'jaguar-e-type'])
        finally:
            event.remove(self.store.engine, 'before_cursor_execute', capture)
        self.assertEqual(len(queries), 1, queries)
        self.assertTrue(queries[0].startswith('SELECT'))
        self.assertEqual(self.store.list_slugs(self.username), list(CARS))
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertIn("script-src 'self'", response.headers['Content-Security-Policy'])
        self.assertIn(b'/static/garage/duel.css', response.data)
        self.assertIn(b'/static/garage/duel.js', response.data)
        self.assertIn(b'<table class="nv-garage-table">', response.data)
        page = DuelMarkup(response.get_data(as_text=True))
        self.assertEqual([value for _, value in page.metrics['acceleration']], ['', '', ''])

    def test_engine_pair_requires_two_exact_reference_cars(self):
        for slugs, pairs in [
            (['porsche-911-gt3', 'ferrari-812-superfast'], [{'left': ['flat-six'], 'right': ['na-v12']}]),
            (['porsche-911-turbo-s', 'ferrari-812-superfast'], []),
            (['ferrari-812-superfast', 'bugatti-chiron', 'porsche-911-gt3'], []),
        ]:
            with self.subTest(cars=slugs):
                page = DuelMarkup(self.compare(slugs).get_data(as_text=True))
                self.assertEqual(page.engine_pairs, pairs)
