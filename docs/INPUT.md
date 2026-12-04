# 输入层：一套意图，四种驱动方式

## 当前 Web 操作（2026-12-03）

Web 的键盘、遥控手势与可选连续指针共用 `frontend/webview/controls.js` 和 store 的选择/确认动作。
鼠标单击仍可直接操作；键盘数字先选中，Enter 才执行。终端和旧桌面视图保留下文的历史绑定。
水墨界面已接入同一输入层：卡牌、敌人、药水和选项通过 `data-*` 属性识别，输入样式在 `styles/input.css`，不依赖视觉类名。超过五张手牌时改为横向滚动，方向键与翻页按钮均可继续访问。

| 操作 | Web 键盘 |
|---|---|
| 切换操作区域 | Tab / Shift+Tab |
| 区域内移动焦点 | 四个方向键；超出视口时自动滚动 |
| 选中第 N 张手牌或第 N 个选项 | 1–9，不立即提交 |
| 执行/确认 | Enter（按钮也可用空格）；Y 为兼容别名 |
| 取消/关闭/暂停 | Esc；按当前选择、弹层逐层处理；C 为取消兼容别名 |
| 下一个/上一个敌人 | T / Shift+T |
| 请求结束回合 | E，然后确认；长按不会重复提交 |
| 药水区域 | P，然后方向键选择、Enter 选中/确认 |
| 牌组 | B；Esc 关闭 |
| 帮助 | H；帮助里显示完整操作 |
| 长列表翻页 | PageUp / PageDown；也有屏幕翻页按钮 |

键盘出牌：`2 → T → Enter`。默认手势出牌：左右切换高亮手牌 → 上移切到敌人 → 左右选敌人 → 捏合确认。
只需小幅移动手掌，无需对准屏幕坐标。高亮牌可直接捏合，使用当前敌人目标；定向牌也可先选具体敌人再确认。

### 游戏内手势模式（默认入口）

在游戏顶部点击“开启手势模式”，允许浏览器使用摄像头。也可以直接打开 `http://127.0.0.1:8097/?input=gesture`（换成实际游戏端口），进入时会请求摄像头权限，不另外启动桌面窗口或 Python 检测器。

开启后自然张开手掌，停稳约一秒（连续 900 毫秒、至少 12 个有效帧），自动定位并开始控制；不再采集左右角，也不需要依次点击采集按钮。准备完成会自动收起预览，默认进入“遥控选择”。准备/精调时不会向游戏提交操作。

摄像头面板可直接切换三种方式，沿用本次准备结果，不重开摄像头：

| 方式 | 选取 | 确认与休息 |
|---|---|---|
| 单步遥控（默认） | 手掌左右偏移切换一项，上下切换区域；回中停稳后才可再次移动 | 拇指食指捏合确认；握拳休息，张掌后从当前位置继续 |
| 数字选牌 | 1–5指停稳约350毫秒选择对应手牌或选项；左右可继续选第6张以后，上下换区域 | 只选中，不自动出牌；捏合后才提交 |
| 光标（可选） | 手掌移动光标，保持原有点击和拖牌方式 | 捏合后松开点击，捏住明显移动可拖动 |

两个遥控方式的区域顺序是工具、药水、敌人、手牌、回合与确认；空区域跳过。手牌上移进入敌人，下移进入结束回合等操作；弹窗打开后只在弹窗内移动。卡牌与敌人有金色焦点描边，面板同时显示目标名称、区域和序号。超过五张手牌时焦点会自动滚动；滑块选中后左右调整。

手掌位置先经过三帧中值和约85毫秒低通滤波，保留自动准备时的稳态中心；移动阈值固定按本次准备后的掌部大小计算，避免掌宽抖动改变灵敏度。水平阈值为掌部大小的36%（归一化画面中限制在5.5%–10%），竖直阈值再增加20%。方向必须明显优于另一轴（至少1.4倍），左右停稳220毫秒、上下停稳340毫秒且至少三帧，才切换一次；斜向与短暂越界不触发。

一次偏移只执行一步，持续偏移不会自动重复。移动后必须回到内圈（水平阈值的55%），连续停稳220毫秒且至少四帧才解锁；短暂经过中心不算复位。侧栏始终显示小型中心框、手掌点和“可移动／判定中／需回中”的提示，收起视频预览也能看见。捏合和松指过程锁住选择，确认后仍需回中才能移动；默认遥控要求自然张掌后移动。场景、回合、弹层和忙碌状态变化后重新要求松指与回中，不重放上一个动作。默认遥控不识别数字，张掌休息不会误选第5张。

