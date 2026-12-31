"""Guest catalogue search remains a read-only operation on the bundled records."""
import os
import re
import unittest
from html import unescape
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from sqlalchemy import event

with patch.dict(os.environ, APP_ENV='development', DATABASE_URL='sqlite:///:memory:'):
    from app import app
    from collection import CARS


class CatalogueSearchTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        engine = app.extensions['garage'].engine

        def reject_checkout(*_):
            self.fail('Catalogue search opened a database connection')

        event.listen(engine, 'checkout', reject_checkout)
        self.addCleanup(event.remove, engine, 'checkout', reject_checkout)

    def results(self, query, **filters):
        response = self.client.get('/collection', query_string=dict(q=query, **filters))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('Set-Cookie', response.headers)
        return re.findall(r'class="nv-card-link" href="/cars/([^"?]+)', response.get_data(as_text=True))

    def test_model_spellings(self):
        for slug, queries in {
            'lamborghini-huracan-sto': ['huracan', 'HURACÁN', '  Huraca\u0301n   STO ', 'hurac'],
            'porsche-911-gt3': ['Porsche GT3', 'porsche GT-3', '911GT3', 'GT3 Porsche'],
            'audi-rs6-avant': ['rs6', 'RS 6', 'Audi RS-6'],
            'jaguar-e-type': ['E Type', 'e–type', 'etype'],
            'jaguar-f-type-r': ['F Type', 'f-type r'],
            'ferrari-812-superfast': ['812', 'F152M', 'Ferrari 2017'],
            'mclaren-f1': ['F1', '1992'],
        }.items():
            for query in queries:
                with self.subTest(query=query):
                    self.assertEqual(self.results(query), [slug])

    def test_engine_and_filter_intersections(self):
        v12s = [slug for slug, car in CARS.items() if car['engine_layout'] == 'v12']
        self.assertEqual(self.results('V12'), v12s)
        self.assertEqual(self.results('V 12', engine='na-v12', powertrain='Plug-in hybrid'),
                         ['lamborghini-revuelto'])
        for query in ('flat six', 'flat-6', '992', '992.1'):
            with self.subTest(query=query):
                self.assertEqual(self.results(query), ['porsche-911-gt3', 'porsche-911-turbo-s'])
        self.assertEqual(self.results('6.5'), ['ferrari-812-superfast', 'lamborghini-revuelto'])
        self.assertEqual(self.results('huracan', brand='ferrari'), [])
        self.assertEqual(self.results('Porsche GT3', sort='match', engine='flat-six'),
                         ['porsche-911-gt3'])

    def test_no_partial_model_codes_or_empty_terms(self):
        for query in ('V1', 'GT33', 'not a car', '---'):
            with self.subTest(query=query):
                self.assertEqual(self.results(query), [])

    def test_grid_anchors_and_direct_route_from_landing_page(self):
        self.assertIn(b'href="/collection#catalogue">Explore all', self.client.get('/').data)
        page = self.client.get('/collection').get_data(as_text=True)
        self.assertIn('href="#catalogue">Browse all', page)
        ids = re.findall(r'<article class="nv-card" id="car-([^"]+)">', page)
        self.assertEqual(ids, list(CARS))
        self.assertIn('class="nv-filter-options" open', page)

    def test_return_from_car_restores_only_catalogue_state_and_targets_card(self):
        slug = 'porsche-911-turbo-s'
        ref = ('http://localhost/collection?q=Porsche&brand=porsche&engine=flat-six&character=Sports+car'
               '&powertrain=Petrol&next=https://example.org&_external=1&sort=match&_anchor=wrong')
        response = self.client.get('/cars/' + slug, headers={'Referer': ref})
        self.assertNotIn('Set-Cookie', response.headers)
        html = response.get_data(as_text=True)
        href = re.search(r'<a href="([^"]+)">Results</a>', html)[1]
        self.assertEqual(html.count(f'href="{href}"'), 2)  # Main navigation and breadcrumb.
        target = urlsplit(unescape(href))
        self.assertFalse(target.netloc)
        self.assertEqual(target.path, '/collection')
        self.assertEqual(target.fragment, 'car-' + slug)
        self.assertEqual(parse_qs(target.query), dict(q=['Porsche'], brand=['porsche'], engine=['flat-six'],
                                                     character=['Sports car'], powertrain=['Petrol'], sort=['match']))
        self.assertIn(f'id="car-{slug}"', self.client.get(target.geturl()).get_data(as_text=True))

    def test_catalogue_return_uses_public_https_origin_behind_render(self):
        with patch.dict(app.config, PRODUCTION=True):
            for source, show_results in [('https://nav12.example', True), ('http://nav12.example', False),
                                         ('https://other.example', False)]:
                with self.subTest(source=source):
                    response = self.client.get('/cars/ferrari-812-superfast', base_url='http://nav12.example',
                                               headers={'Referer': source + '/collection?q=812'})
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(b'href="/collection?q=812#car-ferrari-812-superfast"' in response.data,
                                     show_results)

    def test_direct_or_unrelated_visit_never_borrows_a_search(self):
        for source in ('', 'http://localhost/brands/ferrari?q=812', 'https://other.test/collection?q=812',
                       'http://localhost.other.test/collection?q=812', 'http://[broken/collection?q=812'):
            with self.subTest(source=source):
                res = self.client.get('/cars/ferrari-812-superfast', headers={'Referer': source})
                self.assertEqual(res.status_code, 200)
                self.assertIn(b'href="/collection#catalogue">Collection</a>', res.data)
                self.assertNotIn(b'>Results</a>', res.data)
                self.assertNotIn('Set-Cookie', res.headers)
