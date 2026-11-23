# 四套 View，一套 Presenter

| View | 入口 | 依赖 | 用途 |
|---|---|---|---|
| `frontend/webview` | `python -m frontend.web_gui` | 浏览器 + 已 vendor 的 Vue 3 全局构建 | **当前主前端**：同源代理到同一个后端，卡面/敌人/暗角全部走 SVG→PNG 管线 |
| `legacy/textview` | `python -m legacy.cli` | 无 | 终端可玩，可脚本化喂输入（测试主力） |
| `legacy/tkview` | `python -m legacy.gui` | tkinter（Python 自带） | 零依赖保底窗口 |
| `legacy/pygameview` | `python -m legacy.pygame_gui` | pygame-ce（可选，装到 `.pylibs/`） | 精美版：60fps、开始界面、拖拽出牌、飘字、震屏、悬停上浮 |

四者都只做两件事：**把 `ViewModel` 画出来**、**把玩家操作变成 `Intent`**。规则、命令、状态全在 Presenter 与后端，View 里没有一句判断"能不能出牌"。

> Web 视图是 JS，无法 import Python 的 presenter，因此它自己实现了一层"ViewModel + 意图"。为守住"同一个 Presenter 语言"，它用两条测试把自己钉住：
> - `frontend/webview/input.js` 只产出 `frontend/input/intents.py` 里的那套意图名，视图不直接调 store 方法；
> - `frontend/webview/eventtext.js` 是 `presenter/base.py::render_event` 的浏览器孪生表，`tests/architecture/test_web_event_text.py` 断言两者对**每一个后端真的会发出的事件类型**逐一对齐（并锁定"两边都还不出文案"的那几种，防止单边偷偷改动）。

## 为什么换 UI 不用动逻辑

```
RunPresenter.view_model()  →  ViewModel（纯数据，已完成中文化）
RunPresenter.handle_intent(intent)  ←  Intent（8 种语义动作）
```

ViewModel 里只有展示需要的东西：手牌（名称/费用/描述/是否可打出）、敌人（血量/意图/状态）、选项、日志行、HUD。
所以 pygame 版能做到"颜色按卡牌类型、悬停上浮、拖拽到敌人指定目标"，而这些交互都只映射到既有的 `PlayCard(ref, target)`。

## pygame 版的额外能力

| 能力 | 实现位置 |
|---|---|
| 渐变背景/光斑/网格 | `screens.background` + `draw.vertical_gradient`（缓存） |
| 卡牌按类型上色、悬停上浮与辉光 | `screens.card` + `draw.glow/shadow` |
| 拖拽出牌（拖到敌人=指定目标） | `app._on_press/_on_release` → `intent.play_card(uid, target)` |
| 伤害飘字 | `animate.FloatText` + 状态差分（`app._sync_feedback`） |
| 受击闪红、屏幕震动 | `shake.kick` / `flash` |
| 药水槽（点击使用） | `screens.potion_slots` → `("potion", slot)` → `intents.use_potion` |
| 能量球呼吸、牌堆面板 | `screens.energy_orb / piles_panel` |
| 开始界面（标题 + 模式选择 + 开始） | `menu.menu` + `app.in_menu`（presenter 未开局时显示，点「开始游戏」才 `presenter.start`） |
| 存档并退出 / 继续（3 槽位） | `app._save_and_quit` + `saveload` + `presenter.resume`（json 存储每次操作自动落盘，槽位只是指向 session 的索引） |

## 加第五套 View 的最小成本

1. 实现两个方法：`render(view_model)` 与"把输入变成 Intent"；
2. 在组合根里把 `RunPresenter(port)` 交给它；
3. 不需要改 `presenter/`、`transport/`、`backend/` 的任何一行。

如果需要图形素材（PNG/精灵/音效），也只需要改 `pygameview/`，因为它已经是唯一接触渲染 API 的地方。

## 打击反馈（画面已接入，音效视设备而定）

| 反馈 | 触发 | 实现 |
|---|---|---|
| 卡牌飞行 | 手牌里某张牌消失（= 出牌成功） | `app._spawn_flying`：抓取上一帧卡牌位图 → `animate.FlyingCard` 飞向目标并缩小淡出 |
| 伤害飘字 + 震屏 | 玩家生命下降 | `animate.FloatText` + `animate.Shake.kick` |
| 敌人受击抖动 + 血条 | 敌人生命下降 | `shake_map` 传入 `screens.enemy_card`，按闪红剩余时间做正弦抖动 |
| 死亡碎裂 | 敌人从视图消失 | `app._burst` 生成 16 个 `animate.Particle`（带重力） |
| 回合横幅 | `ViewModel.turn` 变化 | `animate.Banner` 淡入淡出，居中显示"第 N 回合" |
| 音效 | 出牌 / 命中 / 格挡 / 金币 / 治疗 / 通关 / 阵亡 | `sfx.SoundBank`：numpy 合成波形，**没有音频设备时自动静音**，不抛异常 |

