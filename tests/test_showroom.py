"""Read-only garage summaries and exact reference-car links."""
import os
import tempfile
import unittest
from unittest.mock import patch

from flask import template_rendered
from sqlalchemy import event

from accounts import AccountStore
from collection import CARS, ENGINE_STORIES
from garage import GarageStore, _garage_stats

# app.py initializes storage at import, including when running only this file.
_storage = tempfile.TemporaryDirectory(prefix='nav12-showroom-')
with patch.dict(os.environ, {'APP_ENV': 'development', 'DATA_DIR': _storage.name,
                             'DATABASE_URL': 'sqlite:///:memory:'}):
    from app import app


class ShowroomTests(unittest.TestCase):
    def setUp(self):
        accounts = AccountStore('sqlite:///:memory:')
        self.addCleanup(accounts.close)
        accounts.initialize()
        self.store = GarageStore(accounts)
        self.store.initialize()
        extensions = patch.dict(app.extensions, accounts=accounts, garage=self.store)
        extensions.start()
        self.addCleanup(extensions.stop)
        self.username = 'ShowroomDriver'
        accounts.create_account(self.username, 'Showroom-test-password')
        self.client = app.test_client()
        with self.client.session_transaction() as session:
            session['username'] = self.username
            session['auth_version'] = app.extensions['recovery'].snapshot(self.username)['version']

    def showroom(self, slugs):
        for slug in slugs:
            self.store.add(self.username, slug)
        view = {}
        queries = []

        def capture(sender, template, context, **kwargs):
            view.update(context)

        def record(conn, cursor, statement, parameters, context, executemany):
            if 'garage_favourites' in statement:
                queries.append(statement)

        event.listen(self.store.engine, 'before_cursor_execute', record)
        self.addCleanup(event.remove, self.store.engine, 'before_cursor_execute', record)
        with template_rendered.connected_to(capture, app):
            response = self.client.get('/garage')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(queries), 1, queries)
        self.assertTrue(queries[0].startswith('SELECT'))
        return view['garage_saved'], view['garage_stats']

    def test_empty_garage_has_no_leaders(self):
        saved, stats = self.showroom([])
        self.assertEqual(saved, [])
        self.assertEqual(stats, {'brands': 0, 'layouts': 0, 'top_power': None,
                                 'top_speed': None, 'favourite_brand': None})

    def test_reference_trio_preserves_rank_and_uses_one_garage_read(self):
        slugs = ['ferrari-812-superfast', 'bugatti-chiron', 'porsche-911-gt3']
        saved, stats = self.showroom(slugs)
        self.assertEqual([entry['car']['slug'] for entry in saved], slugs)
        self.assertEqual([entry['rank'] for entry in saved], [1, 2, 3])
        self.assertEqual([entry['guide'] for entry in saved], ['na-v12', 'w16', 'flat-six'])
        self.assertEqual((stats['brands'], stats['layouts']), (3, 3))
        self.assertIsNone(stats['favourite_brand'])
        self.assertIs(stats['top_power'], CARS['bugatti-chiron'])
        self.assertIs(stats['top_speed'], CARS['bugatti-chiron'])

    def test_only_the_actual_reference_car_can_preselect_an_engine(self):
        saved, stats = self.showroom(CARS)
        self.assertEqual(len(saved), len(CARS))
        self.assertEqual({entry['guide']: entry['car']['slug'] for entry in saved if entry['guide']},
                         {slug: story['car'] for slug, story in ENGINE_STORIES.items()})
        for entry in saved:
            car = entry['car']
            with self.subTest(car=car['slug']):
                if entry['guide']:
                    self.assertEqual(ENGINE_STORIES[entry['guide']]['car'], car['slug'])
                self.assertEqual(entry['engine_link'], entry['guide'] or car['engine_layout'])
        self.assertIsNone(stats['favourite_brand'])

    def test_mixed_garage_counts_layouts_and_preserves_speed_bounds(self):
        saved, stats = self.showroom(['ferrari-296-gtb', 'porsche-911-turbo-s',
                                      'ferrari-812-superfast', 'mercedes-sl-65-amg'])
        self.assertIsNone(saved[1]['guide'])
        self.assertEqual(saved[1]['engine_link'], 'flat-six')
        self.assertEqual((stats['brands'], stats['layouts']), (3, 3))
        self.assertEqual(stats['favourite_brand'], 'Ferrari')
        self.assertIs(stats['top_power'], CARS['ferrari-296-gtb'])
        self.assertIs(stats['top_speed'], CARS['ferrari-812-superfast'])
        self.assertEqual(stats['top_speed']['speed'], '>340')

    def test_tied_figures_keep_rank_and_unknown_speeds_are_excluded(self):
        unknown = dict(CARS['porsche-911-gt3'], speed='Unconfirmed')
        self.assertIsNone(_garage_stats([unknown])['top_speed'])
        first = CARS['bmw-m4-competition']
        stats = _garage_stats([unknown, first, CARS['audi-rs6-avant']])
        self.assertIs(stats['top_speed'], first)
        self.assertIs(_garage_stats([unknown, first])['top_power'], unknown)
