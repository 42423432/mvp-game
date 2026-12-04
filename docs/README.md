# 文档导航

从仓库根目录的 [README](../README.md) 开始运行项目。核心规则与服务使用 Python，当前主界面使用 Vue；`legacy/` 保留终端、tkinter 和 pygame 视图。

| 需要了解 | 文档 |
|---|---|
| 模块、契约与依赖方向 | [ARCHITECTURE](ARCHITECTURE.md) |
| 当前 Web 结构、生命周期与旧视图边界 | [VIEWS](VIEWS.md) |
| 键盘绑定、游戏内手势与可选 Python 检测器 | [INPUT](INPUT.md) |
| 前后端替换案例、验证范围 | [ADAPTATION](ADAPTATION.md) |
| 约 4 分 30 秒的演示脚本 | [DEMO](DEMO.md) |
| 水墨视觉与美术资源 | [INK](INK.md)、[ART](ART.md) |
| 既往数值实验 | [BALANCE](BALANCE.md) |

`PLAN.md`、`UI_CONCEPTS.md`、`superpowers/plans/` 保存开发计划或历史设计，不代表所有条目均已完成。`TEAM_TASKS.md` 是早期分工计划；正式报告应填写真实成员与实际完成的工作。

测试使用 `npm ci` 后执行 `npm test`；运行游戏无需安装 Node 依赖。自动化 Web 流程使用 jsdom 和真实 Python 服务，不能代替实际浏览器布局或真人摄像头识别效果的验收。

课程最终提交仍需另行准备技术报告 PDF、配音演示视频和真实成员信息，本目录的说明文档不替代这些材料。
