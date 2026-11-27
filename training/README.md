# 手势训练（Hand gesture training）

把「摄像头 → 手部关键点 → 手势 → 语义意图」这一段补齐。识别结果直接走现有的
`frontend/input/gesture.py`（3 帧稳定判定 + 冷却）和 `gesture_mapper.py`，
**presenter / 回放 / 契约都不用改**。

## 0. 环境

训练用 `torch` conda 环境（Python 3.12，已带 torch/numpy）：

```powershell
& 'D:\Anaconda3\envs\torch\python.exe' -m pip install mediapipe scikit-learn joblib
```

`mediapipe` 会自带 `opencv-contrib-python`。本机摄像头为 XiaoMi Webcam（索引 0）。

## 1. 手势词表

| 标签 | 动作 | 新方案用途 | 类型 |
|---|---|---|---|
| `fingers_1..5` | 竖 1–5 指 | 战斗选牌 / 非战斗选第 N 项 | 静态 |
| `thumb_up` | 竖拇指 | 确认（出牌 / 用药） | 静态 |
| `thumb_down` | 拇指向下 | 取消选择 / 返回 | 静态 |
| `wave_off` | 手掌左右摆两下 | 结束回合 / 离开商店 | 动态 |
| `swipe_left/right` | 手掌左右划 | 切目标 / 翻页 | 动态 |
| `fist` | 握拳 | 暂停 | 静态 |
| `open_palm` | 双手五指张开 | 进入/退出药水模式 | 静态（自训练） |
| `rest` | 手离开画面 | 无 | 负样本 |
| `idle_hand` | 手在画面但闲着 | 无 | 负样本 |
| `pinch` / `point` | 捏合 / 指向 | 旧方案用，新方案不依赖 | 静态 |
| `palm_push` | 双手外推 | 旧方案结束回合，新方案改用摆手 | 动态 |

新方案的完整映射在 `frontend/input/gesture_commands.py`；旧的单帧 `gesture_mapper.py` 只用于回放。

## 1.4 渐进阶段（推荐按这个顺序练）

| 阶段 | 手势 | 预训练覆盖 | 需要训练？ |
|---|---|---|---|
| `basic` | `fist` / `point` / `thumb_up` / `rest` | 全部可识别 | 先不用；验证「手势→标签」链路 |
| `static` | 再加 `pinch` / `fingers_1..5` / `thumb_down` | 仅 `fingers_2`（Victory） | 每类采 30 条后训练 |
| `combat` | `fist` / `thumb_up` / `thumb_down` / `fingers_1..5` / `swipe_left/right` / `wave_off` / `rest` | 部分 | 战斗方案的最小采集集 |
| `negatives` | `rest`（手出画面）/ `idle_hand`（手在画面但闲着） | 否 | 采 30+ 条后训练，专门压误报 |
| `full` | 全部标签 | 否 | 采数据训练；弱类用规则兜底 |

```powershell
# 默认 basic：只显示 4 个基础手势
& 'D:\Anaconda3\envs\torch\python.exe' training/collect_gui.py --stage basic
# 静态扩展
& 'D:\Anaconda3\envs\torch\python.exe' training/collect_gui.py --stage static
# 只录负样本（rest 手出画面 / idle_hand 手在画面）
& 'D:\Anaconda3\envs\torch\python.exe' training/collect_gui.py --stage negatives
# 全量
& 'D:\Anaconda3\envs\torch\python.exe' training/collect_gui.py --stage full
```

## 1.5 预训练冷启动（没有数据也能识别一部分）

采集窗口默认加载 MediaPipe 的 Gesture Recognizer（`training/models/gesture_recognizer.task`），
把它的标准类别映射到我们的标签：

| MediaPipe 类别 | 我们的标签 | 对应意图 |
|---|---|---|
| `Closed_Fist` | `fist` | `Pause` |
| `Pointing_Up` | `point` | `SelectTarget` |
| `Thumb_Up` | `thumb_up` | `Confirm` |
| `Victory` | `fingers_2` | `ChooseOption 2` |
| `Open_Palm` | `open_palm` | 药水模式 |
| `Thumb_Down` | `thumb_down` | `Cancel` |
| `ILoveYou` | 不映射 | — |

所以**不需要先录数据**就能看到 4 个手势被识别（青色框 + `*` 后缀）。其余标签
（`pinch`、`fingers_1..5`、`thumb_down`、`wave_off`、`swipe_left/right`、`rest`）
仍然要采集样本并训练自模型（绿色框）。

**融合兜底**：手正对镜头做指向时，自模型常判成 `rest`/`idle_hand`；此时如果预训练
`Pointing_Up` 的置信度 ≥ `--fusion-threshold`（默认 0.7），就改判为 `point`，界面显示
「识别：point（融合）」，`live.py` 的预览标 `point*`。规则见 `training/fusion.py`。

