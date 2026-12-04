# 需求适配：替换边界与验证证据

课程要求至少完成一种前端或后端替换，同时保持核心架构及其他模块实现不变。本项目的主要演示选择是：**固定 Python 后端与契约，切换 Vue 图形游玩和 CLI 脚本交互**。存储、传输和接口适配作为补充案例；它们各有边界，不能据此承诺所有需求都只改一层。

## 1. 分层与可替换点

| 层 | 位置 | 可替换点 |
|---|---|---|
| 契约 | `shared/contract/` | DTO、命令、错误码与版本；作为替换时的共同边界 |
| Model | `backend/domain/`、`service/`、`api/` | 玩法配置、存储、接口版本与处理实现 |
| Web ViewModel | `frontend/webview/store.js`、`state/` | 响应式会话状态、展示派生、选择确认与请求生命周期 |
| Web View | `frontend/webview/views/`、`components/` | 布局、组件与视觉表现 |
| Python MVP | `frontend/presenter/`、`legacy/` | Python Presenter 与终端/tkinter/pygame 视图 |
| 传输 | Web `api.js`；Python `frontend/transport/` | Web 使用 HTTP；Python 支持 HTTP/进程内与 v2 适配器 |

## 2. 主要验收案例：图形前端与脚本前端

两个使用需求分别是浏览器中的图形游玩，以及可重复输入的终端脚本验证。运行时固定同一套 Python 服务，只替换前端入口：

```powershell
# 终端 A：同时启动 Web 页面和 Python API；演示前确认端口空闲
python -m frontend.web_gui --port 8090 --api-port 8765 --store memory

# 浏览器访问 http://127.0.0.1:8090/，进行路线选择和战斗

# 终端 B：连接终端 A 已运行的同一 API 服务
python -m legacy.cli --api http://127.0.0.1:8765 --mode classic --seed 21 --input scripted --json
```

展示两种界面的输入、输出和装配路径，并说明它们都提交契约命令、由后端判定结果。**CLI 在启动时会创建自己的会话**；这里展示共用服务与规则，不演示跨界面接管同一局。脚本默认只走一小段流程，不保证获胜或完成整局。

录制前记录 `git rev-parse HEAD` 作为基线，运行过程中不编辑 `backend/` 和 `shared/`。可用 `git diff --exit-code <基线提交> -- backend shared` 检查相对该基线是否发生改动。这个结论仅适用于所记录的演示范围；此前的功能开发、SQLite 连接修复等不能被描述为“后端一行未改”。

## 3. 适配矩阵

| 需求变化 | 主要修改/选择位置 | 保持的边界 | 证据与适用范围 |
|---|---|---|---|
| 前端实现：Vue Web / CLI | `frontend/webview/` 与 `legacy/cli.py`，各自装配现有接口 | 同一 Python API、领域规则与 v1 命令/DTO | 上述现场切换；`tests/web/web_flow_test.mjs`、`tests/web/input_flow_test.mjs` 验证 Web 真实 API 流程 |
| 存储：memory / JSON / SQLite | `backend/service/store_*.py`、`stores.py` | 会话服务所依赖的 `Store` 接口及前端协议 | `tests/backend/test_persistence.py` 比较三种存储的读写结果 |
| Python 传输：HTTP / inproc | `frontend/transport/`、`frontend/port.py` | Presenter、领域规则及 DTO | `tests/contract/test_transport_equivalence.py`：最多 90 步；结束时提前停止，剔除不同的 session_id 后比较规范化快照 |
| 接口版本：v1 / v2 | `backend/api/`、兼容层、Python `V2Adapter` | Python Presenter/视图消费的 v1 数据形状 | `tests/contract/test_api_version.py`；当前 Web 默认 `/api/v1`，未装配 Python v2 适配器 |
| 输入：键盘 / 剧本 / 转写 / 手势回放 | Python `frontend/input/` | 语义 Intent 与 Presenter | `tests/contract/test_input_equivalence.py` 验证固定回放等价性，不代表真实识别准确率 |
| Web 输入：键盘 / 手势遥控 / 数字 / 光标 | `controls.js`、`interaction/`、手势模块 | 选择确认入口与后端命令 | JavaScript 输入单测及 `tests/web/input_flow_test.mjs`；真实设备仍需验收 |
| 模式：classic / daily / endless | `backend/domain/modes/` 与模式参数 | 现有前端流程及契约 | `tests/backend/test_state_machine.py`；更复杂的新模式可能需要新增界面或 DTO |
| 美术资产 | `assets/svg/`、`generated/`、`characters/` 与前端资源引用 | 战斗规则、命令与 DTO | `tests/architecture/test_assets.py`、`tests/web/portrait_test.mjs`；生成图与 SVG 管线分别维护 |
| 复用既有效果的卡牌/敌人/事件/药水 | `backend/domain/` 中的定义 | 既有 DTO 与通用展示 | 相应规则测试；新增效果语义还需修改处理分支 |
| 新卡牌效果 | `cards.py`、`combat._apply_effects` 与说明 | 可复用的卡牌 DTO | `tests/backend/test_new_mechanics.py`；若改变展示语义则需同步前端 |

## 4. 新需求的判断顺序

1. 规则或数值变化先看 `backend/domain/`，复用 DTO 能表达的部分，并同步文案与测试。
2. 数据存储或传输变化先实现对应端口，使用读写或快照等价性测试守住边界。
3. 操作方式变化先映射既有语义意图；焦点、候选项和确认属于前端，战斗效果仍由命令结算。
4. 视觉和布局变化改 View；展示派生放到 ViewModel，避免在组件内复制领域规则。
5. 既有契约无法表达新语义时，同步命令、投影、DTO 校验与测试，并明确版本兼容策略。

## 5. 架构约束与限制

`tests/architecture/test_import_direction.py` 检查 Python 的导入方向，包括前后端解耦、共享层独立、legacy 不直接访问后端、新前端不依赖 legacy，以及视图不调用 Presenter 内部方法。它扫描的是 Python 源码，不能替代对 JavaScript 分层的审查。

Web 用 store、API、生命周期和输入单测约束模块行为；两套集成流程在 jsdom 中挂载真实 Vue，并连接真实 Python 服务。它们能证明操作与状态链路，不能证明真实浏览器布局、摄像头推理质量或帧率。实际报告应区分自动化结果、现场展示和待验证项目。

当前主界面采用课程允许的 Vue MVVM，后端为 Python；legacy MVP 则保留可替换的 Python 视图。两者共享接口和规则，并非共同调用同一个 Python Presenter。课程演示的取舍与具体时间安排见 [DEMO.md](DEMO.md)。
