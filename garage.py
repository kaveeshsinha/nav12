"""Member favourites, dream rankings and optional Driver DNA in the account database."""
from collections import Counter
from urllib.parse import unquote, urlsplit

from flask import (Blueprint, abort, before_render_template, current_app, redirect,
                   render_template, request, session, url_for)
from sqlalchemy import CheckConstraint, Column, ForeignKey, Integer, String, Table, delete, insert, select, update
from sqlalchemy.exc import SQLAlchemyError

from accounts import StorageUnavailable, metadata, users
from collection import (BRAND_STORIES, BRANDS, CARS, CYLINDERS, ENGINES, ENGINE_STORIES,
                        REFERENCE_GUIDES, SHOWROOMS)
from drive import CHOICES
from drive_match import OPTIONS, validate_answers
from driver_profile import build_profile, heart_story
from lounge import lounge_picks

favourites = Table(
    'garage_favourites', metadata,
    Column('user_id', Integer, ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
    Column('car_slug', String(100), primary_key=True),
    Column('rank', Integer, nullable=False),
    CheckConstraint('rank > 0', name='garage_positive_rank'),
)

# Keep only the five choices. Recompute scores and comparisons against the current
# catalogue when the owner visits a page that uses their saved profile.
dna_answers = Table(
    'driver_dna_answers', metadata,
    Column('user_id', Integer, ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
    *(Column(key, String(32), nullable=False) for key in OPTIONS),
)
DNA_PAGES = {
    'dashboard', 'garage.index', 'garage.driver_dna', 'collection.find_your_drive',
    'collection.index', 'collection.brand', 'collection.car', 'collection.engine',
}


def _garage_cache():
    # Flask can share an application context across requests. Keep even an empty
    # profile or garage scoped strictly to the current HTTP request.
    return request.environ.setdefault('nav12.garage', {})


def current_driver_dna():
    """Share one private profile read between the view and its template."""
    if (request.method != 'GET' or request.endpoint not in DNA_PAGES
            or not session.get('username') or _garage_cache().get('read_failed')):
        return None
    cache = _garage_cache()
    if 'driver_dna' not in cache:
        try:
            answers = current_app.extensions['garage'].load_dna(session['username'])
        except StorageUnavailable:
            # Do not retry the failed lookup when Flask renders the 503 page.
            cache['read_failed'] = True
            raise
        cache['driver_dna'] = build_profile(answers) if answers else None
    return cache['driver_dna']


def _engine_choice(slug, story):
    """Use the guide's reference car even when the guide covers several layouts."""
    car = CARS[story['car']]
    layout = car['engine_layout']
    induction = {2: 'Twin-turbo', 4: 'Quad-turbo'}.get(
        car['turbo_count'], car['induction'].replace('-', ' ').capitalize())
    return {
        'car': f"{BRANDS[car['brand']]['name']} {car['name']}",
        'name': ENGINES[layout]['short_name'],
        'induction': induction,
        'guide': ENGINES[slug]['short_name'],
        'cylinders': CYLINDERS[layout],
        'rpm': story['rpm'],
        'pitch': story['pitch'],
    }


ENGINE_CHOICES = {slug: _engine_choice(slug, story) for slug, story in ENGINE_STORIES.items()}


DRIVETRAINS = {layout['car']: layout for story in BRAND_STORIES.values()
               for layout in story['engineering']}


def _performance(cars):
    """Keep the published labels separate from the numbers used for the charts."""
    metrics = {}
    for key, label, unit in (('power', 'Power', 'PS'), ('torque', 'Torque', 'Nm'),
                             ('acceleration', '0–100 km/h', 's'), ('speed', 'Top speed', 'km/h')):
        readings = []
        for car in cars:
            text = str(car[key])
            if key == 'power':
                text = f"{car['power']:,}"
            elif key == 'torque':
                text = text.split(' Nm', 1)[0]
            numeric = text.removeprefix('>').replace(',', '')
            value = float(numeric) if numeric.replace('.', '', 1).isdecimal() else None
            readings.append(dict(car=car, text=text, value=value))
        maximum = max((r['value'] for r in readings if r['value'] is not None), default=0)
        metrics[key] = dict(key=key, label=label, unit=unit, readings=readings, maximum=maximum)
    return metrics


def _garage_stats(cars):
    """Summarize the ranked catalogue entries already loaded for this request."""
    brands = Counter(car['brand'] for car in cars)
    leaders = brands.most_common(2)
    favourite = None
    if leaders and (len(leaders) == 1 or leaders[0][1] > leaders[1][1]):
        favourite = BRANDS[leaders[0][0]]['name']

    # Rank published figures, keeping lower bounds such as ">340" for display.
    # Unknown figures are excluded and equal figures keep the member's order.
    top_speed = highest = None
    for car in cars:
        label = str(car.get('speed', '')).strip()
        figure = label.removeprefix('>').strip()
        if figure.isdecimal():
            speed = (int(figure), label.startswith('>'))
            if highest is None or speed > highest:
                top_speed, highest = car, speed
    return {
        'brands': len(brands),
        'layouts': len({car['engine_layout'] for car in cars}),
        'top_power': max(cars, key=lambda car: car['power'], default=None),
        'top_speed': top_speed,
        'favourite_brand': favourite,
    }


class GarageStore:
    def __init__(self, accounts):
        self.accounts = accounts
        self.engine = accounts.engine

    def initialize(self):
        # Serialize table creation on startup using the account transaction lock.
        with self.accounts._write() as connection:
            favourites.create(connection, checkfirst=True)
            dna_answers.create(connection, checkfirst=True)

    def load_dna(self, username):
        try:
            with self.engine.connect() as connection:
                row = connection.execute(
                    select(*(dna_answers.c[key] for key in OPTIONS))
                    .join(users, dna_answers.c.user_id == users.c.id)
                    .where(users.c.username_key == username.casefold())
                ).mappings().first()
                return dict(row) if row else None
        except SQLAlchemyError:
            raise StorageUnavailable('Driver DNA is temporarily unavailable.') from None

    def save_dna(self, username, answers):
        validate_answers(answers)
        with self.accounts._write() as connection:
            user_id = self._user_id(connection, username)
            result = connection.execute(update(dna_answers).where(
                dna_answers.c.user_id == user_id).values(**answers))
            if result.rowcount == 0:
                connection.execute(insert(dna_answers).values(user_id=user_id, **answers))

    def delete_dna(self, username):
        with self.accounts._write() as connection:
            user_id = self._user_id(connection, username)
            connection.execute(delete(dna_answers).where(dna_answers.c.user_id == user_id))

    def list_slugs(self, username):
        try:
            with self.engine.connect() as connection:
                return list(connection.scalars(
                    select(favourites.c.car_slug)
                    .join(users, favourites.c.user_id == users.c.id)
                    .where(users.c.username_key == username.casefold())
                    .order_by(favourites.c.rank, favourites.c.car_slug)
                ))
        except SQLAlchemyError:
            raise StorageUnavailable('Garage storage is temporarily unavailable.') from None

    def _user_id(self, connection, username):
        user_id = connection.scalar(select(users.c.id).where(users.c.username_key == username.casefold()))
        if user_id is None:
            raise PermissionError('Account no longer exists.')
        return user_id

    def _ordered(self, connection, user_id):
        return list(connection.scalars(select(favourites.c.car_slug)
                    .where(favourites.c.user_id == user_id)
                    .order_by(favourites.c.rank, favourites.c.car_slug)))

    def _rerank(self, connection, user_id, slugs):
        for rank, slug in enumerate(slugs, 1):
            connection.execute(update(favourites).where(
                favourites.c.user_id == user_id, favourites.c.car_slug == slug
            ).values(rank=rank))

    def add(self, username, slug, restore_position=None):
        if slug not in CARS:
            raise ValueError('Unknown car.')
        if restore_position is not None and (
                type(restore_position) is not int or not 1 <= restore_position <= len(CARS)):
            raise ValueError('Choose an available dream rank.')
        # Reuse the account transaction lock. This serializes rank changes and
        # duplicate saves across workers. Return the count from this same write.
        with self.accounts._write() as connection:
            user_id = self._user_id(connection, username)
            slugs = self._ordered(connection, user_id)
            if slug in slugs:
                return dict(slug=slug, saved=True, count=len(slugs), position=slugs.index(slug) + 1, changed=False)
            count = len(slugs) + 1
            # Another tab may have removed more cars since the undo was offered.
            position = min(restore_position, count) if restore_position is not None else count
            if position < count:
                connection.execute(update(favourites).where(
                    favourites.c.user_id == user_id, favourites.c.rank >= position
                ).values(rank=favourites.c.rank + 1))
            connection.execute(insert(favourites).values(
                user_id=user_id, car_slug=slug, rank=position))
            return dict(slug=slug, saved=True, count=count, position=position, changed=True)

    def remove(self, username, slug):
        with self.accounts._write() as connection:
            user_id = self._user_id(connection, username)
            slugs = self._ordered(connection, user_id)
            if slug not in slugs:
                return dict(slug=slug, saved=False, count=len(slugs), position=None, changed=False)
            position = slugs.index(slug) + 1
            connection.execute(delete(favourites).where(
                favourites.c.user_id == user_id, favourites.c.car_slug == slug))
            if position < len(slugs):
                connection.execute(update(favourites).where(
                    favourites.c.user_id == user_id, favourites.c.rank > position
                ).values(rank=favourites.c.rank - 1))
            return dict(slug=slug, saved=False, count=len(slugs) - 1, position=position, changed=True)

    def rank(self, username, slug, position):
        with self.accounts._write() as connection:
            user_id = self._user_id(connection, username)
            slugs = self._ordered(connection, user_id)
            if slug not in slugs:
                raise LookupError('Car is not saved in your garage.')
            if type(position) is not int or not 1 <= position <= len(slugs):
                raise ValueError('Choose an available dream rank.')
            slugs.remove(slug)
            slugs.insert(position - 1, slug)
            self._rerank(connection, user_id, slugs)


def register_garage(app, login_required):
    store = GarageStore(app.extensions['accounts'])
    store.initialize()
    app.extensions['garage'] = store
    garage = Blueprint('garage', __name__)

    def current_store():
        return current_app.extensions['garage']

    def saved_slugs():
        cache = _garage_cache()
        if 'slugs' not in cache:
            try:
                cache['slugs'] = current_store().list_slugs(session['username'])
            except StorageUnavailable:
                cache['read_failed'] = True
                raise
        return cache['slugs']

    @before_render_template.connect_via(app)
    def garage_context(sender, template, context, **extra):
        # Unlike a context processor, this hook can distinguish an error page
        # from a successful response for the same endpoint. Never retry storage
        # on an error, or show a misleading zero when there is no count.
        context.update(saved_car_slugs=set(), garage_count=None, driver_dna=None)
        if template.name in {'error.html', 'collection/not_found.html'}:
            return
        endpoint = request.endpoint or ''
        if request.method != 'GET' or not session.get('username') or _garage_cache().get('read_failed'):
            return
        if endpoint in {'quotes_page', 'recovery.account_security', 'recovery.change_password'}:
            try:
                context['garage_count'] = len(saved_slugs())
            except StorageUnavailable:
                # Access to account settings must not depend on the count badge.
                pass
        elif endpoint == 'dashboard' or endpoint.startswith(('collection.', 'garage.')):
            slugs = saved_slugs()
            context.update(saved_car_slugs=set(slugs), garage_count=len(slugs), driver_dna=current_driver_dna())
            if endpoint == 'dashboard':
                cars = [CARS[slug] for slug in slugs if slug in CARS]
                first = cars[0] if cars else CARS['ferrari-812-superfast']
                guide = REFERENCE_GUIDES.get(first['slug'], first['engine_layout'])
                picks = lounge_picks(cars)
                # Only define artwork needed in the hero, podium or suggested duel.
                artwork = dict.fromkeys(car['slug'] for car in (cars[:3] or [first]))
                artwork.update(dict.fromkeys(car['slug'] for car in picks['duel']))
                context.update(showrooms=SHOWROOMS, lounge=dict(
                    **picks, cars=cars, stats=_garage_stats(cars), first=first,
                    artwork=list(artwork), guide=guide, engine=ENGINE_STORIES[guide],
                ))

    def require_car(car_slug):
        if car_slug not in CARS:
            abort(404)

    def destination():
        candidate = request.form.get('next', '')
        # Only a local absolute path is accepted. Decode before checking because
        # browsers and intermediaries can normalize encoded slashes/backslashes.
        decoded = unquote(candidate)
        if (decoded.startswith('/') and not decoded.startswith('//')
                and '\\' not in decoded and not any(ord(c) < 32 for c in decoded)):
            parts = urlsplit(decoded)
            if not parts.scheme and not parts.netloc:
                return candidate
        return url_for('garage.index')

    def mutate(action, car_slug, *args):
        require_car(car_slug)
        try:
            result = action(session['username'], car_slug, *args)
        except PermissionError:
            abort(403, description='Please log in with an existing account.')
        except LookupError:
            abort(404, description='This car is not saved in your garage.')
        except ValueError as error:
            abort(400, description=str(error))
        # A normal form submission (including Accept: */*) still redirects.
        if result is not None and request.accept_mimetypes.best_match(
                ('text/html', 'application/json')) == 'application/json':
            return result
        return redirect(destination(), code=303)

    @garage.get('/garage')
    @login_required
    def index():
        cars = [CARS[slug] for slug in saved_slugs() if slug in CARS]
        garage_saved = []
        for rank, car in enumerate(cars, 1):
            guide = REFERENCE_GUIDES.get(car['slug'])
            garage_saved.append({'car': car, 'rank': rank, 'guide': guide,
                                 'engine_link': guide or car['engine_layout']})
        return render_template('garage/index.html', title='My Garage', showrooms=SHOWROOMS,
                               garage_saved=garage_saved, garage_stats=_garage_stats(cars),
                               heart=cars[0] if cars else None)

    @garage.get('/garage/driver-dna')
    @login_required
    def driver_dna():
        profile = current_driver_dna()
        heart = next((CARS[slug] for slug in saved_slugs() if slug in CARS), None)
        return render_template('garage/driver_dna.html', title='Driver DNA', showrooms=SHOWROOMS,
                               heart=heart, choices=CHOICES,
                               reflection=heart_story(profile, heart) if profile and heart else None)

    def change_dna(action, *args):
        try:
            action(session['username'], *args)
        except PermissionError:
            abort(403, description='Please log in with an existing account.')
        except ValueError as error:
            abort(400, description=str(error))
        return redirect(url_for('garage.driver_dna'), code=303)

    @garage.post('/garage/driver-dna/save')
    @login_required
    def save_dna():
        # Missing, duplicate or unrecognised choices must never replace a profile.
        answers = {key: request.form[key] for key in OPTIONS if len(request.form.getlist(key)) == 1}
        return change_dna(current_store().save_dna, answers)

    @garage.post('/garage/driver-dna/delete')
    @login_required
    def delete_dna():
        return change_dna(current_store().delete_dna)

    @garage.post('/garage/add/<car_slug>')
    @login_required
    def add(car_slug):
        if 'restore_position' in request.form:
            position = request.form.get('restore_position', type=int)
            if position is None or request.form.getlist('restore_position') != [str(position)]:
                abort(400, description='Choose an available dream rank.')
            return mutate(current_store().add, car_slug, position)
        return mutate(current_store().add, car_slug)

    @garage.post('/garage/remove/<car_slug>')
    @login_required
    def remove(car_slug):
        return mutate(current_store().remove, car_slug)

    @garage.post('/garage/rank/<car_slug>')
    @login_required
    def rank(car_slug):
        try:
            position = int(request.form.get('position', ''))
        except ValueError:
            abort(400, description='Choose an available dream rank.')
        return mutate(current_store().rank, car_slug, position)

    @garage.get('/garage/compare')
    @login_required
    def compare():
        slugs = request.args.getlist('car')
        selection = set(slugs)
        message = 'Choose between 2 and 4 different cars from your garage.'
        if not 2 <= len(slugs) <= 4 or len(selection) != len(slugs) or not selection.issubset(CARS):
            abort(400, description=message)
        saved = saved_slugs()
        if not selection.issubset(saved):
            abort(400, description=message)
        cars = [CARS[slug] for slug in slugs]
        metrics = _performance(cars)
        pair = None
        if len(cars) == 2 and all(slug in REFERENCE_GUIDES for slug in slugs):
            pair = [REFERENCE_GUIDES[slug] for slug in slugs]
        return render_template(
            'garage/compare.html', title='The Duel · Compare saved cars', compare_cars=cars,
            other_cars=[CARS[slug] for slug in saved if slug in CARS and slug not in slugs],
            showrooms=SHOWROOMS, drivetrains=DRIVETRAINS, guides=REFERENCE_GUIDES,
            metrics=metrics.values(), sprint=metrics['acceleration'], engine_pair=pair,
            has_speed_bound=any(str(car['speed']).startswith('>') for car in cars),
        )

    @garage.get('/garage/compare-engines')
    @login_required
    def compare_engines():
        for side in ('left', 'right'):
            values = request.args.getlist(side)
            if len(values) > 1 or (values and values[0] not in ENGINE_CHOICES):
                abort(400, description='Choose one available engine guide per side.')

        # A link from one guide preselects that engine. Keep the other side distinct.
        left = request.args.get('left')
        right = request.args.get('right')
        if left is None:
            left = 'flat-six' if right == 'w16' else 'w16'
        if right is None:
            right = 'w16' if left == 'flat-six' else 'flat-six'
        if left == right:
            abort(400, description='Choose two different engine guides.')

        return render_template('garage/compare_engines.html', title='Compare engines',
                               pair=(left, right), choices=ENGINE_CHOICES)

    app.register_blueprint(garage)
