"""Public five-choice quiz. The URL alone supplies the choices for a result."""
from flask import render_template, request

from collection import REFERENCE_GUIDES, SHOWROOMS
from drive_match import OPTIONS, WEIGHTS, match_drive

PROMPTS = {
    'road': 'Where would you drive?',
    'priority': 'What matters most?',
    'engine': 'What pulls you in?',
    'style': 'Which look is yours?',
    'dream': 'What’s your dream drive?',
}

# Each question uses a different part of the collection, from cockpit details
# to engine illustrations and the same photographic cutouts as the showroom.
CHOICES = {
    'mountain': ('Mountain pass', 'One hairpin after another'),
    'track': ('Racetrack', 'Every corner counts'),
    'coast': ('Coast road', 'Sea air and sweeping bends'),
    'autobahn': ('Autobahn', 'Long, open straights'),
    'handling': ('Handling', 'Feel every turn'),
    'acceleration': ('Acceleration', 'That first push into your seat'),
    'comfort': ('Comfort', 'Arrive as fresh as you left'),
    'exclusivity': ('Exclusivity', 'Something you rarely see'),
    'revs': ('High revs', 'Naturally aspirated response'),
    'turbo': ('Turbocharged', 'A surge as boost builds'),
    'supercharged': ('Supercharged', 'Belt-driven boost'),
    'hybrid': ('Hybrid', 'Electric power meets petrol'),
    'elegant': ('Elegant', 'Long lines and soft curves'),
    'aggressive': ('Aggressive', 'Sharp edges and a big wing'),
    'understated': ('Understated', 'Quiet confidence'),
    'futuristic': ('Futuristic', 'A glimpse of tomorrow'),
    'weekend': ('Weekend escape', 'Two days and no itinerary'),
    'trackday': ('Track day', 'One more lap to get it right'),
    'touring': ('Grand tour', 'Cross a continent in style'),
    'speed': ('Ultimate speed', 'A run on a closed test track'),
}

DETAILS = {
    'handling': 'porsche-911-gt3-cockpit',
    'acceleration': 'ferrari-812-superfast-instruments',
    'comfort': 'mercedes-sl-65-amg-cockpit',
    'exclusivity': 'mclaren-f1-engine',
}
POSTERS = {'revs': 'na-v12', 'turbo': 'w16', 'supercharged': 'supercharged', 'hybrid': 'v6'}
SILHOUETTES = {
    'elegant': 'aston-martin-db12', 'aggressive': 'lamborghini-huracan-sto',
    'understated': 'audi-rs6-avant', 'futuristic': 'lamborghini-revuelto',
}


def find_your_drive():
    answers = {}
    for name, options in OPTIONS.items():
        values = request.args.getlist(name)
        if len(values) == 1 and values[0] in options:
            answers[name] = values[0]
    attempted = any(name in request.args for name in OPTIONS)
    invalid = attempted and len(answers) != len(OPTIONS)
    result = None
    guide = None
    if attempted and not invalid and request.args.get('edit') != '1':
        result = match_drive(answers)
        car = result['matches'][0]['car']
        guide = REFERENCE_GUIDES.get(car['slug'], car['engine_layout'])
    return render_template(
        'collection/drive.html', title='Find your drive', options=OPTIONS, prompts=PROMPTS,
        choices=CHOICES, details=DETAILS, posters=POSTERS, silhouettes=SILHOUETTES,
        answers=answers, invalid=invalid, result=result, guide=guide, weights=WEIGHTS,
        showrooms=SHOWROOMS,
    ), 400 if invalid else 200
