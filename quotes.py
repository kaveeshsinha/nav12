"""Read-only, primary-sourced automotive quotes for public showcase pages."""
import json
from datetime import date
from pathlib import Path

from collection import ASSETS, BRANDS, CARS

CATALOGUE_DIR = Path(__file__).resolve().parent / 'catalogue'
_RAW_QUOTES = json.loads((CATALOGUE_DIR / 'quotes.json').read_text(encoding='utf-8'))
QUOTES = tuple(q for q in _RAW_QUOTES if q.get('verified') is True)
if not QUOTES:
    raise RuntimeError('catalogue/quotes.json must contain at least one verified quote.')

# Curated showcase pool pairing founder philosophy with distinct local photography.
_SHOWCASE_IDS = (
    'ferry-porsche-build-it-myself',
    'enzo-ferrari-next-one',
    'bruce-mclaren-achievement',
    'ettore-bugatti-incomparable',
)
_BY_ID = {q['id']: q for q in QUOTES}


def enrich_quote(quote):
    brand = BRANDS.get(quote['brand']) if quote.get('brand') else None
    car = CARS.get(quote['car']) if quote.get('car') else None
    asset = ASSETS.get(quote.get('photo') or '')
    return {
        **quote,
        'brand_name': brand['name'] if brand else 'Automotive Heritage',
        'brand_origin': brand['origin'] if brand else 'Highland Park, USA',
        'car_name': f"{brand['name']} {car['name']}" if (brand and car) else None,
        'asset': asset,
    }


ENRICHED_QUOTES = tuple(enrich_quote(q) for q in QUOTES)
ENRICHED_BY_ID = {q['id']: q for q in ENRICHED_QUOTES}


def quote_of_the_day(today=None):
    day = today or date.today()
    return ENRICHED_QUOTES[day.toordinal() % len(ENRICHED_QUOTES)]


def landing_quotes(today=None, count=3):
    daily = quote_of_the_day(today)
    picks = []
    seen_brands = {daily.get('brand')}
    for quote in ENRICHED_QUOTES:
        if quote['id'] == daily['id']:
            continue
        brand = quote.get('brand')
        if brand and brand not in seen_brands:
            picks.append(quote)
            seen_brands.add(brand)
        if len(picks) == count:
            break
    return picks


def auth_showcase_slides(today=None):
    slides = [ENRICHED_BY_ID[qid] for qid in _SHOWCASE_IDS if qid in ENRICHED_BY_ID]
    if not slides:
        slides = list(ENRICHED_QUOTES[:3])
    offset = (today or date.today()).toordinal() % len(slides)
    return slides[offset:] + slides[:offset]
