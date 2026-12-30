"""Member favourites and dream rankings in the existing account database."""
from collections import Counter
from urllib.parse import unquote, urlsplit

from flask import Blueprint, abort, current_app, g, redirect, render_template, request, session, url_for
from sqlalchemy import CheckConstraint, Column, ForeignKey, Integer, String, Table, delete, insert, select, update
from sqlalchemy.exc import SQLAlchemyError

from accounts import StorageUnavailable, metadata, users
from collection import BRAND_STORIES, BRANDS, CARS, CYLINDERS, ENGINES, ENGINE_STORIES, SHOWROOMS
from lounge import lounge_picks

favourites = Table(
    'garage_favourites', metadata,
    Column('user_id', Integer, ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
    Column('car_slug', String(100), primary_key=True),
    Column('rank', Integer, nullable=False),
    CheckConstraint('rank > 0', name='garage_positive_rank'),
)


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
REFERENCE_GUIDES = {story['car']: slug for slug, story in ENGINE_STORIES.items()}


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
        # Add one table; existing accounts and their password hashes are untouched.
        try:
            favourites.create(self.engine, checkfirst=True)
        except SQLAlchemyError:
            raise StorageUnavailable('Garage storage could not be initialized.') from None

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

    def add(self, username, slug):
        if slug not in CARS:
            raise ValueError('Unknown car.')
        # Reuse the account transaction lock. This serializes rank changes and
        # duplicate saves across workers, including with Neon's pooled endpoint.
        with self.accounts._write() as connection:
            user_id = self._user_id(connection, username)
            slugs = self._ordered(connection, user_id)
            if slug not in slugs:
                connection.execute(insert(favourites).values(
                    user_id=user_id, car_slug=slug, rank=len(slugs) + 1))

    def remove(self, username, slug):
        with self.accounts._write() as connection:
            user_id = self._user_id(connection, username)
            connection.execute(delete(favourites).where(
                favourites.c.user_id == user_id, favourites.c.car_slug == slug))
            self._rerank(connection, user_id, self._ordered(connection, user_id))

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
        if 'garage_slugs' not in g:
            try:
                g.garage_slugs = current_store().list_slugs(session['username'])
            except StorageUnavailable:
                g.garage_read_failed = True
                raise
        return g.garage_slugs

    @app.context_processor
    def garage_context():
        endpoint = request.endpoint or ''
        if (request.method == 'GET' and not getattr(g, 'garage_read_failed', False)
                and session.get('username')
                and (endpoint == 'dashboard' or endpoint.startswith(('collection.', 'garage.')))):
            slugs = saved_slugs()
            context = {'saved_car_slugs': set(slugs), 'garage_count': len(slugs)}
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
            return context
        return {'saved_car_slugs': set(), 'garage_count': 0}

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
            action(session['username'], car_slug, *args)
        except PermissionError:
            abort(403, description='Please log in with an existing account.')
        except LookupError:
            abort(404, description='This car is not saved in your garage.')
        except ValueError as error:
            abort(400, description=str(error))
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
                               garage_saved=garage_saved, garage_stats=_garage_stats(cars))

    @garage.post('/garage/add/<car_slug>')
    @login_required
    def add(car_slug):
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
        saved = saved_slugs()
        owned = set(saved)
        if (not 2 <= len(slugs) <= 4 or len(set(slugs)) != len(slugs)
                or any(slug not in owned or slug not in CARS for slug in slugs)):
            abort(400, description='Choose between 2 and 4 different cars from your garage.')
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
