"""Save-slot index: read/write the 3-slot bookmark file (pure, no pygame)."""

import os
import sys
import tempfile
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from legacy.pygameview import saveload  # noqa: E402


def slot(sid="abc", **overrides):
    meta = {
        "session_id": sid, "mode": "classic", "floor": 2,
        "hp": 30, "max_hp": 64, "gold": 12, "screen": "combat", "saved_at": 1,
    }
    meta.update(overrides)
    return meta


class SaveLoadTest(unittest.TestCase):
    def test_defaults_to_three_empty_slots(self):
        with tempfile.TemporaryDirectory() as base_dir:
            self.assertEqual([None, None, None], saveload.load_slots(base_dir))

    def test_write_and_read_round_trip(self):
        with tempfile.TemporaryDirectory() as base_dir:
            saveload.write_slot(base_dir, 1, slot("abc"))
            slots = saveload.load_slots(base_dir)
            self.assertIsNone(slots[0])
            self.assertEqual("abc", slots[1]["session_id"])
            self.assertEqual(2, slots[1]["floor"])
            self.assertIsNone(slots[2])

    def test_clear_slot(self):
        with tempfile.TemporaryDirectory() as base_dir:
            saveload.write_slot(base_dir, 0, slot())
            saveload.clear_slot(base_dir, 0)
            self.assertIsNone(saveload.load_slots(base_dir)[0])

    def test_corrupted_file_yields_empty_slots(self):
        with tempfile.TemporaryDirectory() as base_dir:
            os.makedirs(base_dir, exist_ok=True)
            with open(os.path.join(base_dir, "pygame_saves.json"), "w", encoding="utf-8") as handle:
                handle.write("{this is not json")
            self.assertEqual([None, None, None], saveload.load_slots(base_dir))

    def test_rejects_out_of_range_slot(self):
        """A negative index used to silently overwrite the last slot."""
        with tempfile.TemporaryDirectory() as base_dir:
            for bad in (-1, 3, 99):
                with self.assertRaises(ValueError):
                    saveload.write_slot(base_dir, bad, slot())
                with self.assertRaises(ValueError):
                    saveload.clear_slot(base_dir, bad)
            self.assertEqual([None, None, None], saveload.load_slots(base_dir))



if __name__ == "__main__":
    unittest.main()
