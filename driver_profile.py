"""Build Driver DNA from five answers. No account, garage or browsing state is used."""
from collection import ENGINES
from drive import CHOICES
from drive_match import WEIGHTS, rank_drive


# Editorial signals out of ten, in radar order. These describe a driver's
# preferences. They never enter the car ranking or change the quiz identity.
TRAITS = (
    ('Raw performance', 'Power'),
    ('Handling precision', 'Handling'),
    ('Luxury and comfort', 'Comfort'),
    ('Exclusivity', 'Rarity'),
    ('Mechanical purity', 'Purity'),
    ('Innovation', 'Innovation'),
)
SIGNALS = {
    'mountain':      (5, 10, 2, 4, 9, 2),
    'track':         (9, 10, 1, 3, 7, 6),
    'coast':         (2, 5, 10, 7, 7, 2),
    'autobahn':      (10, 3, 7, 4, 3, 7),
    'handling':      (4, 10, 2, 2, 9, 4),
    'acceleration':  (10, 5, 2, 4, 4, 7),
    'comfort':       (2, 2, 10, 4, 3, 5),
    'exclusivity':   (5, 3, 7, 10, 5, 5),
    'revs':          (7, 6, 3, 7, 10, 2),
    'turbo':         (10, 4, 7, 3, 3, 7),
    'supercharged':  (9, 5, 4, 9, 8, 3),
    'hybrid':        (8, 4, 6, 5, 1, 10),
    'elegant':       (3, 4, 9, 8, 8, 3),
    'aggressive':    (10, 7, 1, 5, 5, 5),
    'understated':   (3, 7, 7, 3, 9, 2),
    'futuristic':    (7, 6, 5, 8, 1, 10),
    'weekend':       (4, 8, 5, 5, 9, 3),
    'trackday':      (8, 10, 1, 4, 8, 5),
    'touring':       (5, 4, 10, 7, 6, 5),
    'speed':         (10, 3, 2, 7, 4, 9),
}

# First applicable cue per axis. Each set covers a complete question.
INSIGHTS = {
    'Power': {
        'acceleration': 'You chose the rush of acceleration as the part of a drive that matters most.',
        'speed': 'Your dream drive takes a car to its limit on a closed test track.',
        'autobahn': 'You picked long, open straights where an engine can stretch its legs.',
        'turbo': 'You like the surge that arrives as the turbo builds boost.',
        'supercharged': 'You chose the instant pull of a belt-driven supercharger.',
        'hybrid': 'You chose electric assistance to help the engine pull away from a standstill.',
        'revs': 'You like to feel power build as the rev counter climbs.',
    },
    'Handling': {
        'handling': 'You put the way a car responds to the wheel first.',
        'mountain': 'Your mountain pass rewards precise steering at every hairpin.',
        'track': 'You chose a circuit where a small steering input can change your line.',
        'trackday': 'Your ideal track day gives you another chance to get each corner right.',
        'weekend': 'Your weekend escape leaves time for a detour through the bends.',
        'touring': 'Your grand tour favours a steady, relaxed line over hours on the road.',
        'speed': 'Your top-speed run calls for stability in a straight line.',
    },
    'Comfort': {
        'comfort': 'You put a calm ride and a comfortable seat first.',
        'touring': 'Your grand tour makes a quiet cabin and a supportive seat worth having.',
        'coast': 'Your coast road suits an easy ride through long, sweeping bends.',
        'autobahn': 'Your long stretches of open road make a quiet cabin welcome.',
        'weekend': 'Your weekend escape leaves room for a little luggage and a relaxed ride.',
        'trackday': 'On your track day a seat that holds you in place matters more than soft trim.',
        'speed': 'Your dream drive is a brief run at full speed, with little time to settle in.',
    },
    'Rarity': {
        'exclusivity': 'You chose exclusivity for the thrill of spotting a car you rarely see.',
        'supercharged': 'You picked supercharging, one of the rarer engine choices in this collection.',
        'futuristic': 'You chose a shape that stands out even among sports cars.',
        'elegant': 'You notice the long, clean lines that give a car its own silhouette.',
        'handling': 'You put steering feel ahead of how rarely a car turns up on the road.',
        'comfort': 'You put the feel of the cabin ahead of how often you see the car.',
        'acceleration': 'You put the first burst of acceleration ahead of rarity.',
    },
    'Purity': {
        'revs': 'You chose the direct response of a naturally aspirated engine.',
        'handling': 'You value the connection between your hands and the front wheels.',
        'mountain': 'On your mountain pass you can feel the car change direction corner by corner.',
        'supercharged': 'You chose a supercharger driven directly by the engine.',
        'weekend': 'Your weekend escape gives you time to enjoy each gear change.',
        'hybrid': 'You welcome an electric motor sharing the work with the engine.',
        'turbo': 'You like the extra shove that comes as a turbo spins up.',
    },
    'Innovation': {
        'hybrid': 'You like the idea of a motor and an engine working together.',
        'futuristic': 'You picked a silhouette that hints at what cars could look like next.',
        'speed': 'Your top-speed run puts aerodynamics and cooling to the test.',
        'turbo': 'You chose an engine that uses exhaust energy to build boost.',
        'revs': 'You favour an engine that draws in air without help from a compressor.',
        'supercharged': 'You chose a mechanical way to give the engine more air.',
    },
}

