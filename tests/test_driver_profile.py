"""All possible Driver DNA profiles, including each #1 garage car paired with each winner."""
from collections import Counter
from itertools import product
import unittest

from collection import CARS
from drive import CHOICES
from drive_match import OPTIONS, WEIGHTS, match_drive
from driver_profile import SIGNALS, build_profile, heart_story


def answers(choices):
    return dict(zip(OPTIONS, choices.split()))


class DriverProfileTests(unittest.TestCase):
    def test_full_ranking_and_breakdowns_for_all_1024_drives(self):
        winners = Counter()
        for choices in product(*OPTIONS.values()):
            selection = dict(zip(OPTIONS, choices))
            public = match_drive(selection)
            profile = build_profile(dict(reversed(selection.items())))
            self.assertEqual(profile['answers'], selection)
            self.assertEqual(profile['identity'], public['identity'])
            self.assertEqual(profile['description'], public['description'])
            matches = profile['matches']
            self.assertEqual(len(matches), 24)
            self.assertEqual(profile['by_slug'].keys(), CARS.keys())
            self.assertEqual([{key: match[key] for key in ('car', 'score', 'reason')}
                              for match in matches[:3]], public['matches'])
            winners[matches[0]['car']['slug']] += 1
            order = []
            for rank, match in enumerate(matches, 1):
                slug = match['car']['slug']
                self.assertIs(profile['by_slug'][slug], match)
                self.assertEqual(match['rank'], rank)
                self.assertTrue(match['explanation'])
                rows = match['breakdown']
                self.assertEqual([row['label'] for row in rows], [CHOICES[x][0] for x in choices])
                self.assertEqual({row['key']: row['weight'] for row in rows}, WEIGHTS)
                fit = {row['key']: row['fit'] for row in rows}
                self.assertTrue(all(0 <= x <= 100 for x in fit.values()))
                total = sum(fit[key] * weight for key, weight in WEIGHTS.items())
                self.assertEqual(match['score'], (total + 50) // 100)
                order.append((-total, -fit['engine'], -fit['priority'], slug))
            self.assertEqual(order, sorted(order))
            self.assertTrue(all(type(axis['value']) is int and 0 <= axis['value'] <= 100 and axis['insight']
                                for axis in profile['traits']))
        self.assertEqual(sum(winners.values()), 1024)
        self.assertEqual(winners.keys(), CARS.keys())

    def test_axes_are_personal_and_deterministic(self):
        self.assertEqual(SIGNALS.keys(), CHOICES.keys())
        profiles = [
            ('coast exclusivity revs elegant touring', 'Rarity', 79),
            ('autobahn acceleration turbo futuristic speed', 'Power', 97),
            ('track handling revs understated trackday', 'Handling', 87),
            ('coast comfort turbo elegant touring', 'Comfort', 92),
            ('mountain handling revs understated weekend', 'Purity', 93),
            ('autobahn comfort hybrid futuristic speed', 'Innovation', 80),
        ]
        for choices, trait, value in profiles:
            with self.subTest(choices=choices):
                selection = answers(choices)
                traits = build_profile(selection)['traits']
                self.assertEqual([t['name'] for t in traits], [
                    'Raw performance', 'Handling precision', 'Luxury and comfort',
                    'Exclusivity', 'Mechanical purity', 'Innovation'])
                self.assertEqual(traits, build_profile(dict(reversed(selection.items())))['traits'])
                self.assertEqual(max(t['value'] for t in traits), value)
                self.assertIn((trait, value), [(t['short'], t['value']) for t in traits])

    def test_every_heart_and_dna_pair_and_empty_garage(self):
        winners = set()
        for choices in product(*OPTIONS.values()):
            profile = build_profile(dict(zip(OPTIONS, choices)))
            top = profile['matches'][0]['car']
            if top['slug'] in winners:
                continue
            winners.add(top['slug'])
            self.assertIsNone(heart_story(profile, None))
            for car in CARS.values():
                story = heart_story(profile, car)
                self.assertTrue(story.strip())
                self.assertEqual('tops both lists' in story, car == top)
            if winners == CARS.keys():
                break
        self.assertEqual(len(winners), 24)
        ferrari = build_profile(answers('coast exclusivity revs elegant touring'))
        comparison = heart_story(ferrari, CARS['bugatti-chiron'])
        self.assertIn('exclusivity', comparison)
        self.assertIn('naturally aspirated', comparison)

    def test_equal_displayed_scores_explain_the_actual_deciding_factor(self):
        for drive, heart, text in (
            ('mountain handling revs futuristic touring', 'audi-r8-performance', 'before rounding'),
            ('mountain exclusivity supercharged elegant touring', 'ferrari-812-superfast', 'supercharged power'),
            ('mountain handling revs aggressive touring', 'ferrari-812-superfast', 'precise handling'),
            ('mountain handling revs futuristic weekend', 'mclaren-f1', 'alphabetically'),
        ):
            with self.subTest(drive=drive):
                profile = build_profile(answers(drive))
                winner = profile['matches'][0]
                self.assertNotEqual(winner['car']['slug'], heart)
                self.assertEqual(winner['score'], profile['by_slug'][heart]['score'])
                story = heart_story(profile, CARS[heart])
                self.assertIn(text, story)
                self.assertIn(str(winner['score']) + '%', story)
                self.assertNotIn('tops both', story)

    def test_rejects_untrusted_or_incomplete_choices(self):
        valid = answers('coast exclusivity revs elegant touring')
        for invalid in (None, [], {}, dict(valid, score=100), dict(valid, engine='v12'),
                        dict(valid, road=['coast']), dict(valid, dream='coast')):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                build_profile(invalid)