数字模式也采用单步移动；确认后，首次松手停稳约350毫秒只做复位，之后主动换指再选牌，自然张掌不会立即选到第5张。握拳也能重新开始数字选择。出牌与忙碌状态恢复保留焦点，牌消失时落到相邻位置；关闭弹窗返回原区域，新对局或切换页面才清空旧焦点。

光标方式的活动范围以当前手掌位置为中心自动生成，宽高固定为画面的 55% / 45%，不会因角落采得太近而放大抖动。遥控方式直接使用手掌的相对偏移，握拳即可重定中心。坐姿或摄像头变了也可点“重新定位”，再次停稳即可。可选“精调捏合”只需按提示张开、再捏住，每个姿态约 700 毫秒；会自动推进，失败只重试当前手型，也能跳过。浏览器 v2 配置按设备和几何来源分别保存，只复用精调阈值，每次启动重新定位；旧四步 v1 参数自动忽略，无需清浏览器缓存。与 Python 窗口的配置分别保存。

指尖距离优先使用模型输出的三维世界坐标，减少侧转/前后重叠带来的假捏合，缺失时才回退图像距离；两种度量切换时取消已有按压。数字使用手指关节弯曲角度和伸展距离，优先三维，模糊姿态不触发数字。遥控捏合允许中指等其余手指弯曲，握拳时禁用确认。光标方式慢速移动加强滤波和死区，捏合候选期间锁定原位置；明显移动持续 60 毫秒后才能拖动，松指时锁定拖放点。仅一只手且位置/大小连续时，可容忍 200 毫秒以内的身份不确定；明确换手、多手歧义、丢手仍会取消。

预览可展开或收起，控制仍会继续；“暂停控制”保留检测，“关闭摄像头”释放设备。丢手、画面超时、切到后台会取消未完成动作；关闭页面也会释放摄像头。

识别直接在浏览器运行，画面不上传、不录制。模型和 WebAssembly 运行时均位于 `assets/hand/`，启用时不访问外部 CDN。摄像头需要 localhost 或 HTTPS 安全上下文；权限拒绝、设备占用和缺失都有游戏内提示。Worker 可用时在后台线程推理，不支持时使用同一模型的主线程路径。实际浏览器帧率与真人命中率仍需授权摄像头后实测。

维护运行时：`assets/package.json` 固定 `@mediapipe/tasks-vision` 版本，安装依赖后执行 `node tools/vendor_hand_runtime.mjs` 可重新复制本地运行资源；可用第一个参数指定已有 `hand_landmarker.task`。实现参照 [MediaPipe 官方 Hand Landmarker Web API](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Web)，许可证与来源在 `assets/hand/`。

### 独立 Python 检测与练习窗口（可选）

```powershell
python -m frontend.web_gui --port 8090 --api-port 8765 --store json
# 可选：使用 Python 摄像头环境，打开独立校准与练习窗口。
python tools/gesture_control.py --publish http://127.0.0.1:8090/pointer
# 使用已有的可选摄像头依赖环境；默认有预览窗口，--headless 可关闭预览
python tools/live_pointer.py --publish http://127.0.0.1:8090/pointer
```

校准窗口按空格依次采集：自然张开、拇指食指捏合、舒适范围左上、舒适范围右下。
需先在所选 Python 环境安装 `training/requirements.txt` 中的可选摄像头依赖。
Windows 也可双击 `start_gesture.cmd`，默认使用 PATH 中的 `python`、连接游戏端口8097；
换 Python 环境时设置 `CARDDEPTHS_GESTURE_PYTHON`，连接其他端口时把发布 URL 作为脚本的第一个参数。
每步先留出摆手时间，再记录至少20个有效帧；两组手型重叠或活动范围过小会要求重试。
捏合时中指等手指自然伸展；握拳会暂停点击，重新张开才能激活。
校准参数原子保存到 `var/pointer_profile.json`，加载时核对摄像头和检测器。
可先做12个目标的本地点击练习，或60秒自然空闲手测试。这些模式不会向游戏发送点击。
空闲测试同时记录实际观察、手在画面中和有效指针追踪的时长；仅检测到握拳或不稳定手部不能算作有效追踪覆盖。
F8 和 Esc 是校准窗口内的快捷键；切到游戏后，Esc 处理游戏内取消/暂停。要停止摄像头发布，需返回校准窗口停止，或把手移出画面以取消当前动作。
练习结果保存到 `var/pointer_checks/`，不保存摄像头画面。

默认使用单个 MediaPipe VIDEO 追踪器，避免鼠标主链路初始化无用的多检测器；
`--detector yolo` 可对比旧 YOLO+ONNX 路径，两种检测器的校准不能混用。
命令行轻量运行可用 `--profile var/pointer_profile.json` 读取已保存校准；
也可显式传入下面的参数覆盖配置。

