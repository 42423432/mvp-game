# 架构说明：Python Model、Vue MVVM 与可替换的 MVP 前端

当前主界面是 Vue 3 Web 前端，后端使用 Python。迁移前的 Python MVP 视图保留在 `legacy/`，用于终端脚本、兼容性验证和前端替换演示。两条界面路径共享游戏规则与 JSON 契约；Web 使用自己的响应式状态层，并不调用 Python Presenter。

## 1. 模块与职责

| 层 | 代码位置 | 职责与边界 |
|---|---|---|
| Model：领域 | `backend/domain/` | 战斗、卡牌、敌人、地图与玩法模式；不依赖前端或 GUI |
| Model：用例与投影 | `backend/service/` | 会话、命令编排、领域状态投影、存储；不依赖前端 |
| Model：接口 | `backend/api/`、`backend/server.py` | v1/v2/兼容接口、HTTP 路由与服务装配 |
| 共享契约 | `shared/contract/` | DTO、命令、错误码、版本与 Python 编解码；不依赖前后端 |
| Web ViewModel | `frontend/webview/store.js`、`state/` | 持有 DTO、派生展示状态、选择与确认、异步请求及反馈 |
| Web View | `frontend/webview/views/`、`components/` | Vue 组件显示状态、接收操作；战斗结算由后端命令决定 |
| Web 应用装配 | `frontend/webview/app/` | 外壳、屏幕切换、资源释放、浏览器与动画生命周期 |
| Web 输入 | `controls.js`、`interaction/`、`camera_gesture.js`、`input.js`（均位于 `frontend/webview/`） | 键盘、手势遥控、连续指针转为焦点、选择和语义意图 |
| Web 传输 | `frontend/webview/api.js` | HTTP JSON、超时取消、错误与命令结果不确定性分类 |
| Python Presenter | `frontend/presenter/` | 为 legacy 视图把 DTO 转为 ViewModel、Intent 转为命令 |
| Python 输入与传输 | `frontend/input/`、`frontend/transport/` | 输入适配、HTTP/进程内通道及 v2 薄适配器 |
| legacy View | `legacy/textview/`、`legacy/tkview/`、`legacy/pygameview/` | 终端、tkinter、pygame 三套历史界面 |
| Python 组合根 | `frontend/web_gui.py`、`frontend/port.py`、`legacy/cli.py`、`legacy/gui.py`、`legacy/pygame_gui.py` | 装配具体实现，不承载战斗规则 |

Web 的详细组件、状态与样式拆分见 [VIEWS.md](VIEWS.md)。

## 2. 两条调用路径

```text
Web：
Vue View → input/controls → store/state → api.js
                                          │ HTTP JSON（默认 /api/v1）
                               backend/api → service → domain

Python MVP：
legacy View → RunPresenter → BackendPort → HTTP / inproc
                                               │
                                    backend/api → service → domain
```

`frontend/web_gui.py` 同时启动静态服务器和 Python API，并同源代理 `/api/*`，因此日常运行不需要额外前端构建或 CORS 配置。legacy 启动器通过 `frontend/port.py::build_port()` 选择 HTTP 或进程内实现。双方通过同一套命令与状态字段协作，不共享 UI 对象。

## 3. 依赖约束与验证范围

`tests/architecture/test_import_direction.py` 扫描 Python 源码，检查：

1. `frontend/` 不依赖 `backend`；装配文件 `web_gui.py`、`port.py` 等白名单只允许在函数内部导入后端。
2. `backend/` 不依赖 `frontend` 或 `tkinter`。
3. `shared/` 不依赖前端、后端或 `tkinter`。
4. `legacy/` 可以使用 `frontend.presenter`、`frontend.transport`、`frontend.port` 与契约，但不直接导入后端，也不调用 Presenter 的内部方法。
5. `frontend/` 不回流依赖 `legacy/`；新增顶层 Python 包不能成为前后端桥梁。

这个检查器不分析 JavaScript，不能单独证明 Web 分层。Web 另外通过 `tests/web/store_test.mjs`、`tests/web/api_test.mjs`、应用生命周期测试和真实 Python API 的 Web 流程测试验证；代码审查仍需确认组件没有复制领域结算规则。jsdom 流程不覆盖真实浏览器像素布局、WASM 推理或真人摄像头准确率。

## 4. 契约与请求边界

