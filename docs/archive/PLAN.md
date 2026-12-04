# 执行计划与当前状态

更新时间：本轮核查后重写（此前这份文档把已完成阶段同时列在"已完成"和"剩余"两栏，已失效）。
契约版本 `API_VERSION=1`；自动化测试 **188 个**。

## 一、已完成并已实测

| 阶段 | 内容 | 验收证据 |
|---|---|---|
| P1 契约层 | `shared/contract`：api_version / errors / commands / dto(validate_state) / codec | 契约即施工图，前端只依赖它 |
| P2 战斗内核 | `backend/domain`：能量-抽牌-格挡、力量/易伤/虚弱/中毒/荆棘/眩晕、中毒引爆、跨回合能量、意图循环、41 张卡、12 个敌人、10 个遗物、篝火升级、奖励三选一 | `tools/smoke_headless.py` 可跑完整局，0 崩溃 |
| P3 玩法模式 | `backend/domain/modes`：classic / daily / endless，仅配置 + 种子策略 | daily 同种子同局；endless 每 5 层 Boss 无限爬 |
| P4a 服务层 | `backend/service`：projector（唯一投影点）、GameSession、SessionRegistry、三种存储 memory/json/sqlite | `tests/backend/test_persistence.py` 三实现同结果 |
| P4b 接口与传输 | `backend/api`：v1 / v2（改名+rev+批量）/ v1-on-v2 兼容层；`backend/server.py`（stdlib http.server） | `tests/contract/test_api_version.py`；实测未知 session 404、版本不符 426 |
| P5 前端骨架 | `frontend/transport`（HTTP / inproc / fake / v2 适配器）+ `frontend/presenter`（ViewModel + 事件中文渲染） | `tests/contract/test_transport_equivalence.py`：HTTP 与 inproc 90 步状态快照逐字节相同 |
| P6 四路输入 | `frontend/input`：9 个语义意图 + 去抖队列 + 键盘/剧本/语音(中文语法)/手势(帧映射+稳定判定)；传感器端口预留 | `tests/contract/test_input_equivalence.py` + `fixtures/` 回放 |
| P7 图形前端（历史） | `legacy/{textview,tkview,pygameview}` + 三个启动器 | `tools/pygame_shot.py` 截图核对；迁 MVVM 后整体移入 `legacy/` 作证据 |
| P8 守卫与文档 | 依赖方向守卫、战斗/状态机/持久化/版本兼容测试；README/ARCHITECTURE/VIEWS/DEMO/BALANCE/INPUT/ART/ADAPTATION | `tests/architecture/` 七条守卫全绿 |
| P9 MVVM Web 前端 | `frontend/webview`（Vue 3 + 同源代理，`frontend/web_gui.py` 一个命令起前后端）+ `tools/web_flow_test.mjs` | jsdom 跑真后端：菜单→地图→战斗→出牌 OK，13 个资产全 200；`backend/`、`shared/` 零改动 |
| P10 工程纪律 | 提交卫生、集成分支、n=100 平衡口径、`tools/run_shimmed_tests.py` 替身目录跑法 | 写进 README「协作约定」，本轮已按它自查 |
| P11 体验闭环 | 暂停覆盖层（Esc/Q）、继续上一局、浏览器设置（音量·静音·减少动效）、WebAudio 合成音效、牌组与牌堆明细、结算账本；契约增量 `session.deck[].cost/type/desc`、`combat.pile_cards`、`session.stats`（7 项）、存档 `version` | `tools/web_flow_test.mjs` 跑到 暂停→牌堆→继续 全绿；`tools/contract_check.py` 盯住加法字段与旧存档；全量测试全绿 |
| P12 内容扩容 | 卡牌 41→57（16 张带搞怪风味文本，含专属卡面「肘击」与该牌的震屏 + man / what can I say 采样演出）、遭遇事件 4→10（`min_floor` 按层分布）、地图每层选项类型不重复、Web 路线条；契约增量 `session.deck[].flavor`、手牌与选项卡 `flavor`/`art` | `--runs 100`：classic 综合 44.3%、最弱 25%、0 崩溃；`contract_check` 扩到内容校验；`web_flow_test` 校验两张专属音频可服务 |
| P13 牌组与奖励口径 | 牌组/牌堆按类型分组（攻击/技能/能力），同名同升级合并 ×N、组头带数量；奖励抽牌稀有度权重显式化（`RARE_CHANCE`/`UNCOMMON_CHANCE`），奖励选项标注稀有度 | `contract_check` 按固定 roll 值验证三个稀有度桶；`web_flow_test` 验证牌组分组渲染 |
| P14 废牌堆 | 把「弃牌堆」正名为**废牌堆**：打出的牌与回合结束的手牌进入废牌堆，抽牌堆空时洗回；洗牌事件带横幅提示、合成音效与牌堆脉冲（帮助面板同步解释） | `web_flow_test` 校验废牌堆标签/页签；`test_web_event_text` 两侧文案同步（`base.py` + `eventtext.js`） |
| P15 初始牌组 | 演示期临时把「肘击」放进初始牌组（11 张，综合 41.0%），按反馈已恢复经典 10 张起手；两次 n=100 数据都记在 BALANCE | `--runs 100`；`web_flow_test` 新局照常 |
| P16 鬼畜区内容 | 按鬼畜区榜单取材：卡「芝士雪豹 / 跳楼机 / 一键三连 / 单曲循环」；Boss「卡皮巴拉」（按反馈保留）与「哈基米」（循环洗脑节奏），两张专属 SVG 立绘；首版 5 张热梗卡（丝瓜汤/回答我/飞沙走石/法拉利）按反馈删除，数据留档 | `--runs 100`：综合 49.0%、最弱 27%、0 崩溃；Boss 池 4 个；立绘已出图 |
| P17 鸡你太美 | 「鸡你太美」卡（2 费，4×4 伤害）：专属卡面（梗图内嵌 SVG）+ 打出时播「你干嘛～」采样；卡面/音效按用户声明已获授权接入，项目方负责授权合规 | `--runs 100`：综合 50.0%、最弱 28%、0 崩溃；`web_flow_test` 校验三段采样可服务 |
| P18 初始牌组（演示） | 演示期把「鸡你太美」放进初始牌组（11 张，综合 54.0% 踩上限），按反馈已移出、恢复 10 张基线；既有战斗测试保留「这张牌可能直接打赢」的兼容分支 | 两次 n=100 都记在 BALANCE；`web_flow_test` 照常 |
| P19 胆子肥嘟嘟 | 社区梗（美团袋鼠「胆子真是肥嘟嘟的」）做成卡「胆子肥嘟嘟」：1 费，格挡 6 + 力量 2；专属卡面（梗图内嵌 SVG）+ 2 秒原声采样；梗图与音频来自社区/音效站，商标与素材权利归原方，仅课程演示 | `--runs 100`：综合 49.0%、最弱 25%、0 崩溃；`web_flow_test` 校验第四段采样可服务 |
| P20 卡面特写演出 | 打出带专属卡面的牌（肘击 / 鸡你太美 / 胆子肥嘟嘟）时，把卡面图放大到战斗区中央，按对应语音总时长虚化消失；减少动效时降级为纯淡出，不阻塞点击 | `web_flow_test` 全绿；无契约与平衡变更 |
| P21 开局金币 | 新增 `START_GOLD = 75`（`RunState` 默认值与 `new_run` 同源），第一次商店可买一张卡/药水但买不起稀有与遗物；旧存档缺 `gold` 时用 75 兜底 | `--runs 100`：综合 50.0%、最弱 29%、0 崩溃；全量测试全绿 |
| P22 局外等级 | 浏览器本地档案 `carddepths.profile`：XP = 层数×10 + 通关 50，升级阈值 100/150/200…；每局按 session id 幂等结算一次；标题页显示 Lv/进度/局数胜场最深层，结算页显示本局 XP 与升级 | `web_flow_test` 校验等级/经验公式与标题页徽章；无契约与平衡变更 |
| P23 局外养成 | 等级换起始资源：每 2 级 +1 最大生命（上限 +5），每级 +2 起始金币（上限 +20）；`POST /sessions` 新增可选 `level`（整数 1–99，越界/非法按 1），后端 `meta_bonus` 结算并写入 `RunState.meta_level`（重开与存档保留）；标题页显示当前加成 | `contract_check` 钉住 1/5/10 级数值与 Lv.10 的 68 HP / 93 金；`web_flow_test` 校验前端公式与加成行；等级 1 平衡不变（59/62/29 = 50.0%） |