音效是程序化合成的（正弦/方波/噪声 + 包络），不引入任何素材文件与版权问题。本机没有音频输出设备，所以渲染与测试都走"静音降级"路径；换到有声卡的机器上会自动启用。

## Web 视图的已知边界

| 能力 | 状态 |
|---|---|
| 标题页（三种模式）、战斗、路线/奖励/商店/篝火/事件、结算页、牌组查看 | ✅ |
| 手牌弧形排布、悬停抬升、伤害飘字、回合笔扫、墨夜/薄月/远山/雾四层景深 | ✅ |
| 键盘全操作（1-9 出牌、E 结束回合、T 换目标、Y 确认、C 取消、Q/Esc 暂停） | ✅ |
| 暂停覆盖层、继续上一局、设置（音量/静音/减少动效）、帮助（状态与机制） | ✅ |
| 逐张查看抽牌堆/废牌堆/消耗堆（`combat.pile_cards`，按费用与名称排序，不泄露抽牌顺序） | ✅ |
| 废牌堆机制：打出的牌与回合结束的手牌进废牌堆，抽牌堆空时废牌堆洗回；洗牌有横幅提示 + 合成音效 + 牌堆脉冲 | ✅ |
| 牌组里按类型分组（攻击/技能/能力），同名同升级合并 ×N；每行显示费用/描述/风味文本（`session.deck` 已带 `cost`/`type`/`desc`/`flavor`） | ✅ |
| 合成音效（WebAudio，镜像 pygame 的 8 个 cue；无音频设备时静音降级） | ✅ |
| 「肘击」专属演出：整屏震动 + 两段采样（man / what can I say），采样缺失时静音不报错 | ✅ |
| 结算账本（回合/出牌/伤害/承伤/精英/药水/金币，`session.stats`） | ✅ |
| 语音/手势输入 | ❌ 词表已预留（`input.js` 与 `intents.py` 同名），但没有传感器适配 |

美术与桌面版共用同一批 PNG（`assets/generated`），所以重跑 `tools/build_svg_assets.py` + `assets/render.mjs` 会同时改变四套视图的外观。

## 「墨渊」水墨重做（当前 Web 视图）

Web 视图在 2026-11 整体换成「墨夜 + 和纸 + 朱印」的地下城气质：深墨舞台（薄月/远山/雾/颗粒四层氛围）上，界面物件都是实物——手牌是和纸卡、敌人是挂轴、意图是符纸、回合按钮是朱印、结算是摊开的残卷。完整设计见 `docs/INK.md`。

- 样式拆成四个不打包的模块，由 `index.html` 直接 `<link>`：`styles/base.css`（变量/舞台/排版）、`styles/ink.css`（纸、木牌、朱印、符纸、墨条）、`styles/screens.css`（各屏构图）、`styles/motion.css`（四母题与降级）。旧的单文件 `styles.css` 已删除。
- 共享构件在 `views/chrome.js`：舞台氛围、跑团 HUD（层号木牌 + 下潜刻度 + 金币/遗物/牌组）、以及三种演出覆盖层。
- 演出全部由现有 DTO 推导，后端零改动：层数降临（`session.floor` 变化）、首领登场（`enemies[].def_id` 命中 `BOSS_POOL` 的前端镜像）、回合笔扫（`combat.turn` 变化）、洗牌墨旋（既有 `reshuffle` 事件）、出牌墨痕（点牌时的手写动画）。
- 「减少动效」同时关闭 CSS 演出与 canvas 特效；`prefers-reduced-motion` 亦然。
- 像素特效层改为透明合成（`fx/frame.js#compositeTransparent`），否则 480×270 的不透明底色会把整个墨夜舞台盖成黑板——这是从暖色主题迁移到深色主题时才会暴露的耦合。

## Web 战斗像素特效（canvas 层）

战斗舞台上方有一层 480×270 的低分辨率 canvas（`views/fx-layer.js`，`image-rendering: pixelated` 放大），用两缓冲帧（`color` 漫反射 + `light` 加光）和种子化粒子绘制。事件到特效的映射是纯函数 `fx/plan.js#effectsFor`，可单测、不依赖 DOM。

| 特效 | 触发事件 | 观感 |
|---|---|---|
| `hit-spark` | 敌人受到伤害 | 白核 + 透镜十字闪光、双层冲击环、8 道短射线、火星与余烬 |
| `crit-burst` | 单次伤害 ≥ 15 | 更大的白核、12 道长射线、三重冲击环，并在 0.14s 后二次爆裂 |
| `death-burst` | `enemy_died` | 碎片 + 烟 + 上飘的魂火柱（wisp）+ 冲击环 |
| `card-burst` | `card_played` | 按卡牌类型（攻击红/技能蓝/能力紫）取色的环 + 环绕火星 + 短射线 |
| `block-shield` | 玩家 `block_gain` | 双层旋转六边形护盾 + 边缘火星（六边形，避免看成受击） |
| `heal-aura` | `heal` | 脚底升起的亮色光点 + 柔环 + 三个上升十字光斑 |
| `poison-bubble` | `status`(poison) / `poison` | 带高光的气泡轮廓上浮 + 顶部破裂 + 绿色薄雾 |

