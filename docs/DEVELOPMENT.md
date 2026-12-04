# 开发说明

运行入口见 [项目 README](../README.md)，提交约定见 [贡献指南](../CONTRIBUTING.md)。本文补充本地环境、测试、资源维护与故障排查。

## 环境与服务

Python 3.12+ 可直接运行核心规则和 Web 服务；Web 使用仓库内的 Vue 与原生 ES 模块，无需构建。开发测试使用 Node.js 24+，依赖由根目录 `package-lock.json` 锁定。可选 pygame 视图、Python 摄像头工具另有依赖，不是 Web 启动前提。

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

macOS/Linux 激活命令为 `source .venv/bin/activate`。常用启动方式：

```sh
python -m frontend.web_gui --port 8090 --api-port 8765 --store json
python -m legacy.cli --api inproc --mode classic
```

第一条同时启动页面服务和 Python API，浏览器访问输出地址；`memory`、`json`、`sqlite` 可替换存储，文件存储默认写入已忽略的 `var/`。Web 使用 v1 API，v2 适配演示使用 Python 客户端，见 [替换案例](ADAPTATION.md)。

## 测试

```sh
npm ci
npm test
npm run test:python
npm run test:unit
npm run test:integration
```

默认调用 PATH 中的 `python`。需要指定解释器时设置 `CARDDEPTHS_PYTHON`，例如 PowerShell 中的 `$env:CARDDEPTHS_PYTHON = '解释器绝对路径'`。

Web 测试位于 `tests/web/`，辅助代码位于 `tests/web/helpers/`。集成流程各自启动临时端口与内存存储的真实 Python 服务，结束后清理进程，不需要提前运行游戏：

```sh
node tests/web/web_flow_test.mjs
node tests/web/input_flow_test.mjs
```

也可在命令末尾传已有页面 URL，测试不会关闭该服务。流程会创建会话，建议使用独立测试服务。它们在 jsdom 中运行真实 Vue，实际浏览器布局、WASM、音频和真人摄像头体验需另行检查。CI 在 Windows/Linux、Python 3.12/3.13 与 Node.js 24 上执行统一入口。

数值变化的采样要求见贡献指南；下列命令只做快速排错，不能替代正式 100 局采样：

```sh
python tools/smoke_headless.py --runs 20 --mode all
```

## 资源维护

| 资源 | 位置与维护方式 |
|---|---|
| SVG 与 PNG | 编辑 `assets/svg/` 或生成器，再运行栅格化；生成器可能覆盖手工 SVG，执行前检查变更范围 |
| 主角立绘 | `assets/characters/` 包含图片及来源清单，独立于 SVG 生成流程；加载失败可回退旧图 |
| 手势运行时与模型 | `assets/hand/` 包含本地推理所需文件及许可证；版本由 `assets/package-lock.json` 锁定 |
| 文档图像 | `docs/images/`；历史 pygame 图片不能标为当前 Web 的实录 |

资源工具依赖与根目录测试依赖分开安装：

```sh
npm ci --prefix assets
python tools/build_svg_assets.py
node assets/render.mjs 2
node tools/vendor_hand_runtime.mjs
```

按实际修改选择命令，无需每次开发都重生成资源。`vendor_hand_runtime.mjs` 可用第一个参数指定已有 `hand_landmarker.task`，具体输入方式见 [操作与手势说明](INPUT.md)。运行需要的 PNG、Vue、手势 WASM/模型及许可证应保留在仓库，`node_modules/` 不提交。

legacy pygame 可选安装 `python -m pip install pygame-ce`；无法写系统环境时，可使用 `python tools/install_pylib.py pygame-ce` 安装到 `.pylibs/`。旧版截图与自动动图工具仅用于该视图，见 [演示说明](DEMO.md)。

## 故障排查

| 现象 | 处理方式 |
|---|---|
| 端口已有服务，启动器退出码为 2 | 确认现有进程用途后处理，或更换 `--port` / `--api-port`；`0` 代表自动分配空闲端口，以输出地址为准 |
| 测试使用了错误的 Python | 检查 PATH 或设置 `CARDDEPTHS_PYTHON`，确认解释器满足版本要求 |
| 栅格化报缺少 Node 模块 | 运行 `npm ci --prefix assets`；根目录的 `npm ci` 只安装测试依赖 |
| 图片缺失或加载失败 | 检查对应资产是否入库及路径是否正确；按需重新栅格化，避免覆盖独立角色图 |
| 摄像头无法启用 | 使用 localhost 页面，检查浏览器授权及设备占用，确认 `assets/hand/` 齐全；键盘可继续游玩 |
| 未知的命令结果/网络中断 | Web 会 GET 同步当前状态；失败时使用“重新同步”，不要以重复点击确认代替恢复 |
| Python 临时目录权限错误 | 检查系统临时目录；受限环境可用 `python tools/run_shimmed_tests.py` 辅助定位，并记录与标准测试的差异 |

无法完成的检查需要记录环境、原因及替代证据。回放夹具可验证输入映射，但不代表真人识别准确率；旧设计、任务分工与开发计划统一存放于 [历史归档](archive/README.md)。
