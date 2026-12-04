# 课程演示脚本（约 4 分 30 秒）

目标：在不超过 5 分钟的带讲解视频中展示核心功能、具体类/接口，以及**固定 Python 后端、替换 Vue Web 与 CLI 前端**的过程。以下为录制计划，不代表视频、真人摄像头或浏览器画面已经完成验收。

## 录制前准备（不计入视频）

在仓库根目录准备 Python 3.12+、Node.js 24+；Web 日常运行不需要 npm 构建，npm 依赖用于测试。

```powershell
npm ci
npm test
git rev-parse HEAD
```

保存测试结果及基线提交。打开编辑器，预先定位下面的类和模块；检查 8090、8765 两个端口空闲，再启动服务：

```powershell
# 终端 A：保持运行，Web 和 CLI 均连接其中的 Python API
python -m frontend.web_gui --port 8090 --api-port 8765 --store memory
```

浏览器打开 `http://127.0.0.1:8090/`。若本机端口被占用，可同时修改启动参数、浏览器地址和后续 CLI 的 API 地址。不要关闭已经被其他程序使用的服务。

若准备展示真人手势，先在本机确认摄像头授权、照明、模型加载与遥控可用；未验证时以键盘完成主流程，固定手势输入的测试结果只能说明映射链路。录制不等待完整测试运行，不尝试打完一整局。

## 0:00–0:25　项目与目标（25 秒）

画面：Web 菜单、提灯行者立绘与三个玩法入口。

讲解要点：回合制卡牌游戏，后端 Python 负责领域规则，当前 Vue 3 主界面采用 MVVM；保留 Python MVP 的终端前端，用于可重复的脚本交互。接下来证明两种前端能够复用同一规则服务。

## 0:25–1:35　核心游玩与输入（70 秒）

画面与动作：

1. 选择经典模式，确认路线选项，进入战斗。
2. 用鼠标或键盘选一张卡、选择敌人、确认出牌；展示能量、伤害、敌人意图与战报变化。
3. 结束回合，展示抽弃牌和敌人行动；打开牌组/帮助后关闭，说明输入仍遵循选择与确认。
4. 真人手势已通过本机预检时，可用最后约 15 秒展示“掌心偏移选择、捏合确认、握拳休息”；否则展示键盘映射及手势入口，不声称已测得识别准确率。

键盘参考：`1`–`9` 选牌/选项，`T` 切换目标，`Enter` 确认，`E` 请求结束回合，`Esc` 取消/暂停，`B` 打开牌组。以当前屏幕提示为准。

讲解要点：界面持有选择、焦点与演出状态；是否可执行、扣费和伤害结算由后端命令处理。若出牌消耗时间超出计划，展示一次出牌和一次回合结束即可。

## 1:35–2:40　架构到类与接口（65 秒）

画面：编辑器依次切换以下文件，避免逐行朗读。

| 定位 | 讲解重点 |
|---|---|
| `backend/domain/combat.py`、`backend/service/session.py` | 战斗规则与会话命令编排分开，界面不参与领域结算 |
| `shared/contract/commands.py`、`dto.py` | 共享命令与 DTO 是替换边界 |
| `frontend/webview/store.js::createStore()`、`state/model.js` | Web ViewModel 持有响应式状态、派生展示与请求流程 |
| `frontend/webview/views/combat.js`、`api.js::createApi()` | 组件显示状态；HTTP 客户端负责协议与错误 |
| `frontend/presenter/run_presenter.py::RunPresenter`、`frontend/port.py::build_port()` | Python 前端经 Presenter 和端口使用同一服务，Web 自己承担对应状态层职责 |
| `backend/service/store.py::Store` | `save`、`load`、`sessions` 支持 memory/JSON/SQLite，实现替换的补充案例 |

讲解要点：Web 与 CLI 共享后端和契约，不共享 Python Presenter。输入、展示、传输和领域规则的边界，使前端替换不需要把 UI 逻辑写入后端。

## 2:40–3:50　替换前端，后端保持运行（70 秒）

画面：保留终端 A 的运行窗口，在终端 B 执行：

```powershell
python -m legacy.cli --api http://127.0.0.1:8765 --mode classic --seed 21 --input scripted --json
```

展示终端的状态输出及最终 JSON，再切回仍可操作的 Web 页面。脚本默认只进行一小段交互，不要求通关。说明：

- Web 满足图形交互游玩需求，CLI 满足脚本化输入与状态验证需求。
- 两者都请求同一个正在运行的 API 服务，后端规则、命令和 DTO 保持不变。
- CLI 启动时创建独立会话；这里没有跨前端接管 Web 当前存档。

然后展示录制前记录的基线提交，并检查演示期间是否改动后端或契约：

```powershell
# 把实际基线提交填入变量；不要照抄占位文字
$demoBaseline = '<录制前记录的提交 SHA>'
git diff --exit-code $demoBaseline -- backend shared
```

演示前工作树应已整理到基线提交。比较无输出且退出码为 0，才可以说明相对此基线没有源代码改动；不把这一结论延伸为整个开发历史后端从未修改。

## 3:50–4:30　证据、局限与收尾（40 秒）

画面：已保存的 `npm test` 成功结果，以及对应测试文件。

讲解只挑与本次演示直接相关的证据：

- Web 集成流程：真实 Vue 在 jsdom 中连接真实 Python API，覆盖界面操作和状态结果。
- `tests/contract/test_transport_equivalence.py`：HTTP 与进程内最多 90 步状态比较，结算时可提前停止，比较前排除会话 ID。
- `tests/backend/test_persistence.py`：三种存储的契约读写结果一致。

说明实际浏览器视觉与真人手势仍需独立验收；视频若展示了已验证的真人手势，就只描述本次设备上的现象，不外推准确率。最后展示两种前端复用后端的路径图，结束录制，保留约 30 秒余量供剪辑和口误。

## 可选补充（不加入上述主视频时长）

接口版本替换用 Python 客户端验证，勿用默认固定 `/api/v1` 的 Web 页面代替：

```powershell
# 独立终端启动另一套测试服务，避免占用主演示 API 端口
python -m backend.server --port 8766 --api v2 --store memory
# 在另一个终端连接：V2Adapter 将 v2 转为 Presenter 使用的形状
python -m legacy.cli --api http://127.0.0.1:8766 --backend-api v2 --input scripted
```

历史 pygame 机器人可用于制作辅助动图，但不能作为当前 Web 界面的实录：

```powershell
python tools/demo.py --headless --max-steps 30 --frames var/demo_frames
python tools/make_gif.py
```

最终 `demo.mp4` 需要真实画面与讲解；技术报告中的截图、测试数量和设备结果必须与实际交付版本一致。
