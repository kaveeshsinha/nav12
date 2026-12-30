"""Selection rules for the member dashboard, independent of account storage."""
from datetime import date, timedelta
from itertools import combinations
import unittest

from collection import CARS
from lounge import lounge_picks
from quotes import ENRICHED_QUOTES, quote_of_the_day


class LoungePickTests(unittest.TestCase):
    day = date(2026, 12, 30)

    def test_empty_garage_has_starters_and_no_personal_claims(self):
        picks = lounge_picks([], self.day)
        starters = [car['slug'] for car, _ in picks['recommendations']]
        self.assertEqual(starters[0], 'ferrari-812-superfast')
        self.assertEqual(len(set(starters)), 3)
        self.assertEqual(picks['duel'], ())
        self.assertEqual(picks['duel_reason'], '')
        self.assertEqual(picks['inspiration'], quote_of_the_day(self.day))

    def test_each_first_save_avoids_repeats_and_gets_a_fresh_verified_voice(self):
        for car in CARS.values():
            with self.subTest(car=car['slug']):
                picks = lounge_picks([car], self.day)
                self.assertEqual(picks['duel'], ())
                suggestions = picks['recommendations']
                self.assertEqual(len(suggestions), 3)
                self.assertEqual(len({c['slug'] for c, _ in suggestions}), 3)
                self.assertTrue(all(c != car and reason for c, reason in suggestions))
                today = picks['inspiration']
                tomorrow = lounge_picks([car], self.day + timedelta(days=1))['inspiration']
                self.assertNotEqual(today, tomorrow)
                self.assertIn(car['brand'], (today['brand'], tomorrow['brand']))
                for quote in (today, tomorrow):
                    self.assertIn(quote, ENRICHED_QUOTES)
                    self.assertTrue(quote['verified'] and quote['source'])

    def test_rank_guides_suggestions_and_the_most_saved_marque_guides_quotes(self):
        first, second, third = (CARS[s] for s in ('ferrari-812-superfast', 'bugatti-chiron',
                                                 'porsche-911-gt3'))
        picks = lounge_picks([first, second, third], self.day)
        self.assertEqual(picks['duel'], (first, third))
        self.assertEqual(picks['inspiration']['brand'], 'ferrari')
        self.assertTrue(all(c['brand'] == 'ferrari' or c['engine_layout'] == 'v12'
                            for c, _ in picks['recommendations']))
        other = lounge_picks([first, second, third, CARS['bugatti-veyron-16-4']], self.day)
        self.assertEqual(other['inspiration']['brand'], 'bugatti')
        self.assertEqual(lounge_picks([second, first, third])['duel'][0], second)

    def test_every_pair_is_in_rank_order_and_has_a_reason(self):
        for pair in combinations(CARS.values(), 2):
            picks = lounge_picks(pair)
            self.assertEqual(picks['duel'], pair)
            self.assertTrue(picks['duel_reason'])

    def test_nearly_full_and_complete_garages_show_only_remaining_cars(self):
        cars = list(CARS.values())
        for size in range(len(cars) - 3, len(cars) + 1):
            picks = lounge_picks(cars[:size])
            self.assertCountEqual([car for car, _ in picks['recommendations']], cars[size:])
            first, second = picks['duel']
            self.assertEqual(first, cars[0])
            self.assertIn(second, cars[1:size])
