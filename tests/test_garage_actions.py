"""Progressive favourite actions and the shared navigation count."""
import os
import unittest
from unittest.mock import patch

from flask import template_rendered
from sqlalchemy import select

from accounts import AccountStore, StorageUnavailable
from collection import CARS
from garage import GarageStore, favourites

with patch.dict(os.environ, APP_ENV='development', DATABASE_URL='sqlite:///:memory:'):
    from app import app


class GarageActionTests(unittest.TestCase):
    def setUp(self):
        accounts = AccountStore('sqlite:///:memory:')
        self.addCleanup(accounts.close)
        accounts.initialize()
        self.store = GarageStore(accounts)
        self.store.initialize()
        self.enterContext(patch.dict(app.extensions, accounts=accounts, garage=self.store))
        self.user = 'TestDriver'
        accounts.create_account(self.user, 'ExamplePassword')
        self.client = app.test_client()
        with self.client.session_transaction() as session:
            session['username'] = self.user
            session['auth_version'] = app.extensions['recovery'].snapshot(self.user)['version']
            session['csrf_token'] = 'member-token'
        self.slugs = list(CARS)

    def post(self, action, slug, accept='application/json', **fields):
        return self.client.post(f'/garage/{action}/{slug}', headers={'Accept': accept},
                                data={'csrf_token': 'member-token', **fields})

    def test_save_and_undo_across_catalogue(self):
        for position, slug in enumerate(self.slugs, 1):
            response = self.post('add', slug)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers['Cache-Control'], 'no-store')
            self.assertEqual(response.json, dict(slug=slug, saved=True, count=position,
                                                 position=position, changed=True))
        for position in (1, len(CARS) // 2, len(CARS)):
            slug = self.slugs[position - 1]
            removal = self.post('remove', slug).json
            self.assertEqual(removal, dict(slug=slug, saved=False, count=len(CARS) - 1,
                                           position=position, changed=True))
            restored = self.post('add', slug, restore_position=removal['position']).json
            self.assertEqual(restored, dict(slug=slug, saved=True, count=len(CARS),
                                            position=position, changed=True))
            self.assertEqual(self.store.list_slugs(self.user), self.slugs)
            with self.store.engine.connect() as db:
                ranks = db.scalars(select(favourites.c.rank).order_by(favourites.c.rank))
                self.assertEqual(list(ranks), list(range(1, len(CARS) + 1)))

    def test_repeated_actions_are_idempotent_and_undo_handles_other_removals(self):
        first, second = self.slugs[:2]
        self.post('add', first)
        self.post('add', second)
        self.assertEqual(self.post('add', second, restore_position=1).json,
                         dict(slug=second, saved=True, changed=False, count=2, position=2))
        removed = self.post('remove', second).json
        self.assertEqual(self.post('remove', second).json,
                         dict(slug=second, saved=False, changed=False, count=1, position=None))
        self.post('remove', first)
        self.assertEqual(self.post('add', second, restore_position=removed['position']).json,
                         dict(slug=second, saved=True, changed=True, count=1, position=1))

    def test_invalid_restore_never_changes_the_garage(self):
        slug = self.slugs[0]
        for value in ('', 'none', '1.5', '0', '-1', str(len(CARS) + 1), ['1', '2']):
            with self.subTest(value=value):
                self.assertEqual(self.post('add', slug, restore_position=value).status_code, 400)
        self.assertEqual(self.post('add', 'unknown-car').status_code, 404)
        self.assertEqual(self.store.list_slugs(self.user), [])

    def test_json_requires_a_valid_member_and_csrf(self):
        slug = self.slugs[0]
        for action in ('add', 'remove'):
            self.assertEqual(self.post(action, slug, csrf_token='wrong').status_code, 400)
        with self.client.session_transaction() as session:
            session['auth_version'] += 1
        stale = self.post('add', slug)
        self.assertEqual((stale.status_code, stale.location), (303, '/login'))
        with self.client.session_transaction() as session:
            session['csrf_token'] = 'member-token'
        for action in ('add', 'remove'):
            guest = self.post(action, slug)
            self.assertEqual((guest.status_code, guest.location), (302, '/login'))
        self.assertEqual(self.store.list_slugs(self.user), [])

    def test_form_redirects_and_rank_protocol_are_preserved(self):
        slug = self.slugs[0]
        for action, accept in [('add', '*/*'), ('rank', 'application/json'), ('remove', 'text/html')]:
            response = self.post(action, slug, accept=accept, position=1, next='/collection?q=812')
            self.assertEqual((response.status_code, response.location), (303, '/collection?q=812'))

    def test_member_count_is_loaded_only_on_relevant_successful_gets(self):
        self.store.add(self.user, self.slugs[0])
        view = {}

        def capture(sender, template, context, **kwargs):
            view.update(context)

        with template_rendered.connected_to(capture, app), patch.object(
                self.store, 'list_slugs', wraps=self.store.list_slugs) as lookup:
            for path in ('/quotes', '/account/security', '/account/change-password', '/collection', '/garage'):
                self.assertEqual(self.client.get(path).status_code, 200)
                self.assertEqual(view['garage_count'], 1)
                lookup.assert_called_once_with(self.user)
                lookup.reset_mock()
            self.assertEqual(self.client.get('/cars/no-such-car').status_code, 404)
            self.assertEqual(self.client.get('/garage/compare').status_code, 400)
            self.assertEqual(self.client.get('/engine').status_code, 200)
            guest = app.test_client()
            for path in ('/quotes', '/collection', '/brands/ferrari'):
                self.assertNotIn('Set-Cookie', guest.get(path).headers)
            lookup.assert_not_called()
            lookup.side_effect = StorageUnavailable('offline')
            self.assertEqual(self.client.get('/account/security').status_code, 200)
            self.assertIsNone(view['garage_count'])
            lookup.assert_called_once_with(self.user)
            lookup.reset_mock()
            self.assertEqual(self.client.get('/garage').status_code, 503)
            lookup.assert_called_once_with(self.user)