**平衡实测（START_HP=64，n=100/策略，0 崩溃）**

| 模式 | defensive | greedy | random | 判定 |
|---|---|---|---|---|
| classic | 59.0% | 62.0% | 29.0% | 综合 50.0%，落 35–55% 目标区间 ✓（greedy 偏高） |
| daily | 1 局/策略 | 1 局/策略 | 1 局/策略 | 当天固定种子，重复跑无统计意义 ✓ |
| endless | 平均 7.3 层 | 7.2 层 | 5.5 层 | 无终局，用层数衡量而非胜率 ✓ |

明细与调参记录见 `docs/BALANCE.md`。

## 二、剩余工作

| 项 | 阻塞原因 | 现在能做的替代验证 |
|---|---|---|
| 真实语音 / 手势传感器接入 | 开发机无麦克风与摄像头 | `fixtures/voice/demo.txt`、`fixtures/gestures/attack.json` 走同一条链路（映射器 + 稳定判定已测） |
| 存档跨版本迁移 / 断线重连 | 有意不做（单机 json 存档） | —— |

## 三、红线（每阶段都要满足）

1. `frontend/` 永不 import `backend/`；`backend/` 永不 import `frontend/` 或 `tkinter`；`legacy/` 可用 frontend，不得用 backend。
2. 跨边界数据只走 `shared/contract`；契约只做加法，破坏性变更必须有兼容层或适配器。
3. 零第三方依赖基线：核心逻辑与终端/tk 视图只用 stdlib；可选依赖只装 `.pylibs/` 且必须有回退路径。
4. 命令先算后写；非法命令不改状态并返回可读错误码。
5. 每阶段结束必须能跑：`python -m unittest discover -s tests -t .` 与 `python tools/smoke_headless.py --runs 20 --mode all`。
6. **文档里的命令必须能跑**：README 与 docs/ 里的 `python -m <模块>` 改了就要逐条实跑一遍，模块不存在即为返工（本轮就是这么抓出 7 个文件 27 处指向已搬迁路径的旧命令）。

## 四、明确不做

多角色、打包 exe、真实摄像头/麦克风采集（本机无设备，只做映射器 + 录制回放 + 可选传感器端口）、跨版本存档迁移。
