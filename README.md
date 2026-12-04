# Card Depths · 前后端分离的 MVP 卡牌 Roguelike

回合制卡牌 Roguelike。**一体的 MVVM**：Python 后端是 Model，frontend/webview（Vue 3）是 ViewModel + View。

> **Python 后端通过 DTO 与命令契约支持 Vue Web 和三套 Python 视图。存储、传输和输入由适配器隔离，可在既有接口内替换。** 当前 Web 使用 v1；v2 的兼容与适配能力由 Python 客户端测试验证。
>
> 演进路径：先用 **MVP**（Python 三套视图）跑通全部玩法，再整体迁到 **MVVM**（Vue 3）。旧实现完整保留在 legacy/，见 legacy/README.md。

逻辑层与两个 View 默认**零第三方依赖**（Python 3.12 标准库 + tkinter）；另有可选的 **pygame-ce 精美视图**，装了才有，没装自动回退 tkinter，以及一套 **Vue 3 的 Web 视图**（浏览器里跑，前后端同源）。核心逻辑、输入、资源与 Web 操作流程均有自动化测试，一局可从第 1 层打到 Boss 并结算。

![自动演示](docs/images/demo.gif)

*机器人自动打完一段（战斗 → 路线选择 → 精英 → 三敌战）。跑 `python tools/demo.py` 可亲自看，任意键接管。*

![pygame 战斗界面](docs/images/pygame-combat.png)

## 5 分钟上手

```powershell
# 运行依赖：Python 3.12+；Web 另需现代浏览器，无需 Node 构建
python -m frontend.web_gui                 # 主前端：起服务后浏览器打开它打印的地址（Vue 3 + 同源代理）

# 旧视图（已移入 legacy/，仅作迁移证据保留；参数与当年一致）
python -m legacy.cli --api inproc --mode classic   # 终端版，同一套 Presenter
python -m legacy.gui                               # tkinter 版
python tools/install_pylib.py pygame-ce            # 可选：装 pygame 到工作区 .pylibs/
python -m legacy.pygame_gui                        # 精美版

# 真正的前后端分离（两个进程）
python -m backend.server --port 8765 --store json
python -m legacy.gui --api http://127.0.0.1:8765
```


