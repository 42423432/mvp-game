# 墨渊 · Card Depths

水墨风回合制卡牌游戏。Python 后端负责战斗、地图与存档，Vue 3 前端负责界面和交互，支持鼠标、键盘与摄像头手势。

包含经典、每日挑战和无尽模式，以及卡牌构筑、路线选择、商店、事件和局外成长。项目采用 MVVM，保留 Python MVP 视图用于前端替换演示。

## 快速开始

需要 **Python 3.12+** 和现代浏览器。在仓库根目录运行：

```bash
python -m frontend.web_gui
```

打开 [http://127.0.0.1:8090](http://127.0.0.1:8090)。启动器会同时运行 Python API 和 Web 页面；运行游戏无需安装 Node.js 或额外 Python 包。

Windows 也可执行 `./run_dev.ps1`。端口被占用时指定其他端口：

```bash
python -m frontend.web_gui --port 8097 --api-port 8777
```

存档默认保存在 `var/`；`--store memory` 使用临时存档，`--store sqlite` 使用 SQLite。

## 操作

| 输入 | 常用操作 |
|---|---|
| 鼠标 | 点击选牌、目标和界面按钮 |
| 键盘 | `1–9` 选中，`Enter` 确认，`T` 换目标，`E` 请求结束回合，`Esc` 返回 |
| 导航 | `Tab` 切换区域，方向键移动，`B` 查看牌组，`H` 查看帮助 |
| 手势 | 顶部开启单步遥控；手掌偏移只切换一项，回中后再移动，捏合确认 |

手势模型在浏览器本地运行，画面不上传。摄像头需要 localhost 或 HTTPS；数字选牌与光标模式可在面板切换。完整绑定见 [输入说明](docs/INPUT.md)。

## 开发与测试

开发测试需要 **Node.js 24+**：

```bash
npm ci
npm test
```

统一入口运行 Python、JavaScript 单测与 Web 集成流程，自动启停临时服务。可通过 `CARDDEPTHS_PYTHON` 指定 Python 解释器。

GitHub Actions 覆盖 Windows/Linux 与 Python 3.12/3.13。Web 流程使用 jsdom 和真实 Python API；实际浏览器布局与真人手势效果仍需单独验收。

## 项目结构

```text
backend/    Python 规则、用例、存储与 HTTP API
frontend/   Vue 界面、输入、状态与传输适配器
shared/     命令、DTO 与错误码契约
assets/     美术、音效、离线手势模型与许可证
tests/      Python 与 Web 自动化测试
training/   可选的手势数据采集与模型训练
tools/      开发、资源生成与验证工具
legacy/     终端、tkinter、pygame 历史视图
docs/       当前说明与归档资料
```

## 更多说明

- [文档导航](docs/README.md)：架构、前后端替换、界面和演示说明。
- [开发与贡献](CONTRIBUTING.md)：环境、目录约定、验证与提交要求。
- [手势训练](training/README.md)：可选 Python 检测与训练依赖。
- [历史视图](legacy/README.md)：旧前端的启动方式与兼容范围。
