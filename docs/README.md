# 文档导航

运行项目从 [项目 README](../README.md) 开始；开发与提交流程分别见 [开发说明](DEVELOPMENT.md) 和 [贡献指南](../CONTRIBUTING.md)。

| 需要了解 | 文档 |
|---|---|
| 模块、契约与依赖方向 | [ARCHITECTURE](ARCHITECTURE.md) |
| 当前 Web 结构、生命周期与旧视图边界 | [VIEWS](VIEWS.md) |
| 键盘绑定、游戏内手势与可选 Python 检测器 | [INPUT](INPUT.md) |
| 前后端替换案例、验证范围 | [ADAPTATION](ADAPTATION.md) |
| 约 4 分 30 秒的演示脚本 | [DEMO](DEMO.md) |
| 水墨视觉与美术资源 | [INK](INK.md)、[ART](ART.md) |
| 平衡目标、采样口径与实验记录 | [BALANCE](BALANCE.md) |
| 历史计划、分工草案与设计方案 | [历史归档](archive/README.md) |

当前主界面使用 Vue，核心规则与服务使用 Python；`legacy/` 保留终端、tkinter 和 pygame 视图用于对照。自动化 Web 流程使用 jsdom 和真实 Python 服务，设备效果与像素布局需要单独验收。

课程最终提交仍需另行准备技术报告 PDF、配音演示视频和真实成员信息，本目录的说明文档不替代这些材料。
