"""One-hand mouse-like control: raw landmarks -> palm cursor and pinch edges.

Run with the optional training environment. No classification checkpoint is needed.
"""
import argparse
import http.client
import json
import os
import sys
import threading
import time
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'training'))

from frontend.input.hand_pointer import HandPointer, PointerMailbox
from frontend.input.pointer_calibration import load_profile


class Publisher:
    def __init__(self, url):
        self.url = urlparse(url)
        if self.url.scheme not in ('http', 'https') or not self.url.hostname:
            raise ValueError('publish URL must be HTTP or HTTPS')
        self.mailbox = PointerMailbox(24)
        self.stopped = threading.Event()
        self.reset_requested = threading.Event()
        self._status = {'connected': False, 'listeners': 0, 'sent': 0, 'last_error': '', 'latency_ms': 0}
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        connection = None
        last_warning = 0
        while not self.stopped.is_set():
            frame = self.mailbox.get(.2)
            if frame is None:
                continue
            # Do not replay edges that were stuck behind a slow or disconnected server.
            if time.monotonic()*1000-frame['timestamp_ms'] > 250:
                self.mailbox.clear()
                self.reset_requested.set()
                continue
            try:
                started = time.monotonic()
                if connection is None:
                    cls = http.client.HTTPSConnection if self.url.scheme == 'https' else http.client.HTTPConnection
                    connection = cls(self.url.hostname, self.url.port, timeout=.3)
                path = self.url.path or '/pointer'
                connection.request('POST', path, json.dumps(frame), {'Content-Type': 'application/json'})
                response = connection.getresponse()
                body = json.loads(response.read())
                if response.status != 202:
                    raise RuntimeError(f'pointer bridge returned HTTP {response.status}')
                self._status = {'connected': True, 'listeners': body.get('listeners', 0),
                                'sent': self._status['sent']+1, 'last_error': '',
                                'latency_ms': (time.monotonic()-started)*1000}
            except Exception as exc:
                if connection:
                    connection.close()
                connection = None
                self.mailbox.clear()
                self.reset_requested.set()
                self._status = dict(self._status, connected=False, last_error=str(exc))
                if time.monotonic()-last_warning > 3:
                    print(f'Pointer connection waiting: {exc}', flush=True)
                    last_warning = time.monotonic()
                self.stopped.wait(.15)
        if connection:
            connection.close()

    def close(self):
        self.stopped.set()
        self.thread.join(timeout=.6)

    @property
    def status(self):
        return dict(self._status)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publish', default='http://127.0.0.1:8090/pointer')
    parser.add_argument('--camera', type=int, default=0)
    parser.add_argument('--headless', action='store_true', help='no preview window; Ctrl+C to stop')
    parser.add_argument('--detector', choices=('mediapipe', 'yolo'))
    parser.add_argument('--profile', help='JSON calibration saved by gesture_control.py')
    parser.add_argument('--close-ratio', type=float)
    parser.add_argument('--release-ratio', type=float)
    parser.add_argument('--debounce-ms', type=float)
    parser.add_argument('--smoothing-ms', type=float)
    parser.add_argument('--active-rect', type=float, nargs=4,
                        metavar=('LEFT', 'TOP', 'RIGHT', 'BOTTOM'))
    args = parser.parse_args()
    profile = load_profile(args.profile) if args.profile else None
    detector = args.detector or (profile['detector'] if profile else 'mediapipe')
    if profile and (profile['detector'] != detector or profile['camera'] != args.camera):
        parser.error('Calibration camera/detector differs from the selected input; recalibrate first')
    parameters = dict(profile['pointer']) if profile else {}
    for name in ('close_ratio', 'release_ratio', 'debounce_ms', 'smoothing_ms', 'active_rect'):
        if getattr(args, name) is not None:
            parameters[name] = getattr(args, name)
    pointer = HandPointer(**parameters)
    import cv2
    from landmarks import open_camera
    from tools.pointer_tracker import PointerTracker

    tracker = PointerTracker(detector=detector, max_hands=2)
    cap = open_camera(args.camera)
    if not cap.isOpened():
        tracker.close()
        cap.release()
        raise SystemExit('Camera did not open')
    publisher = Publisher(args.publish)
    print(f'Pointer -> {args.publish}. Move your palm; pinch and release to click. '
          'Open fingers after re-entry. Q/Esc closes preview; Ctrl+C stops headless.', flush=True)
    last_publish = 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            frame = cv2.flip(frame, 1)
            hands = tracker.process(frame)
            if publisher.reset_requested.is_set():
                publisher.reset_requested.clear()
                pointer.reset()
                publisher.mailbox.put(pointer.packet(time.monotonic()*1000, 'cancel', False, False))
            event = pointer.step(hands, hand_ids=tracker.hand_ids)
            if event['phase'] != 'move' or event['timestamp_ms']-last_publish >= 33:
                publisher.mailbox.put(event)
                last_publish = event['timestamp_ms']
            if not args.headless:
                h, w = frame.shape[:2]
                for hand in hands:
                    for point in hand:
                        cv2.circle(frame, (int(point[0]*w), int(point[1]*h)), 2, (80, 240, 170), -1)
                l, t, r, b = pointer.active_rect
                cv2.rectangle(frame, (int(l*w), int(t*h)), (int(r*w), int(b*h)), (255, 190, 70), 1)
                message = f"{event['phase']}  x={event['x']:.2f} y={event['y']:.2f}  {'PINCH' if event['pinched'] else 'OPEN'}"
                cv2.putText(frame, message, (12, 26), cv2.FONT_HERSHEY_SIMPLEX, .6, (100, 240, 220), 2)
                cv2.imshow('Card Depths pointer - Q to quit', frame)
                if cv2.waitKey(1) & 0xff in (27, ord('q')):
                    break
    except KeyboardInterrupt:
        pass
    finally:
        publisher.mailbox.clear()
        publisher.mailbox.put(pointer.step([]))
        time.sleep(.05)
        publisher.close()
        cap.release()
        tracker.close()
        if not args.headless:
            cv2.destroyAllWindows()


if __name__ == '__main__':
    main()
