"""Read-only vehicle catalogue, independent of account storage."""
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from flask import Blueprint, abort, current_app, render_template, request, url_for

from cockpit import COCKPITS
from model_layouts import LAYOUTS, STUDIO_LAYOUTS

CATALOGUE_DIR = Path(__file__).resolve().parent / 'catalogue'
DATA = json.loads((CATALOGUE_DIR / 'vehicles.json').read_text())
ASSETS = json.loads((CATALOGUE_DIR / 'assets.json').read_text())
BRAND_STORIES = json.loads((CATALOGUE_DIR / 'brand_stories.json').read_text())
ENGINE_STORIES = json.loads((CATALOGUE_DIR / 'engine_stories.json').read_text())
REFERENCE_GUIDES = {story['car']: slug for slug, story in ENGINE_STORIES.items()}
CYLINDERS = {'inline-four': 4, 'inline-six': 6, 'flat-six': 6, 'v6': 6, 'v8': 8,
             'v10': 10, 'v12': 12, 'w12': 12, 'w16': 16}
ENGINES = {engine['slug']: engine for engine in json.loads((CATALOGUE_DIR / 'engines.json').read_text())}
BRANDS = {brand['slug']: brand for brand in DATA['brands']}
CARS = {car['slug']: car for car in DATA['cars']}
MODEL_STORIES = json.loads((CATALOGUE_DIR / 'model_stories.json').read_text())
SHOWROOMS = json.loads((CATALOGUE_DIR / 'showrooms.json').read_text())
FEATURE_TEMPLATES = {
    'ferrari-812-superfast': 'collection/superfast.html',
    'lamborghini-revuelto': 'collection/revuelto.html',
}
BY_BRAND = {slug: [car for car in CARS.values() if car['brand'] == slug] for slug in BRANDS}
BY_ENGINE = {slug: [car for car in CARS.values()
                    if all(car.get(key) == value for key, value in engine['selectors'].items())]
             for slug, engine in ENGINES.items()}
CHARACTERS = {
    'Sports car': 'Precision, balance and a close connection to the road.',
    'Grand tourer': 'Long-distance pace with room for a little comfort.',
    'Supercar': 'Extraordinary performance, unmistakable presence.',
    'Hypercar': 'Engineering at the outer edge of the collection.',
}
POWERTRAINS = {
    'Petrol': 'Combustion power, in very different forms.',
    'Mild hybrid': 'An electric system supports the engine and recovers energy under braking.',
    'Plug-in hybrid': 'A combustion engine, electric motors and a rechargeable battery.',
}


# Reverse the existing guide membership so filtering and model links always agree.
GUIDES_BY_CAR = {slug: [] for slug in CARS}
for guide_slug, models in BY_ENGINE.items():
    for model in models:
        GUIDES_BY_CAR[model['slug']].append(guide_slug)


def _search_words(text):
    folded = unicodedata.normalize('NFKD', text.casefold())
    plain = ''.join(c for c in folded if not unicodedata.combining(c))
    # Keep displacements intact so 6.5 doesn't match the SL 65 or separate digits.
    return re.findall(r'\d+\.\d+|[^\W_]+', plain)


def _search_terms(car):
    """Index whole words and joined spellings such as RS6 and EType."""
    brand = BRANDS[car['brand']]['name']
    layout = car['engine_layout']
    terms = {ENGINES[layout]['code'].casefold()}
    if '-' in layout:
        terms.add(layout.split('-')[0] + str(CYLINDERS[layout]))  # flat6, inline4, inline6
    for field in (f"{brand} {car['name']}", car['variant'], car['engine'], str(car['year'])):
        words = _search_words(field)
        for start, word in enumerate(words):
            # Never join across fields, e.g. Audi's "performance" and "Type 4S".
            terms.update(''.join(words[start:end]) for end in range(start + 1, len(words) + 1))
            # Keep partial name searches, but don't treat F1 as a prefix of F152M.
            if word.isalpha():
                terms.update(word[:n] for n in range(3, len(word)))
            elif '.' in word:
                terms.add(word.partition('.')[0])  # 992 also finds the 992.1 variants
    return terms


