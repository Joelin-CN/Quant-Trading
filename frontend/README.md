# frontend — Electron 桌面前端

技术规划：Electron + React + TypeScript（渲染进程 UI 框架待最终确认）。

## 进程结构

| 目录 | 职责 |
| ---- | ---- |
| src/main/ | 主进程：窗口管理、应用生命周期、系统托盘、快捷键；后续可负责本地后端进程的启动/停止 |
| src/preload/ | 预加载脚本：渲染进程与主进程之间的安全桥（IPC） |
| src/renderer/ | 渲染进程：用户界面（行情、K线、交易、策略、账户、风控） |
| src/shared/ | 主进程与渲染进程共用的类型、常量、IPC 消息定义 |

## 渲染进程（renderer）内部

| 目录 | 职责 |
| ---- | ---- |
| api/ | 后端接口封装（HTTP / WebSocket），不绑定具体后端实现 |
| components/ | 通用组件：K线图、下单面板、表格等 |
| pages/ | 页面：行情、交易、策略、账户、风控 |
| stores/ | 全局状态：登录态、行情缓存、持仓 |
| hooks/ | 可复用逻辑：连接管理、数据刷新 |
| utils/ | 工具函数 |
| types/ | 前端类型定义 |
| assets/ | 图片、字体、样式 |

## 其他

- `resources/` — 打包资源：应用图标等
- `tests/` — 测试（主进程 / 渲染进程分开）
- 构建产物输出到 `dist/` 或 `out/`（已在 `.gitignore` 中忽略，不提交）
