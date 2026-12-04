# Python 兼容视图

当前主界面是 [Vue Web 前端](../README.md)。本目录保留三套 Python 视图，用于终端脚本、兼容验证和前端替换演示。

| 视图 | 启动方式 | 运行依赖 |
|---|---|---|
| 终端 | `python -m legacy.cli --api inproc --mode classic` | Python 标准库 |
| tkinter | `python -m legacy.gui` | tkinter |
| pygame | `python -m legacy.pygame_gui` | pygame-ce，可通过 `python tools/install_pylib.py pygame-ce` 安装 |

以上命令均在仓库根目录执行。Python 视图通过 `frontend/presenter/`、`frontend/transport/` 和共享命令/DTO 契约访问后端；`cli.py`、`gui.py`、`pygame_gui.py` 是各自的组合入口。

也可连接独立运行的 Python 服务：

```bash
python -m backend.server --port 8765 --store json
```

在另一个终端运行：

```bash
python -m legacy.cli --api http://127.0.0.1:8765 --mode classic
```

切换既有前端不需要修改后端代码。CLI 会创建自己的会话，不支持直接接管 Web 的当前存档。演示流程见 [DEMO](../docs/DEMO.md)，接口边界见 [ARCHITECTURE](../docs/ARCHITECTURE.md)。

本目录以兼容修复为主。新增界面功能优先在 `frontend/webview/` 实现；共享 DTO 或命令变化时，应验证这些视图的兼容性。