SEARCH_TERMS = {slug: _search_terms(car) for slug, car in CARS.items()}


def _matches_search(car, words):
    terms = SEARCH_TERMS[car['slug']]
    # Allow the query to split at any complete term. "Porsche GT-3" can
    # match "Porsche" plus "GT3" even though "911" separates them on the page.
    matched = {0}
    for end in range(1, len(words) + 1):
        if any(''.join(words[start:end]) in terms for start in matched):
            matched.add(end)
    return bool(words) and len(words) in matched


def milestone_year(car):
    """A launch milestone can precede the model year (e.g. Emira Turbo SE)."""
    return next(item['year'] for item in BRAND_STORIES[car['brand']]['milestones']
                if item['model'] == car['name'])


def related_guides(slug):
    """Rank other guides by how many cars they share with this guide."""
    overlap = Counter(other for car in BY_ENGINE[slug]
                      for other in GUIDES_BY_CAR[car['slug']] if other != slug)
    return [ENGINES[key] for key, _ in overlap.most_common(3)]


def recommendations(car):
    """Offer three different paths out of a model page, with an explicit reason."""
    def rank(other):
        return (other['engine_layout'] != car['engine_layout'],
                other['induction'] != car['induction'],
                other['character'] != car['character'],
                other['body'] != car['body'],
                abs(other['year'] - car['year']), other['slug'])

    candidates = sorted((other for other in CARS.values() if other['slug'] != car['slug']),
                        key=rank)
    chosen = []

    def select(matches, reason):
        if len(chosen) == 3:
            return False
        for index, other in enumerate(candidates):
            if matches(other):
                chosen.append((candidates.pop(index), reason))
                return True
        return False

    layout = ENGINES[car['engine_layout']]['short_name']
    induction = ENGINES[car['induction']]['short_name']
    marque = BRANDS[car['brand']]['name']
    # Leave siblings available for the marque slot even when they share an engine.
    select(lambda other: other['brand'] != car['brand']
           and other['engine_layout'] == car['engine_layout'], f'Same layout · {layout}')
    select(lambda other: other['brand'] == car['brand'], f'Also from {marque}')
    same_type = select(lambda other: other['character'] == car['character']
                       and other['body'] == car['body'], f'{car["character"]} · {car["body"]}')
    if not same_type:
        select(lambda other: other['character'] == car['character'], f'Same character · {car["character"]}')
    select(lambda other: other['induction'] == car['induction'], f'Same induction · {induction}')
    select(lambda other: other['body'] == car['body'], f'Same body style · {car["body"]}')
    return chosen


FILTER_KEYS = ('q', 'brand', 'powertrain', 'character', 'engine')


def _local_source():
    """Only accept the public origin. Never forward arbitrary referrer URLs."""
    try:
        source = urlsplit(request.referrer or '')
        # Render terminates TLS before the request reaches the production app.
        public_scheme = 'https' if current_app.config.get('PRODUCTION') else request.scheme
        if (source.scheme, source.netloc) == (public_scheme, request.host):
            return source
    except ValueError:
        return None


def catalogue_return_url(slug, source):
    """Keep car URLs shareable and restore the originating list without a session."""
    if not source or source.path != url_for('collection.index'):
        return None
    try:
        params = parse_qs(source.query, keep_blank_values=True, max_num_fields=32)
    except ValueError:
        return None

    # Rebuild a local catalogue URL. Never forward the referrer or routing options.
    filters = {key: params[key][0].strip()[:120] for key in FILTER_KEYS if key in params}
    if params.get('sort', [''])[0] == 'match':
        filters['sort'] = 'match'
    return url_for('collection.index', _anchor='car-' + slug,
                   **{key: value for key, value in filters.items() if value})


