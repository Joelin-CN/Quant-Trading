# frontend — Electron 桌面前端

技术栈：**Electron + Vite + React + TypeScript**；图表：lightweight-charts（K 线，Apache-2.0，署名保留）+ ECharts（情绪图）；状态：Zustand。

## 目录结构

```text
frontend/
├── src/main/          # Electron 主进程：窗口创建、生命周期
├── src/preload/       # contextBridge 安全桥（暴露 apiBaseUrl / appVersion）
├── src/shared/        # 前后端共享 TypeScript 类型
├── src/renderer/      # React 渲染进程
│   ├── api/           # REST 客户端 + 离线 Mock 数据
│   ├── components/    # 布局 / K 线图 / ECharts 封装
│   ├── pages/         # 行情 / 情绪 / 参数 / 信号四个页面
│   ├── stores/        # Zustand 状态
│   └── styles.css     # 深色主题
├── tests/             # 前端测试（占位）
├── dist/              # Vite 构建产物（不入库）
├── dist-electron/     # 主进程/preload 编译产物（不入库）
└── electron-builder.yml
```

## 启动与构建

```bash
cd frontend
npm install          # 首次安装
npm run dev          # 开发模式（Vite + Electron）
npm run build        # 类型检查（electron）+ Vite 生产构建
npm run build:electron  # 打 Windows 安装包（nsis / portable）
```

要求：Node v24 + npm 11（仅 npm）。

## 后端契约

- API Base：`http://127.0.0.1:8000`（preload 暴露，可改）。
- 页面：`/market`（K 线，周期 1/5/15/30/60 分钟与日/周/月，时间尺度 1 周~1 年）、`/sentiment`（0-100 综合情绪仪表 + 时间线 + 条数/占比 + 情绪-价格叠加 + 热词云）、`/params`（分组参数表单 + 预设 + 校验 + 持久化）、`/signals`（待确认信号卡片 + 模拟盘持仓/成交/净值 + 通知）。
- 后端不可达时自动降级为内置 Mock 数据（页面左上角显示"Mock 数据"），便于离线演示。

## 说明

- UI 文案中文；代码注释英文。
- 30 秒轮询信号/持仓；连接状态每 15 秒探测 `/health`。
- WebSocket `/ws` 已预留，后端推送信号/情绪更新时前端可接入实时刷新。