# Answer labels adapted for the middle of a sentence.
PREFERENCES = {
    'mountain': 'mountain roads', 'track': 'circuit driving', 'coast': 'coastal roads',
    'autobahn': 'long motorway straights', 'handling': 'precise handling',
    'acceleration': 'quick acceleration', 'comfort': 'a comfortable ride',
    'exclusivity': 'exclusivity', 'revs': 'naturally aspirated power',
    'turbo': 'turbocharged power', 'supercharged': 'supercharged power',
    'hybrid': 'hybrid assistance', 'elegant': 'elegant lines', 'aggressive': 'bold styling',
    'understated': 'understated styling', 'futuristic': 'futuristic design',
    'weekend': 'weekend escapes', 'trackday': 'track days',
    'touring': 'grand touring', 'speed': 'top-speed runs',
}


def _traits(answers):
    traits = []
    for index, (name, short) in enumerate(TRAITS):
        total = sum(weight * SIGNALS[answers[key]][index] for key, weight in WEIGHTS.items())
        insight = next(line for cue, line in INSIGHTS[short].items() if cue in answers.values())
        traits.append(dict(name=name, short=short, value=(total + 5) // 10, insight=insight))
    return traits


def _explain(car, answers, ratings):
    best, runner = sorted(ratings, key=lambda k: (-ratings[k], -WEIGHTS[k]))[:2]
    weakest = min(ratings, key=lambda k: (ratings[k], -WEIGHTS[k]))
    first, second, low = (PREFERENCES[answers[key]] for key in (best, runner, weakest))
    model = car['name']
    if ratings[best] < 7:
        return f'The {model} comes closest on {first}, with a {ratings[best] * 10}% fit for that choice.'
    if ratings[weakest] >= 7:
        return f'The {model} fits all five of your choices, especially {first} and {second}.'
    intro = f'The {model} suits your taste for {first}.'
    if weakest == 'engine':
        layout = ENGINES[car['engine_layout']]['short_name']
        if '-' in layout:
            layout = layout.lower()
        setup = 'petrol-only' if answers['engine'] == 'hybrid' else car['induction'].replace('-', ' ')
        return f'{intro} Its {setup} {layout} earns {ratings[weakest] * 10}% against your choice of {low}.'
    return f'{intro} Your biggest compromise here is {low}.'


def build_profile(answers):
    """Recompute the full ranking and six preferences from a validated set of choices."""
    profile = rank_drive(answers)
    profile['answers'] = {key: answers[key] for key in WEIGHTS}
    profile['traits'] = _traits(answers)
    profile['by_slug'] = {}
    for rank, match in enumerate(profile['matches'], 1):
        ratings = match.pop('ratings')
        match['rank'] = rank
        match['explanation'] = _explain(match['car'], answers, ratings)
        match['breakdown'] = [
            dict(key=key, label=CHOICES[answers[key]][0], fit=ratings[key] * 10, weight=weight)
            for key, weight in WEIGHTS.items()
        ]
        profile['by_slug'][match['car']['slug']] = match
    return profile


def heart_story(profile, heart):
    """Compare the first-ranked favourite with the quiz winner, using exact weighted gaps."""
    if not heart:
        return None
    winner = profile['matches'][0]
    favourite = profile['by_slug'][heart['slug']]
    model = winner['car']['name']
    preferences = {k: PREFERENCES[v] for k, v in profile['answers'].items()}
    fit = {row['key']: row['fit'] for row in winner['breakdown']}
    other = {row['key']: row['fit'] for row in favourite['breakdown']}
    if winner['car']['slug'] == heart['slug']:
        first, second = sorted(fit, key=lambda k: (-fit[k], -WEIGHTS[k]))[:2]
        return (f'The {model} tops both lists. Your taste for {preferences[first]} '
                f'and {preferences[second]} makes it a natural fit.')

    gaps = {k: (fit[k] - other[k]) * weight for k, weight in WEIGHTS.items()}
    edge = max(gaps, key=gaps.get)
    if winner['score'] == favourite['score']:
        tied = f'Both score {winner["score"]}%.'
        if sum(gaps.values()):
            return f'{tied} The {model} leads before rounding, helped by your preference for {preferences[edge]}.'
        for key in ('engine', 'priority'):
            if gaps[key]:
                return f'{tied} The {model} wins the tie on {preferences[key]}.'
        return (f'{tied} They tie on {preferences["engine"]} and {preferences["priority"]} too, '
                'so we list them alphabetically by model ID.')

    common = max(fit, key=lambda k: (min(fit[k], other[k]), WEIGHTS[k]))
    if min(fit[common], other[common]) >= 80 and common != edge:
        return (f'Both cars suit your taste for {preferences[common]}. '
                f'Your preference for {preferences[edge]} gives the {model} its biggest advantage.')
    return (f'Your preference for {preferences[edge]} carries {WEIGHTS[edge]}% of the score. '
            f'The {model} scores {fit[edge]}% for it and the {heart["name"]} scores {other[edge]}%.')
