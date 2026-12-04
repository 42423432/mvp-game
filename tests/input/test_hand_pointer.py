"""Geometric pointer edges and transport failure handling, without a camera."""
import math
import unittest

from frontend.input.hand_pointer import HandPointer, PointerMailbox
from frontend.web_gui import validate_pointer


def hand(closed=False, x=.4):
    points = [[x, .5, 0.] for _ in range(21)]
    points[0] = [x, .65, 0.]
    points[5] = [x-.08, .45, 0.]
    points[9] = [x, .42, 0.]
    points[13] = [x+.04, .45, 0.]
    points[17] = [x+.08, .48, 0.]
    points[8] = [x-.05, .25, 0.]
    points[4] = [x-.04 if closed else x+.12, .25, 0.]
    for pip, tip, dx in ((10, 12, 0), (14, 16, .04), (18, 20, .08)):
        points[pip] = [x+dx, .35, 0.]
        points[tip] = [x+dx, .20, 0.]
    return points


class PointerTest(unittest.TestCase):
    def ready(self):
        pointer = HandPointer(debounce_ms=60, smoothing_ms=0)
        pointer.step([hand()], 0)
        pointer.step([hand()], 60)
        return pointer

    def test_click_has_exactly_one_down_and_up(self):
        pointer = self.ready()
        frames = [pointer.step([hand(closed)], stamp) for closed, stamp in
                  [(True, 80), (True, 140), (True, 200), (False, 220), (False, 280)]]
        self.assertEqual(['move', 'down', 'move', 'move', 'up'], [p['phase'] for p in frames])

    def test_held_pinch_cannot_repeat(self):
        pointer = self.ready()
        frames = [pointer.step([hand(True)], stamp) for stamp in range(80, 1200, 20)]
        self.assertEqual(1, sum(p['phase'] == 'down' for p in frames))

    def test_closed_hand_on_entry_must_open_before_clicking(self):
        pointer = HandPointer(debounce_ms=60)
        frames = [pointer.step([hand(True)], t) for t in range(0, 300, 20)]
        self.assertFalse(any(p['phase'] == 'down' for p in frames))

    def test_missing_hand_cancels_instead_of_releasing(self):
        pointer = self.ready()
        pointer.step([hand(True)], 80)
        self.assertEqual('down', pointer.step([hand(True)], 140)['phase'])
        frame = pointer.step([], 160)
        self.assertEqual('cancel', frame['phase'])
        self.assertFalse(frame['tracking'])
        self.assertNotEqual('down', pointer.step([hand(True)], 180)['phase'])

    def test_tracking_gap_requires_rearming(self):
        pointer = self.ready()
        self.assertEqual('cancel', pointer.step([hand(True)], 1000)['phase'])

    def test_closed_fist_never_acts_as_pinch(self):
        pointer = self.ready()
        fist = hand(True)
        for tip in (12, 16, 20): fist[tip][1] = .53
        self.assertEqual('cancel', pointer.step([fist], 80)['phase'])
        self.assertEqual('closed_fingers', pointer.last_reason)

    def test_other_handedness_cannot_release_primary_pinch(self):
        pointer = HandPointer(debounce_ms=60)
        pointer.step([hand()], 0, ['Left'])
        pointer.step([hand()], 60, ['Left'])
        pointer.step([hand(True)], 80, ['Left'])
        self.assertEqual('down', pointer.step([hand(True)], 140, ['Left'])['phase'])
        self.assertEqual('cancel', pointer.step([hand()], 160, ['Right'])['phase'])

    def test_second_hand_does_not_replace_primary(self):
        pointer = self.ready()
        x = pointer.step([hand(x=.4), hand(x=.8)], 80)['x']
        self.assertAlmostEqual(x, pointer.step([hand(x=.8), hand(x=.4)], 100)['x'])
        self.assertFalse(pointer.step([hand(x=.8)], 120)['tracking'])

    def test_palm_position_does_not_jump_when_fingertips_close(self):
        pointer = self.ready()
        self.assertEqual(pointer.step([hand()], 80)['x'], pointer.step([hand(True)], 100)['x'])

    def test_coordinates_are_clamped_and_finite(self):
        pointer = HandPointer(smoothing_ms=0)
        for x in (.01, .99):
            pointer.last_wrist = None
            result = pointer.step([hand(x=x)])
            self.assertTrue(0 <= result['x'] <= 1 and math.isfinite(result['y']))

    def test_reverse_timestamp_and_bad_settings_are_rejected(self):
        pointer = self.ready()
        with self.assertRaises(ValueError): pointer.step([], 10)
        with self.assertRaises(ValueError): HandPointer(close_ratio=.5, release_ratio=.4)
        with self.assertRaises(ValueError): HandPointer(active_rect=(.8, 0, .2, 1))


class MailboxTest(unittest.TestCase):
    def frame(self, sequence, phase='move'):
        return {'type': 'pointer', 'stream_id': 'test', 'seq': sequence, 'timestamp_ms': sequence*20,
                'x': .5, 'y': .5, 'phase': phase, 'tracking': True, 'pinched': phase == 'down'}

    def test_motion_is_coalesced_without_losing_edges(self):
        mailbox = PointerMailbox()
        for frame in [self.frame(1), self.frame(2), self.frame(3, 'down'), self.frame(4), self.frame(5), self.frame(6, 'up')]:
            mailbox.put(frame)
        self.assertEqual([2, 3, 5, 6], [mailbox.get(0)['seq'] for _ in range(4)])

    def test_overflow_cancels_stale_clicks(self):
        mailbox = PointerMailbox(2)
        for i in range(3): mailbox.put(self.frame(i, 'down'))
        self.assertEqual('cancel', mailbox.get(0)['phase'])
        self.assertIsNone(mailbox.get(0))

    def test_protocol_rejects_invalid_values_and_edges(self):
        base = self.frame(1)
        self.assertEqual(base, validate_pointer(base))
        for patch in ({'x': float('nan')}, {'y': 2}, {'seq': True}, {'tracking': 1},
                      {'phase': 'up', 'pinched': True}, {'phase': 'down', 'pinched': False}):
            with self.subTest(patch=patch), self.assertRaises(ValueError): validate_pointer(dict(base, **patch))


if __name__ == '__main__':
    unittest.main()
