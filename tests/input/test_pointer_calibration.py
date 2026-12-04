"""Calibration must reject ambiguous gestures and preserve the last usable profile."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from frontend.input.pointer_calibration import build_profile, validate_profile, load_profile, save_profile


class CalibrationTest(unittest.TestCase):
    def samples(self):
        return [(.8 + i * .001) for i in range(30)], [(.10 + i * .001) for i in range(30)]

    def profile(self, **kwargs):
        opened, pinched = self.samples()
        return build_profile(opened, pinched, **kwargs)

    def test_thresholds_are_between_robust_sample_boundaries(self):
        profile = self.profile()
        pointer, summary = profile['pointer'], profile['summary']
        self.assertLess(summary['pinch']['p90'], pointer['close_ratio'])
        self.assertLess(pointer['close_ratio'], pointer['release_ratio'])
        self.assertLess(pointer['release_ratio'], summary['open']['p10'])
        self.assertEqual([.15, .15, .85, .85], pointer['active_rect'])
        self.assertEqual(30, summary['open']['count'])

    def test_nonfinite_and_invalid_samples_do_not_count_as_frames(self):
        opened, pinched = self.samples()
        profile = build_profile(opened + [None, float('nan'), float('inf'), -1, True], pinched)
        self.assertEqual(30, profile['summary']['open']['count'])
        self.assertEqual(5, profile['summary']['open']['discarded_count'])

    def test_extreme_integer_sample_is_discarded_instead_of_crashing(self):
        opened, pinched = self.samples()
        profile = build_profile(opened + [10**10000], pinched)
        self.assertEqual(1, profile['summary']['open']['discarded_count'])

    def test_at_least_twenty_good_frames_are_required_per_gesture(self):
        opened, pinched = self.samples()
        for a, b in [(opened[:19], pinched), (opened, pinched[:19]), ([float('nan')]*30, pinched)]:
            with self.subTest(a=len(a), b=len(b)), self.assertRaisesRegex(ValueError, '至少 20 帧'):
                build_profile(a, b)

    def test_overlapping_and_reversed_samples_are_rejected(self):
        opened, pinched = self.samples()
        for a, b in [(opened, opened), (pinched, opened), ([.32]*30, [.27]*30)]:
            with self.subTest(a=a[0], b=b[0]), self.assertRaisesRegex(ValueError, '分离不足'):
                build_profile(a, b)

    def test_single_extreme_does_not_choose_the_threshold(self):
        opened, pinched = self.samples()
        clean = build_profile(opened, pinched)
        noisy = build_profile(opened + [0], pinched + [4])
        self.assertLess(abs(clean['pointer']['close_ratio']-noisy['pointer']['close_ratio']), .01)

    def test_calibrated_operating_range_and_source_metadata_are_preserved(self):
        profile = self.profile(top_left=(.2, .25), bottom_right=(.8, .85), detector='yolo+onnx', camera=2)
        self.assertEqual([.2, .25, .8, .85], profile['pointer']['active_rect'])
        self.assertTrue(profile['summary']['range_calibrated'])
        self.assertEqual('yolo+onnx', profile['detector'])
        self.assertEqual(2, profile['camera'])

    def test_incomplete_inverted_or_tiny_ranges_are_rejected(self):
        for kwargs in [dict(top_left=(.2, .2)), dict(top_left=(.8, .8), bottom_right=(.2, .2)),
                       dict(top_left=(.2, .2), bottom_right=(.25, .7)),
                       dict(top_left=(-.2, .2), bottom_right=(.7, .7))]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError): self.profile(**kwargs)

    def test_validate_returns_an_independent_copy(self):
        original = self.profile()
        normalized = validate_profile(original)
        normalized['pointer']['active_rect'][0] = .1
        normalized['summary']['open']['count'] = 999
        self.assertEqual(.15, original['pointer']['active_rect'][0])
        self.assertEqual(30, original['summary']['open']['count'])

    def test_malformed_profile_fields_are_rejected(self):
        base = self.profile()
        changes = [('version', True), ('version', 2), ('camera', -1), ('camera', True),
                   ('detector', ''), ('pointer', {}), ('summary', {})]
        for field, value in changes:
            candidate = copy.deepcopy(base)
            candidate[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError): validate_profile(candidate)
        for field, value in [('close_ratio', float('nan')), ('release_ratio', .01),
                             ('debounce_ms', -1), ('smoothing_ms', float('inf')),
                             ('active_rect', [0, 0, 2, 1])]:
            candidate = copy.deepcopy(base)
            candidate['pointer'][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError): validate_profile(candidate)

    def test_malformed_sampling_summary_is_rejected(self):
        for field, value in [('count', 19), ('count', True), ('p10', float('nan')), ('p50', -1)]:
            profile = self.profile()
            profile['summary']['open'][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError): validate_profile(profile)
        profile = self.profile()
        profile['summary']['extra'] = float('inf')
        with self.assertRaises(ValueError): validate_profile(profile)

    def test_save_and_load_round_trip_in_utf8(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'profiles' / 'camera.json'
            profile = self.profile(detector='手部追踪')
            save_profile(path, profile)
            self.assertEqual(profile, load_profile(path))
            self.assertIn('手部追踪', path.read_text(encoding='utf-8'))
            self.assertEqual([], list(path.parent.glob('*.tmp')))

    def test_invalid_save_does_not_overwrite_existing_profile(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'camera.json'
            save_profile(path, self.profile())
            before = path.read_bytes()
            with self.assertRaises(ValueError): save_profile(path, {})
            self.assertEqual(before, path.read_bytes())

    def test_invalid_and_missing_json_have_readable_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'camera.json'
            with self.assertRaisesRegex(ValueError, '无法读取'): load_profile(path)
            path.write_text('{bad json', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, '无法读取'): load_profile(path)
            path.write_text(json.dumps({'version': 99}), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, '版本'): load_profile(path)

    def test_oversized_summary_is_not_saved(self):
        profile = self.profile()
        profile['summary']['extra'] = 'x' * (64 * 1024)
        with self.assertRaisesRegex(ValueError, '过大'): validate_profile(profile)


if __name__ == '__main__':
    unittest.main()
