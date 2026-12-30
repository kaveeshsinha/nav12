"""Check server-rendered catalogue ordering, match scores and model explanations."""
import os
import re
import unittest
from html import unescape
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from accounts import AccountStore
from collection import CARS
from driver_profile import build_profile
from garage import GarageStore

with patch.dict(os.environ, APP_ENV='development', DATABASE_URL='sqlite:///:memory:'):
    from app import app


FERRARI = dict(road='coast', priority='exclusivity', engine='revs', style='elegant', dream='touring')
PORSCHE = dict(road='track', priority='handling', engine='revs', style='understated', dream='trackday')
BUGATTI = dict(road='autobahn', priority='acceleration', engine='turbo', style='futuristic', dream='speed')


def cards(html):
    return re.findall(r'class="nv-card-link" href="/cars/([^"]+)"', html)


def scores(html):
    return [int(value) for value in re.findall(r'class="nv-dna-badge" data-match-score="(\d+)"', html)]


class DriverDNACatalogueTests(unittest.TestCase):
    def setUp(self):
        accounts = AccountStore('sqlite:///:memory:')
        self.addCleanup(accounts.close)
        accounts.initialize()
        self.store = GarageStore(accounts)
        self.store.initialize()
        stores = patch.dict(app.extensions, accounts=accounts, garage=self.store)
        stores.start()
        self.addCleanup(stores.stop)
        self.user = 'CatalogueDriver'
        accounts.create_account(self.user, 'Temporary-matching-2026')
        self.client = app.test_client()
        with self.client.session_transaction() as session:
            session['username'] = self.user
            session['auth_version'] = app.extensions['recovery'].snapshot(self.user)['version']
            session['csrf_token'] = 'catalogue-fixture'

    def save(self, answers):
        response = self.client.post('/garage/driver-dna/save', data=dict(answers, csrf_token='catalogue-fixture'))
        self.assertEqual(response.status_code, 303)
        return build_profile(answers)

    def page(self, path, **query):
        response = self.client.get(path, query_string=query)
        self.assertEqual(response.status_code, 200)
        return unescape(response.get_data(as_text=True))

    def test_profile_sort_preserves_quiz_ties_and_default_order_is_unchanged(self):
        for answers in (FERRARI, PORSCHE):
            profile = self.save(answers)
            ordered = self.page('/collection', sort='match')
            self.assertIn('Best match for me', ordered)
            self.assertIn('href="/garage/driver-dna"', ordered)
            self.assertEqual(cards(ordered), [row['car']['slug'] for row in profile['matches']])
            self.assertEqual(scores(ordered), [row['score'] for row in profile['matches']])
            for query in ({}, {'sort': 'unknown'}):
                natural = self.page('/collection', **query)
                self.assertEqual(cards(natural), list(CARS))
                self.assertEqual(scores(natural), [profile['by_slug'][slug]['score'] for slug in CARS])

    def test_sort_and_filters_compose_and_can_be_reset_independently(self):
        profile = self.save(BUGATTI)
        filters = dict(q='911', engine='flat-six', brand='porsche', powertrain='Petrol')
        for sort in ('catalogue', 'match'):
            page = self.page('/collection', sort=sort, **filters)
            if sort == 'match':
                self.assertIn('name="sort" value="match"', page)
                self.assertIn('href="/collection?sort=match#catalogue">Reset filters', page)
            else:
                self.assertEqual(cards(page), ['porsche-911-gt3', 'porsche-911-turbo-s'])
            orders = dict(re.findall(r'data-order="([^"]+)" href="([^"]+)"', page))
            self.assertEqual(set(orders), {'catalogue', 'match'})
            for mode, href in orders.items():
                expected = dict(filters, sort='match') if mode == 'match' else filters
                self.assertEqual(parse_qs(urlsplit(href).query), {k: [v] for k, v in expected.items()})
        pair = [row for row in profile['matches'] if row['car']['brand'] == 'porsche']
        self.assertEqual(cards(page), [row['car']['slug'] for row in pair])
        self.assertEqual(scores(page), [row['score'] for row in pair])
        empty = self.page('/collection', sort='match', character='Grand tourer', q='812', brand='porsche')
        self.assertIn('No cars match this selection', empty)
        self.assertFalse(cards(empty))

    def test_all_models_explain_their_own_scores_and_keep_related_matches_separate(self):
        profile = self.save(FERRARI)
        self.assertEqual(len(profile['matches']), 24)
        for slug, match in profile['by_slug'].items():
            with self.subTest(slug=slug):
                html = self.page('/cars/' + slug)
                self.assertIn('href="#driver-match"', html)
                self.assertIn(f'id="driver-match" data-match-score="{match["score"]}"', html)
                panel = html.split('id="driver-match"', 1)[1].split('</details>', 1)[0]
                self.assertIn('Why this car suits you', panel)
                self.assertIn(match['reason'], panel)
                self.assertIn(match['explanation'], panel)
                for row in match['breakdown']:
                    self.assertIn(f'<th scope="row">{row["label"]}</th>', panel)
                    self.assertIn(f'--fit:{row["fit"]}%', panel)
                    self.assertIn(f'<td>{row["weight"]}%</td>', panel)
                self.assertEqual(len(cards(html)), 3)
                self.assertEqual(scores(html), [profile['by_slug'][key]['score'] for key in cards(html)])
        for path in ('/brands/ferrari', '/engines/na-v12'):
            html = self.page(path)
            self.assertTrue(cards(html))
            self.assertEqual(scores(html), [profile['by_slug'][key]['score'] for key in cards(html)])

    def test_guest_unprofiled_and_deleted_states_do_not_show_a_match(self):
        self.assertNotIn('Best match for me', self.page('/collection', sort='match'))
        self.save(PORSCHE)
        guest = app.test_client()
        self.assertFalse(scores(guest.get('/collection?sort=match').get_data(as_text=True)))
        self.store.delete_dna(self.user)
        for client in (guest, self.client):
            html = client.get('/collection?sort=match').get_data(as_text=True)
            self.assertEqual(cards(html), list(CARS))
            self.assertFalse(scores(html))
            self.assertNotIn('Best match for me', html)
            self.assertNotIn('driver-match', client.get('/cars/porsche-911-gt3').get_data(as_text=True))
