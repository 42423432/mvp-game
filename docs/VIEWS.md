# 四套视图，共用游戏契约

| View | 入口 | 依赖 | 用途 |
|---|---|---|---|
| `frontend/webview` | `python -m frontend.web_gui` | 浏览器 + 已内置的 Vue 3 全局构建 | **当前主前端**：同源代理到 Python 后端；水墨布局、独立主角立绘与 SVG→PNG 卡面/敌人 |
| `legacy/textview` | `python -m legacy.cli` | 无 | 终端可玩，可脚本化喂输入（测试主力） |
| `legacy/tkview` | `python -m legacy.gui` | tkinter（Python 自带） | 零依赖保底窗口 |
| `legacy/pygameview` | `python -m legacy.pygame_gui` | pygame-ce（可选，装到 `.pylibs/`） | 精美版：60fps、开始界面、拖拽出牌、飘字、震屏、悬停上浮 |

四者负责展示状态和转换玩家操作。Python 视图共用 `RunPresenter`，Web 由 reactive store 承担 ViewModel 职责；视图可根据 DTO 提示可用操作，能否执行命令由后端最终校验。

> Web 视图是 JS，无法 import Python 的 presenter，因此它自己实现了一层"ViewModel + 意图"。为守住"同一个 Presenter 语言"，它用两条测试把自己钉住：
> - `frontend/webview/input.js` 只产出 `frontend/input/intents.py` 里的那套意图名，视图不直接调 store 方法；
> - `frontend/webview/eventtext.js` 是 `presenter/base.py::render_event` 的浏览器孪生表，`tests/architecture/test_web_event_text.py` 断言两者对**每一个后端真的会发出的事件类型**逐一对齐（并锁定"两边都还不出文案"的那几种，防止单边偷偷改动）。


## 当前 Web 前端结构（2026-12-04）

界面保留水墨、和纸与朱印，应用布局重构为顶部工具栏、游戏工作区、独立手势侧栏与底部选择确认栏。主屏不再被摄像头浮层遮挡，手牌采用带序号的直列横向列表；窄屏保留角色生命/能量和卡牌说明，必要时滚动。战报收纳到可展开面板，地图、奖励与商店继续共用选项组件。

| 层 | 文件 | 职责 |
|---|---|---|
| 组合入口 | `app.js`、`app/create-game.js` | 创建、挂载、释放一套应用实例 |
| 应用外壳 | `app/shell.js`、`app/screen-outlet.js` | 分配主屏/侧栏空间、弹层隔离与渲染错误恢复 |
| 浏览器生命周期 | `app/runtime.js`、`app/frame-loop.js` | 监听器、桥接连接、摄像头、后台/减少动效时暂停动画 |
| 会话状态 | `store.js` | 会话请求、持久化与各状态模块的组合 |
| 状态子模块 | `state/model.js`、`initial.js`、`interaction.js`、`feedback.js`、`lifecycle.js` | DTO展示、初始值、选择确认、演出与定时器/异步代次 |
| 输入组合 | `controls.js` | 统一键盘、遥控与连续指针的入口 |
| 输入子模块 | `interaction/targets.js`、`focus.js`、`remote.js`、`pointer.js` | 候选目标缓存、焦点滚动、UID记忆与安全指针协议 |
| 战斗组件 | `views/combat/`、`components/game-card.js` | 玩家、敌阵、手牌与受控卡牌组件 |
| 传输 | `api.js` | 可注入HTTP客户端、超时取消及不确定结果分类 |
| 样式 | `styles/base.css`、`ink.css`、`hud.css`、`combat.css`、`choices.css`、`menu.css`、`overlays.css`、`effects.css`、`motion.css`、`input.css`、`layout.css` | 按材质、功能与布局分工；容器查询跟随实际主屏宽度 |

`createGame()`、`store.destroy()` 与 `controls.destroy()` 都可重复安全释放。返回菜单或销毁会取消在途请求并使旧回调失效；无法确定是否成功的命令只执行一次GET协调，不重放POST，协调失败时通过“重新同步”恢复。浏览器前进/后退缓存会暂停摄像头，恢复后重新准备手势。

