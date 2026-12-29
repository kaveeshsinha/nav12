"""Run: python -m unittest discover -s tests -v. Uses disposable database storage."""
import os
import re
import json
import tempfile
import unittest
from pathlib import Path

_storage = tempfile.TemporaryDirectory(prefix='nav12-test-')
os.environ['DATA_DIR'] = _storage.name
os.environ['DATABASE_URL'] = os.environ.get('NAV12_TEST_DATABASE_URL', 'sqlite:///' + str(Path(_storage.name) / 'test.sqlite3'))
os.environ['APP_ENV'] = 'development'
from app import app, rate_buckets, account
from collection import CARS, BRANDS, ASSETS


class NaV12Tests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        rate_buckets.clear()
        self.client = app.test_client()

    def token(self, route='/login'):
        response = self.client.get(route)
        return re.search(rb'name="csrf_token" value="([^"]+)"', response.data)[1].decode()

    def member(self):
        account('TestDriver', 'Test-password-2026')
        with self.client.session_transaction() as session:
            session['username'] = 'TestDriver'
            session['auth_version'] = app.extensions['recovery'].snapshot('TestDriver')['version']

    def test_account_lifecycle_hash_duplicate_and_session(self):
        name='LifecycleDriver'
        response=self.client.post('/signup', data={'csrf_token':self.token('/signup'), 'username':name, 'password':'Test-password-2026'})
        self.assertEqual(response.status_code,302)
        saved=account(name)
        self.assertNotEqual(saved,'Test-password-2026')
        self.assertTrue(saved.startswith(('scrypt:', 'pbkdf2:')))
        duplicate=self.client.post('/signup',data={'csrf_token':self.token('/signup'),'username':name.lower(),'password':'Other-password-2026'})
        self.assertIn(b'Username already exists',duplicate.data)
        self.assertEqual(account(name),saved)
        bad=self.client.post('/login',data={'csrf_token':self.token(),'username':name,'password':'wrong'})
        self.assertIn(b'Invalid username or password.',bad.data)
        response=self.client.post('/login',data={'csrf_token':self.token(),'username':name,'password':'Test-password-2026'})
        self.assertEqual(response.location,'/dashboard')
        self.assertNotIn(b'Successfully logged in', self.client.get('/dashboard').data)
        self.assertEqual(self.client.get('/collection').status_code,200)
        token=self.token('/dashboard')
        self.assertEqual(self.client.post('/logout',data={'csrf_token':token}).status_code,302)
        self.assertEqual(self.client.get('/dashboard').status_code,302)

    def test_all_forms_reject_missing_wrong_and_stale_csrf(self):
        for path in ('/signup','/login','/logout'):
            for token in ('','wrong'):
                self.assertEqual(self.client.post(path,data={'csrf_token':token}).status_code,400)
        token=self.token()
        self.client.post('/logout',data={'csrf_token':token})
        self.assertEqual(self.client.post('/login',data={'csrf_token':token}).status_code,400)
        self.assertEqual(self.client.get('/logout').status_code,405)

    def test_auth_validation_and_rate_limit_preserved(self):
        token=self.token('/signup')
        response=self.client.post('/signup',data={'csrf_token':token,'username':'=formula','password':'short'})
        self.assertIn(b'Use 3',response.data)
        for i in range(10):
            self.assertEqual(self.client.post('/login',data={'csrf_token':token,'username':'NoSuchDriver','password':'x'}).status_code,200)
        limited=self.client.post('/login',data={'csrf_token':token,'username':'NoSuchDriver','password':'x'})
        self.assertEqual(limited.status_code,429)
        self.assertEqual(limited.headers['Retry-After'],'60')

    def test_login_does_not_reveal_which_usernames_exist(self):
        account('KnownDriver', 'Test-password-2026')
        unknown=self.client.post('/login',data={'csrf_token':self.token(),'username':'GhostDriver','password':'Wrong-password-1'})
        wrong=self.client.post('/login',data={'csrf_token':self.token(),'username':'KnownDriver','password':'Wrong-password-1'})
        self.assertEqual(unknown.status_code,wrong.status_code)
        for response in (unknown,wrong):
            self.assertIn(b'Invalid username or password.',response.data)
            self.assertNotIn(b'User not found',response.data)
            self.assertNotIn(b'Incorrect credentials',response.data)

    def test_one_client_cannot_lock_every_member_out_of_login(self):
        account('InnocentDriver', 'Test-password-2026')
        attacker=app.test_client()
        token=self.token()
        with attacker.session_transaction() as s: s['csrf_token']=token
        statuses=[attacker.post('/login',data={'csrf_token':token,'username':f'Rotate{i}','password':'x'},
                                environ_base={'REMOTE_ADDR':'198.51.100.7'}).status_code for i in range(35)]
        self.assertEqual(statuses[:30],[200]*30)
        self.assertEqual(set(statuses[30:]),{429})
        # The former site-wide cap blocked everyone after 60 attempts; other
        # addresses and members must still be able to sign in.
        for i in range(40):
            response=self.client.post('/login',data={'csrf_token':token,'username':f'Spread{i}','password':'x'},
                                      environ_base={'REMOTE_ADDR':f'203.0.113.{i}'})
            self.assertEqual(response.status_code,200)
        response=self.client.post('/login',data={'csrf_token':token,'username':'InnocentDriver','password':'Test-password-2026'},
                                  environ_base={'REMOTE_ADDR':'192.0.2.10'})
        self.assertEqual(response.location,'/dashboard')

    def test_client_ip_header_resolves_visitors_behind_proxy(self):
        from request_ip import configured_header
        self.assertEqual(configured_header(True,{}),'True-Client-IP')
        self.assertEqual(configured_header(False,{}),'')
        self.assertEqual(configured_header(True,{'CLIENT_IP_HEADER':'none'}),'')
        self.assertEqual(configured_header(False,{'CLIENT_IP_HEADER':'CF-Connecting-IP'}),'CF-Connecting-IP')
        saved=app.config['CLIENT_IP_HEADER']
        app.config['CLIENT_IP_HEADER']='True-Client-IP'
        try:
            token=self.token()
            proxy={'REMOTE_ADDR':'10.0.0.1'}
            # Every visitor shares the proxy socket address; the header separates them.
            for i in range(35):
                response=self.client.post('/login',data={'csrf_token':token,'username':f'Visitor{i}','password':'x'},
                                          environ_base=proxy,headers={'True-Client-IP':f'203.0.113.{i}'})
                self.assertEqual(response.status_code,200)
            # Malformed header values fall back to the socket address.
            statuses=[self.client.post('/login',data={'csrf_token':token,'username':f'Bad{i}','password':'x'},
                                       environ_base=proxy,headers={'True-Client-IP':'not-an-ip'}).status_code for i in range(31)]
            self.assertEqual(statuses[-1],429)
        finally:
            app.config['CLIENT_IP_HEADER']=saved

    def test_member_routes_protected(self):
        for route in ['/dashboard','/collection','/collection/credits']+[f'/brands/{slug}' for slug in BRANDS]+[f'/cars/{slug}' for slug in CARS]:
            self.assertEqual(self.client.get(route).status_code,302,route)

    def test_every_catalogue_route_renders(self):
        self.member()
        for route in ['/dashboard','/collection','/collection/credits']+[f'/brands/{slug}' for slug in BRANDS]+[f'/cars/{slug}' for slug in CARS]:
            self.assertEqual(self.client.get(route).status_code,200,route)

    def test_invalid_routes_return_404_with_recovery(self):
        self.member()
        for route in ('/brands/not-a-brand','/cars/not-a-car'):
            response=self.client.get(route)
            self.assertEqual(response.status_code,404)
            self.assertIn(b'Explore the collection',response.data)

    def test_dashboard_engine_study_and_collection_link_work(self):
        self.member()
        response=self.client.get('/dashboard')
        self.assertIn(b'nv-engine-teaser',response.data)
        self.assertIn(b'engine/engine-teaser.webp',response.data)
        self.assertIn(b'href="/engine"',response.data)
        self.assertIn(b'href="/collection"',response.data)
        self.assertIn(b'800 PS',response.data)

    def test_search_filters_counts_and_empty_state(self):
        self.member()
        cases=[('/collection',10),('/collection?q=812',1),('/collection?brand=porsche',1),('/collection?powertrain=Plug-in+hybrid',1),('/collection?character=Grand+tourer',4),('/collection?brand=ferrari&q=911',0),('/collection?brand=unknown',0)]
        for route,count in cases:
            response=self.client.get(route)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.data.count(b'<article class="nv-card">'),count,route)
            self.assertIn(f'{count} of 10 cars'.encode(),response.data)
            if count==0:self.assertIn(b'No cars match',response.data)
        self.assertIn(b'value="812"',self.client.get('/collection?q=812').data)
        self.assertNotIn(b'<script>alert(1)',self.client.get('/collection?q=%3Cscript%3Ealert(1)').data)

    def test_csp_only_expanded_for_enhanced_pages(self):
        for path in ('/healthz',):
            self.assertIn("script-src 'none'",self.client.get(path).headers['Content-Security-Policy'])
        for path in ('/login', '/signup'):
            self.assertIn("script-src 'self'", self.client.get(path).headers['Content-Security-Policy'])
        self.member()
        response=self.client.get('/collection')
        csp=response.headers['Content-Security-Policy']
        self.assertIn("script-src 'self'",csp)
        self.assertNotIn('unsafe-eval',csp)
        for policy in ("img-src 'self'", "object-src 'none'", "frame-ancestors 'none'", "form-action 'self'"):
            self.assertIn(policy,csp)
        self.assertEqual(response.headers['Cache-Control'],'no-store')
        self.assertEqual(response.headers['X-Content-Type-Options'],'nosniff')
        self.assertEqual(response.headers['X-Frame-Options'],'DENY')
        cookies=self.client.get('/login').headers.getlist('Set-Cookie')
        self.assertTrue(app.config['SESSION_COOKIE_HTTPONLY'])
        self.assertEqual(app.config['SESSION_COOKIE_SAMESITE'],'Lax')

    def test_media_files_catalogue_and_sources_integrity(self):
        self.assertEqual(len(BRANDS),10)
        for car in CARS.values():
            self.assertIn(car['brand'],BRANDS)
            self.assertTrue(car['source'].startswith('https://'))
            self.assertIsInstance(car['year'],int)
            for key in car['images']:
                self.assertIn(key,ASSETS)
        for key,asset in ASSETS.items():
            self.assertTrue(asset['license'])
            for suffix in ('-480.webp','-960.webp','-1600.webp','-1600.jpg'):
                self.assertTrue((Path(app.static_folder)/(asset['file']+suffix)).is_file(),key+suffix)

    def test_account_files_never_exposed(self):
        for path in ('/data/users.xlsx','/catalogue/users.xlsx','/static/../data/users.xlsx'):
            self.assertEqual(self.client.get(path).status_code,404)
        self.assertNotIn('USER_FILE', app.config)
        self.assertFalse((Path(_storage.name) / 'users.xlsx').exists())

    def test_public_landing_page_header_and_member_redirect(self):
        guest = self.client.get('/')
        self.assertEqual(guest.status_code, 200)
        self.assertIn("script-src 'none'", guest.headers['Content-Security-Policy'])
        for expected in (b'auth-header-login', b'auth-header-signup', b'Log in', b'Sign up',
                         b'Quote of the day', b'812 Superfast', b'911 GT3', b'Revuelto',
                         b'The V12 engine study', b'Why join the garage', b'href="/quotes"'):
            self.assertIn(expected, guest.data)
        self.member()
        member_root = self.client.get('/')
        self.assertEqual(member_root.status_code, 302)
        self.assertEqual(member_root.location, '/dashboard')

    def test_verified_quotes_catalogue_daily_rotation_and_filtering(self):
        from datetime import date
        from quotes import ENRICHED_QUOTES, QUOTES, quote_of_the_day
        self.assertGreaterEqual(len(QUOTES), 10)
        for q in ENRICHED_QUOTES:
            self.assertTrue(q['verified'])
            self.assertTrue(q['source'].startswith('https://'), q['id'])
            self.assertTrue(q['source_title'])
            self.assertTrue(q['speaker'] and q['role'] and q['text'])
            if q['brand'] is not None:
                self.assertIn(q['brand'], BRANDS)
            if q['car'] is not None:
                self.assertIn(q['car'], CARS)
            if q['photo'] is not None:
                self.assertIn(q['photo'], ASSETS)
        q1 = quote_of_the_day(date(2026, 12, 28))
        q2 = quote_of_the_day(date(2026, 12, 29))
        self.assertNotEqual(q1['id'], q2['id'])
        all_resp = self.client.get('/quotes')
        self.assertEqual(all_resp.status_code, 200)
        self.assertIn("script-src 'none'", all_resp.headers['Content-Security-Policy'])
        self.assertEqual(all_resp.data.count(b'<article class="nv-quote-card'), len(ENRICHED_QUOTES))
        ferrari_resp = self.client.get('/quotes?brand=ferrari')
        self.assertEqual(ferrari_resp.status_code, 200)
        self.assertIn(b'Enzo Ferrari', ferrari_resp.data)
        self.assertNotIn(b'Ferry Porsche', ferrari_resp.data)
        heritage_resp = self.client.get('/quotes?brand=heritage')
        self.assertEqual(heritage_resp.status_code, 200)
        self.assertIn(b'Henry Ford', heritage_resp.data)
        fallback_resp = self.client.get('/quotes?brand=not-a-brand')
        self.assertEqual(fallback_resp.data.count(b'<article class="nv-quote-card'), len(ENRICHED_QUOTES))

    def test_unified_auth_tabs_auto_login_on_signup_and_safe_next_redirects(self):
        gated = self.client.get('/cars/ferrari-812-superfast')
        self.assertEqual(gated.status_code, 302)
        self.assertEqual(gated.location, '/login?next=/cars/ferrari-812-superfast')
        login_page = self.client.get(gated.location)
        self.assertEqual(login_page.status_code, 200)
        self.assertIn(b'nv-auth-tabs', login_page.data)
        self.assertIn(b'Back to home', login_page.data)
        self.assertIn(b'/signup?next=/cars/ferrari-812-superfast', login_page.data)
        signup_token = self.token('/signup?next=/cars/ferrari-812-superfast')
        created = self.client.post('/signup', data={
            'csrf_token': signup_token,
            'username': 'InstantDriver',
            'password': 'Instant-password-2026',
            'next': '/cars/ferrari-812-superfast',
        })
        self.assertEqual(created.status_code, 302)
        self.assertEqual(created.location, '/cars/ferrari-812-superfast')
        # Signed in immediately after signup without a separate login POST.
        self.assertEqual(self.client.get('/cars/ferrari-812-superfast').status_code, 200)
        self.client.post('/logout', data={'csrf_token': self.token('/dashboard')})
        # Malicious or loop next targets always fall back safely to /dashboard.
        for unsafe in ('https://evil.example/phish', '//evil.example', '/\\evil.example',
                       '/%2fevil.example', '/login', '/signup', '/logout'):
            with self.subTest(unsafe=unsafe):
                resp = self.client.post('/login', data={
                    'csrf_token': self.token('/login'),
                    'username': 'InstantDriver',
                    'password': 'Instant-password-2026',
                    'next': unsafe,
                })
                self.assertEqual(resp.status_code, 302)
                self.assertEqual(resp.location, '/dashboard')
                self.client.post('/logout', data={'csrf_token': self.token('/dashboard')})


if __name__=='__main__': unittest.main()