## 2. 采数据

推荐用 PySide6 窗口（能看到摄像头画面、手部关键点、当前手势和进度）：

```powershell
& 'D:\Anaconda3\envs\torch\python.exe' training/collect_gui.py
```

- 左侧：实时画面 + 手部关键点；右侧：当前手势、提示、进度条、各手势计数列表。
- **识别标识**：绿色框 = 模型识别到手势（标签 + 置信度）；黄色框 = 检测到手但未判定；框旁 `~Nf` 是姿态估计的手指数（采集辅助）。模型存在时会自动加载 `training/models/gesture_mlp.pt`，也可用 `--model` 指定。
- **SPACE** 录一条，**N** 切下一条，**Q** 退出；勾选「自动采集」后每 1.2 秒自动录一条。
- 目标数量默认 30 条/手势，可改 `--samples`；数据同样写到 `training/data/gesture_data.npz`，可断点续录。

命令行版（无 GUI，适合远程/低配）：

```powershell
& 'D:\Anaconda3\envs\torch\python.exe' training/collect.py --samples 30
```

- 预览窗口里按 **SPACE** 录一条；**Q/ESC** 退出；`--auto` 每 1.2 秒自动录一条。
- 每条样本 = **24 帧 × 128 维**关键点（约 0.8 秒）；**只存关键点，不存视频**。
- 数据写到 `training/data/gesture_data.npz`，可断点续录（每录一条就落盘）。
- 建议每个手势 30 条，至少 20 条；`rest` 录 30 条（手离开画面）。
- 换人/换摄像头/光照变化大时，补录 10 条再重训。

## 3. 训练

```powershell
& 'D:\Anaconda3\envs\torch\python.exe' training/train.py --epochs 80
```

也可以直接在采集窗口点 **「训练并重载 (T)」**：后台跑 `train.py`，完成后自动重载模型，
不用关窗；日志会显示 `val_acc` / 混淆矩阵的进度。

- 模型：默认 `--features geom`：从 3D 关键点算手指关节角/指尖距离/掌心法向，24 帧统计成 272 维，再进 MLP；
  `--features flat` 回退到原始 24×128 展平。checkpoint 里记录 `feature_mode`，采集窗口/`live.py` 自动按它预处理。
- 默认对训练集做 **sqrt 类别权重**（`--balance none|sqrt|inverse`）和 **3 倍数据增强**
  （时间平移/抖动/缩放/镜像/速度缩放，`--augment N`，0 关闭）；验证集不增强。
- 输出 `training/models/gesture_mlp.pt` 与同名 `.json`（标签、均值/方差、混淆矩阵、每类召回/精确率）。
- **看 `val_bal`（平衡准确率）和 `macroF1`，别只看 `val_acc`**：多数类占 90% 时 val_acc 会骗人。
- 某类召回低就补该类样本，别急着加网络层数。

## 4. 实时试跑

```powershell
& 'D:\Anaconda3\envs\torch\python.exe' tools/live_gesture.py
```

- 每帧滑窗预测，连续 3 帧同标签才触发意图（复用 `GestureInput`），打印：

```text
PlayCard 1              conf=0.87 src=gesture raw=pinch
EndTurn                 conf=0.91 src=gesture raw=wave_off
```

- `--threshold 0.7` 更保守；`--cooldown 8` 降低连击。

### 4.1 指挥官演示（本地模拟战斗）

```powershell
& 'D:\Anaconda3\envs\torch\python.exe' tools/live_gesture.py --commander
```

- 摄像头识别 + 键盘注入手势：`1–5` 选牌、`a/d` 切目标、`t` 确认、`w/p` 结束回合、`x` 取消、`f` 暂停、`o` 药水模式
- 预览底部显示 `sel / tgt / pot`；动作打到 `MockCombat`（本地假战斗），控制台打印“选中/出牌/结束回合”
- 键盘手势会重复 3 帧以满足稳定性判定；摄像头识别照常
- 数字/滑动/摆手目前靠键盘注入；摄像头只认 `thumb_up`/`thumb_down`/`fist`。补数据用：
  `collect_gui.py --stage combat --samples 30`（含 `fingers_1..5`、左右滑、摆手）

### 4.2 接真后端

```powershell
# 游戏服务没开的话先开
python -m frontend.web_gui --port 8090 --api-port 8765 --store json

# 自动走到战斗，再打开手势窗口
& 'D:\Anaconda3\envs\torch\python.exe' tools/live_gesture.py --real --auto-combat --server http://127.0.0.1:8090/api/v1
```

