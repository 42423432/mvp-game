# legacy/ — 迁移前的 MVP 前端（仅作证据保留）

> **这不是当前前端。** 项目现在是**一体的 MVVM**：Python 后端作为 Model，`frontend/webview/`（Vue 3）作为 ViewModel + View。
> 这个目录里的三套 Python 视图是迁移前的实现，保留下来是为了证明一件事：**换掉整个前端，后端一行都不用改。**

## 里面有什么

| 目录 / 文件 | 说明 |
|---|---|
| `textview/` | 终端视图（可脚本化，用于冒烟与自动化） |
| `tkview/` | tkinter 视图（零依赖保底 UI） |
| `pygameview/` | pygame-ce 精美视图（拖拽出牌、粒子、震屏、SVG 美术） |
| `cli.py` / `gui.py` / `pygame_gui.py` | 三套视图各自的启动器（组合根） |
| `port.py` | `ViewPort` 协议：Python 视图必须实现的三个方法 |

## 为什么保留它

课程要求之一是「**在不改变代码框架的前提下，单独替换前端或者后端实现完全不同的需求**」。
这个目录就是那条要求的物证：

```
                  shared/contract（唯一契约，JSON DTO）
                            │
      ┌─────────────────────┼──────────────────────┐
      │                     │                      │
  legacy/textview      legacy/tkview         legacy/pygameview     ← 迁移前（MVP）
      │                     │                      │
      └──────────────┬──────┴──────────────────────┘
                     │
          frontend/presenter + transport（共用，未改）
                     │
              backend/（Python Model，未改）

  替换后：
          frontend/webview（Vue 3，MVVM）  ← 现在的唯一前端
                     │  HTTP + JSON
              backend/（同一套 Model，一行未改）
```

## 怎么运行（如果你还想看旧界面）

```powershell
python -m legacy.cli --api inproc --mode classic        # 终端版
python -m legacy.gui                                    # tkinter 版
python -m legacy.pygame_gui                             # pygame 版（需 tools/install_pylib.py pygame-ce）
```

## 依赖规则（由 `tests/architecture/test_import_direction.py` 强制）

| 允许 | 禁止 |
|---|---|
| `legacy/*` 可以 import `frontend.presenter` / `frontend.transport` / `frontend.port` / `shared.contract` | `legacy/*` **不得** import `backend`（Model 只能通过契约访问） |
| `frontend/*`（含 webview）不得 import `legacy` | 防止新前端回流到旧实现 |

## 维护约定

- **新功能只进 Web 前端**（`frontend/webview/`）。这个目录只做必要的兼容性修复，不再加内容。
- 修改 `backend/` 的 DTO 时，若这里用到了那个字段，需要同步改；但不要为了 legacy 去迁就设计。
- 它存在的价值是"可对比"，不是"可维护"——将来真要删，请先确认 `docs/ADAPTATION.md` 里的证据还能用其他方式展示。
