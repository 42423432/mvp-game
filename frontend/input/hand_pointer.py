"""Camera-independent continuous hand pointer and bounded transport mailbox.

Landmarks are image coordinates, before wrist-relative classification normalization.
No classifier or optional numerical library is needed by this state machine.
"""
import math
import threading
import time
from collections import deque
from uuid import uuid4


def measure_hand(hand):
    """Shared calibration/live geometry, retaining image position and a closed-fist guard."""
    try:
        if len(hand) != 21 or any(len(point) < 3 or not all(math.isfinite(float(v)) for v in point[:3]) for point in hand):
            return None
        scale = max(math.dist(hand[5][:2], hand[17][:2]), math.dist(hand[0][:2], hand[9][:2]))
        if scale < .015:
            return None
        center = [sum(float(hand[i][axis]) for i in (0, 5, 9, 13, 17))/5 for axis in (0, 1)]
        relaxed = sum(math.dist(hand[tip][:2], hand[0][:2]) > 1.10*math.dist(hand[pip][:2], hand[0][:2])
                      for tip, pip in ((12, 10), (16, 14), (20, 18)))
        return {'ratio': math.dist(hand[4][:2], hand[8][:2])/scale,
                'center': center, 'scale': scale, 'open_fingers': relaxed}
    except (TypeError, ValueError, OverflowError):
        return None


class PointerMailbox:
    """Coalesce adjacent motion, preserve edges, cancel rather than replay overflow."""
    def __init__(self, capacity=64):
        self.capacity = capacity
        self.pending = deque()
        self.condition = threading.Condition()

    def put(self, frame):
        with self.condition:
            if frame['phase'] == 'move' and self.pending and self.pending[-1]['phase'] == 'move':
                self.pending[-1] = frame
            elif len(self.pending) >= self.capacity:
                self.pending.clear()
                self.pending.append(dict(frame, phase='cancel', tracking=False, pinched=False))
            else:
                self.pending.append(frame)
            self.condition.notify()

    def get(self, timeout=1.):
        with self.condition:
            if not self.pending:
                self.condition.wait(timeout)
            return self.pending.popleft() if self.pending else None

    def clear(self):
        with self.condition:
            self.pending.clear()


class HandPointer:
    def __init__(self, close_ratio=.25, release_ratio=.42, debounce_ms=80,
                 active_rect=(.15, .15, .85, .85), smoothing_ms=45):
        if not 0 < close_ratio < release_ratio:
            raise ValueError('close ratio must be positive and less than release ratio')
        left, top, right, bottom = active_rect
        if not 0 <= left < right <= 1 or not 0 <= top < bottom <= 1:
            raise ValueError('active rectangle must be inside the image')
        if debounce_ms < 0 or smoothing_ms < 0:
            raise ValueError('timings must be non-negative')
        self.close_ratio, self.release_ratio = close_ratio, release_ratio
        self.debounce_ms, self.smoothing_ms = debounce_ms, smoothing_ms
        self.active_rect = active_rect
        self.stream_id, self.sequence = uuid4().hex, 0
        self.position = (.5, .5)
        self.last_wrist = None
        self.last_time = None
        self.last_seen = None
        self.primary_id = None
        self.observation = None
        self.last_reason = 'waiting'
        self.reset()

    def reset(self):
        self.armed = False
        self.closed = False
        self.candidate = None
        self.candidate_since = None

    def packet(self, now, phase, tracking, pinched):
        self.sequence += 1
        return {'type': 'pointer', 'stream_id': self.stream_id, 'seq': self.sequence,
                'timestamp_ms': float(now), 'x': self.position[0], 'y': self.position[1],
                'phase': phase, 'tracking': bool(tracking), 'pinched': bool(pinched)}

    def step(self, hands, timestamp_ms=None, hand_ids=None):
        now = time.monotonic() * 1000 if timestamp_ms is None else float(timestamp_ms)
        if not math.isfinite(now) or (self.last_time is not None and now < self.last_time):
            raise ValueError('timestamps must be finite and monotonic')
        gap = self.last_time is not None and now - self.last_time > 250
        dt = 50 if self.last_time is None else now - self.last_time
        self.last_time = now
        self.observation = None
        if gap:
            self.reset()
            self.last_reason = 'gap'
            return self.packet(now, 'cancel', False, False)
        ids = list(hand_ids) if hand_ids is not None else [None]*len(hands)
        if len(ids) != len(hands):
            raise ValueError('hand identity count must match landmarks')
        valid = [(hand, identity, measured) for hand, identity in zip(hands, ids)
                 if (measured := measure_hand(hand)) is not None]
        hand = None
        if valid:
            if self.last_wrist is not None and self.last_seen is not None and now - self.last_seen < 350:
                candidates = [item for item in valid if self.primary_id is None or hand_ids is None or item[1] == self.primary_id]
                if candidates:
                    closest = min(candidates, key=lambda item: math.dist(item[0][0][:2], self.last_wrist))
                    if math.dist(closest[0][0][:2], self.last_wrist) <= .28:
                        hand, identity, measured = closest
            else:
                hand, identity, measured = max(valid, key=lambda item: item[2]['scale'])
                self.reset()
        if hand is None:
            self.reset()
            self.last_reason = 'missing_or_changed_hand'
            return self.packet(now, 'cancel', False, False)
        self.observation = measured
        self.primary_id = identity
        self.last_wrist = tuple(float(v) for v in hand[0][:2])
        self.last_seen = now
        center = measured['center']
        left, top, right, bottom = self.active_rect
        target = (max(0., min(1., (center[0]-left)/(right-left))),
                  max(0., min(1., (center[1]-top)/(bottom-top))))
        alpha = 1. if not self.smoothing_ms else 1-math.exp(-max(1., dt)/self.smoothing_ms)
        self.position = tuple(old+(new-old)*alpha for old, new in zip(self.position, target))
        ratio = measured['ratio']
        if not measured['open_fingers']:
            self.reset()
            self.last_reason = 'closed_fingers'
            return self.packet(now, 'cancel', False, False)
        self.last_reason = 'tracking'
        if not self.armed:
            if ratio >= self.release_ratio:
                if self.candidate != 'ready':
                    self.candidate, self.candidate_since = 'ready', now
                if now-self.candidate_since >= self.debounce_ms:
                    self.armed, self.closed, self.candidate = True, False, None
            else:
                self.candidate = None
            return self.packet(now, 'move', True, not self.armed)
        desired = self.closed
        if not self.closed and ratio <= self.close_ratio:
            desired = True
        elif self.closed and ratio >= self.release_ratio:
            desired = False
        phase = 'move'
        if desired != self.closed:
            if self.candidate != desired:
                self.candidate, self.candidate_since = desired, now
            if now-self.candidate_since >= self.debounce_ms:
                self.closed, self.candidate = desired, None
                phase = 'down' if desired else 'up'
        else:
            self.candidate = None
        return self.packet(now, phase, True, self.closed)