遥控每帧读取候选快照，DOM和可操作状态变化后失效；焦点装饰与光标移动不导致整页重扫。输入缓存测试覆盖200个静止帧无新的全DOM查询和样式计算。`npm test` 统一验证状态、HTTP边界、应用生命周期、样式解析、键盘/手势与实际后端流程。页面像素布局与真人摄像头准确率仍需真实浏览器验收。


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
| 和纸手牌、悬停抬升、伤害飘字、回合笔扫、墨夜/薄月/远山/雾景深 | ✅ |
| 键盘全操作（1–9 选中、Enter 确认、E 请求结束回合、T 换目标、Tab/方向键导航、Esc 分层返回） | ✅ |
| 暂停覆盖层、继续上一局、设置（音量/静音/减少动效）、帮助（状态与机制） | ✅ |
| 逐张查看抽牌堆/废牌堆/消耗堆（`combat.pile_cards`，按费用与名称排序，不泄露抽牌顺序） | ✅ |
| 废牌堆机制：打出的牌与回合结束的手牌进废牌堆，抽牌堆空时废牌堆洗回；洗牌有横幅提示 + 合成音效 + 牌堆脉冲 | ✅ |
| 牌组里按类型分组（攻击/技能/能力），同名同升级合并 ×N；每行显示费用/描述/风味文本（`session.deck` 已带 `cost`/`type`/`desc`/`flavor`） | ✅ |
| 合成音效（WebAudio，镜像 pygame 的 8 个 cue；无音频设备时静音降级） | ✅ |
| 「肘击」专属演出：整屏震动 + 两段采样（man / what can I say），采样缺失时静音不报错 | ✅ |
| 特殊卡面特写：打出带 `art` 的牌（肘击 / 鸡你太美 / 胆子肥嘟嘟）时，卡面放大到战斗区中央，随对应语音结束虚化消失；减少动效时只淡出 | ✅ |
| 局外等级 + 养成：标题页显示 Lv/XP 进度、当前加成（生命/金币）与累计战绩，结算页显示本局 XP；档案存浏览器 localStorage，按 session id 幂等结算，创建对局时把等级交给后端结算加成 | ✅ |
| 结算账本（回合/出牌/伤害/承伤/精英/药水/金币，`session.stats`） | ✅ |
| 游戏内摄像头手势模式（默认遥控选择，可选数字选牌/光标），与键盘共用选择确认动作 | ✅ 顶部按钮开启，模型本地运行，真人命中率待验收，见 `docs/INPUT.md` |
| 语音输入 | 终端/旧桌面适配器与回放可用，当前 Web 未接入实时麦克风 |

卡面与敌人美术和桌面版共用 `assets/generated`；Web 主角使用独立的 `assets/characters/player_wanderer_v2.png`，其生成提示词、来源和校验值在同目录 manifest 中。重跑 SVG 资源管线不会覆盖这张立绘。
## 水墨前端与统一输入（2026-12-03）

从 GitHub `main` 提交 `21510a72c3a1cdaa3fe207da51b42106fd88da04` 迁入水墨表现层，并合入本地输入和进度功能：

- 迁入时拆分基础、材质、屏幕与动效样式；后续重构进一步按 HUD、战斗、选项、菜单、覆盖层等职责拆分，当前文件以本文“当前 Web 前端结构”和 `index.html` 为准，旧 `styles.css` 已移除。
- `views/chrome.js` 共享舞台/HUD与楼层、首领、回合、洗牌演出。`store.js` 根据 DTO/事件派生表现状态；命令仍通过同一 API 提交。
- `views/character-rig.js` 驱动人物姿态；`views/fx-layer.js` 将事件粒子与 ambient 光尘绘制到透明 canvas。锚点使用当前 `.hero-side` 与 `.foe[data-enemy-id]`，避免改版后仍查找旧类名。
- 本地局外等级、特色卡音效/特写、续玩、设置、选牌确认、精确目标与断流取消全部保留。新输入通过 `data-*` 属性绑定，不依赖卡牌或敌人的视觉类名。

验证入口为 `npm test`；`tests/web/web_flow_test.mjs` 覆盖真实 API、页面、特效锚点、减少动效清理、牌组与续玩，`tests/web/input_flow_test.mjs` 覆盖键盘/手势流程。真实浏览器截图检查与真人手势精度仍需实测。

## 视图演进：从三套 Python 视图到一套 Vue 前端

项目的前端实现换过一次，这是"框架可替换"最直接的证据。

| 阶段 | 实现 | 技术 | 状态 |
|---|---|---|---|
| 阶段一 | `legacy/textview`、`legacy/tkview`、`legacy/pygameview` | Python（MVP：Presenter 中转） | 保留，不再开发 |
| 阶段二 | `frontend/webview` | Vue 3（MVVM：reactive store + 组件） | **当前主前端** |

两种实现共用同一套后端规则与契约。切换既有前端时不需要编辑这些模块；整个项目演进期间仍有独立修复，例如 SQLite 连接释放，不能据此声称历史上后端完全没有改动：

```
frontend/presenter/      把 DTO 变成 ViewModel（Web 端有自己的 store.js 承担同等角色）
frontend/transport/      HTTP / 进程内
shared/contract/         DTO 与命令
backend/                 Model（同一运行基线下支持两种前端）
```

差异只在"怎么画"和"怎么把操作变成命令"：

| | 阶段一（MVP） | 阶段二（MVVM） |
|---|---|---|
| 状态持有 | Presenter 里持有 `state` | Vue `reactive` store |
| 渲染 | 每帧全量重绘（pygame）/ 手动刷新（tk） | 声明式模板 + 细粒度更新 |
| 交互 | 意图 → `intent_to_command` | 事件 → `api.js` 构造同一套命令 |
| 样式能力 | 手写圆角/阴影/渐变 | CSS：毛玻璃、多层阴影、过渡动画 |

验证方式：`tests/web/web_flow_test.mjs` 在 jsdom 里挂载真实 Vue 应用，通过 HTTP 连接真实 Python 后端。Web 与 CLI 可连接同一个后端服务，但 CLI 启动会创建自己的会话；不承诺跨前端接管同一个存档。可执行的替换演示见 `docs/DEMO.md`。

