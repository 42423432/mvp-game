# 三套 View，一套 Presenter

| View | 入口 | 依赖 | 用途 |
|---|---|---|---|
| `views/textview` | `python -m frontend.cli` | 无 | 终端可玩，可脚本化喂输入（测试主力） |
| `views/tkview` | `python -m frontend.gui` | tkinter（Python 自带） | 零依赖保底窗口 |
| `views/pygameview` | `python -m frontend.pygame_gui` | pygame-ce（可选，装到 `.pylibs/`） | 精美版：60fps、开始界面、拖拽出牌、飘字、震屏、悬停上浮 |

三者都只做两件事：**把 `ViewModel` 画出来**、**把玩家操作变成 `Intent`**。规则、命令、状态全在 Presenter 与后端，View 里没有一句判断"能不能出牌"。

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

## 加第四套 View 的最小成本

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
