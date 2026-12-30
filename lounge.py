"""Read-only dashboard selections, based solely on the current garage ranking."""
from collections import Counter
from datetime import date

from collection import BRANDS, CARS, ENGINES
from quotes import ENRICHED_QUOTES, quote_of_the_day


def _layout(car):
    label = ENGINES[car['engine_layout']]['short_name']
    return label.lower() if '-' in label else label


def _recommendations(cars):
    if not cars:
        return [
            (CARS['ferrari-812-superfast'], 'A naturally aspirated V12 up front.'),
            (CARS['porsche-911-gt3'], 'A flat-six behind the rear axle.'),
            (CARS['bugatti-chiron'], 'Four turbochargers and sixteen cylinders.'),
        ]

    saved = {car['slug'] for car in cars}
    available = [car for slug, car in CARS.items() if slug not in saved]
    picks = []
    # Work down the ranking. Give the top car different routes to discovery
    # before falling back to matches for the rest of the garage.
    for car in cars:
        name = car['name']
        layout = _layout(car)
        induction = ENGINES[car['induction']]['short_name']
        brand = BRANDS[car['brand']]['name']
        available.sort(key=lambda other: (
            other['engine_layout'] != car['engine_layout'],
            other['character'] != car['character'],
            abs(car['power'] - other['power']), other['slug'],
        ))
        for key, reason in (
            ('engine_layout', f"Shares your {name}’s {layout} layout."),
            ('brand', f"Another model from {brand}."),
            ('induction', f"{induction} like your {name}."),
            ('character', f"Another {car['character'].lower()} for your garage."),
            ('drive', f"{car['drive']} like your {name}."),
        ):
            match = next((other for other in available if other[key] == car[key]), None)
            if match:
                available.remove(match)
                picks.append((match, reason))
            if len(picks) == 3 or not available:
                return picks
    return picks


def _duel(cars):
    if len(cars) < 2:
        return (), ''
    first = cars[0]
    # Prefer a marque rivalry, then a shared architecture. Rank breaks ties.
    rival = max(cars[1:], key=lambda other: tuple(
        first[k] == other[k] for k in ('brand', 'engine_layout', 'induction', 'character')
    ))
    left, right = _layout(first), _layout(rival)
    methods = {'naturally-aspirated': 'natural aspiration', 'turbocharged': 'turbocharging',
               'supercharged': 'supercharging'}
    a, b = (methods[car['induction']] for car in (first, rival))
    if left == right and a == b:
        reason = f"Compare two takes on the {ENGINES[first['induction']]['short_name'].lower()} {left}."
    elif left == right:
        reason = f"Compare {a} and {b} in two {left} engines."
    elif a == b:
        reason = f"Both the {left} and the {right} use {a}."
    else:
        reason = f"Compare the {left}’s {a} with the {right}’s {b}."
    return (first, rival), reason


def _inspiration(cars, today):
    if not cars:
        return quote_of_the_day(today)
    brands = Counter(car['brand'] for car in cars)
    favourite = brands.most_common(1)[0][0]
    quotes = [q for q in ENRICHED_QUOTES if q.get('brand') == favourite]
    day = today.toordinal()
    if not quotes:
        return quote_of_the_day(today)
    if len(quotes) > 1:
        return quotes[day % len(quotes)]
    # With only one quotation, alternate it with a different verified voice.
    others = [q for q in ENRICHED_QUOTES if q.get('brand') != favourite]
    if day % 2 or not others:
        return quotes[0]
    pool = [q for q in others if q.get('brand') in brands] or others
    return pool[(day // 2) % len(pool)]


def lounge_picks(cars, today=None):
    """Return recommendations, an owned pair and a daily quotation for ranked cars."""
    duel, reason = _duel(cars)
    return dict(recommendations=_recommendations(cars), duel=duel, duel_reason=reason,
                inspiration=_inspiration(cars, today or date.today()))
