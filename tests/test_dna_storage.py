"""The quiz stays public. Only a member's explicit POST may change Driver DNA."""
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from flask import template_rendered
from sqlalchemy import event
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable
from werkzeug.datastructures import MultiDict

from accounts import AccountStore
from garage import GarageStore, dna_answers

with patch.dict(os.environ, {'APP_ENV': 'development', 'DATABASE_URL': 'sqlite:///:memory:'}):
    from app import app


PROFILE = '/garage/driver-dna'
SAVE, DELETE = PROFILE + '/save', PROFILE + '/delete'
FERRARI = dict(road='coast', priority='exclusivity', engine='revs', style='elegant', dream='touring')
PORSCHE = dict(road='track', priority='handling', engine='revs', style='understated', dream='trackday')
TOKEN = 'driver-dna-test-csrf'


class DriverDNAStorageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix='nav12-dna-')
        self.addCleanup(directory.cleanup)
        self.url = 'sqlite:///' + str(Path(directory.name) / 'accounts.sqlite3')
        self.accounts = AccountStore(self.url)
        self.addCleanup(self.accounts.close)
        self.accounts.initialize()
        self.store = GarageStore(self.accounts)
        self.store.initialize()
        extensions = patch.dict(app.extensions, accounts=self.accounts, garage=self.store)
        extensions.start()
        self.addCleanup(extensions.stop)
        self.username = 'DriverOne'
        self.client = self.member(self.username)

    def member(self, name):
        self.accounts.create_account(name, 'Disposable-driver-password')
        client = app.test_client()
        with client.session_transaction() as session:
            session['username'] = name
            session['auth_version'] = app.extensions['recovery'].snapshot(name)['version']
            session['csrf_token'] = TOKEN
        return client

    def post(self, path, data, client=None):
        response = (client or self.client).post(path, data=dict(data, csrf_token=TOKEN))
        self.assertEqual((response.status_code, response.location), (303, PROFILE))

    def test_only_owner_can_save_replace_or_remove_and_ranks_stay_intact(self):
        other = self.member('DriverTwo')
        cars = ['bugatti-chiron', 'porsche-911-gt3']
        for car in cars:
            self.store.add(self.username, car)
        self.post(SAVE, dict(FERRARI, username='DriverTwo', next='//example.org'))
        self.assertEqual(self.store.load_dna('DRIVERONE'), FERRARI)
        self.assertIsNone(self.store.load_dna('DriverTwo'))
        self.client.get('/find-your-drive', query_string=PORSCHE)
        self.assertEqual(self.store.load_dna(self.username), FERRARI)
        self.post(SAVE, FERRARI, other)
        self.post(SAVE, PORSCHE)
        self.post(SAVE, PORSCHE)
        self.assertEqual(self.store.load_dna(self.username), PORSCHE)
        self.post(DELETE, {'username': 'DriverTwo'})
        self.post(DELETE, {})
        self.assertIsNone(self.store.load_dna(self.username))
        self.assertEqual(self.store.load_dna('DriverTwo'), FERRARI)
        self.assertEqual(self.store.list_slugs(self.username), cars)

    def test_schema_upgrade_and_two_connections_keep_one_complete_set_of_answers(self):
        self.assertEqual(set(dna_answers.c.keys()), {'user_id', *FERRARI})
        ddl = str(CreateTable(dna_answers).compile(dialect=postgresql.dialect()))
        self.assertIn('PRIMARY KEY (user_id)', ddl)
        self.assertIn('REFERENCES users (id) ON DELETE CASCADE', ddl)
        self.store.add(self.username, 'bugatti-chiron')
        original = self.accounts.read_hash(self.username)
        dna_answers.drop(self.accounts.engine)  # Existing garage from before Driver DNA
        self.store.initialize()
        other = AccountStore(self.url)
        self.addCleanup(other.close)
        second = GarageStore(other)
        writes = [(self.store, FERRARI), (second, PORSCHE)] * 4
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda pair: pair[0].save_dna(self.username, pair[1]), writes))
        saved = second.load_dna(self.username)
        self.assertIn(saved, (PORSCHE, FERRARI))
        other.close()
        second.initialize()
        self.assertEqual(second.load_dna(self.username), saved)
        self.assertEqual(second.list_slugs(self.username), ['bugatti-chiron'])
        self.assertEqual(other.read_hash(self.username), original)

    def test_members_do_not_share_saved_answers_or_rank_one_in_a_shared_app_context(self):
        other = self.member('DriverTwo')
        self.post(SAVE, FERRARI)
        self.post(SAVE, PORSCHE, other)
        self.store.add(self.username, 'bugatti-chiron')
        with app.app_context():
            first = self.client.get(PROFILE)
            second = other.get(PROFILE)
        self.assertIn(b'data-profile="ferrari-812-superfast"', first.data)
        self.assertIn(b'data-comparison="split"', first.data)
        self.assertIn(b'data-profile="porsche-911-gt3"', second.data)
        self.assertIn(b'data-comparison="empty"', second.data)

    def test_guest_csrf_and_stale_sessions_cannot_mutate_a_profile(self):
        self.store.save_dna(self.username, FERRARI)
        guest = app.test_client()
        self.assertEqual(guest.get(PROFILE).location, '/login?next=' + PROFILE)
        with guest.session_transaction() as session:
            session['csrf_token'] = TOKEN
        for path in (SAVE, DELETE):
            self.assertEqual(self.client.get(path).status_code, 405)
            for token in ('', 'wrong'):
                response = self.client.post(path, data=dict(PORSCHE, csrf_token=token))
                self.assertEqual(response.status_code, 400)
            response = guest.post(path, data=dict(PORSCHE, csrf_token=TOKEN))
            self.assertEqual((response.status_code, response.location), (302, '/login'))
        for method, path in (('GET', PROFILE), ('POST', SAVE), ('POST', DELETE)):
            with self.client.session_transaction() as session:
                session.update(username=self.username, auth_version=-1, csrf_token=TOKEN)
            stale = self.client.open(path, method=method, data=dict(PORSCHE, csrf_token=TOKEN))
            self.assertEqual((stale.status_code, stale.location), (303, '/login'))
        self.assertEqual(self.store.load_dna(self.username), FERRARI)

    def test_invalid_or_duplicate_values_never_replace_previous_answers(self):
        self.post(SAVE, FERRARI)
        repeated = MultiDict(PORSCHE)
        repeated.add('road', 'coast')
        for values in (repeated, {'road': 'coast'}, dict(PORSCHE, engine='unknown')):
            values['csrf_token'] = TOKEN
            response = self.client.post(SAVE, data=values)
            self.assertEqual(response.status_code, 400)
            self.assertEqual(self.store.load_dna(self.username), FERRARI)

    def test_profile_and_heart_are_recomputed_per_request_even_for_empty_garage(self):
        def capture(sender, template, context, **kwargs):
            view.update(context)

        def read():
            view.clear()
            with template_rendered.connected_to(capture, app):
                response = self.client.get(PROFILE)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers['Cache-Control'], 'no-store')
            self.assertIn("script-src 'self'", response.headers['Content-Security-Policy'])

        view = {}
        read()
        self.assertIsNone(view['driver_dna'])
        self.assertIsNone(view['heart'])
        self.post(SAVE, FERRARI)
        read()
        self.assertEqual(view['driver_dna']['answers'], FERRARI)
        self.assertIsNone(view['reflection'])
        self.store.add(self.username, 'bugatti-chiron')
        self.store.add(self.username, 'ferrari-812-superfast')
        read()
        self.assertEqual(view['heart']['slug'], 'bugatti-chiron')
        self.assertTrue(view['reflection'])
        self.store.rank(self.username, 'ferrari-812-superfast', 1)
        read()
        self.assertEqual(view['heart'], view['driver_dna']['matches'][0]['car'])
        self.post(DELETE, {})
        read()
        self.assertIsNone(view['driver_dna'])
        self.assertEqual(view['heart']['slug'], 'ferrari-812-superfast')

    def test_read_scope_one_lookup_per_relevant_member_page_none_for_guests(self):
        public = ['/collection?sort=match', '/find-your-drive', '/brands/ferrari',
                  '/cars/ferrari-812-superfast', '/engines/na-v12']
        self.post(SAVE, FERRARI)
        with patch.object(self.store, 'load_dna', wraps=self.store.load_dna) as lookup:
            for path in (PROFILE, '/dashboard', '/garage', *public):
                with self.subTest(path=path):
                    lookup.reset_mock()
                    self.assertEqual(self.client.get(path).status_code, 200)
                    lookup.assert_called_once_with(self.username)
            lookup.reset_mock()
            for path in ('/quotes', '/engines', '/account/security', '/garage/compare-engines'):
                self.assertEqual(self.client.get(path).status_code, 200)
            self.post(DELETE, {})
            lookup.assert_not_called()

        def reject_checkout(*args):
            self.fail('Anonymous catalogue access attempted a database connection')

        guest = app.test_client()
        event.listen(self.store.engine, 'checkout', reject_checkout)
        try:
            for path in public:
                response = guest.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn('Set-Cookie', response.headers)
        finally:
            event.remove(self.store.engine, 'checkout', reject_checkout)

    def test_storage_failure_yields_generic_error_without_recursing(self):
        dna_answers.drop(self.store.engine)
        for path in (PROFILE, '/collection', SAVE, DELETE):
            response = (self.client.post(path, data=dict(PORSCHE, csrf_token=TOKEN))
                        if path in (SAVE, DELETE) else self.client.get(path))
            self.assertEqual(response.status_code, 503)
            self.assertNotIn(b'driver_dna_answers', response.data)
            self.assertNotIn(b'sqlite', response.data)
