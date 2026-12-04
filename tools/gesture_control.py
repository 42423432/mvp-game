"""Guided calibration, local click practice and live control. Images are never saved."""
import argparse
from collections import deque
from datetime import datetime
import json
import os
from pathlib import Path
import statistics
import sys
import threading
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'training'))

from frontend.input.hand_pointer import HandPointer
from frontend.input.pointer_calibration import build_profile, load_profile, save_profile
from tools.live_pointer import Publisher


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publish', default='http://127.0.0.1:8097/pointer')
    parser.add_argument('--camera', type=int, default=0)
    parser.add_argument('--detector', choices=('mediapipe', 'yolo'), default='mediapipe')
    parser.add_argument('--profile', type=Path, default=ROOT / 'var/pointer_profile.json')
    parser.add_argument('--smoke-seconds', type=float, default=0, help='automatically close after N seconds (preview only)')
    parser.add_argument('--no-camera', action='store_true', help='UI inspection only; controls remain disabled')
    parser.add_argument('--ui-snapshot', type=Path, help='save the empty UI only; requires --no-camera')
    args = parser.parse_args()
    if args.camera < 0 or args.smoke_seconds < 0:
        parser.error('camera and smoke-seconds must be non-negative')
    if args.ui_snapshot and not args.no_camera:
        parser.error('--ui-snapshot only works with --no-camera')

    from PySide6.QtCore import Qt, QThread, Signal, QTimer, QRectF
    from PySide6.QtGui import QImage, QPainter, QColor, QPen, QShortcut, QKeySequence, QFontDatabase, QFont
    from PySide6.QtWidgets import (QApplication, QWidget, QLabel, QPushButton, QVBoxLayout,
                                  QHBoxLayout, QProgressBar, QGroupBox)

    class CameraWorker(QThread):
        status = Signal(str)
        failed = Signal(str)

        def __init__(self):
            super().__init__()
            self.lock = threading.Lock()
            self.latest = None
            self.serial = 0

        def run(self):
            cap = tracker = None
            try:
                self.status.emit('正在加载手部追踪器…')
                import cv2
                from tools.pointer_tracker import PointerTracker
                tracker = PointerTracker(args.detector)
                cap = cv2.VideoCapture(args.camera, cv2.CAP_DSHOW)
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                if not cap.isOpened():
                    raise RuntimeError('无法打开摄像头，请关闭其他占用摄像头的程序')
                stamps = deque(maxlen=45)
                timings = deque(maxlen=45)
                self.status.emit('摄像头已打开：先预览，再校准')
                while not self.isInterruptionRequested():
                    ok, frame = cap.read()
                    if not ok:
                        raise RuntimeError('摄像头没有返回画面')
                    frame = cv2.flip(frame, 1)
                    hands = tracker.process(frame)
                    now = time.monotonic()
                    stamps.append(now)
                    timings.append(tracker.last_ms)
                    fps = (len(stamps)-1)/(stamps[-1]-stamps[0]) if len(stamps) > 1 else 0.
                    with self.lock:
                        self.serial += 1
                        self.latest = (self.serial, frame, hands, list(tracker.hand_ids), now*1000,
                                       {'fps': fps, 'tracking_ms': statistics.median(timings)})
            except Exception as exc:
                self.failed.emit(str(exc))
            finally:
                if cap is not None: cap.release()
                if tracker is not None: tracker.close()

        def take(self):
            with self.lock:
                return self.latest

    class CameraView(QWidget):
        def __init__(self):
            super().__init__()
            self.setMinimumSize(480, 360)
            self.image = None
            self.hands = []
            self.rectangle = (.15, .15, .85, .85)

        def paintEvent(self, event):
            painter = QPainter(self)
            painter.fillRect(self.rect(), QColor('#111419'))
            if self.image is None:
                painter.setPen(QColor('#d6dce5'))
                painter.drawText(self.rect(), Qt.AlignCenter, '等待摄像头画面…')
                return
            image = self.image.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            x, y = (self.width()-image.width())/2, (self.height()-image.height())/2
            painter.drawImage(int(x), int(y), image)
            l, t, r, b = self.rectangle
            painter.setPen(QPen(QColor('#e5b45d'), 2))
            painter.drawRect(QRectF(x+l*image.width(), y+t*image.height(), (r-l)*image.width(), (b-t)*image.height()))
            painter.setPen(QPen(QColor('#68e5b3'), 4))
            for hand in self.hands:
                for px, py, _ in hand:
                    painter.drawPoint(int(x+px*image.width()), int(y+py*image.height()))

    class PracticePad(QWidget):
        def __init__(self):
            super().__init__()
            self.setMinimumSize(480, 190)
            self.mode = None
            self.cursor = None
            self.results = []
            self.sequence = [4, 0, 8, 2, 6, 1, 7, 3, 5, 0, 8, 4]
            self.captured = None

        def start(self, mode):
            self.mode = mode
            self.results = []
            self.started = self.since = self.last = time.monotonic()
            self.false_clicks = 0
            self.observed = self.hand_seconds = self.tracking_seconds = 0.
            self.captured = None
            self.update()

        def finish(self, status):
            result = {'mode': self.mode, 'status': status, 'trials': self.results,
                      'correct': sum(row['success'] for row in self.results),
                      'planned_trials': len(self.sequence), 'idle_false_clicks': self.false_clicks,
                      'elapsed_seconds': round(time.monotonic()-self.started, 2),
                      'observed_seconds': round(self.observed, 2), 'hand_visible_seconds': round(self.hand_seconds, 2),
                      'tracking_seconds': round(self.tracking_seconds, 2)}
            if self.mode == 'idle':
                required = .8*max(.001, self.observed)
                result['coverage_valid'] = (status == 'complete' and self.observed >= 54
                                            and self.hand_seconds >= required and self.tracking_seconds >= required)
            self.mode = None
            self.captured = None
            self.update()
            return result

        def center(self, number):
            return ((number % 3+.5)/3, (number//3+.5)/3)

        def feed(self, packet, hand_present):
            if not self.mode: return None
            now = time.monotonic()
            delta = min(.2, max(0., now-self.last))
            self.last = now
            self.observed += delta
            if hand_present: self.hand_seconds += delta
            if hand_present and packet['tracking'] and packet['phase'] != 'cancel':
                self.tracking_seconds += delta
            self.cursor = (packet['x'], packet['y']) if packet['tracking'] else None
            if packet['phase'] == 'cancel': self.captured = None
            if self.mode == 'idle':
                if packet['phase'] == 'down': self.captured = True
                elif packet['phase'] == 'up' and self.captured:
                    self.false_clicks += 1
                    self.captured = None
                if now-self.started >= 60: return self.finish('complete')
            else:
                target = self.sequence[len(self.results)]
                cx, cy = self.center(target)
                hit = (((packet['x']-cx)*self.width())**2+((packet['y']-cy)*self.height())**2)**.5 < .09*min(self.width(), self.height())
                if now-self.since > 8:
                    self.results.append({'target': target, 'success': False, 'reason': 'timeout'})
                    self.captured = None
                    self.since = now
                elif packet['phase'] == 'down':
                    self.captured = (hit, len(self.results))
                elif packet['phase'] == 'up' and self.captured is not None:
                    correct = self.captured == (True, len(self.results)) and hit
                    self.results.append({'target': target, 'success': correct, 'reason': 'hit' if correct else 'wrong_click',
                                         'seconds': round(now-self.since, 3)})
                    self.captured = None
                    self.since = now
                if len(self.results) == len(self.sequence): return self.finish('complete')
            self.update()

        def paintEvent(self, event):
            painter = QPainter(self)
            painter.fillRect(self.rect(), QColor('#111419'))
            painter.setPen(QColor('#c4cedb'))
            if not self.mode:
                painter.drawText(self.rect(), Qt.AlignCenter, '本地练习区 · 校准后可测试点击与空闲误触\n练习期间不会向游戏发送动作')
                return
            if self.mode == 'idle':
                text = f'空闲测试：保持手在画面中，但不要捏合\n剩余 {max(0, 60-(time.monotonic()-self.started)):.0f} 秒 · 误触 {self.false_clicks} 次'
                painter.drawText(self.rect(), Qt.AlignCenter, text)
            else:
                cx, cy = self.center(self.sequence[len(self.results)])
                radius = .09*min(self.width(), self.height())
                painter.setBrush(QColor('#dca844'))
                painter.drawEllipse(QRectF(cx*self.width()-radius, cy*self.height()-radius, radius*2, radius*2))
                painter.drawText(8, 20, f'捏合点击金色圆点：{len(self.results)+1}/{len(self.sequence)} · 已正确 {sum(r["success"] for r in self.results)} 次')
            if self.cursor:
                painter.setPen(QPen(QColor('#68d8ff'), 2))
                painter.setBrush(Qt.NoBrush)
                painter.drawEllipse(QRectF(self.cursor[0]*self.width()-7, self.cursor[1]*self.height()-7, 14, 14))

    class GestureWindow(QWidget):
        steps = [('张开', '张开拇指和食指，其余手指自然伸展，掌心朝向镜头'),
                 ('捏合', '拇指和食指指尖接触，其余手指自然伸展'),
                 ('左上', '保持张开，将手掌移到舒服活动范围的左上位置'),
                 ('右下', '保持张开，将手掌移到舒服活动范围的右下位置')]

        def __init__(self):
            super().__init__()
            self.setWindowTitle('Card Depths · 手势校准与控制')
            self.resize(1080, 820)
            self.profile = None
            self.pointer = HandPointer()
            self.publisher = None
            self.mode = 'preview'
            self.capture_started = None
            self.step_index = 0
            self.samples = [[] for _ in self.steps]
            self.camera_ready = False
            self.last_serial = -1
            self.worker = None
            self.last_publish = 0
            self.frames_seen = self.hand_frames = 0
            self.latest_diagnostics = {}
            layout = QVBoxLayout(self)
            title = QLabel('手掌移动定位 · 捏合后松开点击 · 先校准，再进入游戏')
            title.setObjectName('title')
            layout.addWidget(title)
            self.status = QLabel('正在准备摄像头…' if not args.no_camera else '界面检查模式：没有启动摄像头')
            layout.addWidget(self.status)
            body = QHBoxLayout()
            left = QVBoxLayout()
            self.camera = CameraView()
            left.addWidget(self.camera, 3)
            self.pad = PracticePad()
            left.addWidget(self.pad, 2)
            body.addLayout(left, 2)
            right = QVBoxLayout()
            self.prompt = QLabel('首次使用请完成四步校准。过程中只预览，不会操作游戏。')
            self.prompt.setWordWrap(True)
            right.addWidget(self.prompt)
            self.progress = QProgressBar()
            right.addWidget(self.progress)
            self.capture = QPushButton('开始校准 [空格]')
            self.capture.clicked.connect(self.capture_step)
            right.addWidget(self.capture)
            reset = QPushButton('重新校准')
            reset.clicked.connect(self.reset_calibration)
            right.addWidget(reset)
            self.metrics = QLabel('等待关键点…')
            self.metrics.setWordWrap(True)
            right.addWidget(self.metrics)
            self.practice_button = QPushButton('本地点击练习（12 个目标）')
            self.practice_button.clicked.connect(lambda: self.start_practice('click'))
            right.addWidget(self.practice_button)
            self.idle_button = QPushButton('空闲手误触测试（60 秒）')
            self.idle_button.clicked.connect(lambda: self.start_practice('idle'))
            right.addWidget(self.idle_button)
            self.play = QPushButton('开始操作游戏 [F8]')
            self.play.setObjectName('play')
            self.play.clicked.connect(self.start_control)
            right.addWidget(self.play)
            stop = QPushButton('暂停控制 / 停止练习 [Esc]')
            stop.clicked.connect(self.stop_actions)
            right.addWidget(stop)
            self.connection = QLabel(f'游戏接口：{args.publish}\n尚未向游戏发送动作')
            self.connection.setWordWrap(True)
            right.addWidget(self.connection)
            self.result = QLabel('')
            self.result.setWordWrap(True)
            right.addWidget(self.result)
            right.addStretch()
            notes = QLabel('点击后不用把整只手移出画面。\n握拳会暂停点击；再次张开才能恢复。\n开始控制后切回游戏窗口；本窗口可以最小化。\n只保存校准参数与测试结果，不保存画面。')
            notes.setWordWrap(True)
            right.addWidget(notes)
            body.addLayout(right, 1)
            layout.addLayout(body, 1)
            for key, action in (('Space', self.capture_step), ('F8', self.start_control), ('Escape', self.stop_actions)):
                shortcut = QShortcut(QKeySequence(key), self)
                shortcut.setAutoRepeat(False)
                shortcut.activated.connect(action)
            if args.profile.exists():
                try:
                    profile = load_profile(args.profile)
                    if profile['camera'] != args.camera or profile['detector'] != args.detector:
                        raise ValueError('上次配置使用了不同的摄像头或追踪器，请重新校准')
                    self.apply_profile(profile)
                    self.prompt.setText('已加载上次校准。可以先点“本地点击练习”，确认后再开始操作游戏。')
                except ValueError as exc: self.result.setText(str(exc))
            self.update_buttons()
            self.timer = QTimer(self)
            self.timer.timeout.connect(self.poll)
            self.timer.start(16)
            if not args.no_camera:
                self.worker = CameraWorker()
                self.worker.status.connect(self.status.setText)
                self.worker.failed.connect(self.camera_failed)
                self.worker.start()
            if args.smoke_seconds:
                QTimer.singleShot(int(args.smoke_seconds*1000), self.close)

        def update_buttons(self):
            collecting = self.capture_started is not None
            self.capture.setEnabled(self.camera_ready and not collecting)
            enabled = self.camera_ready and self.profile is not None and not collecting
            self.play.setEnabled(enabled)
            self.practice_button.setEnabled(enabled)
            self.idle_button.setEnabled(enabled)

        def apply_profile(self, profile):
            self.profile = profile
            self.pointer = HandPointer(**profile['pointer'])
            self.camera.rectangle = profile['pointer']['active_rect']
            self.capture.setText('重新采集张开手指 [空格]')

        def reset_calibration(self):
            self.stop_actions()
            self.profile = None
            self.samples = [[] for _ in self.steps]
            self.step_index = 0
            self.capture_started = None
            self.capture.setText('采集张开手指 [空格]')
            self.prompt.setText(self.steps[0][1]+'。准备好后按空格。')
            self.progress.setValue(0)
            self.update_buttons()

        def capture_step(self):
            if not self.camera_ready or self.capture_started is not None: return
            if self.profile is not None: self.reset_calibration()
            self.stop_actions()
            self.samples[self.step_index] = []
            self.capture_started = time.monotonic()
            self.prompt.setText(f'{self.step_index+1}/4：{self.steps[self.step_index][1]}。先摆好，随后保持约两秒。')
            self.update_buttons()

        def stop_actions(self):
            self.capture_started = None
            if self.publisher is not None:
                self.publisher.mailbox.clear()
                self.publisher.mailbox.put(self.pointer.packet(time.monotonic()*1000, 'cancel', False, False))
            self.pointer.reset()
            if self.pad.mode:
                self.save_result(self.pad.finish('stopped'))
            self.mode = 'preview'
            self.status.setText('预览中：不会操作游戏')

        def start_practice(self, mode):
            if not self.profile or not self.camera_ready: return
            self.stop_actions()
            self.mode = 'practice'
            self.pad.start(mode)
            self.status.setText('本地练习中：不会向游戏发送点击')

        def start_control(self):
            if not self.profile or not self.camera_ready: return
            self.stop_actions()
            if self.publisher is None:
                try: self.publisher = Publisher(args.publish)
                except ValueError as exc:
                    self.result.setText(str(exc)); return
            self.mode = 'control'
            self.status.setText('正在操作游戏：请先张开手指，再切回游戏窗口')

        def camera_failed(self, message):
            self.stop_actions()
            self.camera_ready = False
            self.status.setText('摄像头错误：'+message)
            self.update_buttons()

        def save_result(self, result):
            result.update(detector=args.detector, camera=args.camera, profile=str(args.profile))
            directory = ROOT / 'var/pointer_checks'
            directory.mkdir(parents=True, exist_ok=True)
            path = directory / f'{datetime.now():%Y%m%d_%H%M%S}_{uuid4().hex[:6]}.json'
            path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
            if result['mode'] == 'click':
                text = f"点击练习：{result['correct']}/{len(result['trials'])}，状态：{result['status']}"
            else:
                text = f"空闲误触：{result['idle_false_clicks']} 次，有效追踪覆盖{'足够' if result.get('coverage_valid') else '不足，不能判定通过'}"
            self.result.setText(text+'\n结果：'+str(path))

        def poll(self):
            data = self.worker.take() if self.worker else None
            if data is None: return
            if time.monotonic()*1000-data[4] > 250:
                if self.camera_ready or self.mode != 'preview' or self.capture_started is not None:
                    self.stop_actions()
                self.camera_ready = False
                self.status.setText('摄像头画面超时：控制已暂停，等待新画面')
                self.update_buttons()
                return
            if data[0] == self.last_serial: return
            self.last_serial, frame, hands, ids, timestamp, diagnostics = data
            self.frames_seen += 1
            self.hand_frames += bool(hands)
            self.latest_diagnostics = diagnostics
            if not self.camera_ready:
                print(f'GESTURE_READY detector={args.detector} camera={args.camera}', flush=True)
                self.status.setText('摄像头已就绪：预览中，不会操作游戏')
            self.camera_ready = True
            if self.publisher and self.publisher.reset_requested.is_set():
                self.publisher.reset_requested.clear()
                self.pointer.reset()
                self.publisher.mailbox.put(self.pointer.packet(time.monotonic()*1000, 'cancel', False, False))
            event = self.pointer.step(hands, timestamp, ids)
            observed = self.pointer.observation
            h, w = frame.shape[:2]
            self.camera.image = QImage(frame.data, w, h, frame.strides[0], QImage.Format_BGR888).copy()
            self.camera.hands = hands
            self.camera.update()
            ratio = f"{observed['ratio']:.3f}" if observed else '—'
            reason = {'closed_fingers': '手指收拢：请让中指等自然伸展',
                      'missing_or_changed_hand': '未找到稳定的主手', 'gap': '帧间隔过大，已取消动作'}
            action = reason.get(self.pointer.last_reason, '请先张开手指' if not self.pointer.armed else event['phase'])
            self.metrics.setText(f"{args.detector} · {diagnostics['fps']:.1f} 帧/秒\n追踪耗时中位数 {diagnostics['tracking_ms']:.1f} ms\n捏合距离比例：{ratio}\n状态：{action}")
            if self.capture_started is not None:
                elapsed = time.monotonic()-self.capture_started
                if observed and observed['open_fingers'] and elapsed >= .8:
                    value = observed['ratio'] if self.step_index < 2 else observed['center']
                    self.samples[self.step_index].append(value)
                self.progress.setValue(min(100, int(max(0, elapsed-.8)/2.*100)))
                if elapsed >= 2.8 and len(self.samples[self.step_index]) >= 20:
                    self.capture_started = None
                    self.step_index += 1
                    if self.step_index < 4:
                        self.prompt.setText(self.steps[self.step_index][1]+'。准备好后按空格。')
                        self.capture.setText('采集'+self.steps[self.step_index][0]+' [空格]')
                    else:
                        try:
                            top_left = [statistics.median(row[i] for row in self.samples[2]) for i in (0, 1)]
                            bottom_right = [statistics.median(row[i] for row in self.samples[3]) for i in (0, 1)]
                            profile = build_profile(self.samples[0], self.samples[1], top_left=top_left,
                                                    bottom_right=bottom_right, detector=args.detector, camera=args.camera)
                            save_profile(args.profile, profile)
                            self.apply_profile(profile)
                            self.prompt.setText('校准完成。建议先做本地点击练习，再开始操作游戏。')
                            self.result.setText('校准已保存：'+str(args.profile))
                        except ValueError as exc:
                            self.step_index = 0
                            self.capture.setText('重新采集张开手指 [空格]')
                            self.prompt.setText('校准未通过：'+str(exc))
                elif elapsed > 10:
                    self.capture_started = None
                    self.prompt.setText('有效手部帧不足。调整光照、距离和手型后，按空格重试当前步骤。')
            if self.mode == 'practice':
                result = self.pad.feed(event, bool(hands))
                if result:
                    self.save_result(result)
                    self.stop_actions()
            elif self.mode == 'control' and self.publisher:
                if event['phase'] != 'move' or timestamp-self.last_publish >= 33:
                    self.publisher.mailbox.put(event)
                    self.last_publish = timestamp
            if self.publisher:
                status = self.publisher.status
                message = f"上次回执：{'已连接' if status['connected'] else '未连接'}游戏 · {status['listeners']} 个页面接收 · 本地往返 {status['latency_ms']:.1f} ms"
                self.connection.setText(message+'\n'+(status['last_error'] or args.publish))
            self.update_buttons()

        def closeEvent(self, event):
            self.stop_actions()
            if self.worker and self.worker.isRunning():
                self.worker.requestInterruption()
                if not self.worker.wait(1000):
                    event.ignore()
                    QTimer.singleShot(200, self.close)
                    return
            self.timer.stop()
            if self.publisher: self.publisher.close()
            print(json.dumps({'phase': 'closed', 'source': 'ui-check' if args.no_camera else 'camera', 'frames_seen': self.frames_seen, 'frames_with_hands': self.hand_frames,
                              'diagnostics': self.latest_diagnostics, 'profile_loaded': self.profile is not None}), flush=True)
            event.accept()

    app = QApplication(sys.argv[:1])
    font_path = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts/msyh.ttc'
    if font_path.exists():
        font_id = QFontDatabase.addApplicationFont(str(font_path))
        families = QFontDatabase.applicationFontFamilies(font_id)
        if families: app.setFont(QFont(families[0], 10))
    app.setStyleSheet('''QWidget { background:#15191f; color:#e7edf5; font-family:"Microsoft YaHei"; font-size:14px; }
      QLabel#title { font-size:20px; font-weight:600; padding:8px; }
      QPushButton { background:#29323f; padding:10px; border:1px solid #43536b; border-radius:7px; }
      QPushButton:hover { background:#37465a; } QPushButton:disabled { color:#667383; background:#1b222c; }
      QPushButton#play { background:#725016; } QProgressBar { border:1px solid #43536b; border-radius:4px; text-align:center; }
      QProgressBar::chunk { background:#b4883d; }''')
    window = GestureWindow()
    window.show()
    if args.ui_snapshot:
        args.ui_snapshot.parent.mkdir(parents=True, exist_ok=True)
        QTimer.singleShot(150, lambda: window.grab().save(str(args.ui_snapshot)))
    return app.exec()


if __name__ == '__main__':
    raise SystemExit(main())
