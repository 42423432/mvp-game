# Card Depths · 前后端分离的 MVP 卡牌 Roguelike

一个用 **MVP（Model-View-Presenter）** 架构写的回合制卡牌 Roguelike。它要证明的事情只有一个：

> **后端换实现、换模式、换接口版本，前端一行不改照样跑；输入换成语音或手势，Presenter 一行不改照样跑。**

逻辑层与两个 View **默认零第三方依赖**（纯 Python 3.12 标准库 + tkinter）；另有一个可选的 **pygame-ce 精美视图**，装了才有，没装则自动回退到 tkinter。目前 132 个自动化测试全绿，一局可从第 1 层打到 Boss 并结算。

**三套 UI，同一套 Presenter 与后端**：终端（textview）· tkinter（tkview）· pygame（pygameview）。

## 快速开始

```powershell
# 1) 直接开窗口玩（单机模式，进程内直连后端）
python -m frontend.gui

# 2) 前后端分成两个进程（真正的前后端分离）
python -m backend.server --port 8765 --store json
python -m frontend.gui --api http://127.0.0.1:8765

# 3) 终端版（和窗口版共用同一个 Presenter）
python -m frontend.cli --api inproc --mode classic --seed 21

# 4) 语音模式（把转写稿当说话，低置信度会二次确认）
python -m frontend.cli --input voice --transcript fixtures/voice/demo.txt

# 5) 手势模式（回放录制的手势片段，走真实的手势映射与稳定判定）
python -m frontend.gui --input gesture

# 6) 精美版（pygame，可选）：先装依赖，再开窗口
python tools/install_pylib.py pygame-ce
python -m frontend.pygame_gui

# 7) 测试与平衡
python -m unittest discover -s tests -t .
python tools/smoke_headless.py --runs 20 --mode all
```

> 依赖装到工作区内的 `.pylibs/`（不入库）。沙箱里 pip 的临时目录操作会被拒，所以 `tools/install_pylib.py` 用"下载 wheel + 解压"的方式安装。

本机自带的 Python 是：`C:\Users\lhm27\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`（如果 `python` 不在 PATH 就用它）。

## 界面

**pygame 版（1280×760，60fps，拖拽出牌 + 伤害飘字 + 震屏）**

![pygame 战斗界面](docs/images/pygame-combat.png)

**tkinter 版（零依赖保底 UI）**

![战斗界面](docs/images/combat.png)

**路线选择**

![路线选择](docs/images/map.png)

两套窗口共用同一个 Presenter、同一个后端契约；换的只是 `frontend/views/` 下的一个目录（见 `docs/VIEWS.md`）。

## 操作

| 场景 | 键位 |
|---|---|
| 出牌 | `1`-`9`（手牌序号）或鼠标点卡牌 |
| 换目标 | `t`（或点敌人面板） |
| 结束回合 | `e` |
| 使用药水 | 点左侧药水槽；终端按 `p1`-`p3` |
| 选择节点/奖励 | `1`-`9` 或鼠标点选项 |
| 确认/取消识别结果 | `y` / `c` |
| 退出 | `q` |

## 架构一览

```
shared/contract/    前后端唯一共享物：DTO、命令、错误码、版本、编解码
backend/            Model 侧：domain(规则) → service(用例/投影/存储) → api(v1/v2/兼容层) → server(HTTP)
frontend/           View+Presenter 侧：transport(端口) → presenter → views(tkview/textview)，input(四路适配器)
tools/              smoke_headless(平衡机器人)、screenshot(截图核对)
```

依赖方向是单向的，并且由 `tests/architecture/test_import_direction.py` 强制：

```
views → presenter → (shared/contract + input.intents)
                        ↑
transport ──────────────┘        backend  →  shared/contract      （永不反向）
```

## 可替换的四个轴

