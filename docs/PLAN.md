# 执行计划（重排版）

更新时间：本轮核查后重排。契约版本 API_VERSION=1。

## 一、已完成并已实测

| 阶段 | 内容 | 验收证据 |
|---|---|---|
| P1 契约层 | `shared/contract`：api_version / errors / commands / dto(validate_state) / codec | 契约即施工图，前端只依赖它 |
| P2 战斗内核 | `backend/domain`：能量-抽牌-格挡、力量/易伤/虚弱/中毒、意图循环、20 张卡、8 种敌人、5 遗物、篝火升级、奖励三选一 | `tools/smoke_headless.py` 可跑完整局 |
| P3 玩法模式 | `backend/domain/modes`：classic / daily / endless，仅配置 + 种子策略 | daily 同种子同局；endless 每 5 层 Boss 无限爬 |
| P4a 服务层 | `backend/service`：projector（唯一投影点）、GameSession、SessionRegistry、三种存储 memory/json/sqlite | 待补单测（P8） |
| P4b 接口与传输 | `backend/api`：v1 / v2（改名+rev+批量）/ v1-on-v2 兼容层；`backend/server.py`（stdlib http.server，每 session 串行） | 实测：v1 正常、v2 `deck_count`+`rev`+批量可用、v1-on-v2 返回 v1 形状、未知 session 404、版本不符 426 |

**平衡实测（START_HP=78，每格 20 局，0 崩溃）**

| 模式 | defensive | greedy | random | 判定 |
|---|---|---|---|---|
| classic | 70% | 50% | 30% | 综合 50%，落 35–55% 目标区间 ✓ |
| daily | 70% | 50% | 30% | 与 classic 同曲线 ✓ |
| endless | 平均层数 8.8 | 6.8 | 5.8 | 无终局，用圈数衡量而非胜率 ✓ |

| P5 前端骨架 | `frontend/transport`（HTTP / inproc / fake / v2 适配器）+ `frontend/presenter`（ViewModel + 事件中文渲染）+ `frontend/views/textview` + `frontend/cli.py` 组合根 | 实测：终端可玩；`test_transport_equivalence` 证明 HTTP 与 inproc 90 步状态快照逐字节相同 |

| P6 四路输入 | `frontend/input`：8 个语义意图 + 去抖队列 + 键盘/剧本/语音(中文语法)/手势(帧映射+稳定判定)；传感器端口预留 | 终端可玩；`fixtures` 与四路编码等价测试全绿 |
| P7 图形前端 | `frontend/views/tkview`：顶栏/敌人/手牌/日志/选项/HUD，程序化绘制 + 点击命中区 + 伤害飘字 | `tools/screenshot.py` 截图核对布局 |
| P8 守卫与文档 | 依赖方向守卫、战斗/状态机/持久化/版本兼容测试；README/ARCHITECTURE/DEMO/BALANCE/INPUT | `74 tests OK`、烟雾 20 局 0 崩溃 |

## 二、剩余阶段（按此顺序执行）

### P4b 接口与传输（下一步）
- `backend/api/v1.py`：health / create_session / get_state / apply_command（传输无关的 handler）
- `backend/api/schema_v2.py` + `v2.py`：v2 契约（`hp→health`、`max_hp→health_max`、批量命令、rev 版本号）
- `backend/api/compat_v1_on_v2.py`：用 v2 实现对外提供 v1 外观
- `backend/server.py`：`http.server` 传输，路由 `/api/v1/...`，`--port/--store/--mode/--api`
- 验收：起服务后用 urllib 走完 create → command → state；`--port 0` 自动选端口；未知 session 返回 404 + `SESSION_NOT_FOUND`

### P5 前端骨架（不依赖 tkinter 就能跑完一局）
- `frontend/transport`：`BackendPort` 协议 + `http_transport` / `inproc_transport` / `fake_transport` / `adapters/v2_adapter`
- `frontend/presenter`：把 ViewState 变成 ViewModel + 处理 intent 的薄层（不含规则、不含 tkinter）
- `frontend/views/textview`：终端一局可玩（与 GUI 共用同一 Presenter）
- 验收：`python -m frontend.cli --api inproc` 与 `--api http://127.0.0.1:PORT` 走同一剧本，状态快照逐字节一致

### P6 输入方式可替换
- `frontend/input`：8 个语义 intent + intents 队列（250ms 去抖、低置信度二次确认、Cancel 撤回）
- 适配器：keyboard+鼠标（完整）/ scripted（剧本回放）/ voice（中文关键词语法 + 转写源）/ gesture（关键点帧 → 手势映射 + fixtures 回放）
- 验收：同一剧本由 keyboard / scripted / voice / gesture 四路 intent 驱动，产生同一状态序列

### P7 tkinter 图形前端
- `frontend/views/tkview`：卡牌/敌人/意图/血条/日志/地图/结算 + `after(16)` 插值与 juice + 输入模式 HUD
- 验收：起后端 + `python -m frontend.gui`，键盘打一局；截图核对渲染

### P8 守卫、测试、文档、提交
- 单测：`tests/backend`（规则）、`tests/contract`（golden / 后端互换 / 传输等价 / 版本兼容）、`tests/presenter`（FakeView 回放）、`tests/input`（语法与映射）、`tests/architecture`（依赖方向守卫）
- 文档：README / ARCHITECTURE / DEMO / BALANCE / INPUT
- git：分批提交（契约+域 → 服务+存储 → 接口+传输 → 前端+输入 → 图形+文档）

## 三、红线（每阶段都要满足）
1. `frontend/` 永不 import `backend/`；`backend/` 永不 import `frontend/` 或 `tkinter`。
2. 跨边界数据只走 `shared/contract`；契约只做加法，破坏性变更必须有兼容层或适配器。
3. 零第三方依赖：只允许 stdlib（实测 tkinter / http.server / urllib / sqlite3 / unittest 均可用）。
4. 命令先算后写；非法命令不改状态并返回可读错误码。
5. 每阶段结束必须能跑：`python -m unittest discover -s tests` 与 `python tools/smoke_headless.py --runs 20 --mode all`。

## 四、明确不做
多角色、商店、美术资源、打包 exe、真实摄像头/麦克风采集（本机无设备，只做映射器 + 录制回放 + 可选传感器端口）。