需要 **Python 3.12+**，且 `python` 在 PATH 上。推荐用虚拟环境：

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1      # Windows；macOS/Linux 用 source .venv/bin/activate
python -m pip install pygame-ce  # 只有想跑精美视图时才需要
```

核心逻辑与 tk/终端视图**不需要任何第三方包**，克隆下来即可运行。

Web 开发与测试使用 **Node.js 24+**。在仓库根目录安装已锁定的测试依赖，然后运行统一入口：

```powershell
npm ci
npm test                  # Python + JavaScript 单测 + 两套真实后端 Web 流程
npm run test:unit         # JavaScript 状态、生命周期、输入与特效单测
npm run test:python       # 仅 Python 测试
npm run test:integration  # 两套 Web 流程，各自使用临时端口和内存存储
```

测试默认使用 PATH 中的 `python`；需要指定解释器时设置 `CARDDEPTHS_PYTHON`。
集成测试自动启动服务、等待就绪并清理进程，不需要预先运行游戏，也不占用8090/8765等固定端口。
单独执行 `node tools/input_flow_test.mjs` 或 `node tools/web_flow_test.mjs` 同样会自动启停服务；传入 URL 时使用已有服务，测试结束不会关闭它。
前端采用原生ES模块与已内置的Vue运行时，无需构建即可启动；应用外壳、状态、输入、战斗组件及样式已按职责拆分，详见 [Web前端结构](docs/VIEWS.md)。
这些 Web 流程使用 jsdom，验证真实 Vue 与后端的连接及操作结果；实际浏览器布局、WASM 和摄像头体验仍须单独验收。
GitHub Actions 在 Windows/Linux、Python 3.12/3.13 与 Node 24 上运行同一个 `npm test`。

## 协作约定（提 PR 前必读）

### 1. 分支与 PR

| 项 | 约定 |
|---|---|
| 主干 | `main` 保持可运行，**只通过 PR 合入** |
| 分支名 | `feature/<主题>`、`fix/<主题>`、`docs/<主题>` |
| 提交信息 | `type(scope): summary`，英文；type ∈ feat/fix/refactor/test/docs/balance/chore |
| PR 必须包含 | ① 动机 ② 影响面与回退方式 ③ 测试结果（UI 改动再附截图）—— 三条缺一不可 |
| 粒度 | **一个 PR 只做一件事**；把修 bug、调平衡、改文档混在一个提交里会让审查与回滚都变贵 |
| 审查 | 至少一轮；定量问题（数值/性能）要求给数据，不接受"感觉" |

### 2. 硬约束（有测试强制，别绕）

1. **依赖方向**：`frontend/*` 不得 import `backend`（组合根 `cli.py`/`gui.py`/`pygame_gui.py` 除外）；`backend/*` 不得 import `frontend`/`tkinter`；`shared/*` 不依赖任何人。由 `tests/architecture/test_import_direction.py` 强制。
2. **状态改动只走契约命令**：所有状态变更经 `shared/contract/commands.py`。新增命令/字段要同步四处——命令定义、`backend/service/projector.py` 投影、`shared/contract/dto.py` 校验、测试。
3. **零第三方依赖基线**：核心逻辑与 tk/终端视图只能用标准库。可选依赖只能装进 `.pylibs/`，且必须有回退路径（pygame 缺失→tkinter；美术 PNG 缺失→矢量绘制）。
4. **测试门槛**：`npm test` 必须全绿（含 `python -m unittest discover -s tests -t .`、JavaScript单测和Web集成流程）；涉及数值改动还要跑 `tools/smoke_headless.py` 确认 0 崩溃、胜率在 35–55%。
5. **文案与数值同步**：事件/商店/卡面的 `label`/`detail` 字符串直接渲染到 UI，改数值必须同步改文案，否则 UI 会说谎。
6. **美术**：SVG 是源（`assets/svg/`），栅格产物放 `assets/generated/`；独立生成的角色图及来源清单放 `assets/characters/`，文字不进图片。
7. **提交卫生**：`__pycache__/`、`.venv/`、`.pylibs/`、构建产物一律不入库（提交前 `git status` 自查）；提交信息里不夹带无关文件。
8. **平衡口径**：验收数字必须 `--runs 100`。n=30 的置信区间约 ±9pt，5pt 的改动在 n=30 下**看不出真假**（本项目已经因此误报过一次：同一配置 random 策略 16.7% ↔ 34.0%）。
9. **环境受限时的替代验证**：若测试因环境跑不了（例如沙箱禁止在 `mkdtemp` 目录里建子目录），不能只说"环境问题"——要写清根因并给出替代验证（如 `python tools/run_shimmed_tests.py` 用替身目录实跑），否则等于没验证。

### 3. 合并纪律（多个 PR 并行时）

1. **先做集成分支**：并行 PR 不要逐个盲合。建 `integration/<主题>`，把它们合到一起，在**合并后的整体**上跑测试与审查——单个 PR 各自绿灯不代表合起来没冲突（本项目吃过：Boss 复合动作让平衡脚本的伤害估算失效，单独合谁都不会红）。
2. **冲突中断必须重试**：`git merge` 因冲突停下时，后续的 merge 命令会被 git 拒绝。修完冲突后要**逐条重跑**剩余的 merge，并用 `git merge-base --is-ancestor <branch> HEAD` 确认每个分支都真的进了 HEAD（本项目吃过：一次合并把 demo 分支整个漏掉，PR 里说的功能根本不存在）。
3. **S1 不进入合并**：审查标为 S1（会真坏）的问题必须在合并前修掉，不能"边合边修"。S2/S3 可以随下一轮处理，但要在 PR 里列明。
4. **合并前检查表**：

```
[ ] npm test                                       # Python、JavaScript与Web流程全绿
[ ] python tools/smoke_headless.py --runs 100 --mode all   # 0 崩溃、胜率在 35–55%
[ ] git merge-base --is-ancestor <每个待合分支> HEAD      # 集成分支场景必查
[ ] PR 描述三要素齐备（动机 / 影响面 / 测试结果）
[ ] UI 改动附截图
```

### 4. 常见坑

| 现象 | 原因/解法 |
|---|---|
| 没有 pip 权限 / pip 报 `Permission denied ... whl`（受限容器、公司镜像等） | 用 `python tools/install_pylib.py <包名>`：下载 wheel 并解压到 `.pylibs/`，不改动系统环境 |
| `ModuleNotFoundError: pygame` | 需要 `tools/install_pylib.py pygame-ce`；没装会自动回退 tkinter |
| 美术图缺失 | 跑 `python tools/build_svg_assets.py` 再 `cd assets; node render.mjs 2`；缺图会自动回退矢量绘制，但观感会退化 |
| `node render.mjs` 报找不到模块 | `cd assets; npm install`（resvg-js，约 4.4MB，已 gitignore） |
| 本机没声音/没摄像头 | 该环境下音频与真实语音/手势不可验证，用 `fixtures/` 里的回放数据走同一条链路 |
| 起服务时报 `port … already answers on this host` 并以退出码 2 结束 | 端口上有上一次没关掉的进程。Windows 允许重复 bind 但连接仍归老进程，所以启动器直接拒绝；先结束它，或用 `--port` / `--api-port` 换端口（`--port 0` 让系统挑空闲端口） |
| `git status` 刷出 `could not open directory 'tmp…/': Permission denied`，仓库根目录多出空的 `tmp*` 目录 | 本机 Python 的临时目录不可用，`tempfile` 回退到当前目录建目录，清理时又被拒。这些目录是空的、不是代码问题：确认无内容后删掉即可；受限环境里改用 `python tools/run_shimmed_tests.py` 就不会产生它们 |

## 目录与职责

```
shared/contract/   前后端唯一共享物：DTO、命令、错误码、版本、编解码
backend/           Model 侧：domain(规则) → service(用例/投影/存储) → api(v1/v2/兼容层) → server(HTTP)
frontend/          ViewModel + View 侧：webview(Vue 3) + presenter/transport/input；port.py 是各启动器共用的 port 工厂
legacy/            迁移前的 MVP 前端（textview / tkview / pygameview + 三个启动器），仅作证据保留
assets/            SVG/PNG 美术、角色立绘及来源清单、离线手势模型/运行时、资源脚本
tools/             平衡机器人、截图、资源生成、依赖安装、推送脚本
tests/             backend / contract / presenter / input / architecture 五组
docs/              ARCHITECTURE / VIEWS / INPUT / DEMO / BALANCE / PLAN / ART
```

```
views → presenter → (shared/contract + input.intents)
                       ↑
transport ─────────────┘        backend → shared/contract   （永不反向）
```

## 常用命令

| 目的 | 命令 |
|---|---|
| 全量测试 | `python -m unittest discover -s tests -t .` |
| 全层回归（需先 npm ci） | `npm test` |
| Web 集成（自动启停服务） | `npm run test:integration` |
| 单个测试 | `python -m unittest tests.backend.test_potions -v` |
| 平衡烟雾 | `python tools/smoke_headless.py --runs 20 --mode all` |
| 截图 | `python tools/pygame_shot.py --screen combat`（可选 combat/map/shop/reward/event/rare_hand） |
| 生成美术源 | `python tools/build_svg_assets.py` |
| 栅格化美术 | `cd assets; node render.mjs 2` |
| 装可选依赖 | `python tools/install_pylib.py pygame-ce` |

## 怎么加内容（改哪里）

| 想加 | 改这里 | 要动契约吗 |
|---|---|---|
| 一张卡牌 | `backend/domain/cards.py` 的 `CARD_DEFS` | 否（`kind`/`rarity` 复用现有枚举值） |
| 一种敌人 | `backend/domain/enemies.py` + `assets/svg/enemy_<id>.svg`（重跑资源管线） | 否 |
| 一件遗物 | `backend/domain/relics.py` | 否 |
| 一个遭遇事件 | `backend/domain/story.py`（代价/门槛走 `require_hp`/`cost_gold`/`require_relic`） | 否 |
| 一种药水 | `backend/domain/potions.py`（heal/block/status_self/damage 四种 op） | 否 |
| 节点权重 | `backend/domain/mapgen.py` 的 `WEIGHTS`（总和必须 = 1.00） | 否 |
| 新命令/字段 | `shared/contract/commands.py` + `dto.py` + `projector.py` + 测试 | **是** |
| 新 Web 界面 | `frontend/webview/views/` + `app/screen-outlet.js`，并在 `docs/VIEWS.md` 登记 | 否 |
| 新输入模态 | Web 接入 `frontend/webview/controls.js`；Python 适配器放 `frontend/input/`，复用现有意图 | 否 |
| 新接口版本 | `backend/api/`（v3 + 兼容层），并加 `tests/contract/test_api_version.py` 用例 | **是** |

## 可替换的轴（架构卖点，均有测试）

| 轴 | 取值 | 证明 |
|---|---|---|
| 存储 | memory / json / sqlite | `tests/backend/test_persistence.py` 三实现同结果 |
| 传输 | HTTP / inproc | `tests/contract/test_transport_equivalence.py` 最多 90 步，去除会话 ID 后比较状态；结束时提前停止 |
| 接口版本 | v1 / v2(+兼容层/适配器) | `tests/contract/test_api_version.py` 验证 Python 适配器；当前 Web 固定 v1 |
| 输入 | 键盘 / 剧本 / 语音 / 手势 | `tests/contract/test_input_equivalence.py` 验证回放链路，真实识别率另行实测 |
| 玩法模式 | classic / daily / endless | `tests/backend/test_state_machine.py` |
| 界面实现 | Vue Web / 终端 / tkinter / pygame | `docs/VIEWS.md`、`tools/web_flow_test.mjs`、`tests/architecture/test_pygame_view_contract.py` |

## 内容规模

**63 张卡**（30 张围绕六机制设计，其中 22 张带一句搞怪风味文本，含 3 张专属卡面「肘击」「鸡你太美」「胆子肥嘟嘟」）· 初始牌组 10 张（打击 ×5 / 防御 ×4 / 破防）· 初始金币 75（另有局外等级加成）· 10 个遗物 · 4 种药水（3 格槽）· 8 种普通敌人 + 2 精英 + **4 个节奏不同的 Boss**（深渊之主越打越凶 / 腐化主教自愈+爆发 / 卡皮巴拉泡澡回血 / 哈基米循环洗脑） · 5 层地图（战斗/精英/篝火/宝藏/商店/遭遇/Boss，每层选项类型不重复）· 第 4 层起 3 敌人战 · 奖励三选一 · 精英战后遗物三选一 · 商店（买卡/买遗物/删牌/买药水）· **10 个遭遇事件**（自动售货机、深渊外卖、会说话的青蛙、面试官、许愿池、镜子里的自己……）· 药水战斗中一次性使用。

**六个机制**：力量 / 虚弱 / 易伤 / 中毒 / **荆棘**（被攻击反弹）/ **眩晕**（敌人跳过一回合）；另有**中毒引爆**（把毒层换成伤害）与**跨回合能量**（下回合额外能量）。大部分新牌围绕这些机制设计。

![商店](docs/images/pygame-shop.png)

## 美术（SVG 管线）

| 层 | 位置 | 说明 |
|---|---|---|
| 源文件 | `assets/svg/*.svg` | 卡面底图（3 类渐变）、稀有度边框（3 档＋金框四角）、费用宝石、12 个图标、11 个敌人形象、面板与按钮三态 |
| 生成器 | `tools/build_svg_assets.py` | 参数化模板，配色/尺寸集中一处 |
| 栅格化 | `assets/render.mjs`（resvg-js） | 2 倍分辨率 PNG，抗锯齿 + 透明通道 |
| 运行时 | `legacy/pygameview/assets.py` | 加载并缓存；**缺图自动回退**矢量绘制 |
| Web 主角 | `assets/characters/` | “提灯行者”透明立绘与生成清单；加载失败回退旧 PNG，再回退字符 |

卡牌文字由 pygame 实时绘制，换语言/字号不用重出美术。设计与路线见 `docs/ART.md`。

## 已知限制（有意为之，勿当 bug）

- 导入守卫是**字符串匹配**，拼接名字可绕过；要彻底封死需要 import hook。
- 接口 v2 的适配器只做字段重命名，不做语义迁移。
- 存储可选 memory/json/sqlite；Web 会记录当前会话以续玩，legacy pygame 另有多槽位索引。尚无跨版本存档迁移；Web 可重新同步当前状态，但不会自动重放结果未知的命令。
- 摄像头手势已接入 Web，自动化验证覆盖几何、确认防抖和操作流程；真人识别率与实际浏览器布局仍待实测。Web 尚未接入实时麦克风。

## 文档

- `docs/ARCHITECTURE.md` —— 分层契约、依赖规则、扩展点
- `docs/VIEWS.md` —— 四套视图（Web + legacy 三套）的绘制与坐标约定
- `docs/INPUT.md` —— 意图词表、四路输入映射、接真实麦克风/摄像头的做法
- `docs/DEMO.md` —— 约 4 分 30 秒演示脚本（核心玩法、架构与 Web/CLI 前端替换）
- `docs/BALANCE.md` —— 平衡实测数据、资源汇率、调参记录
- `docs/ART.md` —— 美术方向、P0/P1/P2 优化路线、性能与内存预算
- `docs/INK.md` —— Web 前端的「墨渊」水墨重构：视觉语法、屏幕构图、演出与技术落点
- `docs/PLAN.md` —— 历史开发计划；当前界面与输入以 `docs/VIEWS.md`、`docs/INPUT.md` 及测试结果为准
- `docs/ADAPTATION.md` —— 需求适配矩阵：改一层、其余不动的证据

## 当前状态

| 模块 | 状态 |
|---|---|
| 契约层 / 战斗内核 / 三种玩法模式 | ✅ |
| 接口 v1+v2+兼容层 / HTTP 传输 / 三种存储 | ✅ |
| 前端 transport / presenter / Web 视图 + legacy 三套视图 | ✅ |
| 四路输入（键盘/剧本/语音/手势） | ✅ |
| 商店 / 事件 / 药水 / 遗物三选一 | ✅ |
| SVG 美术管线 + 九宫格面板 + 光效 | ✅ |
| 开始界面 + 多槽位存档并退出 / 继续（legacy pygame 版） | ✅ |
| 验收基建（资产契约、帧预算） | ✅ |
| Web 视图（Vue 3）：标题页 / 战斗 / 路线与选项 / 商店 / 事件 / 结算 / 牌组与牌堆 | ✅ |
| Web 视图「墨渊」水墨主题：墨夜舞台、和纸手札、朱印、层数降临 / 首领登场 / 结算卷轴 | ✅ |
| 牌组按类型分组（攻击/技能/能力），同名合并 ×N；战斗后三选一按稀有度 roll（8% / 32% / 60%） | ✅ |
| 废牌堆：打出的牌与回合结束的手牌进废牌堆，抽牌堆空时洗回（横幅 + 音效 + 牌堆脉冲） | ✅ |
| 暂停覆盖层 / 继续上一局 / 设置（音量·静音·减少动效）/ 合成音效 | ✅ |
| 「肘击」专属：震屏 + man / what can I say 采样音效 | ✅ |
| 「鸡你太美」专属卡面 + 「你干嘛～」采样音效（素材按用户声明已获授权，仅课程演示） | ✅ |
| 「胆子肥嘟嘟」专属卡面（美团袋鼠梗）+ 「不救我？你滴胆子真是肥嘟嘟的！」采样音效 | ✅ |
| 特殊卡面特写：卡面放大到战斗区中央，随语音结束虚化消失（减少动效时只淡出） | ✅ |
| 局外等级 + 养成：每局按层数 + 通关给 XP；每 2 级 +1 起始生命（上限 +5）、每级 +2 起始金币（上限 +20）；菜单预览加成，创建对局时把等级交给后端（1–99 夹紧）结算 | ✅ |
| 结算账本（回合 / 出牌 / 伤害 / 承伤 / 精英 / 药水 / 金币） | ✅ |
| Web 摄像头手势接入 | ✅ 本地模型、默认遥控选择；真人准确率待实测 |
| Web 实时麦克风 | ⏳ 未接入；Python 适配器与回放链路保留 |
| 四个 Boss 的节奏差异（深渊之主越打越凶 / 腐化主教自愈+爆发 / 卡皮巴拉泡澡回血 / 哈基米循环洗脑） | ✅ |