| 轴 | 数量 | 怎么证明 |
|---|---|---|
| 存储 | memory / json / sqlite | `tests/backend/test_persistence.py` 三实现同结果 |
| 传输 | HTTP / inproc | `tests/contract/test_transport_equivalence.py` 90 步状态快照逐字节相同 |
| 接口版本 | v1 / v2(+兼容层/适配器) | `tests/contract/test_api_version.py` |
| 输入 | 键盘 / 剧本 / 语音 / 手势 | `tests/contract/test_input_equivalence.py` |
| 玩法模式 | classic / daily / endless | `tests/backend/test_state_machine.py` |
| 界面实现 | 终端 / tkinter / pygame | `docs/VIEWS.md`、`tests/architecture/test_pygame_view_contract.py` |

## 内容规模

30 张卡（含 10 张第二梯队）· 10 个遗物 · 8 种普通敌人 + 2 精英 + 2 Boss · 5 层地图（战斗/精英/篝火/宝藏/商店/遭遇/Boss）· 第 4 层起 3 敌人战 · 奖励三选一 · 精英战后**遗物三选一** · 篝火休息或升级 · **商店**（买卡/买遗物/删牌）· **4 个遭遇事件**（祭坛/商队遗骸/苦修者/毒沼，各有代价与回报）· **药水槽 3 格**（治疗/力量/火焰/铁壁，战斗中用、商店可买、战斗 25% 掉落）。

![商店](docs/images/pygame-shop.png)


## 美术资源（SVG 管线）

界面不是"代码画方块"，而是**矢量美术 + 栅格化**：

| 层 | 位置 | 说明 |
|---|---|---|
| 源文件 | `assets/svg/*.svg` | 卡面底图（3 类渐变）、稀有度边框（3 档＋金框四角）、费用宝石、12 个图标、11 个敌人形象、面板。手写 SVG：渐变、径向高光、投影、描边、纹理 |
| 生成器 | `python tools/build_svg_assets.py` | 参数化模板批量产出 SVG（配色/尺寸集中一处，改一处即重生全部美术） |
| 栅格化 | `node assets/render.mjs 2` | 用 `@resvg/resvg-js` 按 2 倍分辨率渲染成 PNG（抗锯齿、透明通道） |
| 运行时 | `frontend/views/pygameview/assets.py` | 首次使用时加载并缓存缩放后的 PNG；**缺图自动回退**到矢量绘制，没跑资源管线也能玩 |

卡片文字（名称、描述、费用、序号）不进图片，由 pygame 实时绘制，换语言/换字号不用重出美术。

### 首次拿到代码后

```powershell
python tools/build_svg_assets.py     # 改美术时才跑（生成 assets/svg）
cd assets && npm install             # 只装一次（resvg-js）
node render.mjs 2                    # SVG -> assets/generated/*.png
```

`assets/generated/` 里已带渲染好的 PNG，克隆下来直接能跑；`node_modules` 与 npm 缓存已 gitignore。

## 文档

- `docs/ARCHITECTURE.md` —— MVP 分层契约、依赖规则、扩展点（加一张卡/一个屏幕要改哪几处）
- `docs/INPUT.md` —— 意图词表、键盘/语音/手势三套映射、如何接真实麦克风与摄像头
- `docs/DEMO.md` —— 6 分钟演示脚本（换存储、换模式、换接口、换输入，前端不动）
- `docs/BALANCE.md` —— 平衡实测数据与调参记录
- `docs/PLAN.md` —— 分阶段计划与完成情况

## 当前状态

| 阶段 | 状态 |
|---|---|
| 契约层 / 战斗内核 / 三种玩法模式 | ✅ |
| 接口 v1+v2+兼容层 / HTTP 传输 / 三种存储 | ✅ |
| 前端 transport / presenter / 终端前端 | ✅ |
| 四路输入（键盘/剧本/语音/手势） | ✅ |
| tkinter 图形前端 | ✅ |
| 测试与文档 | ✅ 74 tests, 0 crashes |