「减少动效」开关现在同时作用于 canvas 层（`effectsFor(..., reduceMotion=true)` 返回空），不再只关 CSS 动画。视觉自检两条路：`node tools/fx_render.mjs --out var/fx/contact-sheet.png` 出 PNG 联系表；`http://127.0.0.1:8090/fx/preview.html` 在真浏览器里逐个播放。

## 人物动态化（character rig）

每个角色（主角 + 每个敌人）都由 `views/character-rig.js` 驱动，姿态数学在 `fx/pose.js`——纯函数、不碰 DOM，所以可以直接单测。

- **待机**：两条频率不同的正弦波叠加（呼吸 + 重心偏移），种子来自角色 id 的哈希，因此同一场战斗里每个敌人的呼吸相位、幅度、倾斜都不同，不会整齐划一地"一起呼吸"。
- **反应**：四种短促脉冲——受击（后仰 + 闪红 + 压扁）、出牌（先蓄力后前冲）、格挡（下沉展宽）、死亡（向右倒伏，刻意不选 -90°，否则尸体会压到相邻敌人）。
- **实现**：rAF 里直接写 `style.transform` / `style.filter`，**不走响应式**——每帧改响应式状态会让整个战斗视图每帧重渲染。「减少动效」开关或系统 `prefers-reduced-motion` 生效时整只角色完全静止。
- **自检**：`node tools/rig_render.mjs var/fx/rig-sheet.png` 输出五条姿态带（idle / hurt / attack / block / dead），不用开浏览器就能判断曲线对不对、倒伏会不会压到邻居。

`tools/web_flow_test.mjs` 的"每个敌人都有立绘"断言已改为数 `.rig-img`（`character-rig` 接管了原来的 `.portrait`）。

## 人物周围的浮动粒子（ambient）

每个角色脚下都持续升起一小列光尘，画在与战斗特效同一张 480×270 canvas 上（`fx/ambient.js` + `views/fx-layer.js`），所以**不增加额外的 canvas 或 rAF 循环**。

| 预置 | 用在谁身上 | 观感 |
|---|---|---|
| `hero` | 主角 | 暖金色、18 粒、带闪烁（twinkle） |
| `enemy` | 普通敌人 | 冷蓝灰、14 粒、更稀疏，不抢主角的视觉重心 |
| `poison` | 有「中毒」状态的敌人 | 黄绿色，自动覆盖 `enemy` |
| `dead` | 已死亡的敌人 | 灰色、粒子更大更慢，像尸体在冒烟 |

- 预置由 `pickPreset(enemy)` 从存活状态与状态列表推断，**没有新增契约字段**。
- 每具身体一个 field，按角色 id 哈希播种；身体离场时 field 被回收，三个敌人一场最多约 40 个粒子。
- 创建时**预填**一圈粒子，否则每场战斗开头会看到"光尘从脚底长出来"的两秒空窗。
- `p.dot` 只有 1 像素，所以 `size > 1` 的粒子改用 `p.circle` 画成实心圆片——否则在 480×270 放大到屏幕后几乎看不见。
- 「减少动效」时不画 ambient。
- 自检：`node tools/ambient_render.mjs var/fx/ambient-sheet.png` 输出四行预置 × 五个时间点，带角色剪影与地平线，便于判断密度与扩散范围。

## 视图演进：从三套 Python 视图到一套 Vue 前端

项目的前端实现换过一次，这是"框架可替换"最直接的证据。

| 阶段 | 实现 | 技术 | 状态 |
|---|---|---|---|
| 阶段一 | `legacy/textview`、`legacy/tkview`、`legacy/pygameview` | Python（MVP：Presenter 中转） | 保留，不再开发 |
| 阶段二 | `frontend/webview` | Vue 3（MVVM：reactive store + 组件） | **当前唯一前端** |

两次实现共用同一批下层，**没有改动**：

```
frontend/presenter/      把 DTO 变成 ViewModel（Web 端有自己的 store.js 承担同等角色）
frontend/transport/      HTTP / 进程内
shared/contract/         DTO 与命令
backend/                 Model（一行未改）
```

差异只在"怎么画"和"怎么把操作变成命令"：

| | 阶段一（MVP） | 阶段二（MVVM） |
|---|---|---|
| 状态持有 | Presenter 里持有 `state` | Vue `reactive` store |
| 渲染 | 每帧全量重绘（pygame）/ 手动刷新（tk） | 声明式模板 + 细粒度更新 |
| 交互 | 意图 → `intent_to_command` | 事件 → `api.js` 构造同一套命令 |
| 样式能力 | 手写圆角/阴影/渐变 | CSS：毛玻璃、多层阴影、过渡动画 |

验证方式：`tools/web_flow_test.mjs` 在 jsdom 里挂载真实 Vue 应用，打真 HTTP 打到真 Python 后端（本沙箱无法launch无头浏览器，这是替代方案）。