1. 非破坏性扩展优先增加字段；移除或改变字段语义需要考虑主版本与兼容策略。契约定义在 `shared/contract/`，后端投影在 `backend/service/projector.py`。
2. Python 客户端在 `RunPresenter.start()` 检查版本，并使用 DTO 校验。Web 用 JavaScript JSON 客户端消费同一套 v1 字段，不直接调用 Python codec 或校验函数。
3. 领域命令合法性由后端判断，非法动作返回契约错误；视图可利用 DTO 的 `playable`、`enabled` 等字段显示可操作状态。
4. Web 请求可取消，返回菜单或销毁应用会使旧响应失效。命令 POST 结果不确定时只用一次 GET 重新获取状态，不自动重放 POST；协调失败后暂停命令，等待用户重新同步。

### v2 演示的适用范围

| 项 | v1 | v2 |
|---|---|---|
| 会话字段 | `hp` / `max_hp` / `deck_size` | `health` / `health_max` / `deck_count` |
| 响应信封 | `{api_version, state}` | `{api_version: 2, rev, state}` |
| 命令 | 单条命令 | `{commands: [...]}` 批量命令 |

Python 启动器支持两种方式，均由 `tests/contract/test_api_version.py` 验证：

- `--backend-api v1-on-v2`：使用后端兼容层，路径为 `/api/v2`，响应为 v1 形状。
- `--backend-api v2`：使用 `frontend/transport/adapters/v2_adapter.py` 把 v2 转回 Presenter 使用的 v1 形状。

当前 Web 的默认 `api.js` 使用 `/api/v1`，没有装配上述 Python 适配器。Web 启动器虽然提供 `--backend-api` 参数，也不能据此宣称默认 Web 页面可直接切换到 v2；版本替换演示使用 legacy 客户端。

## 5. 输入与生命周期

`frontend/input/intents.py` 与 `frontend/webview/input.js` 定义对应的语义意图，包括选牌、选目标、结束回合、药水、选项、确认、取消、导航与暂停。窗口开合、焦点与候选项是前端交互状态，提交后端的仍是契约命令。

Web 手势默认采用遥控选择：掌心偏移换区域/目标，捏合确认，握拳休息；数字选牌和连续光标为可选模式。摄像头采集与 MediaPipe 推理在浏览器本地运行，运行资源位于 `assets/hand/`。规则模型不接收视频帧。自动定位、捏合去抖、失踪取消与方向锁定由输入层处理，真人设备体验需另行验收。

`app/runtime.js` 统一管理事件、桥接连接与摄像头；`app/frame-loop.js` 在页面隐藏或减少动效时暂停相应动画。状态请求、定时器、焦点候选缓存与资源释放分属独立模块，重复销毁受到测试覆盖。

## 6. 常见扩展点

| 想加什么 | 主要修改位置与影响 |
|---|---|
| 一张卡牌 | `backend/domain/cards.py` 加定义；复用既有效果与 DTO 时不需改界面 |
| 一个敌人或遗物 | `backend/domain/enemies.py` / `relics.py`；新增机制时补领域处理与测试，美术另行增加 |
| 一种玩法模式 | `backend/domain/modes/` 增加 `ModeConfig` 模块并在 `__init__.py` 注册 |
| 一种卡牌效果 | `cards.py` 增加效果定义与说明，`combat._apply_effects` 增加处理，补规则测试 |
| 一种药水或遭遇事件 | `backend/domain/potions.py` / `story.py`；既有 op 可数据化扩展，新语义需补领域处理 |
| 一个 Web 屏幕 | `frontend/webview/views/` 增加组件，在 `app/screen-outlet.js` 登记；必要时增加展示派生字段 |
| 一种新 UI | 通过 HTTP 契约消费 DTO、发送命令；已有 Python Presenter 也可供新的 Python View 复用 |
| 一种新存储 | 实现 `backend/service/store.py::Store` 的 `save`、`load`、`sessions`，在 `stores.py` 注册 |
| 一种新输入 | Web 在输入控制层映射到既有选择/确认与意图；Python 实现输入端口后连接 Presenter |

扩展复用既有字段时通常只修改对应层；需要新增业务语义或契约时，应明确同步的模块，而不是承诺所有需求都能只改一个文件。

## 7. 替换演示的边界

最直接的课程演示是：固定同一版本的 Python API 服务，在 Vue 图形交互与 CLI 脚本交互之间切换。演示过程中不修改 `backend/` 或 `shared/`，展示相同规则服务如何支持两种使用方式，步骤见 [DEMO.md](DEMO.md)。

这不等同于宣称整个开发历史没有修改后端。存储连接关闭等独立修复仍可能存在；应以演示前固定的提交为基线。Web 与 CLI 默认分别创建会话，也不代表可以无缝接管同一局存档。
