"""Member dashboard integration against a disposable garage."""
import os
import tempfile
import unittest
from html.parser import HTMLParser
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from flask import template_rendered
from sqlalchemy import event

from accounts import AccountStore
from collection import CARS
from garage import GarageStore, REFERENCE_GUIDES

_storage = tempfile.TemporaryDirectory(prefix='nav12-dashboard-')
with patch.dict(os.environ, {'APP_ENV': 'development', 'DATA_DIR': _storage.name,
                             'DATABASE_URL': 'sqlite:///:memory:'}):
    from app import app


class DashboardMarkup(HTMLParser):
    """Read actual calls to action, excluding the shared menu of every car and guide."""
    def __init__(self, html):
        super().__init__()
        self.links = []
        self.forms = {}
        self.form = None
        self.in_nav = False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'nav':
            self.in_nav = True
        elif not self.in_nav and tag == 'a' and 'href' in attrs:
            self.links.append(urlsplit(attrs['href']))
        elif tag == 'form' and attrs.get('action', '').startswith('/garage/'):
            self.form = {}
            self.forms[attrs['action']] = (attrs.get('method', '').lower(), self.form)
        elif self.form is not None and tag == 'input' and 'name' in attrs:
            self.form[attrs['name']] = attrs.get('value')

    def handle_endtag(self, tag):
        if tag == 'nav':
            self.in_nav = False
        elif tag == 'form':
            self.form = None


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.accounts = AccountStore('sqlite:///:memory:')
        self.addCleanup(self.accounts.close)
        self.accounts.initialize()
        self.store = GarageStore(self.accounts)
        self.store.initialize()
        extensions = patch.dict(app.extensions, accounts=self.accounts, garage=self.store)
        extensions.start()
        self.addCleanup(extensions.stop)
        self.user = 'LoungeDriver'
        self.client = self.member(self.user)

    def member(self, username):
        self.accounts.create_account(username, 'Disposable-lounge-2026')
        client = app.test_client()
        with client.session_transaction() as session:
            session['username'] = username
            session['auth_version'] = app.extensions['recovery'].snapshot(username)['version']
        return client

    def dashboard(self, client=None):
        queries = []
        view = {}

        def capture(sender, template, context, **kwargs):
            view.update(context)

        def record(conn, cursor, statement, parameters, context, executemany):
            if 'garage_favourites' in statement:
                queries.append(statement)

        event.listen(self.store.engine, 'before_cursor_execute', record)
        try:
            with template_rendered.connected_to(capture, app):
                response = (client or self.client).get('/dashboard')
        finally:
            event.remove(self.store.engine, 'before_cursor_execute', record)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertEqual(len(queries), 1, queries)
        self.assertTrue(queries[0].startswith('SELECT'))
        html = response.get_data(as_text=True)
        lounge = view['lounge']
        page = DashboardMarkup(html)
        self.assertTrue(lounge['inspiration']['verified'])
        self.assertIn(urlsplit(lounge['inspiration']['source']), page.links)
        if lounge['cars']:
            first = lounge['cars'][0]
            self.assertIn(f'data-hero="{first["slug"]}"', html)
            guide = REFERENCE_GUIDES.get(first['slug'], first['engine_layout'])
            self.assertEqual(lounge['guide'], guide)
            self.assertIn('/engines/' + guide, [link.path for link in page.links])
        else:
            self.assertIn('data-empty', html)
        links = [parse_qs(link.query).get('car') for link in page.links if link.path == '/garage/compare']
        if len(lounge['cars']) >= 2:
            pair = [car['slug'] for car in lounge['duel']]
            self.assertEqual(len(set(pair)), 2)
            self.assertEqual(pair[0], first['slug'])
            self.assertIn(lounge['duel'][1], lounge['cars'])
            self.assertIn(pair, links)
        else:
            self.assertFalse(links)
            self.assertFalse(lounge['duel'])
        return lounge, page

    def test_dashboard_requires_login_and_never_reuses_another_members_garage(self):
        guest = app.test_client().get('/dashboard')
        self.assertEqual(guest.status_code, 302)
        self.assertEqual(guest.location, '/login')
        self.store.add(self.user, 'bugatti-chiron')
        self.store.add(self.user, 'porsche-911-gt3')
        first, _ = self.dashboard()
        self.assertEqual(first['stats']['top_power']['slug'], 'bugatti-chiron')
        second, _ = self.dashboard(self.member('OtherDriver'))
        self.assertEqual(second['cars'], [])
        self.assertIsNone(second['stats']['top_power'])

    def test_save_recommendation_returns_to_a_personalised_dashboard(self):
        empty, page = self.dashboard()
        car, reason = empty['recommendations'][0]
        self.assertTrue(reason)
        path = '/garage/add/' + car['slug']
        method, fields = page.forms[path]
        self.assertEqual(method, 'post')
        self.assertEqual(fields['next'], '/dashboard')
        self.assertTrue(fields['csrf_token'])
        self.assertEqual(self.client.post(path, data={'next': '/dashboard'}).status_code, 400)
        response = self.client.post(path, data=fields)
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.location, '/dashboard')
        one, page = self.dashboard()
        self.assertEqual(one['cars'], [car])
        self.assertNotIn(path, page.forms)
        self.assertNotIn(car, [choice for choice, _ in one['recommendations']])

    def test_rank_post_moves_hero_and_updates_engine_and_duel(self):
        for slug in ('ferrari-812-superfast', 'porsche-911-gt3'):
            self.store.add(self.user, slug)
        tied, page = self.dashboard()
        self.assertIsNone(tied['stats']['favourite_brand'])
        self.store.add(self.user, 'ferrari-296-gtb')
        path = '/garage/rank/porsche-911-gt3'
        method, fields = page.forms[path]
        self.assertEqual((method, fields['position'], fields['next']), ('post', '1', '/dashboard'))
        response = self.client.post(path, data=fields)
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.location, '/dashboard')
        ranked, _ = self.dashboard()
        self.assertEqual([c['slug'] for c in ranked['cars']],
                         ['porsche-911-gt3', 'ferrari-812-superfast', 'ferrari-296-gtb'])
        self.assertEqual(ranked['stats']['favourite_brand'], 'Ferrari')

    def test_every_dream_car_in_a_full_garage(self):
        for slug in CARS:
            self.store.add(self.user, slug)
        for slug in CARS:
            with self.subTest(slug=slug):
                self.store.rank(self.user, slug, 1)
                view, page = self.dashboard()
                self.assertEqual(view['cars'][0]['slug'], slug)
                self.assertEqual(len(view['cars']), len(CARS))
                self.assertFalse(view['recommendations'])
                self.assertFalse(any(path.startswith('/garage/add/') for path in page.forms))