def register_collection(app, login_required=None):
    """Register public pages, accepting the old decorator argument for compatibility."""
    from drive import find_your_drive

    catalogue = Blueprint('collection', __name__)
    catalogue.add_url_rule('/find-your-drive', view_func=find_your_drive)

    @app.context_processor
    def collection_context():
        if request.endpoint == 'dashboard' or (request.endpoint or '').startswith(('collection.', 'garage.')):
            return dict(gallery_brands=BRANDS, gallery_cars=CARS, cars_by_brand=BY_BRAND,
                        gallery_assets=ASSETS, engine_types=ENGINES, cars_by_engine=BY_ENGINE,
                        nav_characters=CHARACTERS, nav_powertrains=POWERTRAINS)
        return {}

    @catalogue.errorhandler(404)
    def not_found(error):
        return render_template('collection/not_found.html', title='Car not found'), 404

    @catalogue.get('/collection')
    def index():
        from garage import current_driver_dna

        filters = {key: request.args.get(key, '').strip()[:120] for key in FILTER_KEYS}
        active_filters = {key: value for key, value in filters.items() if value}
        # Start with the full quiz ranking so ties keep their original order
        # and narrowing the results never changes a car's score or position.
        profile = current_driver_dna() if request.args.get('sort') == 'match' else None
        cars = [match['car'] for match in profile['matches']] if profile else list(CARS.values())
        for key in ('brand', 'powertrain', 'character'):
            if filters[key]:
                cars = [car for car in cars if car[key] == filters[key]]
        if filters['engine']:
            matching = {car['slug'] for car in BY_ENGINE.get(filters['engine'], [])}
            cars = [car for car in cars if car['slug'] in matching]
        if filters['q']:
            query = _search_words(filters['q'])
            cars = [car for car in cars if _matches_search(car, query)]
        return render_template('collection/index.html', title='Car Collection', cars=cars,
                               filters=filters, active_filters=active_filters, by_match=bool(profile),
                               powertrains=sorted({c['powertrain'] for c in CARS.values()}),
                               characters=sorted({c['character'] for c in CARS.values()}),
                               featured=CARS['lamborghini-revuelto'])

    @catalogue.get('/cockpit')
    @catalogue.get('/cars/<car_slug>/cockpit')
    def cockpit(car_slug='ferrari-812-superfast'):
        if car_slug not in COCKPITS:
            abort(404)
        car = CARS[car_slug]
        brand = BRANDS[car['brand']]
        models = list(COCKPITS)
        index = models.index(car_slug)
        # Prefer the other car from the same marque, preserving the original A/B demo.
        rival = next((slug for slug in models
                      if slug != car_slug and CARS[slug]['brand'] == car['brand']), models[index - 1])
        if car_slug == 'ferrari-812-superfast':
            rival = 'bugatti-chiron'
        elif car_slug in ('bugatti-chiron', 'porsche-911-gt3'):
            rival = 'ferrari-812-superfast'
        return render_template('cockpit/index.html', title=f"{brand['name']} {car['name']} · Virtual cockpit",
                               car=car, brand=brand, spec=COCKPITS[car_slug], cockpits=COCKPITS,
                               showrooms=SHOWROOMS, rival=rival, position=index + 1,
                               previous_car=CARS[models[index - 1]],
                               next_car=CARS[models[(index + 1) % len(models)]])

    @catalogue.get('/time-machine')
    @catalogue.get('/time-machine/<brand_slug>')
    def time_machine(brand_slug='ferrari'):
        if brand_slug not in BRAND_STORIES:
            abort(404)
        brand = BRANDS[brand_slug]
        cars = BY_BRAND[brand_slug]
        return render_template('studio/time.html', title=brand['name'] + ' · Time Machine',
                               brand=brand, story=BRAND_STORIES[brand_slug], stories=BRAND_STORIES,
                               models={car['name']: car for car in cars}, cars=cars,
                               jump_year=milestone_year(cars[0]),
                               palette=SHOWROOMS[cars[0]['slug']])

    def studio(car_slug, mode, label):
        from vehicle_art import vehicle_art

        car = CARS.get(car_slug)
        if car is None:
            abort(404)
        brand = BRANDS[car['brand']]
        heritage = BRAND_STORIES[car['brand']]
        engineering = next(item for item in heritage['engineering'] if item['car'] == car_slug)
        layout = STUDIO_LAYOUTS[car_slug]
        return render_template('studio/lab.html', title=f"{brand['name']} {car['name']} · {label}",
                               mode=mode, label=label, car=car, brand=brand, palette=SHOWROOMS[car_slug],
                               layout=layout, art=vehicle_art(car, layout), story=MODEL_STORIES.get(car_slug),
                               engineering=engineering, year=milestone_year(car), has_cockpit=car_slug in COCKPITS,
                               cylinders=CYLINDERS[car['engine_layout']])

    @catalogue.get('/cars/<car_slug>/wind-tunnel')
    def wind_tunnel(car_slug):
        return studio(car_slug, 'wind', 'Wind Tunnel')

    @catalogue.get('/cars/<car_slug>/x-ray')
    def xray(car_slug):
        return studio(car_slug, 'xray', 'X-Ray Mode')

    @catalogue.get('/engines')
    def engines():
        return render_template('collection/engines.html', title='Engine types', stories=ENGINE_STORIES,
                               groups=('Signature combinations', 'Cylinder layouts', 'Air & boost'))

    @catalogue.get('/engines/<engine_slug>')
    def engine(engine_slug):
        engine = ENGINES.get(engine_slug)
        if engine is None:
            abort(404)
        story = ENGINE_STORIES.get(engine_slug)
        reference = CARS[story['car']] if story else None
        template = 'collection/engine_guide.html' if story else 'collection/engine.html'
        return render_template(template, title=engine['name'], engine=engine, story=story,
                               reference=reference, cylinders=CYLINDERS[reference['engine_layout']] if story else 0,
                               cars=BY_ENGINE[engine_slug], related_engines=related_guides(engine_slug))

    @catalogue.get('/brands/<brand_slug>')
    def brand(brand_slug):
        brand = BRANDS.get(brand_slug)
        if brand is None:
            abort(404)
        story = BRAND_STORIES.get(brand_slug)
        template = 'collection/brand_story.html' if story else 'collection/brand.html'
        return render_template(template, title=brand['name'], brand=brand, story=story,
                               cars=BY_BRAND[brand_slug], featured=BY_BRAND[brand_slug][0])

    @catalogue.get('/cars/<car_slug>')
    def car(car_slug):
        car = CARS.get(car_slug)
        if car is None:
            abort(404)
        story = MODEL_STORIES.get(car_slug)
        source = _local_source()
        from_brand = source and source.path == url_for('collection.brand', brand_slug=car['brand'])
        template = FEATURE_TEMPLATES.get(car_slug, 'collection/model.html' if story else 'collection/car.html')
        return render_template(template, title=BRANDS[car['brand']]['name'] + ' ' + car['name'],
                               catalogue_return=catalogue_return_url(car_slug, source), from_brand=from_brand,
                               story=story, layout=LAYOUTS.get(car_slug), milestone_year=milestone_year(car),
                               has_cockpit=car_slug in COCKPITS,
                               car=car, brand=BRANDS[car['brand']], related=recommendations(car),
                               guides=[ENGINES[key] for key in GUIDES_BY_CAR[car_slug]])

    @catalogue.get('/collection/credits')
    def credits():
        return render_template('collection/credits.html', title='Photography & sources',
                               showroom_photos={s['photo'] for s in SHOWROOMS.values()})

    app.register_blueprint(catalogue)
