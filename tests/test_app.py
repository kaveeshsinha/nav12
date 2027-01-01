"""Run: python -m unittest discover -s tests -v. Uses disposable database storage."""
import os
import re
import json
import tempfile
import unittest
from html import unescape
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from sqlalchemy import event

_storage = tempfile.TemporaryDirectory(prefix='nav12-test-')
os.environ['DATA_DIR'] = _storage.name
os.environ['DATABASE_URL'] = os.environ.get('NAV12_TEST_DATABASE_URL', 'sqlite:///' + str(Path(_storage.name) / 'test.sqlite3'))
os.environ['APP_ENV'] = 'development'
from app import app, rate_buckets, account
from collection import CARS, BRANDS, ASSETS, ENGINES

CATALOGUE_ROUTES = [
    '/collection', '/collection?q=812', '/collection/credits', '/engines',
    *(f'/brands/{slug}' for slug in BRANDS),
    *(f'/cars/{slug}' for slug in CARS),
    *(f'/engines/{slug}' for slug in ENGINES),
]


class NaV12Tests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        rate_buckets.clear()
        self.client = app.test_client()

    def token(self, route='/login'):
        response = self.client.get(route)
        return re.search(rb'name="csrf_token" value="([^"]+)"', response.data)[1].decode()

    def guest_save_links(self, response):
        html = response.get_data(as_text=True)
        links = re.findall(r'<a class="nv-favourite-button" href="([^"]+)"', html)
        self.assertTrue(links, 'Missing guest save link')
        return [unescape(link) for link in links]

    def assert_catalogue_headers(self, response):
        csp = response.headers['Content-Security-Policy']
        directives = {item.strip() for item in csp.split(';')}
        for policy in ("script-src 'self'", "img-src 'self'", "object-src 'none'",
                       "frame-ancestors 'none'", "form-action 'self'"):
            self.assertIn(policy, directives)
        self.assertNotIn('unsafe-eval', csp)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertEqual(response.headers['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(response.headers['X-Frame-Options'], 'DENY')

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
        for route in ('/dashboard', '/garage', '/garage/compare', '/account/security',
                      '/account/change-password'):
            with self.subTest(route=route):
                response = self.client.get(route)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(urlsplit(response.location).path, '/login')

    def test_guest_catalogue_needs_no_database_or_session_cookie(self):
        # Garage, account and recovery reads share this engine. Even checking out
        # a connection can wake Neon because the production pool uses pre-ping.
        engine = app.extensions['garage'].engine

        def unexpected_checkout(*args):
            self.fail('Guest catalogue request accessed the database')

        event.listen(engine, 'checkout', unexpected_checkout)
        self.addCleanup(event.remove, engine, 'checkout', unexpected_checkout)
        for route in CATALOGUE_ROUTES:
            with self.subTest(route=route):
                response = self.client.get(route)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn('Set-Cookie', response.headers)
                self.assertNotIn(b'name="csrf_token"', response.data)
                self.assertIn(b'href="/static/garage/garage.css"', response.data)
                self.assertRegex(response.data, rb'class="nv-path-line"[^>]*>\s*<a href="/">Home</a>')
                self.assertNotIn(b'Your garage', response.data)
                self.assert_catalogue_headers(response)

    def test_guest_save_links_keep_the_current_page_and_filters(self):
        for route in ('/collection', '/collection?q=812&brand=ferrari', '/brands/ferrari',
                      '/cars/ferrari-812-superfast', '/engines/v12'):
            with self.subTest(route=route):
                response = self.client.get(route)
                html = response.get_data(as_text=True)
                self.assertIn('aria-label="Log in to save 812 Superfast to your garage"', html)
                self.assertIn('Save to garage', html)
                self.assertNotIn('action="/garage/', html)
                for index, href in enumerate(self.guest_save_links(response)):
                    target = urlsplit(href)
                    self.assertEqual(target.path, '/login')
                    destination, = parse_qs(target.query)['next']
                    path, _, anchor = destination.partition('#')
                    self.assertEqual(path, route)
                    if index == 0 and route.startswith('/cars/'):
                        self.assertEqual(anchor, '')  # Main save control is already on the cover.
                    else:
                        self.assertIn(anchor.removeprefix('save-'), CARS)
                        self.assertTrue(anchor.startswith('save-'))

    def test_car_context_follows_a_guest_through_both_account_tabs(self):
        for slug, car in CARS.items():
            for path, target in (('/login', '/cars/' + slug),
                                 ('/signup', f"/brands/{car['brand']}#save-{slug}")):
                with self.subTest(model=slug, tab=path):
                    response = self.client.get(path, query_string={'next': target})
                    html = unescape(response.get_data(as_text=True))
                    self.assertIn(f'name="next" value="{target}"', html)
                    self.assertIn(f"<strong>{car['name']}</strong>", html)
                    self.assertIn(ASSETS[car['images'][0]]['file'] + '-960.webp', html)
                    self.assertNotIn('data-auth-slide', html)
        for target in ('/cars/missing-car', '//example.org/#save-ferrari-812-superfast', '/garage'):
            response = self.client.get('/login', query_string={'next': target})
            self.assertNotIn(b'nv-auth-choice', response.data)
            self.assertIn(b'data-auth-slide', response.data)

    def test_return_to_the_same_card_only_for_its_own_brand(self):
        for slug, car in CARS.items():
            brand_path = f"/brands/{car['brand']}"
            card = f'href="{brand_path}#car-{slug}"'.encode()
            for origin in ('http://localhost', 'https://other.example'):
                with self.subTest(model=slug, origin=origin):
                    response = self.client.get('/cars/' + slug, headers={'Referer': origin + brand_path})
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(card in response.data, origin == 'http://localhost')

    def test_every_catalogue_route_renders(self):
        self.member()
        for route in ['/dashboard', *CATALOGUE_ROUTES]:
            self.assertEqual(self.client.get(route).status_code,200,route)

    def test_invalid_routes_return_404_with_recovery(self):
        self.member()
        for role, client in (('guest', app.test_client()), ('member', self.client)):
            for route in ('/brands/not-a-brand', '/cars/not-a-car', '/engines/unknown'):
                with self.subTest(role=role, route=route):
                    response = client.get(route)
                    self.assertEqual(response.status_code, 404)
                    self.assertIn(b'Explore the collection', response.data)
                    self.assert_catalogue_headers(response)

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
        cases = [
            ('/collection', 24),
            ('/collection?q=812', 1),
            ('/collection?q=911', 2),
            ('/collection?brand=porsche', 2),
            ('/collection?powertrain=Plug-in+hybrid', 2),
            ('/collection?powertrain=Mild+hybrid', 1),
            ('/collection?character=Grand+tourer', 8),
            ('/collection?brand=ferrari&q=911', 0),
            ('/collection?brand=unknown', 0),
        ]
        for route,count in cases:
            response=self.client.get(route)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.data.count(b'<article class="nv-card"'),count,route)
            self.assertIn(f'{count} of {len(CARS)} cars'.encode(),response.data)
            if count==0:self.assertIn(b'No cars match',response.data)
        self.assertIn(b'value="812"',self.client.get('/collection?q=812').data)
        self.assertNotIn(b'<script>alert(1)',self.client.get('/collection?q=%3Cscript%3Ealert(1)').data)

    def test_csp_only_expanded_for_enhanced_pages(self):
        for path in ('/', '/quotes', '/healthz'):
            self.assertIn("script-src 'none'", self.client.get(path).headers['Content-Security-Policy'].split('; '))
        for path in ('/login', '/signup'):
            self.assertIn("script-src 'self'", self.client.get(path).headers['Content-Security-Policy'])
        self.member()
        self.assert_catalogue_headers(self.client.get('/collection'))
        self.assertTrue(app.config['SESSION_COOKIE_HTTPONLY'])
        self.assertEqual(app.config['SESSION_COOKIE_SAMESITE'],'Lax')

    def test_media_files_catalogue_and_sources_integrity(self):
        self.assertEqual(len(BRANDS), 12)
        self.assertEqual(len(CARS), 24)
        for car in CARS.values():
            self.assertIn(car['brand'], BRANDS)
            self.assertTrue(car['source'].startswith('https://'))
            self.assertIsInstance(car['year'], int)
            self.assertGreaterEqual(len(set(car['images'])), 4, car['slug'])
            for key in car['images']:
                self.assertIn(key, ASSETS)
        for asset in ASSETS.values():
            for suffix in ('-480.webp', '-960.webp', '-1600.webp', '-1600.jpg'):
                path = Path(app.static_folder) / (asset['file'] + suffix)
                self.assertGreater(path.stat().st_size, 0, str(path))

    def test_catalogue_photographs_have_public_attribution(self):
        html = self.client.get('/collection/credits').get_data(as_text=True)
        credits = dict(re.findall(r'<article [^>]*id="([^"]+)"[^>]*>(.*?)</article>', html, re.S))
        licences = {
            'CC0 1.0': 'https://creativecommons.org/publicdomain/zero/1.0/',
            'CC BY 2.0': 'https://creativecommons.org/licenses/by/2.0/',
            'CC BY 4.0': 'https://creativecommons.org/licenses/by/4.0/',
            'CC BY-SA 4.0': 'https://creativecommons.org/licenses/by-sa/4.0/',
            'CC BY-SA 3.0': 'https://creativecommons.org/licenses/by-sa/3.0/',
            'CC BY-SA 2.0': 'https://creativecommons.org/licenses/by-sa/2.0/',
        }
        for key, asset in ASSETS.items():
            with self.subTest(photo=key):
                self.assertIn(asset['license'], licences)
                self.assertEqual(asset['license_url'], licences[asset['license']])
                self.assertTrue(asset['source'].startswith('https://'))
                self.assertNotIn(asset['creator'].strip().casefold(), ('', 'unknown'))
                self.assertTrue(asset['alt'].strip())
                self.assertTrue(asset['attribution_requirements'].strip())
                credit = unescape(credits[key])
                for field in ('creator', 'license', 'attribution_requirements'):
                    self.assertIn(asset[field], credit)
                for field in ('source', 'license_url'):
                    self.assertIn(f'href="{asset[field]}"', credit)

    def test_superfast_story_and_six_photo_gallery(self):
        from quotes import ENRICHED_QUOTES
        slug = 'ferrari-812-superfast'
        car = CARS[slug]
        html = unescape(self.client.get('/cars/' + slug).get_data(as_text=True))
        for section in ('performance', 'engineering', 'design', 'gallery', 'specifications'):
            self.assertIn(f'id="{section}"', html)
            self.assertIn(f'href="#{section}"', html)
        engineering = html.split('id="engineering"', 1)[1].split('</section>', 1)[0]
        self.assertIn('href="/engines/na-v12"', engineering)
        self.assertIn('href="/engine"', engineering)
        quote = next(q for q in ENRICHED_QUOTES if q['verified'] and q['car'] == slug)
        self.assertIn(quote['text'], html)
        self.assertIn(quote['speaker'], html)
        self.assertIn(f'href="{quote["source"]}"', html)
        self.assertEqual(len(car['images']), 6)
        self.assertEqual(re.findall(r'data-gallery-image[^>]*data-key="([^"]+)"', html), car['images'])
        for key in car['images']:
            self.assertIn(f'href="/static/{ASSETS[key]["file"]}-1600.jpg"', html)
            self.assertIn(f'href="/collection/credits#{key}"', html)
        hero = ASSETS[car['images'][0]]['file'] + '-2560.webp'
        self.assertIn('/static/' + hero, html)
        self.assertTrue((Path(app.static_folder) / hero).is_file())

    def test_revuelto_story_photos_powertrain_and_guest_actions(self):
        slug = 'lamborghini-revuelto'
        path = '/cars/' + slug
        response = self.client.get(path)
        html = unescape(response.get_data(as_text=True))
        self.assertIn('href="/login?next=' + path + '"', html)
        compare = re.search(r'id="compare".*?href="([^"]+)"', html, re.S)[1]
        self.assertEqual(urlsplit(compare).path, '/login')
        self.assertEqual(parse_qs(urlsplit(compare).query)['next'], [path + '#compare'])
        self.assertNotIn('action="/garage/', html)
        self.assertIn('Combined power', html)
        self.assertIn('V12 torque', html)
        for value in ('1015', '725', '2.5', '>350'):
            self.assertIn(f'data-value="{value}"', html)
        self.assertIn('1,015</span>', html)
        self.assertIn('Mitja Borkert', html)
        car = CARS[slug]
        self.assertEqual(len(car['images']), 6)
        self.assertEqual(re.findall(r'data-gallery-image[^>]*data-key="([^"]+)"', html), car['images'])
        for key in car['images']:
            self.assertIn(f'href="/static/{ASSETS[key]["file"]}-1600.jpg"', html)
            self.assertIn(f'href="/collection/credits#{key}"', html)
        lead = ASSETS[car['images'][0]]['file'] + '-2560.webp'
        self.assertIn('/static/' + lead, html)
        self.assertTrue((Path(app.static_folder) / lead).is_file())
        expected = ['v12', 'front', 'rear', 'battery']
        for attr in ('data-part', 'data-component'):
            self.assertCountEqual(re.findall(attr + r'="([^"]+)"', html), expected)
        for key in expected:
            self.assertIn(f'aria-controls="component-{key}"', html)
            self.assertIn(f'id="component-{key}" class="rv-detail">', html)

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
                         b'The V12 engine study', b'Why join the garage', b'href="/quotes"',
                         b'href="/collection">Browse the collection', b'href="/engine"',
                         f'Explore all {len(CARS)} cars'.encode()):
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
        gated = self.client.get('/garage')
        self.assertEqual(gated.status_code, 302)
        self.assertEqual(gated.location, '/login?next=/garage')

        car_path = '/cars/ferrari-812-superfast'
        guest = self.client.get(car_path)
        self.assertIn(b'href="/engine">Explore the V12 engine study', guest.data)
        save_link = self.guest_save_links(guest)[0]
        self.assertEqual(save_link, '/login?next=' + car_path)
        login_page = self.client.get(save_link)
        self.assertEqual(login_page.status_code, 200)
        self.assertIn(b'nv-auth-tabs', login_page.data)
        self.assertIn(b'Back to home', login_page.data)
        signup_link = '/signup?next=' + car_path
        self.assertIn(f'class="nv-auth-tab" href="{signup_link}"'.encode(), login_page.data)
        signup_page = self.client.get(signup_link)
        self.assertIn(f'class="nv-auth-tab" href="{save_link}"'.encode(), signup_page.data)
        fields = dict(re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]+)"',
                                 signup_page.get_data(as_text=True)))
        self.assertEqual(fields['next'], car_path)
        created = self.client.post('/signup', data={
            **fields,
            'username': 'InstantDriver',
            'password': 'Instant-password-2026',
        })
        self.assertEqual(created.status_code, 302)
        self.assertEqual(created.location, car_path)
        # Signed in immediately after signup without a separate login POST.
        member = self.client.get(created.location)
        self.assertEqual(member.status_code, 200)
        self.assertIn(b'href="/dashboard">Dashboard</a>', member.data)
        self.assertIn(b'method="post" action="/garage/add/ferrari-812-superfast"', member.data)
        self.assertNotIn(b'Log in to save', member.data)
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