- 会创建一个**独立会话**并自动走到战斗；控制台打印 session / HP / 敌人 / 手牌，HUD 显示 `sel/tgt/pot` 和一行 `HP / 敌人 / 手牌`
- 打完一场后在奖励/商店界面，按 `w/p`（摆手）相当于“离开/继续”
- 命令走 `/api/v1/sessions/{id}/commands`：`PlayCard / EndTurn / UsePotion / ChooseOption`
- 注意：这是后端里的一局，不是浏览器里正在玩的那一局；两边互不影响
- 状态机在 `frontend/input/gesture_commands.py`，`MockCombat` 和 `GameClient` 共用同一套 commander

### 4.3 浏览器游戏联动

```powershell
# 1) 起 web 游戏（已起可跳过）
python -m frontend.web_gui --port 8090 --api-port 8765 --store json

# 2) 摄像头只负责推流，不再自己开一局
& 'D:\Anaconda3\envs\torch\python.exe' tools/live_gesture.py --publish http://127.0.0.1:8090/gesture
```

打开 <http://127.0.0.1:8090/>，进战斗后底部会显示“手势已连接”；做手势会直接操作浏览器里的这一局。

防串台默认值：`--stable 6`（连续 6 帧）、`--cooldown 18`（触发后忽略 18 帧）、
`--min-confidence 0.65`；页面端还有 260ms 动作锁和 650ms 同手势锁。
太灵敏就调大 stable/cooldown，太迟钝就调小。

## 5. 数据格式

```text
gesture_data.npz
  X: float32 (N, 24, 128)   每帧：2 只手 × 21 点 × (x,y,z)，腕部相对、按手大小归一化，+2 个存在位
  y: <U32   (N,)            标签，如 pinch / fist / rest
```

数据质量：默认 `gesture_data.npz`（423 条，14 类，全部由 **YOLO+ONNX** 检测器采集）：
`fingers_1..5`、`fist`、`idle_hand`、`open_palm`、`rest`、`swipe_left/right`、
`thumb_down/up`、`wave_off`。`gesture_mlp_yolo.pt`（默认模型）`val_bal 0.905 / macroF1 0.904`。
弱项：`fingers_1` 0.67/0.80、`fist` 0.83/0.71、`idle_hand` 0.67/0.80；
动态手势可用：`swipe_left` 0.83/1.00、`swipe_right` 1.00/0.86、`wave_off` 0.83/0.83。
旧 MediaPipe 428 条特征已分离，备份为 `gesture_data_mediapipe428.npz` 与
`gesture_mlp_mediapipe428.pt`，不要再和新数据混训。

## 6. 已知限制

- 静态手势（捏合/指向/竖指/握拳）用单帧窗口即可；滑动/摆手依赖运动，采样本时要**连贯做完整个动作**。
- 摆手需要整只手在画面内，幅度大一点；单手也能做。
- 光照、背景、手离镜头远近都会影响效果；数据要覆盖实际使用条件。
- 真后端已接：`tools/live_gesture.py --real --auto-combat` 会创建会话并把意图发到 `/api/v1`。

## 7. 检测器栈

顺序：**YOLO11n-pose-hands → MediaPipe HandLandmarker（原图/翻转/加边）→ ONNX palm+handpose**。

- `training/models/yolo11n-pose-hands.pt`：社区 YOLO11n-pose 手部模型（21 点，Hand Keypoints 数据集）。
  模型卡说明它对捏合/滑动较弱、对张开手较好；本项目的 1–5 指属于这个范围。
- `training/models/palm_detection_mediapipe.onnx` + `handpose_estimation_mediapipe.onnx`：
  OpenCV Zoo 的 MediaPipe 手部 ONNX，用 onnxruntime 跑；YOLO 的 2D 点会交给它精修成 3D。
- MediaPipe 仍是兜底；三者都失败才返回空。

权重下载位置（全部在 D 盘 `training/models/`）：

```powershell
# YOLO 权重（镜像）
Invoke-WebRequest 'https://ghproxy.net/https://raw.githubusercontent.com/chrismuntean/YOLO11n-pose-hands/bda894403f378d2a298d2f88ae9d5ed6d4e9f8e3/runs/pose/train/weights/best.pt' -OutFile training/models/yolo11n-pose-hands.pt

# ONNX 模型（HF 镜像）
Invoke-WebRequest 'https://hf-mirror.com/opencv/opencv_zoo/resolve/main/models/palm_detection_mediapipe/palm_detection_mediapipe_2023feb.onnx' -OutFile training/models/palm_detection_mediapipe.onnx
Invoke-WebRequest 'https://hf-mirror.com/opencv/opencv_zoo/resolve/main/models/handpose_estimation_mediapipe/handpose_estimation_mediapipe_2023feb.onnx' -OutFile training/models/handpose_estimation_mediapipe.onnx
```

cuDNN：环境里 Conda 的 `Library\bin` 有一份损坏的 cuDNN，`yolo_hand.py` 会在导入 torch 前把
`site-packages\nvidia\cudnn\bin` 提到 PATH 最前；装的是 `nvidia-cudnn-cu12 9.28`，与 CUDA 12.8 匹配。
