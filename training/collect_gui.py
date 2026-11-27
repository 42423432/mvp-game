"""PySide6 collection window for hand-gesture samples.

Shows the live camera with hand landmarks, the current gesture prompt, a per-gesture progress bar
and the recorded counts. SPACE records one 24-frame sample, N skips to the next gesture, Q quits.
Data goes to the same npz as collect.py, so both windows can share a dataset.
"""

import argparse
import json
import os
import sys
import time
from collections import Counter, deque

import cv2
import numpy as np
from PySide6.QtCore import QProcess, Qt, QTimer
from PySide6.QtGui import QImage, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from landmarks import FEATURE_DIM, HandTracker, estimate_fingers, hand_shape, open_camera
from pretrained import PretrainedGestures
from fusion import fuse_point

HERE = os.path.dirname(os.path.abspath(__file__))

# Progressive stages: start with poses the pretrained recognizer already knows, then add the
# custom ones (needs data), then the dynamic ones (needs data + rules).
STAGES = {
    "basic": ("fist", "point", "thumb_up", "rest"),
    "static": ("pinch", "point", "thumb_up", "thumb_down", "fist", "fingers_1", "fingers_2",
               "fingers_3", "fingers_4", "fingers_5", "rest"),
    "combat": ("fist", "thumb_up", "thumb_down", "fingers_1", "fingers_2", "fingers_3",
               "fingers_4", "fingers_5", "swipe_left", "swipe_right", "wave_off",
               "open_palm", "rest"),
    "negatives": ("rest", "idle_hand"),
    "full": None,
}

EXPECTED_SHAPE = {
    "point": "拇指✓ 食指✓ 中✓ 无名✗ 小✗",
    "thumb_up": "拇指✓ 食指✗ 中✗ 无名✗ 小✗",
    "fist": "五指收拢（拇指可压外侧）",
    "rest": "画面里不要有手",
    "idle_hand": "手在画面里，自然放松（不要握拳/指向）",
}


def load_gestures(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)["gestures"]


def load_data(path, window):
    if not os.path.exists(path):
        return np.zeros((0, window, FEATURE_DIM), dtype=np.float32), np.zeros((0,), dtype="<U32")
    data = np.load(path, allow_pickle=False)
    X, y = data["X"], data["y"]
    if X.ndim != 3:
        return np.zeros((0, window, FEATURE_DIM), dtype=np.float32), np.zeros((0,), dtype="<U32")
    if X.shape[0] == 0:
        return np.zeros((0, window, FEATURE_DIM), dtype=np.float32), np.zeros((0,), dtype="<U32")
    if X.shape[1] != window:
        raise SystemExit(f"dataset uses window {X.shape[1]}, this window uses {window}")
    return X, y


def save_data(path, X, y):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    np.savez_compressed(path, X=X, y=y)


