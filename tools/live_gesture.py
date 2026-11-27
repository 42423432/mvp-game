"""Live recognition: webcam -> model -> GestureInput / gesture commander.

The model emits one label per frame window; GestureInput (frontend/input/gesture.py) does the
3-frame stability check and cooldown, then maps to the same intents the keyboard uses. This is a
tool, not a package: tools/ is allowed to import both training and frontend for integration demos.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TRAINING = os.path.join(ROOT, "training")
sys.path.insert(0, ROOT)
sys.path.insert(0, TRAINING)

import cv2
import numpy as np
import torch

from landmarks import HandTracker, open_camera, target_from_hands
from train import GestureMLP
from fusion import fuse_point
from pretrained import PretrainedGestures
from features import geometry_features

from frontend.input.gesture import GestureInput  # noqa: E402
from frontend.input.gesture_commands import GestureCommander  # noqa: E402
from frontend.input import intents as intentlib  # noqa: E402
from shared.contract import commands as cmdlib  # noqa: E402

KEY_GESTURES = {
    ord("1"): "fingers_1",
    ord("2"): "fingers_2",
    ord("3"): "fingers_3",
    ord("4"): "fingers_4",
    ord("5"): "fingers_5",
    ord("a"): "swipe_left",
    ord("d"): "swipe_right",
    ord("t"): "thumb_up",
    ord("x"): "thumb_down",
    ord("w"): "wave_off",
    ord("p"): "wave_off",
    ord("f"): "fist",
    ord("o"): "open_palm",
}


class GestureEvent:
    def __init__(self, raw, confidence):
        self.raw = raw
        self.confidence = confidence


def raw_event(frame):
    """Mapper for GestureInput that keeps the raw gesture instead of translating it."""
    gesture = (frame or {}).get("gesture")
    if not gesture:
        return None
    return GestureEvent(gesture, float((frame or {}).get("confidence", 0.9)))


class MockCombat:
    """A tiny local battle so the commander can be exercised before wiring the real server."""

    def __init__(self):
        self.turn = 1
        self.target = "e1"
        self.potions = ["heal", "power", "shield"]
        self.enemies = [
            {"id": "e1", "name": "史莱姆", "alive": True, "hp": 24},
            {"id": "e2", "name": "盗贼", "alive": True, "hp": 22},
            {"id": "e3", "name": "弓手", "alive": True, "hp": 20},
        ]
        self.hand = []
        self._refill()

    def _refill(self):
        names = ["打击", "防御", "重击", "连击", "蓄力"]
        self.hand = [
            {"uid": self.turn * 10 + index, "name": names[index], "playable": True,
             "targeted": index in (0, 2, 3)}
            for index in range(5)
        ]

    def snapshot(self):
        return {
            "screen": "combat",
            "hand": list(self.hand),
            "enemies": list(self.enemies),
            "target": self.target,
            "potions": list(self.potions),
        }

    def apply(self, intent):
        if intent is None:
            return "仅选择"
        if intent.kind == intentlib.PLAY_CARD:
            position = int(intent.payload.get("ref", 0)) - 1
            if not 0 <= position < len(self.hand):
                return "无效卡位"
            card = self.hand.pop(position)
            target = intent.payload.get("target")
            if target:
                for enemy in self.enemies:
                    if enemy["id"] == target:
                        enemy["hp"] -= 6
                        if enemy["hp"] <= 0:
                            enemy["alive"] = False
            return f"打出 {card['name']} -> {target or '无目标'}"
        if intent.kind == intentlib.END_TURN:
            self.turn += 1
            self._refill()
            alive = [enemy for enemy in self.enemies if enemy["alive"]]
            if not alive:
                for enemy in self.enemies:
                    enemy["alive"] = True
                    enemy["hp"] = 24
                self.turn = 1
            return f"结束回合 -> 第 {self.turn} 回合"
        if intent.kind == intentlib.USE_POTION:
            index = int(intent.payload.get("index", 0))
            if 0 <= index < len(self.potions):
                return f"使用药水 {self.potions.pop(index)}"
            return "无效药水槽"
        if intent.kind == intentlib.PAUSE:
            return "暂停（模拟）"
        if intent.kind == intentlib.CANCEL:
            return "取消"
        return intent.kind



class GameClient:
    """HTTP client for the real backend: create a session, read state, apply intents."""

    def __init__(self, base, mode="classic", seed=None, level=1):
        self.base = base.rstrip("/")
        self.mode = mode
        self.seed = seed
        self.level = level
        self.session_id = None
        self.state = None

    def _request(self, method, path, body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(
            self.base + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json"} if data is not None else {},
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            raise RuntimeError(f"HTTP {exc.code}: {detail[:200]}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"cannot reach {self.base}: {exc.reason}") from exc

    def create(self):
        payload = {"mode": self.mode, "level": self.level}
        if self.seed is not None:
            payload["seed"] = self.seed
        response = self._request("POST", "/sessions", payload)
        self.session_id = response["session_id"]
        self.state = response["state"]
        return response

    def command(self, command):
        response = self._request("POST", f"/sessions/{self.session_id}/commands", command)
        self.state = response["state"]
        return response

    def snapshot(self):
        state = self.state or {}
        session = state.get("session") or {}
        combat = state.get("combat") or {}
        enemies = list(combat.get("enemies") or [])
        target = next((enemy.get("id") for enemy in enemies if enemy.get("alive", True)), None)
        return {
            "screen": state.get("screen") or "menu",
            "hand": list(combat.get("hand") or []),
            "enemies": enemies,
            "target": target,
            "potions": list(session.get("potions") or []),
        }

    def apply(self, intent):
        if intent is None:
            return "仅选择"
        state = self.state or {}
        combat = state.get("combat") or {}
        if intent.kind == intentlib.PLAY_CARD:
            position = int(intent.payload.get("ref", 0)) - 1
            hand = combat.get("hand") or []
            if not 0 <= position < len(hand):
                return "无效卡位"
            command = cmdlib.play_card(hand[position]["uid"], intent.payload.get("target"))
        elif intent.kind == intentlib.END_TURN:
            if state.get("screen") != "combat" and state.get("choices"):
                command = cmdlib.choose_option(len(state["choices"]) - 1)
            else:
                command = cmdlib.end_turn()
        elif intent.kind == intentlib.USE_POTION:
            command = cmdlib.use_potion(
                int(intent.payload.get("index", 0)),
                intent.payload.get("target"),
                intent.payload.get("potion_id"),
            )
        elif intent.kind == intentlib.CHOOSE_OPTION:
            command = cmdlib.choose_option(int(intent.payload.get("index", 1)) - 1)
        else:
            return "客户端动作，未发送"
        try:
            self.command(command)
        except RuntimeError as exc:
            return f"后端拒绝：{exc}"
        return f"已发送 {command['type']}"

    def advance_to_combat(self, max_steps=25):
        """Demo helper: walk the map/reward/shop until a battle starts."""
        for _ in range(max_steps):
            state = self.state or {}
            screen = state.get("screen")
            if screen == "combat":
                return True
            choices = state.get("choices") or []
            if not choices:
                return False
            pick = 0
            if screen == "map":
                for index, choice in enumerate(choices):
                    if choice.get("kind") in ("battle", "elite"):
                        pick = index
                        break
                else:
                    pick = 0
            elif screen == "shop":
                for index, choice in enumerate(choices):
                    if "离开" in str(choice.get("label", "")):
                        pick = index
                        break
                else:
                    pick = len(choices) - 1
            elif screen == "reward":
                pick = 0
            elif screen == "event":
                pick = 0
            try:
                self.command(cmdlib.choose_option(pick))
            except RuntimeError:
                return False
        return False

    def describe(self):
        state = self.state or {}
        session = state.get("session") or {}
        combat = state.get("combat") or {}
        hp = f"{session.get('hp', '?')}/{session.get('max_hp', '?')}"
        enemies = " ".join(
            f"{enemy.get('name', '?')} {max(0, int(enemy.get('hp', 0)))}"
            for enemy in combat.get("enemies") or [] if enemy.get("alive", True)
        )
        hand = " ".join(card.get("name", "?") for card in combat.get("hand") or [])
        return f"HP {hp} | 敌人 {enemies or '—'} | 手牌 {hand or '—'}"


class WebcamSource:
    name = "webcam-hand-landmarks"

    def __init__(self, model_path, camera=0, threshold=0.6, use_pretrained=True, fusion_threshold=0.7,
                 status=None):
        checkpoint = torch.load(model_path, map_location="cpu", weights_only=False)
        self.labels = checkpoint["labels"]
        self.window = int(checkpoint["window"])
        self.feature_mode = checkpoint.get("feature_mode", "flat")
        self.mean = np.array(checkpoint["mean"], dtype=np.float32)
        self.std = np.array(checkpoint["std"], dtype=np.float32)
        self.model = GestureMLP(int(checkpoint["input_dim"]), len(self.labels))
        self.model.load_state_dict(checkpoint["state_dict"])
        self.model.eval()
        self.tracker = HandTracker(max_hands=2, fast=True)
        self.cap = open_camera(camera)
        if not self.cap.isOpened():
            raise SystemExit("camera did not open")
        self.threshold = threshold
        self.fusion_threshold = fusion_threshold
        self.pretrained = None
        if use_pretrained:
            try:
                self.pretrained = PretrainedGestures()
            except Exception as exc:  # noqa: BLE001
                print("pretrained unavailable:", exc)
        self.buffer = deque(maxlen=self.window)
        self.closed = False
        self.status = status
        self.forced_gesture = None

    def _predict(self):
        if len(self.buffer) < self.window:
            return "rest", 0.0
        window = np.stack(self.buffer).astype(np.float32)
        if self.feature_mode == "geom":
            features = geometry_features(window)[None]
        else:
            features = window[None].reshape(1, -1)
        features = (features - self.mean) / self.std
        with torch.no_grad():
            logits = self.model(torch.from_numpy(features))
        probabilities = torch.softmax(logits, dim=1)[0].numpy()
        index = int(probabilities.argmax())
        return self.labels[index], float(probabilities[index])

    def frames(self):
        try:
            while not self.closed:
                ok, frame = self.cap.read()
                if not ok:
                    break
                frame = cv2.flip(frame, 1)
                hands = self.tracker.process(frame)
                self.buffer.append(self.tracker.vector(hands))
                label, confidence = self._predict()
                fusion = None
                gesture = label if label not in ("rest", "idle_hand") and confidence >= self.threshold else None
                if gesture is None and self.pretrained is not None:
                    fusion = fuse_point(label, confidence, self.pretrained.recognize(frame), self.fusion_threshold)
                    if fusion is not None:
                        gesture, confidence, _ = fusion
                if gesture in ("thumb_up", "thumb_down") and hands:
                    # Image y grows downward: tip above the wrist is thumb_up, below is thumb_down.
                    direction = "up" if hands[0][4][1] < hands[0][0][1] else "down"
                    corrected = "thumb_" + direction
                    if corrected != gesture:
                        gesture = corrected
                        confidence = max(confidence, 0.75)
                target = target_from_hands(hands, frame.shape[1]) if gesture in ("point", "pinch") else None
                self.tracker.draw(frame, hands)
                cv2.rectangle(frame, (0, 0), (frame.shape[1], 78), (18, 14, 10), -1)
                shown = "point*" if fusion else label
                cv2.putText(frame, f"{shown} {confidence:.2f}", (14, 32),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 200, 60), 2)
                cv2.putText(frame, "Q quit", (14, 62),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (230, 220, 200), 1)
                if self.status is not None:
                    state = self.status()
                    game = state.get("game")
                    if game:
                        cv2.putText(frame, str(game)[:90], (14, frame.shape[0] - 50),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 230, 180), 1)
                    line = (f"sel {state['selected_card'] or '-'} | tgt {state['target_name'] or '-'} | "
                            f"pot {'ON' if state['potion_mode'] else 'off'}")
                    cv2.putText(frame, line, (14, frame.shape[0] - 10),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (120, 220, 255), 1)
                    cv2.putText(frame, "1-5 sel  a/d tgt  t ok  w/p end  x cancel  f pause  o potion",
                                (14, frame.shape[0] - 30),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (210, 190, 150), 1)
                cv2.imshow("gesture live", frame)
                key = cv2.waitKey(1) & 0xFF
                if key in (27, ord("q")):
                    break
                if key in KEY_GESTURES:
                    self.forced_gesture = [KEY_GESTURES[key], 3]
                if self.forced_gesture is not None:
                    gesture = self.forced_gesture[0]
                    confidence = 1.0
                    fusion = None
                    self.forced_gesture[1] -= 1
                    if self.forced_gesture[1] <= 0:
                        self.forced_gesture = None
                yield {"gesture": gesture, "confidence": confidence, "target": target}
        finally:
            self.closed = True
            self.cap.release()
            cv2.destroyAllWindows()
            self.tracker.close()
            if self.pretrained is not None:
                self.pretrained.close()

    def stop(self):
        self.closed = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=os.path.join(TRAINING, "models", "gesture_mlp.pt"))
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--threshold", type=float, default=0.6)
    parser.add_argument("--fusion-threshold", type=float, default=0.7,
                        help="pretrained Pointing_Up score needed to rescue rest/idle_hand")
    parser.add_argument("--no-pretrained", action="store_true", help="disable the fallback recogniser")
    parser.add_argument("--commander", action="store_true",
                        help="drive the discrete gesture commander against a local mock battle")
    parser.add_argument("--publish", default="",
                        help="POST gesture labels to the web bridge, e.g. http://127.0.0.1:8090/gesture")
    parser.add_argument("--real", action="store_true", help="drive a real backend session instead")
    parser.add_argument("--auto-combat", action="store_true",
                        help="with --real, walk the map until a battle starts")
    parser.add_argument("--server", default="http://127.0.0.1:8090/api/v1")
    parser.add_argument("--mode", default="classic")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--level", type=int, default=1)
    parser.add_argument("--stable", type=int, default=6, help="frames before an intent fires")
    parser.add_argument("--cooldown", type=int, default=18, help="frames ignored after a gesture")
    parser.add_argument("--min-confidence", type=float, default=0.65,
                        help="ignore published gestures below this confidence")
    args = parser.parse_args()
    if not os.path.exists(args.model):
        raise SystemExit(f"no model at {args.model}; run train.py first")

    if args.publish:
        source = WebcamSource(args.model, args.camera, args.threshold,
                              use_pretrained=not args.no_pretrained,
                              fusion_threshold=args.fusion_threshold)
        gesture_input = GestureInput(source, stable=args.stable, cooldown=args.cooldown, mapper=raw_event)
        print(f"publishing gestures to {args.publish}. Keys work too; Q quits.\n", flush=True)

        def sink(event):
            if event.confidence < args.min_confidence:
                print(f"  skip {event.raw} {event.confidence:.2f}", flush=True)
                return
            body = json.dumps({"gesture": event.raw, "confidence": event.confidence}).encode("utf-8")
            request = urllib.request.Request(
                args.publish, data=body, method="POST",
                headers={"Content-Type": "application/json"},
            )
            try:
                with urllib.request.urlopen(request, timeout=1) as response:
                    response.read()
                print(f"  -> {event.raw} {event.confidence:.2f}", flush=True)
            except Exception as exc:  # noqa: BLE001
                print(f"  publish failed: {exc}", flush=True)
    elif args.real:
        try:
            client = GameClient(args.server, args.mode, args.seed, args.level)
            client.create()
            if args.auto_combat:
                client.advance_to_combat()
        except RuntimeError as exc:
            raise SystemExit(str(exc))
        commander = GestureCommander()
        commander.update(client.snapshot())
        source = WebcamSource(args.model, args.camera, args.threshold,
                              use_pretrained=not args.no_pretrained,
                              fusion_threshold=args.fusion_threshold,
                              status=lambda: {**commander.state(), "game": client.describe()})
        gesture_input = GestureInput(source, stable=args.stable, cooldown=args.cooldown, mapper=raw_event)
        print(f"real session {client.session_id}\n{client.describe()}\n"
              "Keys: 1-5 select, a/d target, t confirm, w/p end turn, x cancel, f pause, o potions. Q quits.\n",
              flush=True)

        def sink(event):
            result = commander.handle({"gesture": event.raw, "confidence": event.confidence})
            state = result["state"]
            if result["note"]:
                print(f"  {result['note']:<24} sel={state['selected_card']} tgt={state['target_name']} "
                      f"pot={state['potion_mode']}")
            if result["intent"] is not None:
                action = client.apply(result["intent"])
                print(f"  {result['intent'].describe():<24} -> {action}")
            commander.update(client.snapshot())
            print("  " + client.describe())
    elif args.commander:
        mock = MockCombat()
        commander = GestureCommander()
        commander.update(mock.snapshot())
        source = WebcamSource(args.model, args.camera, args.threshold,
                              use_pretrained=not args.no_pretrained,
                              fusion_threshold=args.fusion_threshold,
                              status=commander.state)
        gesture_input = GestureInput(source, stable=args.stable, cooldown=args.cooldown, mapper=raw_event)
        print("commander demo. Keys: 1-5 select, a/d target, t confirm, w/p end turn, "
              "x cancel, f pause, o potions. Q quits.\n")

        def sink(event):
            result = commander.handle({"gesture": event.raw, "confidence": event.confidence})
            state = result["state"]
            if result["note"]:
                print(f"  {result['note']:<24} sel={state['selected_card']} tgt={state['target_name']} "
                      f"pot={state['potion_mode']}")
            if result["intent"] is not None:
                action = mock.apply(result["intent"])
                print(f"  {result['intent'].describe():<24} -> {action}")
            commander.update(mock.snapshot())
    else:
        source = WebcamSource(args.model, args.camera, args.threshold,
                              use_pretrained=not args.no_pretrained,
                              fusion_threshold=args.fusion_threshold)
        gesture_input = GestureInput(source, stable=args.stable, cooldown=args.cooldown)
        print("live. Q in the preview to quit. Intents print below with 3-frame stability.\n")

        def sink(intent):
            print(f"{intent.describe():<24} conf={intent.confidence:.2f} src={intent.source} raw={intent.raw}")

    try:
        gesture_input.start(sink)
    except KeyboardInterrupt:
        source.stop()
    print("stopped")


if __name__ == "__main__":
    main()
