# 架构说明：MVP 分层与前后端契约

## 1. 角色映射

| MVP 角色 | 代码位置 | 职责 | 禁止 |
|---|---|---|---|
| Model | `backend/domain/` | 规则、数值、状态机，纯函数式 | 不做 I/O、不格式化文案、不 import 前端 |
| 用例/投影 | `backend/service/` | 会话、命令编排、把领域状态投影成 DTO、存储 | 不 import 前端、不含 UI 文案 |
| 前后端契约 | `shared/contract/` | DTO 形状、命令、错误码、版本、编解码 | 只放数据与常量 |
| Presenter | `frontend/presenter/` | 把 DTO 变成 ViewModel；把 Intent 变成命令；中文文案渲染 | 不含游戏规则、不 import tkinter、不 import backend |
| View | `frontend/views/` | 只画 ViewModel、只回传 Intent | 不判断规则、不访问传输层 |
| 输入适配器 | `frontend/input/` | 各种输入 → 8 个语义 Intent | 不 import views |
| 组合根 | `frontend/cli.py`、`frontend/gui.py`、`backend/server.py` | 唯一允许同时知道两侧的地方 | 不放业务逻辑 |

## 2. 依赖方向（测试强制）

```
frontend/views      →  frontend/presenter  →  frontend/input + shared/contract
frontend/transport  →  shared/contract
backend/*           →  shared/contract
```

红线由 `tests/architecture/test_import_direction.py` 检查：

1. `frontend/` 不得在模块层 import `backend`；只有组合根 `cli.py` 允许在函数内部 import（`build_port`）。
2. `backend/` 不得 import `frontend` 或 `tkinter`。
3. `shared/` 不得依赖任何一侧，也不得 import tkinter。
4. `frontend/views/` 不得调用 Presenter 的私有方法（`_resolve_card`、`intent_to_command` 等）。

## 3. 契约规则（跨边界红线）

1. **只做加法**：新增字段允许，客户端必须忽略未知字段；删改字段 = 主版本号 +1。
2. 每个响应都带 `api_version`；版本兼容判断在客户端入口（`RunPresenter.start`），不散落在传输层。
3. 跨边界数据只走 `shared/contract/codec.py`；`dto.validate_state()` 在客户端收到即校验。
4. 破坏性变更只有两条合法路径：
   - 后端提供 **兼容层**（`backend/api/compat_v1_on_v2.py`）；
   - 前端加一个 **薄适配器**（`frontend/transport/adapters/v2_adapter.py`）。
   两条路径都被 `tests/contract/test_api_version.py` 覆盖。
5. 命令先算后写：非法命令返回 `ILLEGAL_MOVE` 且不改状态（`tests/backend/test_combat.py` 验证）。

## 4. v2 到底改了什么（用来演示"接口换了前端照跑"）

| 项 | v1 | v2 |
|---|---|---|
| 会话字段 | `hp` / `max_hp` / `deck_size` | `health` / `health_max` / `deck_count` |
| 响应信封 | `{api_version, state}` | `{api_version: 2, rev, state}` |
| 命令 | 一次一条 | `{commands: [...]}` 批量 |

前端有两种应对方式，都不需要改 presenter/views：

- 连 `--backend-api v1-on-v2`（后端兼容层）：前端继续收到 v1 形状；
- 连 `--backend-api v2`（前端适配器）：`V2Adapter` 在传输层把 v2 形状翻回 v1。

## 5. 输入契约

输入侧是第三条可替换轴，见 `docs/INPUT.md`。核心是一条：**屏幕只发 Intent，Presenter 只认 Intent**。

```
键盘/鼠标 ─┐
剧本回放 ─┤
语音转写 ─┼→ IntentQueue(250ms 去抖 + 置信度) → RunPresenter.handle_intent → 命令 → BackendPort
手势帧  ─┘
```

## 6. 扩展点（各改几处）

| 想加什么 | 要改的地方 |
|---|---|
| 一张新卡 | `backend/domain/cards.py` 加定义（效果 + 升级 + 描述），自动进奖励池；测试会自动覆盖描述与效果 |
| 一个新敌人 | `backend/domain/enemies.py` 加定义与意图循环，按 tier 进对应池 |
| 一个新遗物 | `backend/domain/relics.py` 加定义，在 `combat.start_combat/end_turn` 里挂钩子 |
| 一种新玩法模式 | `backend/domain/modes/` 加一个 `ModeConfig` 并在 `__init__.py` 注册（约 20 行） |
| 一种新节点（已示范：商店） | `backend/domain/shop.py` 管货架与价格，`mapgen` 注册节点类型，`game_state` 加选择分支，`projector` 加一条 choices 分支 |
| 一种新卡牌效果 | `backend/domain/cards.py` 加一个 `OP_*` + `OP_HINTS`，在 `combat._apply_effects` 补分支 |
| 一种新药水 | `backend/domain/potions.py` 加一条定义（heal/block/status_self/damage 四种 op），自动进商店与掉落池 |
| 一个遭遇事件 | `backend/domain/story.py` 加一条数据（文本 + 选项 + 效果 op），不用改规则引擎；`game_state._apply_story_effects` 已有 lose_hp/lose_max_hp/gold/grant_card/grant_relic/upgrade_random 六种 op |
| 第 4 套 UI | `frontend/views/` 新目录，实现"画 ViewModel + 输入转 Intent"，组合根里换一行 |
| 一种新存储 | `backend/service/` 实现 `Store` 三方法，加进 `stores.py` |
| 一个新界面 | `frontend/presenter/` 加 section 函数 + `frontend/views/` 两个 View 各加一个绘制分支 |
| 一种新输入方式 | `frontend/input/` 实现 `InputPort`（capabilities + start + stop），映射到 8 个 Intent 之一 |
| 真实语音/摄像头 | 实现 `frontend/input/recognizers/stt_port.py` 或 `pose_port.py`，其余不动 |

## 7. 为什么没有 ORM / 框架

YAGNI：一局状态就是一个可 JSON 化的 dataclass 树，三个存储各自 30~50 行，比引入依赖更容易审计，也让"零安装"这条验收线成立。

## legacy/ 的定位（迁移前的 MVP 前端）

| 规则 | 说明 |
|---|---|
| 允许 | legacy/* 可以 import frontend.presenter / frontend.transport / frontend.port / shared.contract |
| 禁止 | legacy/* 不得 import backend（Model 只能通过契约访问） |
| 禁止 | frontend/* 不得 import legacy（新前端不能回流到旧实现） |

启动器：legacy/cli.py、legacy/gui.py、legacy/pygame_gui.py 与 frontend/web_gui.py 一样是组合根，
允许在函数内 import backend 装配依赖；共用的 port 工厂在 frontend/port.py。

这四条规则由 tests/architecture/test_import_direction.py 强制
（含 test_legacy_views_never_reach_the_backend 与 test_frontend_does_not_depend_on_legacy）。
