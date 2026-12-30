"""Find Your Drive. Score catalogue cars against five choices, without member state."""
from typing import NamedTuple

from collection import CARS


OPTIONS = {
    'road': ('mountain', 'track', 'coast', 'autobahn'),
    'priority': ('handling', 'acceleration', 'comfort', 'exclusivity'),
    'engine': ('revs', 'turbo', 'supercharged', 'hybrid'),
    'style': ('elegant', 'aggressive', 'understated', 'futuristic'),
    'dream': ('weekend', 'trackday', 'touring', 'speed'),
}
WEIGHTS = {'road': 20, 'priority': 25, 'engine': 25, 'style': 10, 'dream': 20}


class Profile(NamedTuple):
    # Editorial fit out of ten, in OPTIONS order within each question. The
    # engineering question is calculated separately from the vehicle record.
    # Any selected cue picks the first explanation, otherwise use the second.
    road: tuple
    priority: tuple
    style: tuple
    dream: tuple
    cues: tuple
    reason: str
    alternative: str


PROFILES = {
    'ferrari-812-superfast': Profile(
        (8, 6, 10, 9), (8, 9, 8, 9), (10, 7, 4, 5), (8, 6, 10, 8),
        ('revs', 'touring', 'coast'),
        'A naturally aspirated V12 up front and a rev counter in the centre of the dash invite you to take the long way home.',
        'Rear-wheel steering gives this 800 PS grand tourer a keen response when the road starts to twist.'),
    'lamborghini-revuelto': Profile(
        (6, 9, 6, 9), (7, 10, 4, 9), (4, 9, 2, 10), (7, 8, 4, 10),
        ('hybrid', 'acceleration', 'speed'),
        'For that rush of acceleration, three electric motors join the V12 to send a combined 1,015 PS to all four wheels.',
        'Scissor doors and an exposed V12 give the low wedge of this Lamborghini the drama of a concept car.'),
    'porsche-911-gt3': Profile(
        (10, 10, 6, 7), (10, 7, 4, 7), (6, 8, 7, 5), (8, 10, 5, 7),
        ('track', 'trackday', 'handling', 'mountain'),
        'Porsche pairs double wishbones up front with a flat-six behind the rear axle for the corners you chase.',
        'A naturally aspirated flat-six and a track display keep your attention on engine speed and the next shift.'),
    'mercedes-amg-gt-63': Profile(
        (8, 7, 7, 10), (8, 9, 9, 6), (7, 10, 6, 7), (8, 6, 10, 7),
        ('handling', 'mountain', 'track', 'trackday'),
        'Rear-axle steering helps this long-bonneted grand tourer turn into the tighter bends on your route.',
        'For long runs between cities, the twin-turbo V8 works through nine gears and variable all-wheel drive.'),
    'bmw-m4-competition': Profile(
        (9, 9, 6, 8), (9, 7, 7, 5), (4, 10, 6, 6), (10, 9, 7, 5),
        ('handling', 'mountain', 'track', 'aggressive'),
        'Those wide arches frame a rear-drive coupé with a twin-turbo straight-six for the climb out of each corner.',
        'A four-seat cabin makes room for friends on your weekend away, with 510 PS going to the rear wheels.'),
    'audi-r8-performance': Profile(
        (8, 9, 8, 9), (9, 9, 6, 7), (6, 7, 9, 8), (10, 8, 7, 8),
        ('revs', 'weekend', 'coast', 'understated'),
        'Behind the clean lines and signature side blades sits a mid-mounted V10 that makes its 620 PS without a turbo.',
        'Quattro puts 620 PS through all four wheels as the mid-mounted V10 takes you to 100 km/h in 3.1 seconds.'),
    'mclaren-750s': Profile(
        (9, 10, 6, 8), (10, 9, 4, 8), (6, 8, 4, 10), (7, 10, 4, 8),
        ('handling', 'track', 'trackday', 'mountain'),
        'A light carbon-fibre structure and linked hydraulic suspension reward small steering inputs through fast bends.',
        'A twin-turbo V8 sits just behind the cabin, sending all 750 PS to the rear wheels through seven gears.'),
    'aston-martin-db12': Profile(
        (9, 5, 10, 8), (8, 8, 9, 7), (10, 5, 9, 5), (9, 4, 10, 6),
        ('coast', 'comfort', 'handling', 'mountain'),
        'Adaptive dampers suit a route that switches between tight bends and long, easy stretches.',
        'Below the DB12’s low roofline, you can reach the controls you use most without going through a touchscreen.'),
    'bentley-continental-gt-speed': Profile(
        (7, 4, 9, 10), (7, 8, 10, 9), (10, 5, 7, 4), (8, 4, 10, 9),
        ('comfort', 'touring', 'elegant', 'coast'),
        'Traditional cabin materials and the effortless pull of a twin-turbo W12 make a long journey part of the pleasure.',
        'All-wheel steering sharpens this W12 coupé’s responses when your route turns away from the motorway.'),
    'bugatti-chiron': Profile(
        (4, 7, 6, 10), (6, 10, 7, 10), (7, 7, 3, 10), (6, 6, 6, 10),
        ('speed', 'autobahn', 'turbo', 'acceleration'),
        'Four turbochargers feed a 1,500 PS W16 that takes the Chiron to its electronic limit of 420 km/h.',
        'A single sweeping curve frames the cabin, where a narrow centre console leaves the instruments in clear view.'),
    'ferrari-296-gtb': Profile(
        (9, 9, 8, 7), (9, 9, 5, 8), (8, 6, 5, 9), (8, 9, 5, 7),
        ('hybrid', 'weekend', 'futuristic'),
        'Start your drive on electric power alone and call on the twin-turbo V6 behind the seats when the road opens up.',
        'Both the electric motor and the twin-turbo V6 drive the rear wheels, giving you 830 PS of combined power.'),
    'lamborghini-huracan-sto': Profile(
        (8, 10, 6, 7), (10, 9, 2, 8), (3, 10, 1, 8), (7, 10, 3, 7),
        ('track', 'trackday', 'handling', 'aggressive'),
        'For circuit days, the STO gives you fixed-ratio steering and separate settings for wet and dry tracks.',
        'The naturally aspirated V10 makes its full 640 PS at 8,000 rpm, a good reason to hold that gear a little longer.'),
    'porsche-911-turbo-s': Profile(
        (9, 9, 7, 10), (9, 10, 7, 7), (6, 6, 10, 6), (9, 8, 8, 9),
        ('acceleration', 'speed', 'turbo', 'autobahn'),
        'For a hard launch, the twin-turbo flat-six puts 800 Nm through all four wheels to reach 100 km/h in 2.7 seconds.',
        'The familiar 911 roofline hides active aerodynamics that adjust the front spoiler and rear wing as you drive.'),
    'mercedes-sl-65-amg': Profile(
        (5, 3, 10, 8), (5, 7, 9, 9), (10, 4, 9, 3), (10, 2, 9, 4),
        ('coast', 'weekend', 'elegant', 'exclusivity'),
        'Fold the steel roof away and take the coast road in the collection’s only open-top V12.',
        'The twin-turbo V12 delivers 1,000 Nm from 2,000 rpm so you can gather speed in a tall gear.'),
    'bmw-m3-e30': Profile(
        (10, 9, 7, 4), (10, 3, 5, 6), (5, 6, 10, 1), (10, 9, 4, 2),
        ('handling', 'mountain', 'weekend', 'understated'),
        'The dogleg manual puts second and third directly opposite each other, just right for a string of hairpins.',
        'The original M3 pairs touring-car roots with a high-revving four-cylinder engine that makes 200 PS without a turbo.'),
    'audi-rs6-avant': Profile(
        (6, 4, 7, 9), (6, 8, 9, 5), (5, 7, 10, 6), (9, 3, 10, 6),
        ('hybrid', 'acceleration', 'turbo', 'futuristic'),
        'A 48-volt mild hybrid system works alongside the twin-turbo V8, recovering energy as you ease off the throttle.',
        'Take the whole weekend with you. There’s space for 548 litres of luggage behind the rear seats of this 600 PS estate.'),
    'mclaren-f1': Profile(
        (9, 8, 7, 9), (9, 8, 4, 10), (8, 5, 7, 8), (9, 7, 5, 10),
        ('speed', 'revs', 'autobahn', 'exclusivity'),
        'A central driving seat puts you directly in front of a naturally aspirated V12 in a car capable of 386 km/h.',
        'From the central seat you can see both front wings equally and feel the road through unassisted steering.'),
    'aston-martin-vanquish': Profile(
        (7, 6, 9, 10), (7, 9, 8, 10), (9, 9, 5, 6), (8, 5, 10, 9),
        ('touring', 'turbo', 'autobahn', 'speed'),
        'On a long open road the twin-turbo V12 gives you 1,000 Nm all the way from 2,500 to 5,000 rpm.',
        'A long bonnet and a sharply cut tail frame two seats and a V12 mounted low behind the front axle.'),
    'bentley-flying-spur-speed': Profile(
        (5, 2, 9, 10), (5, 7, 10, 8), (9, 3, 10, 6), (8, 2, 10, 7),
        ('touring', 'comfort', 'understated', 'elegant'),
        'Settle into a four-door saloon with nearly 3.2 metres between the axles and a W12 for long stretches of motorway.',
        'For a car this long, it turns surprisingly tightly. At low speeds the rear wheels steer against the fronts.'),
    'bugatti-veyron-16-4': Profile(
        (4, 7, 8, 10), (5, 10, 6, 10), (9, 5, 7, 6), (8, 5, 5, 10),
        ('speed', 'exclusivity', 'autobahn', 'futuristic'),
        'Bugatti gave this 407 km/h coupé a second key just to set the suspension and aerodynamics for top speed.',
        'Four turbos and all-wheel drive help the W16 launch this coupé from rest to 100 km/h in 2.5 seconds.'),
    'lotus-emira-v6-se': Profile(
        (10, 9, 8, 4), (10, 5, 2, 6), (7, 6, 6, 6), (9, 9, 3, 3),
        ('supercharged', 'handling', 'mountain', 'weekend'),
        'The supercharger spins faster as the revs rise, and an exposed manual linkage lets you see each shift.',
        'A mid-mounted V6, rear-wheel drive and six manual gears put you in charge of every shift.'),
    'lotus-emira-turbo-se': Profile(
        (10, 9, 8, 6), (10, 6, 3, 6), (8, 6, 7, 8), (10, 9, 4, 4),
        ('handling', 'mountain', 'weekend', 'trackday'),
        'A quick-responding twin-scroll turbo and eight paddle-shift gears suit a road full of switchbacks.',
        'Under the sculpted body, a turbo four matches the V6 Emira’s 406 PS and adds 60 Nm of peak torque.'),
    'jaguar-f-type-r': Profile(
        (8, 6, 9, 7), (7, 8, 6, 6), (8, 9, 4, 3), (10, 5, 6, 6),
        ('acceleration', 'supercharged', 'speed', 'turbo'),
        'A supercharger gives this five-litre V8 its punch, with all-wheel drive putting 700 Nm to work off the line.',
        'A low nose and four exhausts frame a close two-seat cabin made for a weekend away.'),
    'jaguar-e-type': Profile(
        (8, 4, 10, 5), (7, 4, 6, 10), (10, 2, 8, 1), (10, 3, 8, 3),
        ('elegant', 'exclusivity', 'weekend', 'coast'),
        'Beneath the 1961 coupé’s sculpted bonnet, three carburettors feed a straight-six with a distinctly period character.',
        'Independent rear suspension lets each wheel follow the road beneath the 1961 coupé’s curved bodywork.'),
}

