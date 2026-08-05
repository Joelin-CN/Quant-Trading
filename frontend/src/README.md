# src — 前端源码

Electron 进程结构：

- `main/` — 主进程：窗口管理、应用生命周期、系统托盘、快捷键
- `preload/` — 预加载脚本：渲染进程与主进程的安全桥
- `renderer/` — 渲染进程：用户界面
- `shared/` — 主进程与渲染进程共用的类型、常量、IPC 消息定义

各进程详细职责见 [frontend/README.md](../README.md)。
