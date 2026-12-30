"""HTTP and no-script contracts for the public Find Your Drive quiz."""
import os
import tempfile
import unittest
from html.parser import HTMLParser
from unittest.mock import patch
from urllib.parse import urlsplit

from sqlalchemy import event

from accounts import AccountStore
from drive_match import OPTIONS, match_drive
from garage import GarageStore

_storage = tempfile.TemporaryDirectory(prefix='nav12-drive-')
with patch.dict(os.environ, {'APP_ENV': 'development', 'DATA_DIR': _storage.name,
                             'DATABASE_URL': 'sqlite:///:memory:'}):
    from app import app


QUIZ = '/find-your-drive'
FERRARI = dict(road='coast', priority='exclusivity', engine='revs', style='elegant', dream='touring')
PORSCHE = dict(road='track', priority='handling', engine='revs', style='understated', dream='trackday')
BUGATTI = dict(road='autobahn', priority='acceleration', engine='turbo', style='futuristic', dream='speed')


class DrivePage(HTMLParser):
    def __init__(self, response):
        super().__init__()
        self.links = set()
        self.forms = []
        self.groups = []
        self.checked = []
        self.winners = []
        self.alert = False
        self.content = []
        self.feed(response.get_data(as_text=True))
        self.text = ' '.join(''.join(self.content).split())

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a' and 'href' in attrs:
            self.links.add(urlsplit(attrs['href']).path)
        if tag == 'form':
            self.forms.append((attrs.get('method', 'get').lower(), attrs.get('action', '')))
        if tag == 'fieldset':
            self.groups.append([])
        if tag == 'input' and attrs.get('type') == 'radio':
            answer = (attrs['name'], attrs['value'])
            self.groups[-1].append(answer)
            if 'checked' in attrs:
                self.checked.append(answer)
        if 'data-winner' in attrs:
            self.winners.append(attrs['data-winner'])
        if attrs.get('role') == 'alert':
            self.alert = True

    def handle_data(self, data):
        self.content.append(data)


class FindYourDriveTests(unittest.TestCase):
    def setUp(self):
        self.accounts = AccountStore('sqlite:///:memory:')
        self.addCleanup(self.accounts.close)
        self.accounts.initialize()
        self.garage = GarageStore(self.accounts)
        self.garage.initialize()
        stores = patch.dict(app.extensions, accounts=self.accounts, garage=self.garage)
        stores.start()
        self.addCleanup(stores.stop)
        self.client = app.test_client()

    def guest(self, answers=None, status=200):
        # Even a pool checkout can wake Neon when connection pre-ping is enabled.
        def reject_checkout(*args):
            self.fail('Anonymous quiz request opened a database connection')

        event.listen(self.accounts.engine, 'checkout', reject_checkout)
        try:
            response = self.client.get(QUIZ, query_string=answers)
        finally:
            event.remove(self.accounts.engine, 'checkout', reject_checkout)
        self.assertEqual(response.status_code, status)
        self.assertNotIn('Set-Cookie', response.headers)
        self.assertNotIn(b'name="csrf_token"', response.data)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertEqual(response.headers['X-Frame-Options'], 'DENY')
        self.assertEqual(response.headers['X-Content-Type-Options'], 'nosniff')
        policies = {item.strip() for item in response.headers['Content-Security-Policy'].split(';')}
        self.assertTrue({"script-src 'self'", "img-src 'self'", "object-src 'none'",
                         "frame-ancestors 'none'", "form-action 'self'"} <= policies)
        return DrivePage(response)

    def test_catalogue_and_home_link_to_a_public_native_form(self):
        for path in ('/', '/collection'):
            self.assertIn(QUIZ, DrivePage(self.client.get(path)).links, path)
        page = self.guest()
        self.assertIn(('get', QUIZ), page.forms)
        self.assertIn('/login', page.links)
        self.assertNotIn('/garage', page.links)
        self.assertEqual(len(page.groups), 5)
        for group, (name, values) in zip(page.groups, OPTIONS.items()):
            self.assertCountEqual(group, [(name, option) for option in values])
        self.assertFalse(page.checked)
        self.assertFalse(page.winners)

    def test_guest_results_include_three_explained_matches_without_javascript(self):
        for answers, slug, identity, guide in (
            (FERRARI, 'ferrari-812-superfast', 'The Traditionalist', 'na-v12'),
            (PORSCHE, 'porsche-911-gt3', 'The Purist', 'flat-six'),
            (BUGATTI, 'bugatti-chiron', 'The Speed Seeker', 'w16'),
        ):
            with self.subTest(car=slug):
                page = self.guest(answers)
                self.assertEqual(page.winners, [slug])
                self.assertIn(identity, page.text)
                self.assertIn('/engines/' + guide, page.links)
                self.assertIn(QUIZ, page.links)
                for match in match_drive(answers)['matches']:
                    self.assertIn('/cars/' + match['car']['slug'], page.links)
                    self.assertIn(match['reason'], page.text)
                    self.assertIn(str(match['score']) + '%', page.text.replace(' ', ''))

    def test_edit_restores_the_five_selections_without_storing_them(self):
        edit = self.guest(dict(PORSCHE, edit='1'))
        self.assertIn(('get', QUIZ), edit.forms)
        self.assertCountEqual(edit.checked, PORSCHE.items())
        self.assertFalse(edit.winners)
        self.assertFalse(self.guest().checked)

    def test_incomplete_invalid_and_repeated_answers_return_an_actionable_error(self):
        for args in ({'road': 'mountain'}, dict(FERRARI, engine='<script>alert(1)</script>'),
                     list(FERRARI.items()) + [('style', 'aggressive')]):
            with self.subTest(args=args):
                page = self.guest(args, 400)
                self.assertTrue(page.alert)
                self.assertIn(('get', QUIZ), page.forms)
                self.assertFalse(page.winners)
                self.assertNotIn('alert(1)', page.text)

    def test_member_nav_and_session_invalidation_still_apply(self):
        username = 'DriveMember'
        self.accounts.create_account(username, 'Disposable-drive-2026')
        self.garage.add(username, 'bugatti-chiron')
        with self.client.session_transaction() as session:
            session['username'] = username
            session['auth_version'] = app.extensions['recovery'].snapshot(username)['version']
        response = self.client.get(QUIZ, query_string=FERRARI)
        self.assertEqual(response.status_code, 200)
        page = DrivePage(response)
        self.assertIn('/garage', page.links)
        self.assertNotIn('/login', page.links)
        self.assertEqual(page.winners, ['ferrari-812-superfast'])
        self.assertEqual(self.garage.list_slugs(username), ['bugatti-chiron'])
        with self.client.session_transaction() as session:
            session['auth_version'] -= 1
        stale = self.client.get(QUIZ, query_string=FERRARI)
        self.assertEqual((stale.status_code, stale.location), (303, '/login'))
        self.assertEqual(self.client.get('/dashboard').status_code, 302)