# A driver can favour an engine for one reason and the car for another.
# Each answer casts one vote for the driver traits it describes.
IDENTITIES = {
    'The Purist': (
        ('mountain', 'track', 'handling', 'revs', 'understated', 'trackday'),
        'You remember a road by its corners and a car by the way the steering feels in your hands.'),
    'The Speed Seeker': (
        ('autobahn', 'acceleration', 'turbo', 'futuristic', 'speed'),
        'You want to feel the surge build through the gears and see what happens when the straight opens up.'),
    'The Grand Tourer': (
        ('coast', 'autobahn', 'comfort', 'hybrid', 'understated', 'touring'),
        'You like a car that makes a full day on the road feel like an invitation to go a little farther.'),
    'The Thrill Seeker': (
        ('track', 'acceleration', 'supercharged', 'hybrid', 'aggressive', 'trackday'),
        'You want the first press of the accelerator to be a moment you remember all the way home.'),
    'The Connoisseur': (
        ('coast', 'exclusivity', 'turbo', 'elegant', 'futuristic', 'weekend'),
        'You notice the sweep of a roofline and the details that give a car its own signature.'),
    'The Traditionalist': (
        ('mountain', 'exclusivity', 'revs', 'elegant', 'weekend', 'touring'),
        'You like a long stretch of road, a timeless silhouette and an engine you can hear working.'),
}