class CollectWindow(QMainWindow):
    def __init__(self, gestures, out_path, target, window, camera, model_path="", threshold=0.6,
                 use_pretrained=True, fusion_threshold=0.7):
        super().__init__()
        self.setWindowTitle("Card Depths · 手势采集")
        self.resize(1060, 640)
        self.gestures = gestures
        self.out_path = out_path
        self.target = target
        self.window_frames = window
        self.model_path = model_path
        self.threshold = threshold
        self.fusion_threshold = fusion_threshold
        self.use_pretrained = use_pretrained
        self.pretrained = None
        self.training = False
        self.train_process = None
        self.model = None
        self.labels = []
        self.mean = None
        self.std = None
        self.model_status = "未加载模型"
        self.pretrained_status = "未加载预训练"
        self.feature_mode = "flat"
        self.predict_buffer = deque(maxlen=window)
        self._detection_state = None
        self._detection_text = ""
        self.index = 0
        self.collecting = False
        self.buffer = []
        self.auto = False
        self.auto_clock = 0.0
        self.recording_label = None
        self.recording_name = ""
        self.hand_visible = False
        self.X, self.y = load_data(out_path, window)
        self.counts = Counter(self.y.tolist()) if len(self.y) else Counter()
        self.capture = open_camera(camera)
        self.camera_ok = self.capture.isOpened()
        self.camera_index = camera
        self._last_camera_try = 0.0
        self.tracker = None if not self.camera_ok else HandTracker(max_hands=2)
        self.frames_seen = 0
        self.frames_stamp = time.time()
        self.fps = 0.0

        self._build_ui()
        self._load_model()
        self._load_pretrained()
        self._select(self._first_needed())
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(40)

        for key, slot in (("Space", self.start_recording), ("N", self.next_gesture),
                          ("T", self.train_model), ("Q", self.close)):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setContext(Qt.ApplicationShortcut)
            shortcut.activated.connect(slot)

    # ---------------- UI ----------------
    def _build_ui(self):
        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(14)

        left = QVBoxLayout()
        self.preview = QLabel("camera…")
        self.preview.setMinimumSize(640, 480)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet("background:#12100d;color:#c9b98f;border:1px solid #3a3026;")
        left.addWidget(self.preview, 1)
        self.status = QLabel("")
        self.status.setStyleSheet("color:#b9a983;")
        left.addWidget(self.status)
        left_widget = QWidget()
        left_widget.setLayout(left)
        root.addWidget(left_widget, 3)

        right = QVBoxLayout()
        title = QLabel("手势采集")
        title.setStyleSheet("font-size:20px;font-weight:700;color:#f1dfb8;")
        right.addWidget(title)
        self.gesture_name = QLabel("")
        self.gesture_name.setStyleSheet("font-size:17px;font-weight:700;color:#ffd977;")
        right.addWidget(self.gesture_name)
        self.current_badge = QLabel("")
        self.current_badge.setWordWrap(True)
        self.current_badge.setStyleSheet(
            "font-size:14px;font-weight:700;color:#39ff88;padding:6px 8px;"
            "border:1px solid #2f6f4a;border-radius:6px;background:#12201a;"
        )
        right.addWidget(self.current_badge)
        self.hand_badge = QLabel("手：未检测")
        self.hand_badge.setStyleSheet(
            "font-size:13px;font-weight:700;color:#ff8b7a;padding:4px 8px;"
            "border:1px solid #6f3a32;border-radius:6px;background:#201210;"
        )
        right.addWidget(self.hand_badge)
        self.prompt = QLabel("")
        self.prompt.setWordWrap(True)
        self.prompt.setStyleSheet("color:#cdbd9b;")
        right.addWidget(self.prompt)
        self.expected = QLabel("")
        self.expected.setStyleSheet("font-size:12px;color:#ffd977;")
        right.addWidget(self.expected)
        self.kind = QLabel("")
        self.kind.setStyleSheet("color:#8f7f63;font-size:12px;")
        right.addWidget(self.kind)

        self.detection = QLabel("识别：—")
        self.detection.setStyleSheet(
            "font-size:14px;font-weight:700;color:#8d7f66;padding:6px 8px;"
            "border:1px solid #3a3026;border-radius:6px;background:#17130e;"
        )
        right.addWidget(self.detection)
        right.addWidget(QLabel("绿色框 = 识别到手势；黄色框 = 检测到手但未判定；无框 = 没手"))
        self.shape = QLabel("手型：—")
        self.shape.setStyleSheet("font-size:12px;color:#e8d8b0;")
        right.addWidget(self.shape)
        self.mapping = QLabel("")
        self.mapping.setWordWrap(True)
        self.mapping.setStyleSheet("color:#8fb9c9;font-size:11px;")
        right.addWidget(self.mapping)

        self.progress = QProgressBar()
        self.progress.setTextVisible(True)
        right.addWidget(self.progress)
        self.progress_text = QLabel("")
        self.progress_text.setStyleSheet("color:#e8d8b0;")
        right.addWidget(self.progress_text)

        self.list = QListWidget()
        self.list.setStyleSheet(
            "QListWidget{background:#17130e;color:#d9c8a4;border:1px solid #3a3026;font-size:13px;}"
            "QListWidget::item:selected{background:#2d2417;color:#ffe6a8;}"
        )
        self.list.itemClicked.connect(self._pick)
        right.addWidget(self.list, 1)

        buttons = QHBoxLayout()
        self.record_button = QPushButton("录制一条 (Space)")
        self.record_button.clicked.connect(self.start_recording)
        buttons.addWidget(self.record_button)
        self.next_button = QPushButton("下一条 (N)")
        self.next_button.clicked.connect(self.next_gesture)
        buttons.addWidget(self.next_button)
        right.addLayout(buttons)

        self.train_button = QPushButton("训练并重载 (T)")
        self.train_button.clicked.connect(self.train_model)
        right.addWidget(self.train_button)

        self.auto_box = QCheckBox("自动采集（每 1.2 秒一条）")
        self.auto_box.stateChanged.connect(self._toggle_auto)
        right.addWidget(self.auto_box)

        self.log = QLabel("SPACE 录一条 · N 下一条 · Q 退出")
        self.log.setWordWrap(True)
        self.log.setStyleSheet("color:#9c8d72;font-size:12px;")
        right.addWidget(self.log)
        right_widget = QWidget()
        right_widget.setLayout(right)
        right_widget.setMinimumWidth(360)
        root.addWidget(right_widget, 2)

        self.setCentralWidget(central)
        if not self.camera_ok:
            self.log.setText("摄像头打不开：检查索引/占用后重启")

    # ---------------- state ----------------
    def _current(self):
        return self.gestures[self.index]

    def _count(self, label=None):
        return self.counts.get(label or self._current()["label"], 0)

    def _first_needed(self):
        """Start on the class that is furthest from its target (usually rest)."""
        incomplete = [
            (self.counts.get(gesture["label"], 0), index)
            for index, gesture in enumerate(self.gestures)
            if self.counts.get(gesture["label"], 0) < self.target
        ]
        return min(incomplete)[1] if incomplete else 0

    def _refresh_progress(self):
        count = self._count()
        self.progress.setMaximum(max(self.target, count))
        self.progress.setValue(count)
        suffix = " · 已达标" if count >= self.target else ""
        self.progress_text.setText(f"{count} / {self.target}{suffix}")

    def _select(self, index):
        self.index = max(0, min(len(self.gestures) - 1, index))
        item = self._current()
        self.gesture_name.setText(item["name"])
        self.prompt.setText(item["prompt"])
        self.kind.setText(f"类型：{item['kind']} · 标签：{item['label']} · 意图：{item['intent']}")
        self.expected.setText("目标手型：" + EXPECTED_SHAPE.get(item["label"], "自由"))
        self._refresh_progress()
        count = self._count()
        state = "已达标，可切下一个" if count >= self.target else f"{count} / {self.target}"
        self.current_badge.setText(f"当前录入：{item['name']} · {item['label']} · {state}")
        self.list.clear()
        for position, gesture in enumerate(self.gestures):
            count = self.counts.get(gesture["label"], 0)
            row = QListWidgetItem(f"{gesture['name']:<8} {count:>3} / {self.target}")
            self.list.addItem(row)
        self.list.setCurrentRow(self.index)
        self.log.setText(f"目标：{item['name']} — {item['prompt']}")

    def _pick(self, item):
        if self.collecting:
            return
        self._select(self.list.row(item))

    def next_gesture(self):
        if self.collecting:
            self.log.setText("正在录制，等这一条结束")
            return
        self._select((self.index + 1) % len(self.gestures))

    def _toggle_auto(self, state):
        self.auto = bool(state)
        self.auto_clock = time.time()
        self.log.setText("自动采集开：保持手势，每 1.2 秒录一条" if self.auto else "自动采集关")

    # ---------------- model ----------------
    def _load_model(self):
        self.predict_buffer.clear()
        if not self.model_path or not os.path.exists(self.model_path):
            self.model_status = "未训练模型：只显示手部检测"
            self.detection.setText("识别：未训练模型")
            return
        try:
            import torch
            from train import GestureMLP

            checkpoint = torch.load(self.model_path, map_location="cpu", weights_only=False)
            self.labels = checkpoint["labels"]
            self.feature_mode = checkpoint.get("feature_mode", "flat")
            self.mean = np.array(checkpoint["mean"], dtype=np.float32)
            self.std = np.array(checkpoint["std"], dtype=np.float32)
            self.model = GestureMLP(int(checkpoint["input_dim"]), len(self.labels))
            self.model.load_state_dict(checkpoint["state_dict"])
            self.model.eval()
            self.model_status = f"模型：{os.path.basename(self.model_path)}（{len(self.labels)} 类）"
            self.detection.setText("识别：等待手势")
        except Exception as exc:  # noqa: BLE001
            self.model_status = f"模型加载失败：{exc}"
            self.detection.setText("识别：模型加载失败")

    def _load_pretrained(self):
        if not self.use_pretrained:
            self.pretrained_status = "预训练：关闭"
            self.mapping.setText("预训练：关闭（--no-pretrained）")
            return
        try:
            self.pretrained = PretrainedGestures()
            self.pretrained_status = "预训练模型已加载"
            self.mapping.setText(
                "预训练映射：Closed_Fist→fist · Pointing_Up→point · Thumb_Up→thumb_up · "
                "Victory→fingers_2；其余标签需自训练"
            )
        except Exception as exc:  # noqa: BLE001
            self.pretrained = None
            self.pretrained_status = f"预训练不可用：{exc}"
            self.mapping.setText(f"预训练不可用：{exc}")

    def _drain_train_output(self, process, is_error):
        stream = process.readAllStandardError() if is_error else process.readAllStandardOutput()
        text = bytes(stream).decode("utf-8", "replace")
        for line in text.splitlines():
            line = line.strip()
            if line and ("val_acc" in line or line.startswith("labels") or "saved" in line or "recall" in line):
                self.log.setText(line[-120:])

    def train_model(self):
        if self.training or self.collecting:
            return
        if len(self.y) < 8 or len(set(self.y.tolist())) < 2:
            self.log.setText("样本太少：至少两个类别、每类几条再训练")
            return
        self.training = True
        self.train_button.setEnabled(False)
        self.record_button.setEnabled(False)
        self.log.setText("训练中…（后台，完成后自动重载模型）")
        process = QProcess(self)
        process.setWorkingDirectory(HERE)
        process.setProgram(sys.executable)
        process.setArguments([os.path.join(HERE, "train.py"), "--epochs", "60", "--min-samples", "2"])
        process.readyReadStandardOutput.connect(lambda: self._drain_train_output(process, False))
        process.readyReadStandardError.connect(lambda: self._drain_train_output(process, True))
        process.finished.connect(self._on_trained)
        self.train_process = process
        process.start()

    def _on_trained(self, code, status):
        self.training = False
        self.train_button.setEnabled(True)
        self.record_button.setEnabled(True)
        if code == 0:
            self._load_model()
            self.log.setText(f"训练完成，已重载模型（{len(self.labels)} 类）")
        else:
            self.log.setText(f"训练失败（exit {code}），看控制台输出")
        self.train_process = None

    def _predict(self):
        if self.model is None or len(self.predict_buffer) < self.window_frames:
            return None, 0.0
        import torch
        from features import geometry_features

        window = np.stack(self.predict_buffer).astype(np.float32)
        if self.feature_mode == "geom":
            features = geometry_features(window)[None]
        else:
            features = window[None].reshape(1, -1)
        features = (features - self.mean) / self.std
        with torch.no_grad():
            probabilities = torch.softmax(self.model(torch.from_numpy(features)), dim=1)[0].numpy()
        index = int(probabilities.argmax())
        return self.labels[index], float(probabilities[index])

    # ---------------- recording ----------------
    def start_recording(self):
        if self.collecting or not self.camera_ok or self.training:
            return
        label = self._current()["label"]
        if label == "rest":
            if getattr(self, "hand_visible", False):
                self.log.setText("空手代表手离开画面：请先把手移出画面，等「手：未检测到」再录")
                return
        elif not getattr(self, "hand_visible", False):
            self.log.setText("没检测到手：先把手放回画面，等「手：已检测」再录")
            return
        if self._count() >= self.target:
            self.log.setText("这个手势已经够了；按 N 切下一个，或继续录额外的样本")
        self.collecting = True
        self.recording_label = label
        self.recording_name = self._current()["name"]
        self.buffer = []
        self.record_button.setEnabled(False)
        self.list.setEnabled(False)
        self.auto_clock = time.time()
        self.log.setText(f"录制中… {self.recording_name}（{self.recording_label}）")

    def _finish_sample(self):
        label = self.recording_label or self._current()["label"]
        name = self.recording_name or self._current()["name"]
        if len(self.buffer) >= self.window_frames:
            sample = np.stack(self.buffer[: self.window_frames])[None].astype(np.float32)
            hand_frames = sum(
                1 for frame in sample[0] if frame[126] > 0.5 or frame[127] > 0.5
            )
            two_hand_frames = sum(
                1 for frame in sample[0] if frame[126] > 0.5 and frame[127] > 0.5
            )
            required = max(1, int(self.window_frames * 0.6))
            if label == "rest" and hand_frames > int(self.window_frames * 0.2):
                self.log.setText(
                    f"空手代表手离开画面（{hand_frames}/{self.window_frames} 帧有手），本条未保存；把手移出再录"
                )
            elif label != "rest" and hand_frames < required:
                self.log.setText(
                    f"手没检测到（{hand_frames}/{self.window_frames} 帧），本条未保存；把手放回画面再录"
                )
            elif label == "open_palm" and two_hand_frames < required:
                self.log.setText(
                    f"双手张开需要两只手都在画面（{two_hand_frames}/{self.window_frames} 帧），本条未保存"
                )
            else:
                self.X = np.concatenate([self.X, sample], axis=0)
                self.y = np.append(self.y, label)
                self.counts[label] = self.counts.get(label, 0) + 1
                save_data(self.out_path, self.X, self.y)
                self.log.setText(f"+1 {name}（{self.counts[label]} / {self.target}）")
        else:
            self.log.setText("采集不完整，已丢弃")
        self.collecting = False
        self.buffer = []
        self.recording_label = None
        self.recording_name = ""
        self.record_button.setEnabled(True)
        self.list.setEnabled(True)
        self._refresh_progress()
        item = self._current()
        state = "已达标，可切下一个" if self._count() >= self.target else f"{self._count()} / {self.target}"
        self.current_badge.setText(f"当前录入：{item['name']} · {item['label']} · {state}")
        row = self.list.item(self.index)
        if row is not None:
            row.setText(f"{self._current()['name']:<8} {self._count():>3} / {self.target}")
        self.list.setCurrentRow(self.index)
        if self.auto and self._count() >= self.target and self.index + 1 < len(self.gestures):
            self._select(self.index + 1)

    def _retry_camera(self):
        now = time.time()
        if now - self._last_camera_try < 2.0:
            return False
        self._last_camera_try = now
        try:
            self.capture.release()
        except Exception:  # noqa: BLE001
            pass
        self.capture = open_camera(self.camera_index)
        if self.capture.isOpened():
            self.camera_ok = True
            if self.tracker is None:
                self.tracker = HandTracker(max_hands=2, fast=True)
            self.log.setText("摄像头已连接")
            return True
        self.log.setText("摄像头被占用/打不开，每 2 秒重试…")
        return False

    # ---------------- frame loop ----------------
    def _draw_indicator(self, frame, hands, recognized, confidence, label, fingers=None, pretrained=None):
        height, width = frame.shape[:2]
        if recognized:
            color = (80, 255, 140)
        elif pretrained:
            color = (255, 220, 120)
        else:
            color = (60, 200, 255)
        if recognized or pretrained:
            cv2.rectangle(frame, (2, 2), (width - 3, height - 3), color, 5)
        elif hands:
            cv2.rectangle(frame, (2, 2), (width - 3, height - 3), color, 3)
        for points in hands:
            xs = points[:, 0] * width
            ys = points[:, 1] * height
            pad = 14
            x0, y0 = max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad)
            x1, y1 = min(width - 1, int(xs.max()) + pad), min(height - 1, int(ys.max()) + pad)
            cv2.rectangle(frame, (x0, y0), (x1, y1), color, 2)
            if recognized:
                tag = f"{label} {confidence:.2f}"
            elif pretrained:
                tag = f"{pretrained[0]} {pretrained[1]:.2f}*"
            elif fingers is not None:
                tag = f"~{fingers}f"
            else:
                tag = "hand"
            cv2.putText(frame, tag, (x0, max(16, y0 - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

    def _tick(self):
        if not self.camera_ok and not self._retry_camera():
            return
        ok, frame = self.capture.read()
        if not ok:
            self.log.setText("读不到摄像头帧")
            return
        frame = cv2.flip(frame, 1)
        self.tracker.expect_hand = self._current()["label"] != "rest"
        hands = self.tracker.process(frame)
        vector = self.tracker.vector(hands)
        self.hand_visible = bool(hands)
        if hands:
            self.hand_badge.setText("手：已检测")
            self.hand_badge.setStyleSheet(
                "font-size:13px;font-weight:700;color:#39ff88;padding:4px 8px;"
                "border:1px solid #2f6f4a;border-radius:6px;background:#12201a;"
            )
        else:
            self.hand_badge.setText("手：未检测到")
            self.hand_badge.setStyleSheet(
                "font-size:13px;font-weight:700;color:#ff8b7a;padding:4px 8px;"
                "border:1px solid #6f3a32;border-radius:6px;background:#201210;"
            )
        self.tracker.draw(frame, hands)
        self.predict_buffer.append(vector)
        fingers = max((estimate_fingers(points) for points in hands), default=None)
        if hands:
            shape = hand_shape(hands[0])
            marks = " ".join(
                f"{name}{'✓' if shape[key] else '✗'}"
                for name, key in (("拇指", "thumb"), ("食指", "index"), ("中", "middle"),
                                  ("无名", "ring"), ("小", "pinky"))
            )
            self.shape.setText(f"手型（估计，仅供参考）：{marks}")
        else:
            self.shape.setText("手型：—")
        if self.tracker.expect_hand:
            label, confidence = self._predict()
        else:
            label, confidence = "rest", 1.0
        negative = label in ("rest", "idle_hand")
        recognized = label if (label and not negative and confidence >= self.threshold) else None
        source = "self" if recognized else ""
        pretrained = None
        raw = ""
        if self.pretrained is not None and (recognized is None or negative):
            found = self.pretrained.recognize(frame)
            if found:
                raw, score, mapped = max(found, key=lambda item: item[1])
                if score >= self.threshold and mapped:
                    pretrained = (mapped, score, raw)
                fusion = fuse_point(label, confidence, found, self.fusion_threshold)
                if fusion is not None:
                    label, confidence, source = fusion
                    recognized = label
        self._draw_indicator(frame, hands, recognized, confidence, label, fingers, pretrained)
        if recognized:
            tag = "融合" if source == "fusion" else "自训练"
            text = f"识别：{label}  {confidence:.2f}（{tag}）"
            style = ("font-size:14px;font-weight:700;color:#39ff88;padding:6px 8px;"
                     "border:1px solid #2f6f4a;border-radius:6px;background:#12201a;")
            state = "rec"
        elif pretrained:
            text = f"预训练：{raw} → {pretrained[0]}  {pretrained[1]:.2f}"
            style = ("font-size:14px;font-weight:700;color:#6fe3ff;padding:6px 8px;"
                     "border:1px solid #2f5f6f;border-radius:6px;background:#12202a;")
            state = "pretrain"
        elif hands:
            text = f"检测到 {len(hands)} 只手 · 约 {fingers} 指 · 未判定"
            style = ("font-size:14px;font-weight:700;color:#ffc857;padding:6px 8px;"
                     "border:1px solid #6f5a2f;border-radius:6px;background:#201a12;")
            state = "hand"
        else:
            text = "识别：—"
            style = ("font-size:14px;font-weight:700;color:#8d7f66;padding:6px 8px;"
                     "border:1px solid #3a3026;border-radius:6px;background:#17130e;")
            state = "none"
        if text != self._detection_text:
            self._detection_text = text
            self.detection.setText(text)
        if state != self._detection_state:
            self._detection_state = state
            self.detection.setStyleSheet(style)

        if self.collecting:
            self.buffer.append(vector)
            cv2.putText(frame, f"REC {len(self.buffer)}/{self.window_frames}", (14, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (80, 220, 255), 2)
            if len(self.buffer) >= self.window_frames:
                try:
                    self._finish_sample()
                except Exception as exc:  # noqa: BLE001
                    self.collecting = False
                    self.buffer = []
                    self.recording_label = None
                    self.recording_name = ""
                    self.record_button.setEnabled(True)
                    self.list.setEnabled(True)
                    self.log.setText(f"保存失败：{exc}")
        else:
            if self.auto and not self.training and time.time() - self.auto_clock > 1.2 and self._count() < self.target:
                self.start_recording()
            cv2.putText(frame, f"{self._current()['label']}  {self._count()}/{self.target}",
                        (14, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (240, 200, 60), 2)

        self.frames_seen += 1
        now = time.time()
        if now - self.frames_stamp >= 1.0:
            self.fps = self.frames_seen / (now - self.frames_stamp)
            self.frames_seen = 0
            self.frames_stamp = now
        self.status.setText(f"检测到手：{len(hands)} 只 · {self.fps:.0f} FPS · 已存 {len(self.y)} 条")
        self._show(frame)

    def _show(self, frame_bgr):
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        height, width, channels = rgb.shape
        image = QImage(rgb.data, width, height, channels * width, QImage.Format_RGB888).copy()
        pixmap = QPixmap.fromImage(image).scaled(
            self.preview.width(), self.preview.height(), Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        self.preview.setPixmap(pixmap)

    # ---------------- shutdown ----------------
    def closeEvent(self, event):
        self.timer.stop()
        if self.train_process is not None and self.train_process.state() != QProcess.NotRunning:
            self.train_process.kill()
        if self.camera_ok:
            self.capture.release()
        if self.tracker is not None:
            self.tracker.close()
        if self.pretrained is not None:
            self.pretrained.close()
        save_data(self.out_path, self.X, self.y)
        super().closeEvent(event)


def acquire_single_instance():
    """Windows named mutex: a second collection window exits instead of fighting over the camera."""
    if os.name != "nt":
        return None
    import ctypes

    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, "CardDepthsGestureCollector")
    if not handle:
        return None
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(handle)
        return False
    return handle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gestures", default=os.path.join(HERE, "gestures.json"))
    parser.add_argument("--out", default=os.path.join(HERE, "data", "gesture_data.npz"))
    parser.add_argument("--samples", type=int, default=30)
    parser.add_argument("--window", type=int, default=24)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--only", default="", help="comma separated labels to collect")
    parser.add_argument("--stage", choices=("basic", "static", "combat", "negatives", "full"), default="basic",
                        help="basic = pretrained poses only; static adds custom poses; full adds motion")
    parser.add_argument("--model", default=os.path.join(HERE, "models", "gesture_mlp.pt"),
                        help="optional trained model for the live recognition chip")
    parser.add_argument("--threshold", type=float, default=0.6)
    parser.add_argument("--fusion-threshold", type=float, default=0.7,
                        help="pretrained Pointing_Up score needed to rescue rest/idle_hand")
    parser.add_argument("--no-pretrained", action="store_true", help="disable the MediaPipe gesture recognizer")
    parser.add_argument("--select", default="", help="label to select on startup (for live checks)")
    parser.add_argument("--smoke", type=float, default=0.0, help="auto-quit after N seconds (CI)")
    parser.add_argument("--smoke-record", action="store_true", help="record one sample then quit (CI)")
    parser.add_argument("--smoke-train", action="store_true", help="train once then quit (CI)")
    parser.add_argument("--shot", default="", help="save one screenshot to this path then quit")
    args = parser.parse_args()

    lock = acquire_single_instance()
    if lock is False:
        print("another collection window is already running; close it first")
        raise SystemExit(2)

    app = QApplication([])
    gestures = load_gestures(args.gestures)
    if args.stage != "full":
        wanted_stage = set(STAGES[args.stage])
        gestures = [gesture for gesture in gestures if gesture["label"] in wanted_stage]
        order = {label: index for index, label in enumerate(STAGES[args.stage])}
        gestures.sort(key=lambda item: order[item["label"]])
    if args.only:
        wanted = {part.strip() for part in args.only.split(",") if part.strip()}
        gestures = [gesture for gesture in gestures if gesture["label"] in wanted]
    if not gestures:
        raise SystemExit("no gestures selected")
    window = CollectWindow(gestures, args.out, args.samples, args.window, args.camera,
                           args.model, args.threshold, use_pretrained=not args.no_pretrained,
                           fusion_threshold=args.fusion_threshold)
    if args.select:
        labels = [gesture["label"] for gesture in gestures]
        if args.select in labels:
            window._select(labels.index(args.select))
    window.setWindowTitle(f"Card Depths · 手势采集 · {args.stage}")
    window.show()
    if args.shot:
        def grab_and_close():
            window.grab().save(args.shot)
            window.close()
        QTimer.singleShot(1500, grab_and_close)
    elif args.smoke_record:
        QTimer.singleShot(800, window.start_recording)
        QTimer.singleShot(6000, window.close)
    elif args.smoke_train:
        QTimer.singleShot(1200, window.train_model)
        QTimer.singleShot(20000, window.close)
    elif args.smoke:
        QTimer.singleShot(int(args.smoke * 1000), window.close)
    code = app.exec()
    print("saved samples:", len(window.y), "labels:", dict(sorted(window.counts.items())))
    print("model:", window.model_status, "classes:", window.labels)
    raise SystemExit(code)


if __name__ == "__main__":
    main()
