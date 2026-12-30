"""Coverage of the complete five-question decision space."""
from itertools import product
import unittest
from unittest.mock import patch

from collection import CARS
from drive_match import IDENTITIES, OPTIONS, PROFILES, WEIGHTS, match_drive


class DriveMatchTests(unittest.TestCase):
    def test_editorial_profiles_cover_the_catalogue(self):
        self.assertEqual(len(CARS), 24)
        self.assertEqual(PROFILES.keys(), CARS.keys())
        self.assertEqual(WEIGHTS, dict(road=20, priority=25, engine=25, style=10, dream=20))
        self.assertEqual(sum(WEIGHTS.values()), 100)
        answers = {answer for choices in OPTIONS.values() for answer in choices}
        self.assertEqual(len(answers), 20)
        self.assertEqual(len(IDENTITIES), 6)
        for traits, description in IDENTITIES.values():
            self.assertTrue(set(traits) <= answers and description)
        for slug, profile in PROFILES.items():
            with self.subTest(car=slug):
                self.assertTrue(set(profile.cues) <= answers)
                for topic in ('road', 'priority', 'style', 'dream'):
                    row = getattr(profile, topic)
                    self.assertEqual(len(row), len(OPTIONS[topic]))
                    self.assertTrue(all(0 <= rating <= 10 for rating in row))

    def test_all_1024_paths_are_repeatable_and_all_cars_can_win(self):
        winners, identities = set(), set()
        n = 0
        for choices in product(*OPTIONS.values()):
            answers = dict(zip(OPTIONS, choices))
            result = match_drive(answers)
            self.assertEqual(result, match_drive(dict(reversed(answers.items()))))
            self.assertTrue(result['description'])
            matches = result['matches']
            self.assertEqual(len(matches), 3)
            self.assertEqual(len({m['car']['slug'] for m in matches}), 3)
            scores = [m['score'] for m in matches]
            self.assertEqual(scores, sorted(scores, reverse=True))
            self.assertTrue(all(type(s) is int and 0 <= s <= 100 for s in scores))
            for match in matches:
                self.assertIs(match['car'], CARS[match['car']['slug']])
                self.assertTrue(match['reason'].strip())
            winners.add(matches[0]['car']['slug'])
            identities.add(result['identity'])
            n += 1
        self.assertEqual(n, 1024)
        self.assertEqual(winners, set(CARS))
        self.assertEqual(identities, set(IDENTITIES))

    def test_three_reference_drives(self):
        for choices, winner, identity in (
            ('coast exclusivity revs elegant touring', 'ferrari-812-superfast', 'The Traditionalist'),
            ('autobahn acceleration turbo futuristic speed', 'bugatti-chiron', 'The Speed Seeker'),
            ('track handling revs understated trackday', 'porsche-911-gt3', 'The Purist'),
        ):
            with self.subTest(winner=winner):
                result = match_drive(dict(zip(OPTIONS, choices.split())))
                self.assertEqual(result['identity'], identity)
                self.assertEqual(result['matches'][0]['car']['slug'], winner)

    def test_exact_tie_does_not_depend_on_catalogue_order(self):
        answers = dict(road='mountain', priority='handling', engine='revs',
                       style='futuristic', dream='weekend')
        result = match_drive(answers)
        # The R8 and F1 both earn 91.5 points with equal engine and priority fit.
        self.assertEqual([(m['car']['slug'], m['score']) for m in result['matches'][:2]],
                         [('audi-r8-performance', 92), ('mclaren-f1', 92)])
        with patch('drive_match.CARS', dict(reversed(CARS.items()))):
            self.assertEqual(result, match_drive(answers))

    def test_supercharging_and_both_kinds_of_hybrid(self):
        answers = dict(road='mountain', priority='handling', engine='supercharged',
                       style='futuristic', dream='weekend')
        self.assertEqual(match_drive(answers)['matches'][0]['car']['induction'], 'supercharged')
        answers['engine'] = 'hybrid'
        self.assertEqual(match_drive(answers)['matches'][0]['car']['powertrain'], 'Plug-in hybrid')
        answers.update(road='autobahn', priority='comfort', style='understated', dream='touring')
        self.assertEqual(match_drive(answers)['matches'][0]['car']['powertrain'], 'Mild hybrid')

    def test_invalid_answers_never_produce_a_match(self):
        valid = {name: choices[0] for name, choices in OPTIONS.items()}
        for invalid in (None, [], {}, dict(valid, extra='value'), dict(valid, dream=''),
                        dict(valid, road='revs'), dict(valid, style=['elegant'])):
            with self.subTest(answers=invalid), self.assertRaises(ValueError):
                match_drive(invalid)
