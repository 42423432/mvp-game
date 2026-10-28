# 演示脚本（约 6 分钟）

目标：用最短路径证明 **后端可换、输入可换，前端不改**。

## 0. 准备（30 秒）

```powershell
python -m unittest discover -s tests -t .      # 188 tests OK
# 受限沙箱里 tempfile 建子目录会被拒（WinError 5），那 7 个用例改用替身目录跑：
python tools/run_shimmed_tests.py
```

## 1. 一局可玩（60 秒）

```powershell
python -m frontend.web_gui       # 主前端：浏览器打开它打印的地址
# 或旧视图（legacy/，仅作迁移证据）：
python -m legacy.gui
```

Web 版：点模式 → 选路线 → 打两回合即可。
tkinter 版：键盘 `1`-`9` 出牌、`t` 换目标、`e` 结束回合。
说一句：界面上的每个数字都来自后端的 DTO，View 只负责画。

## 2. 真正的前后端分离（60 秒）

终端 A：

```powershell
python -m backend.server --port 8765 --store json
```

终端 B / C：

```powershell
python -m legacy.gui --api http://127.0.0.1:8765
python -m legacy.cli --api http://127.0.0.1:8765
```

**一套规则、两套 UI、两个进程。** 关掉终端 A，再操作 → 窗口不崩，提示"后端未启动"。

## 3. 换存储，前端不动（45 秒）

```powershell
python -m backend.server --port 8765 --store sqlite
```

前端还是原来那条命令，继续打。也可换 `--store memory`。
证据：`tests/backend/test_persistence.py::StoreTest::test_all_stores_round_trip_the_same_payload`。

## 4. 换玩法模式，前端不动（45 秒）

```powershell
# 模式在"创建会话"时选择，所以由前端带参数（后端无需重启）
python -m legacy.gui --api http://127.0.0.1:8765 --mode daily     # 当天固定种子
python -m legacy.gui --api http://127.0.0.1:8765 --mode endless   # 每 5 层 Boss，无限爬
```

界面上的"第 X/Y 层"和目标数值自己变了，前端代码没动 —— 模式只是后端的 `ModeConfig`。

## 5. 换接口版本，前端不动（90 秒）

两种应对，任选其一：

```powershell
# A) 后端兼容层：v2 实现、v1 外观
python -m backend.server --port 8765 --api v1-on-v2
python -m legacy.gui --api http://127.0.0.1:8765 --backend-api v1-on-v2

# B) 前端薄适配器：直连 v2
python -m backend.server --port 8765 --api v2
python -m legacy.gui --api http://127.0.0.1:8765 --backend-api v2
```

还可以演反面：`--backend-api v1` 去连 v2 后端 → 前端立刻给可读报错"API 主版本不兼容"（不是堆栈）。

## 6. 换输入方式，Presenter 不动（90 秒）

```powershell
# 剧本回放
python -m legacy.cli --input scripted

# 语音（把转写稿当说话）
python -m legacy.cli --input voice --transcript fixtures/voice/demo.txt

# 手势（回放录像，走真实映射 + 3 帧稳定判定）
python -m legacy.gui --input gesture
```

HUD 左下角会显示"当前输入方式 / 最近意图 / 待确认"。语音说话含糊时（"好像是出牌第一张"）会先回显再等 `y` 确认。

## 7. 收尾：一条命令看全部证据

```powershell
python -m unittest discover -s tests -t .
```

重点看这四个：
- `tests.contract.test_transport_equivalence` —— HTTP 与 inproc 90 步状态逐字节相同
- `tests.backend.test_persistence` —— 三种存储同结果
- `tests.contract.test_api_version` —— v1 前端跑 v2 后端（两种方式）
- `tests.contract.test_input_equivalence` —— 同一个意图，键盘/语音/手势/剧本四种编码解出同一结果

## 一键自动演示（不需要操作）

```powershell
python tools/demo.py                        # 窗口自动对局，任意键暂停机器人并接管
python tools/demo.py --mode endless --seed 7 # 无尽模式
python tools/demo.py --manual                # 一开始就由你操作
python tools/demo.py --headless --max-steps 30 --frames var/demo_frames
python tools/make_gif.py                     # 帧序列 -> docs/images/demo.gif
```

机器人通过**同一个 Presenter** 发意图（和键盘完全同一条路径），所以接管不会改变任何状态机行为。
想把它放进 PR 或文档：`tools/demo.py --headless` 出帧，`tools/make_gif.py` 合成 GIF（默认 720 宽、600ms/帧、约 1.8MB）。