def _engine_fit(car, choice):
    """Keep hybrids eligible for their actual combustion engine as well."""
    if choice == 'hybrid':
        return {'Plug-in hybrid': 10, 'Mild hybrid': 8, 'Petrol': 2}[car['powertrain']]
    induction = car['induction']
    if choice == 'revs':
        return 10 if induction == 'naturally-aspirated' else 3
    if choice == 'turbo':
        return 10 if induction == 'turbocharged' else 3
    return 10 if induction == 'supercharged' else 3


def validate_answers(answers):
    """Require one valid choice from each of the five questions."""
    if not isinstance(answers, dict) or answers.keys() != OPTIONS.keys() or any(
            answers[key] not in choices for key, choices in OPTIONS.items()):
        raise ValueError('Choose one of the four options for each of the five questions.')


def rank_drive(answers):
    """Rank the catalogue once, using the same component scores for the quiz and DNA."""
    validate_answers(answers)
    selected = set(answers.values())
    index = {key: choices.index(answers[key]) for key, choices in OPTIONS.items()}

    def votes(title):
        traits = IDENTITIES[title][0]
        # For an even split, favour the dream drive and then the priority.
        return len(selected.intersection(traits)), answers['dream'] in traits, answers['priority'] in traits

    identity = max(IDENTITIES, key=votes)

    def rank(slug):
        profile = PROFILES[slug]
        ratings = {key: _engine_fit(CARS[slug], answers[key]) if key == 'engine'
                   else getattr(profile, key)[index[key]] for key in WEIGHTS}
        total = sum(weight * ratings[key] for key, weight in WEIGHTS.items())
        # Rank before rounding. Ties favour engine fit, priority and then a stable slug.
        return -total, -ratings['engine'], -ratings['priority'], slug, ratings

    matches = []
    for negative_total, _, _, slug, ratings in sorted(map(rank, CARS)):
        profile = PROFILES[slug]
        matches.append({
            'car': CARS[slug],
            'score': (-negative_total + 5) // 10,
            'reason': profile.reason if selected.intersection(profile.cues) else profile.alternative,
            'ratings': ratings,
        })
    return {'identity': identity, 'description': IDENTITIES[identity][1], 'matches': matches}


def match_drive(answers):
    """Return a driver identity and the three highest weighted editorial fits."""
    result = rank_drive(answers)
    result['matches'] = result['matches'][:3]
    for match in result['matches']:
        del match['ratings']
    return result
