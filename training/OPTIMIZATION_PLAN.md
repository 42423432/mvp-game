# 手势识别优化计划

> 问题：手**正对镜头**做三指指向时，2D 关键点在透视下被压扁，食指伸直的信号在 x/y 上几乎消失；自训练模型把它判成 `rest`/`idle_hand`。
> 现状：179 条数据（fist 74 / idle 44 / point 31 / rest 30），4 类 MLP；验证集 point 召回 0.83、精确率 0.62，idle 召回 0.56。
> 目标：**正对镜头指向召回 ≥80%、精确率 ≥85%，负类误触发 <1 次/分钟，val_bal ≥85%**。

---

## 1. 技术路线对比

| 路线 | 成本 | 预期收益 | 风险 |
|---|---|---|---|
| **A. 预训练融合**（快招） | 0.5 天 | 自模型判 rest/idle 时，用 MediaPipe Gesture Recognizer 的 `Pointing_Up` 兜底 | 预训练对正对镜头也可能不稳；误报增加 |
| **B. 3D 世界坐标 + 角度特征**（核心） | 2–3 天 | 从根上解决透视压缩：手指角度/掌心法向不受镜头方向影响 | MediaPipe 的 z 有噪声；需重录/版本化数据 |
| **C. 时序模型**（1D CNN/GRU） | 2–3 天 | 利用“手向镜头推进”的运动和深度变化 | 数据量小，容易过拟合 |
| **D. 数据协议/标签治理** | 1–2 天 | 消除 point↔idle 的手型歧义，按场次切分 | 需要重新录、耗时 |

顺序：**先 A 验证、再 B 换特征、同时 D 补数据、最后 C 看是否必要**。

---

## 2. 分阶段计划

### P0 · 预训练融合（0.5 天）

- 在 `collect_gui`/`live.py` 的预测层加规则：
  - 自模型 top1 ∈ {`rest`, `idle_hand`} 且预训练 `Pointing_Up` 分数 ≥0.7 → 输出 `point`（标记 `source=fusion`）。
  - 连续 3 帧一致才显示/触发（复用 `GestureInput` 的稳定判定）。
- 实机测 10 次正对镜头指向 + 60 秒空闲：
  - 记录 point 召回、误触发次数。
- **决策门**：正对镜头召回 ≥80% 且误触发 <1 次/分钟 → 先上线，P1 降级为可选；否则进入 P1。

### P1 · 特征升级：3D world landmarks + 几何特征（2–3 天）

1. **采集端**
   - `landmarks.py` 同时返回 `hand_landmarks`（2D 归一化）与 `hand_world_landmarks`（米制 3D）。
   - 数据文件加 `version` 字段；旧数据保留，不覆盖。
2. **特征 v2**（每只手）
   - 3D 世界坐标（腕部相对、按手大小归一化）：63
   - 2D 坐标：63（保留）
   - 手指弯曲角：每指 3 个关节角，拇指 3 + 四指 12 = 15
   - 指尖到腕距离 5、指尖两两距离 10（按手大小归一化）
   - 掌心法向（叉积）3；手存在位 1
   - 合计约 160/手；双手约 320/帧。
3. **模型**
   - 先用「24 帧统计特征（均值/方差/极值）+ MLP」跑通（输入 ~1280），避免直接上大网络。
   - 对比 v1 的 val_bal / point 召回 / idle 误报。
4. **数据**
   - 正对镜头指向 20–30 条、斜向 10 条；`rest` 与 `idle_hand` 各补 20 条。
   - `idle_hand` 定义为**放松/半握**，不再包含三指张开（与 point 冲突的手型移到 `open_palm` 或丢弃）。

### P2 · 数据协议与标签治理（1–2 天，与 P1 并行）

- 采集加 `--session`（日期/场次），`npz` 存 `session` 数组；训练按**场次**切验证集。
- 明确标签：
  - `point`：拇指+食指+中指伸出、无名/小指收拢，正对镜头也要录。
  - `idle_hand`：手在画面但不做指令（放松、托腮、拿手机），**不要三指张开**。
  - `open_palm`（可选）：五指张开，作为独立负类，避免和 point 抢边界。
- 每次录制后跑数据审计（手型分布/手缺失率），只报告、不自动删。

### P3 · 时序模型（2–3 天，仅在 P1/P2 后仍不达标时）

- 输入 24 帧 × 每帧 320 维，用 **1D CNN**（3 个 Conv1d block + 全局池化）或 **GRU**（2 层，hidden 64）。
- 保留类别权重、时间平移/抖动/镜像/速度缩放增强。
- 对比 MLP 的 point 召回与负类误报；不达标就回退到 P1 模型 + 规则。

### P4 · 评估与集成（1 天）

- 离线：按场次验证集，报 per-class recall/precision、val_bal、macroF1。
- 实机：
  - 正对/斜向指向各 10 次，记录成功率；
  - 空闲 60 秒、托腮 30 秒、拿手机 30 秒，记录误触发/分钟；
  - 单次推理延迟。
- 阈值：自模型置信度阈值按类调；point 可设更高阈值换精确率；3 帧稳定 + 冷却。
- 集成：`live.py` → `GestureInput` → presenter / Web 桥，跑通 10 次完整操作。

---

## 3. 时间表（7 个工作日）

| 天 | 任务 | 产出 |
|---|---|---|
| D1 | P0 融合 + 实机 10 次 | 融合规则、召回/误报数据 |
| D2 | P1 采集端：world landmarks + 数据版本 | 新特征采集器 |
| D3 | P1 特征/训练 v2 | v2 模型 + 对比表 |
| D4 | P2 补数据（正对镜头、idle/open_palm） | 数据集 v2 |
| D5 | P2/P3 按场次评估；必要时 1D CNN | 评估报告 |
| D6 | P4 阈值/稳定性/误报测试 | 实机表 |
| D7 | 集成与演示、文档 | 演示 + 交付 |

---

## 4. 验收标准

- 正对镜头 point 召回 ≥80%，精确率 ≥85%；
- `rest`/`idle_hand` 误触发 <1 次/分钟；
- 整体 val_bal ≥85%，macroF1 ≥80%；
- 单次推理 <100ms（CPU）；
- 连续 10 次指向操作无重复触发。

---

## 5. 风险与对策

| 风险 | 对策 |
|---|---|
| MediaPipe world z 噪声大 | 只用角度/比例特征，不直接用绝对 z；2D 与 3D 特征融合 |
| 数据少、过拟合 | 增强 + 类别权重 + 按场次验证；先统计特征再上时序模型 |
| point/idle 手型歧义 | 明确 idle 定义；三指张开归 `open_palm` 或丢弃 |
| 预训练融合误报 | 仅当自模型判 rest/idle 且预训练高分时启用；3 帧稳定 + 冷却 |
| 换特征后旧数据作废 | 数据加 `version`；旧数据保留用于对比，不覆盖 |

---

## 6. 参考

- [MediaPipe HandLandmarker（2D + world landmarks）](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker/index)
- [3D 几何特征 + MediaPipe 的手势识别（PointNet/MLP）](https://www.sciencedirect.com/science/article/pii/S2665917424006731)
- [MediaPipe z-depth 可靠性讨论](https://github.com/homuler/MediaPipeUnityPlugin/issues/1356)
- [MediaPipe + LSTM 时序手势识别](https://asmedigitalcollection.asme.org/letterstransrobotics/article-pdf/doi/10.1115/1.4070090/7550348/altr-25-1013.pdf)
