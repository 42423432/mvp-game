"""Run state round-trips and the three stores are interchangeable."""

import os
import shutil
import sys
import sqlite3
import unittest
from unittest.mock import patch

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from backend.domain import game_state, mapgen  # noqa: E402
from backend.domain.run_state import RunState  # noqa: E402
from backend.service.store_json import JsonFileStore  # noqa: E402
from backend.service.store_memory import MemoryStore  # noqa: E402
from backend.service.store_sqlite import SqliteStore  # noqa: E402


def run_in_combat(seed=12):
    run = game_state.new_run("persist", "classic", seed)
    run.pending = {"combat_kind": mapgen.BATTLE}
    run.screen = "combat"
    from backend.domain import combat as combatus

    combatus.start_combat(run, mapgen.encounter_for(run, mapgen.BATTLE, run.floor), [])
    return run


class RoundTripTest(unittest.TestCase):
    def test_run_state_survives_dict_round_trip(self):
        run = run_in_combat()
        clone = RunState.from_dict(run.to_dict())
        self.assertEqual(run.to_dict(), clone.to_dict())
        self.assertEqual(run.combat.turn, clone.combat.turn)
        self.assertEqual(len(run.deck), len(clone.deck))

    def test_rng_state_is_part_of_the_round_trip(self):
        run = run_in_combat()
        run.rng.randint(1, 6, "probe")
        clone = RunState.from_dict(run.to_dict())
        self.assertEqual(run.rng.to_dict(), clone.rng.to_dict())


class StoreTest(unittest.TestCase):
    def setUp(self):
        base = os.path.join(PROJECT_ROOT, "var", "test-stores")
        os.makedirs(base, exist_ok=True)
        self.workdir = os.path.join(base, self._testMethodName)
        shutil.rmtree(self.workdir, ignore_errors=True)
        os.makedirs(self.workdir, exist_ok=True)
        self.stores = [
            MemoryStore(),
            JsonFileStore(os.path.join(self.workdir, "json")),
            SqliteStore(os.path.join(self.workdir, "runs.db")),
        ]

    def tearDown(self):
        shutil.rmtree(self.workdir, ignore_errors=True)

    def test_all_stores_round_trip_the_same_payload(self):
        payload = run_in_combat().to_dict()
        for store in self.stores:
            with self.subTest(store=store.name):
                store.save(payload)
                self.assertEqual(payload, store.load(payload["session_id"]))
                self.assertIn(payload["session_id"], store.sessions())

    def test_missing_session_returns_none(self):
        for store in self.stores:
            with self.subTest(store=store.name):
                self.assertIsNone(store.load("does-not-exist"))

    def test_corrupt_json_is_ignored_not_raised(self):
        store = JsonFileStore(os.path.join(self.workdir, "corrupt"))
        path = os.path.join(store.directory, "broken.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        self.assertIsNone(store.load("broken"))

    def test_sqlite_connections_close_on_success_and_failure(self):
        connections = []
        real_connect = sqlite3.connect
        def connect(*args, **kwargs):
            conn = real_connect(*args, **kwargs)
            connections.append(conn)
            return conn
        with patch('backend.service.store_sqlite.sqlite3.connect', side_effect=connect):
            store = SqliteStore(os.path.join(self.workdir, 'closed.db'))
            store.save({'session_id': 'probe', 'value': 1})
            self.assertEqual({'session_id': 'probe', 'value': 1}, store.load('probe'))
            self.assertEqual(['probe'], store.sessions())
            with self.assertRaises(TypeError):
                store.save({'session_id': 'probe', 'invalid': {object()}})
            self.assertEqual(1, store.load('probe')['value'])
        self.assertEqual(6, len(connections))
        for conn in connections:
            with self.assertRaises(sqlite3.ProgrammingError):
                conn.execute('SELECT 1')


if __name__ == "__main__":
    unittest.main()
