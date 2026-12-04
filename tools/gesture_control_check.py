"""Synthetic GUI workflow check. Does not open a camera or measure real accuracy."""
import os
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import numpy as np
    from PySide6.QtWidgets import QApplication
    from frontend.input.hand_pointer import measure_hand
    from frontend.input.pointer_calibration import load_profile
    from tests.input.test_hand_pointer import hand
    from tools import gesture_control
    previous_exec, previous_argv, previous_root = QApplication.exec, sys.argv, gesture_control.ROOT
    with tempfile.TemporaryDirectory(prefix='pointer-ui-') as directory:
        profile_path = Path(directory) / 'test_profile.json'
        # Any practice results produced by regression cases stay in this temporary workspace.
        gesture_control.ROOT = Path(directory)

        def check(_app):
            window = next(widget for widget in QApplication.topLevelWidgets() if type(widget).__name__ == 'GestureWindow')
            assert not window.play.isEnabled() and window.publisher is None
            window.camera_ready = True
            window.update_buttons()

            class Worker:
                serial = 0
                current = None
                frozen = stale = False

                def take(self):
                    if not self.frozen: self.serial += 1
                    return (self.serial, np.zeros((480, 640, 3), np.uint8), [self.current], ['Left'],
                            time.monotonic()*1000-(1000 if self.stale else 0), {'fps': 30., 'tracking_ms': 10.})

                def isRunning(self): return False

            worker = Worker()
            window.worker = worker
            for index in range(4):
                pose = hand(index == 1)
                if index >= 2:
                    dx, dy = (-.12, -.12) if index == 2 else (.18, .18)
                    pose = [[x+dx, y+dy, z] for x, y, z in pose]
                observed = measure_hand(pose)
                worker.current = pose
                # The fixture teleports between corners; allow the old association to expire.
                window.pointer.last_seen = time.monotonic()*1000-400
                window.capture_step()
                window.capture_started = time.monotonic()-3.
                value = observed['ratio'] if index < 2 else observed['center']
                window.samples[index] = [value]*19
                window.poll()
                assert window.step_index == index+1, f'Calibration did not advance at step {index}: {window.prompt.text()}'
                assert window.publisher is None and window.mode == 'preview', 'Calibration must never publish clicks'
            profile = load_profile(profile_path)
            assert profile['pointer']['active_rect'][2] > profile['pointer']['active_rect'][0]
            assert window.play.isEnabled()
            window.start_practice('click')
            assert window.publisher is None and window.mode == 'practice'
            x, y = window.pad.center(window.pad.sequence[0])
            down = {'phase':'down', 'tracking':True, 'x':x, 'y':y}
            window.pad.feed(down, True)
            window.pad.feed(dict(down, phase='cancel', tracking=False), False)
            window.pad.feed(dict(down, phase='up'), True)
            assert not window.pad.results, 'Lost tracking must not complete a practice click'
            result = None
            for expected in window.pad.sequence:
                x, y = window.pad.center(expected)
                packet = {'phase':'down', 'tracking':True, 'x':x, 'y':y}
                window.pad.feed(packet, True)
                result = window.pad.feed(dict(packet, phase='up'), True)
            assert result['correct'] == 12 and result['status'] == 'complete'
            assert window.publisher is None
            window.pad.start('idle')
            window.pad.started -= 61
            idle = window.pad.feed({'phase':'move','tracking':False,'x':.5,'y':.5}, False)
            assert idle['status'] == 'complete' and not idle['coverage_valid'], 'Empty-camera idle check cannot pass'

            def idle_session(tracking):
                window.pad.start('idle')
                started = window.pad.started
                result = None
                with patch.object(gesture_control.time, 'monotonic') as monotonic:
                    for frame in range(1, 303):
                        monotonic.return_value = started+frame*.2
                        result = window.pad.feed({'phase':'move' if tracking else 'cancel', 'tracking':tracking,
                                                  'x':.5, 'y':.5}, True)
                        if result: break
                assert result and result['observed_seconds'] >= 54
                return result

            cancelled = idle_session(False)
            assert cancelled['hand_visible_seconds'] >= 54 and cancelled['tracking_seconds'] == 0
            assert not cancelled['coverage_valid'], 'Visible but cancelled hands cannot pass idle coverage'
            window.save_result(cancelled)
            assert '不足，不能判定通过' in window.result.text()
            tracked = idle_session(True)
            assert tracked['coverage_valid'] and tracked['tracking_seconds'] >= 54, 'Stable tracking must remain eligible'

            for activity in ('control', 'calibration', 'practice'):
                window.camera_ready = True
                window.mode = 'control' if activity == 'control' else 'preview'
                if activity == 'calibration': window.capture_started = time.monotonic()
                if activity == 'practice':
                    window.mode = 'practice'
                    window.pad.start('click')
                worker.frozen = worker.stale = True
                assert worker.serial == window.last_serial, 'The stale fixture must repeat the last consumed frame'
                window.poll()
                assert window.mode == 'preview' and window.capture_started is None and window.pad.mode is None
                assert not window.camera_ready and not window.play.isEnabled() and not window.capture.isEnabled()
                assert '超时' in window.status.text()
                worker.frozen = worker.stale = False
                window.poll()
                assert window.camera_ready and window.play.isEnabled()
                assert window.mode == 'preview', 'Fresh frames must not restart control or practice automatically'
                assert window.publisher is None
            window.close()
            print('OK: synthetic calibration and click practice; valid tracking coverage; stale-frame stop and preview-only recovery')
            return 0

        try:
            QApplication.exec = check
            sys.argv = ['gesture_control_check', '--no-camera', '--profile', str(profile_path)]
            return gesture_control.main()
        finally:
            QApplication.exec, sys.argv = previous_exec, previous_argv
            gesture_control.ROOT = previous_root


if __name__ == '__main__':
    raise SystemExit(main())
