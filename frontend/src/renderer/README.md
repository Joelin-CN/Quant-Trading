# renderer — 渲染进程（用户界面）

| 目录 | 职责 |
| ---- | ---- |
| api/ | 后端接口封装（HTTP / WebSocket），不绑定后端具体实现 |
| components/ | 通用组件：K线图、下单面板、表格等 |
| pages/ | 页面：行情、交易、策略、账户、风控 |
| stores/ | 全局状态：登录态、行情缓存、持仓 |
| hooks/ | 可复用逻辑：连接管理、数据刷新 |
| utils/ | 工具函数 |
| types/ | 类型定义 |
| assets/ | 图片、字体、样式 |

详细说明见 [frontend/README.md](../../README.md)。
