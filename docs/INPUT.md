# 输入层：一套意图，四种驱动方式

## 1. 意图词表（只有 8 个，这是"换输入很便宜"的原因）

| 意图 | 载荷 | 键盘 | 语音示例 | 手势（离散方案） |
|---|---|---|---|---|
| `PlayCard` | `ref`（序号或 uid） | `1`-`9` / 点击卡牌 | 出牌第一张 / 打出打击 | 竖 1–5 指选牌 + 竖拇指确认 |
| `SelectTarget` | `target` | `t` / 点击敌人 | 打左边的 | 左右滑切换目标 |
| `EndTurn` | — | `e` | 结束回合 | 摆手 |
| `UsePotion` | `index` + `target` | （预留） | 喝药水 | 张开手掌 → 竖指选槽 → 竖拇指 |
| `ChooseOption` | `index` | `1`-`9`（非战斗屏） | 选择第二个 | 竖 1/2/3 指 |
| `Confirm` | — | `y` | 确认 / 对 | 竖拇指 |
| `Cancel` | — | `c` | 取消 / 算了 | 拇指向下 |
| `Navigate` | `direction` | （预留） | 下一张 / 上一张 | 左右滑（非战斗） |
| `Pause` | — | `q` | 暂停 / 退出 | 握拳（长按） |

## 2. 四个适配器

| 文件 | 状态 | 说明 |
|---|---|---|
| `frontend/input/keyboard.py` | 完整可用 | 终端与 tkinter 共用同一套键位映射 |
| `frontend/input/scripted.py` | 完整可用 | JSON 剧本回放（测试、教学、演示） |
| `frontend/input/voice.py` + `voice_grammar.py` | 完整可用 | 中文关键词语法（30+ 句式）+ 转写源；不需要麦克风 |
| `frontend/input/gesture.py` + `gesture_mapper.py` | 完整可用 | 单帧/回放 → 意图（旧映射，供 `fixtures/gestures` 回放） |
| `frontend/input/gesture_commands.py` | 新增 | **离散手势状态机**：选卡/切目标/药水模式/确认，产出意图 + HUD 状态 |

## 2.1 离散手势方案（战斗）

不做“手当鼠标”，手势当遥控器按钮：数字选、滑动换、拇指确认。

```
竖 2 指（选中第 2 张）→ 右滑（目标切到右边敌人）→ 竖拇指（打出）
```

- 选卡/切目标/开药水模式只改本地状态，不提交命令；**只有竖拇指/捏合会真正执行**
- 目标由左右滑在存活敌人间循环，HUD 显示当前目标
- 药水：张开手掌进入药水模式 → 竖 1/2/3 指选槽 → 竖拇指使用 → 自动退出
- 摆手结束回合/离开；拇指向下取消并清空选择；握拳暂停
- 状态机在 `frontend/input/gesture_commands.py`，校验脚本 `tools/gesture_commands_check.py`

## 2.2 浏览器手势桥

摄像头进程不再自己开一局，而是把标签推给页面：

```text
tools/live_gesture.py --publish http://127.0.0.1:8090/gesture
  → POST /gesture
  → SSE /gesture/stream
  → frontend/webview/gesture.js（与 Python 同规则的选卡/切目标/药水状态机）
  → store.handleIntent(...)（复用键盘意图，不新开会话）
```

- 页面 HUD 显示“手势已连接 / 已选：某牌”，选中的卡有金色描边
- 浏览器游戏和摄像头窗口共用同一局；关掉摄像头窗口后 EventSource 会自动重连
- 键盘注入仍然可用（预览窗按键也会推给页面）


## 3. 去抖与置信度

```
适配器 ──► IntentQueue（同一意图 250ms 内只放行一次）
        ──► RunPresenter.handle_intent
              ├─ confidence < 0.6：先回显"识别为 X"，等 Confirm/Cancel
              ├─ 无待确认且可执行：转成后端命令
              └─ Cancel 撤回待确认意图
```

语音识别器自带的置信度会与语法置信度取小（`VoiceInput`、`intent_from_transcript`），所以"含糊的识别"不会直接误操作。

## 4. 现在就能玩的两条"假传感器"路径

- **语音**：`fixtures/voice/demo.txt` 每行一句转写稿
  ```powershell
  python -m legacy.cli --input voice --transcript fixtures/voice/demo.txt
  ```
- **手势**：`fixtures/gestures/attack.json` 是一段录制帧
  ```powershell
  python -m legacy.gui --input gesture
  ```

## 5. 接真实麦克风 / 摄像头（唯一需要可选依赖的地方）

本机（当前环境）**没有摄像头也没有麦克风**，所以真实采集链路没有被验证，计划里明确定位为"可选扩展档"：

```python
# 语音：实现 TranscriptSource，交给 VoiceInput
from frontend.input.recognizers.stt_port import TranscriptSource
from frontend.input.voice import VoiceInput

class WhisperTranscript(TranscriptSource):
    name = "whisper"
    def lines(self):
        for text, confidence in my_engine.stream():     # 你的引擎
            yield text, confidence

VoiceInput(WhisperTranscript(), context_provider=presenter.view_model).start(presenter.handle_intent)
```

```python
# 手势：实现 PoseFrameSource，交给 GestureInput
from frontend.input.recognizers.pose_port import PoseFrameSource
from frontend.input.gesture import GestureInput

class MediaPipePose(PoseFrameSource):
    name = "mediapipe"
    def frames(self):
        for frame in my_tracker.stream():               # {"gesture": ..., "confidence": ..., "target": ...}
            yield frame

GestureInput(MediaPipePose()).start(presenter.handle_intent)
```

装依赖（可选，需网络）：

```powershell
python -m venv .venv
.\.venv\Scripts\pip install mediapipe   # 或 vosk / faster-whisper
```

接口之外的代码（意图、队列、presenter、两个 View）一行都不用改。