`--active-rect LEFT TOP RIGHT BOTTOM` 调整手的有效活动区域（默认 0.15 0.15 0.85 0.85），
`--close-ratio` / `--release-ratio` 调整捏合与松开的掌部归一化阈值（默认 0.25 / 0.42），
`--debounce-ms` / `--smoothing-ms` 调整稳定时间和平滑（默认 80 / 45 毫秒）。这些为待实机校准的初始值。

连续指针读取检测器的原始图像关键点，不经过分类 MLP、24 帧窗口或离散手势的待释放锁。
生产端按主手位置连续关联，使用掌心/指根控制光标；先观察到松开才接受捏下，恢复连接也必须重新松开。
桥接协议为 `POST /pointer` → `SSE /pointer/stream`，包含 stream_id、seq、timestamp_ms、
x/y、phase(move/down/up/cancel)、tracking、pinched。移动可合并，按下/松开边沿保序；
队列溢出取消而非重放点击，浏览器拒绝重复/延迟包，并在 350 毫秒断流后取消。
旧标签发布器仍可作为键盘动作快捷入口，非战斗摆手不再默认执行最后一个选项。

验证命令：

```powershell
npm ci
npm test
# 也可单独运行：
python -m unittest tests.input.test_hand_pointer -v
python -m unittest tests.input.test_pointer_calibration -v
python tools/gesture_control_check.py
node tests/web/input_flow_test.mjs   # 自动启动临时端口服务；也可传已有游戏URL
node --test tests/web/hand_pointer_test.mjs tests/web/quick_calibration_test.mjs tests/web/camera_gesture_test.mjs
node --test tests/web/hand_remote_test.mjs tests/web/remote_controls_test.mjs
```

自动化验证覆盖几何边沿、消息队列、遥控焦点、数字与确认分离、键盘与浏览器流程；实际手势命中率和连续误触仍须摄像头实测。

### 可行性检查（2026-12-03）

当前链路可以覆盖菜单、卡牌、敌人、药水、确认、翻页和滑块。默认建议用遥控选择，数字选牌作为可选方式；精确拖牌保留在光标方式中。
本机此前摄像头空画面预览约 30 FPS，这只能证明采集和处理能够实时运行；尚无真人完成校准、点击练习或连续游戏的结果，不能据此宣称命中率达标。

现有约束：

- 捏合与数字优先使用三维关键点，但侧手、遮挡和弯曲手指仍可能使模型输出不稳定；数字模式宜正对镜头摆手，模糊姿态会被忽略。
- 主手左右身份提示变得不确定时会取消当前按压。这个保守处理可避免另一只手完成原操作，但可能打断拖牌；恢复后需张开再捏合。
- 单步遥控需要明确偏移与稳定回中，长时间偏移不会连续切换；方向模糊时不操作。数字需要约350毫秒停稳，速度与准确率仍需真人复测。
- 80 毫秒去抖要求手型稳定；30 FPS 下边沿确认通常需要约 100 毫秒，另外还有采集、传输和显示耗时。暂未测量真人端到端延迟。
- 纯手势产生的网页点击不能代替浏览器要求的首次真实用户操作；若需要声音，先在游戏页面真实点击或按一次 Enter。

建议下一轮真人验收：遥控连续选牌/选敌100次、数字1–5各20次、握拳休息与自然空闲5分钟无意外提交，并完成3场战斗；记录耗时、误选、误确认和纠正次数。这些是待测目标，当前不宣称真人命中率达标。光标方式仍可用12点本地练习作快速筛查。

以下章节描述旧终端、桌面视图与离散手势方案；Web 当前绑定以上表为准。

## 1. 意图词表（只有 8 个，这是"换输入很便宜"的原因）

| 意图 | 载荷 | 键盘 | 语音示例 | 手势（离散方案） |
|---|---|---|---|---|
| `PlayCard` | `ref`（序号或 uid） | `1`-`9` / 点击卡牌 | 出牌第一张 / 打出打击 | 竖 1–5 指选牌 + 竖拇指确认 |
| `SelectTarget` | `target` | `t` / 点击敌人 | 打左边的 | 左右滑切换目标 |
| `EndTurn` | — | `e` | 结束回合 | 摆手 |
| `UsePotion` | `index` + `target` | （预留） | 喝药水 | 双手张开 → 竖指选槽 → 竖拇指 |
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
- 药水：双手张开进入药水模式 → 竖 1/2/3 指选槽 → 竖拇指使用 → 自动退出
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
