# 需求适配：这个框架怎么应对变化

> 课程要求：「在不改变代码框架的前提下，单独替换前端或者后端实现完全不同的需求。」
> 这份文档就是那条要求的答案：**每一种需求变化，只需要动一层，其余层不动**，而且每条都有对应测试。

## 1. 分层与可替换点

| 层 | 位置 | 它能被替换成什么 |
|---|---|---|
| 契约 | `shared/contract/` | 不变（唯一共享物：DTO、命令、错误码、codec、api_version） |
| Model | `backend/domain` → `service` → `api` → `server` | 换存储、换接口版本、换玩法规则 |
| ViewModel | `frontend/webview/store.js`（Vue reactive） | 换状态组织方式 |
| View | `frontend/webview/views/*.js` | 换界面实现（当前 Vue 组件；历史上是 Python 三套视图） |
| 命令通道 | `frontend/webview/api.js` + `frontend/transport/` | 换 HTTP / 进程内 |

## 2. 需求适配矩阵（改一层，其余不动）

| 需求变化 | 只改这里 | **没有**改的地方 | 证据（跑得出来的） |
|---|---|---|---|
| 换存储：内存 / JSON / SQLite | `backend/service/store_*.py` | presenter、视图、契约 | `tests/backend/test_persistence.py`：三实现同结果 |
| 换传输：HTTP / 进程内 | `frontend/transport/` | presenter、视图、Model | `tests/contract/test_transport_equivalence.py`：90 步状态快照逐字节相同 |
| 换接口版本：v1 → v2 | `backend/api/v2.py`（+ 兼容层/适配器） | 视图、presenter 的业务逻辑 | `tests/contract/test_api_version.py` |
| 换输入：键盘 / 剧本 / 语音 / 手势 | `frontend/input/*.py` + `input.js` | presenter、Model | `tests/contract/test_input_equivalence.py` |
| 换玩法模式：classic / daily / endless | `backend/domain/modes.py` | 视图、presenter、契约 | `tests/backend/test_state_machine.py` |
| 换美术风格 | `assets/svg/` + `tools/build_svg_assets.py` | Model、presenter、契约 | `tests/architecture/test_assets.py` |
| **换整个前端：MVP → MVVM** | 新增 `frontend/webview/`，旧视图移入 `legacy/` | **`backend/` 与 `shared/` 一行未改** | `tools/web_flow_test.mjs`（真后端跑通）+ `git diff` 证明 backend 零改动 |
| 加内容：卡牌 / 敌人 / 事件 / 药水 | `backend/domain/*.py` | 前端（DTO 自动带出，无需改视图） | 188 个测试 + `tools/smoke_headless.py` |
| 加一种卡牌效果 | `cards.py` 的 `OP_*` + `combat._apply_effects` | 视图（卡面文案由 `describe()` 生成） | `tests/backend/test_new_mechanics.py` |

一句话概括：**需求落在哪一层，就只改那一层**；跨层只经过 `shared/contract`。

## 3. 新需求进来时的决策顺序

1. **是规则/数值变化吗？** → 改 `backend/domain`，前端不动（DTO 会带出来）。
2. **是数据来源变化吗？**（存储、接口、传输）→ 改 `backend/service` 或 `backend/api` 或 `frontend/transport`，用等价性测试守住。
3. **是操作方式变化吗？**（键盘/语音/手势）→ 改 `frontend/input`，映射到既有 8 个意图，presenter 不动。
4. **是界面变化吗？** → 只改 View（`frontend/webview/views`），ViewModel 只加派生字段。
5. **要动契约吗？** → 这是最贵的一步：必须同时改 命令定义 / 投影 / 校验 / 测试 四处，并考虑 v2 兼容层。

## 4. 架构约束是怎么被强制住的

不是靠自觉，是靠测试（`tests/architecture/`）：

| 规则 | 测试 |
|---|---|
| `frontend/*` 不得 import `backend`（组合根除外，且只能函数内） | `test_import_direction.py::test_frontend_never_reaches_into_backend` |
| `backend/*` 不得 import `frontend` / `tkinter` | `test_backend_never_imports_frontend_or_tkinter` |
| `shared/contract` 不依赖任何东西 | `test_shared_contract_depends_on_nothing` |
| `legacy/*` 可用 frontend，不得用 backend | `test_legacy_views_never_reach_the_backend` |
| 新前端不得回流到 `legacy` | `test_frontend_does_not_depend_on_legacy` |
| 新加的顶层包不得成为"桥" | `test_new_top_level_packages_do_not_bridge_the_two_sides` |
| 视图不得调用 presenter 内部方法 | `test_views_do_not_call_presenter_internals` |

## 5. 已知的取舍（答辩时可能被问）

| 问题 | 现状 | 理由 |
|---|---|---|
| 为什么前端不是 Python？ | 课程允许「前端用 Vue.js 等 MVVM 友好框架，后端必须 Python」，本项目走的是这条 | Python 桌面栈的画面上限明显低于浏览器（无 shader/无真模糊/字体渲染弱），而作业也看重呈现效果 |
| MVP 与 MVVM 为什么都出现过？ | 先 MVP 跑通玩法 → 整体迁 MVVM，旧代码留在 `legacy/` | 迁移过程本身就是"需求适配"的证据；但**当前架构只有一个**：MVVM |
| 契约里为什么有 `api_version`？ | v1/v2 并存 + 兼容层 | 演示"换接口版本不动前端" |
| 前端有没有偷偷实现规则？ | 没有：`webview` 只做展示派生（血条比例、排序），所有状态变更走契约命令 | `test_import_direction.py` + 代码审查 |
