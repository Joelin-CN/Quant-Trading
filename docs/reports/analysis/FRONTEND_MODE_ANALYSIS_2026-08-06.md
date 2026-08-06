# 前端"交易模式"接入点分析报告 - 2026-08-06

> 只读分析报告（未修改任何业务代码）。服务于"前端增加模拟盘/实盘模式切换"的规划。

## 1. 现状摘要

### 1.1 技术栈与工程

- Electron 33 + Vite 6 + React 18 + TypeScript 5.6 + Zustand 5 + react-router-dom 6 + ECharts / lightweight-charts。
- 构建命令：`npm run build`（`tsc -p tsconfig.electron.json && vite build`）；package.json 无 lint / test 脚本；`frontend/tests/` 仅有 `.gitkeep`，当前无测试。

### 1.2 页面与路由（App.tsx）

| 路由 | 页面 | 职责 |
| ---- | ---- | ---- |
| /market | MarketPage | 行情 K 线（lightweight-charts + 报价条），60s 轮询 |
| /sentiment | SentimentPage | 情绪监控 |
| /params | ParamsPage | 策略/风控/数据/情绪参数，保存到后端 |
| /signals | SignalsPage | 待确认信号 + 模拟盘持仓/净值/成交/通知，30s 轮询 |

### 1.3 状态与数据流

- 4 个 Zustand store：useMarketStore / useSentimentStore / useParamsStore / useSignalsStore。
- 统一模式：`api.get/post/put`（api/client.ts，12s 超时）→ 成功置 `usingMock=false`；任一路径失败 → 整体回退 `api/mock.ts` 并置 `usingMock=true`（页面显示 "Mock 数据" 徽标）。
- Params 已有 localStorage 缓存（`qt_params`）；其余状态无持久化。

### 1.4 SignalsPage 现状（与交易模式最相关）

- 消费：`GET /signals?status=all`、`/paper/positions`、`/paper/orders`、`/paper/equity`、`/risk/status`、`/notifications`（Promise.all 并行）。
- 操作：`POST /signals/{id}/confirm`，body `{decision: "confirm"|"reject"}`，成功后 `fetchAll`。
- 展示：待确认信号卡片（确认/拒绝按钮）、模拟盘持仓表、净值曲线、成交记录、通知列表。
- 结论：整个页面硬编码"模拟盘"数据源；无模式概念；`/paper/account` 接口未被消费（无账户摘要）；无任何实盘相关类型或 UI。

### 1.5 类型层（shared/types.ts）

- 已有：`PaperPosition` / `PaperOrder` / `EquityPoint` / `RiskStatus` / `SignalItem` / `NotificationItem` / `Bar` / `Quote` / `ParamGroups` 等。
- 缺失：`TradingMode`、`AccountSummary`（资金/净值/可用）、Live 系列类型、信号与账户/模式的关联字段。

## 2. 模式概念落点建议

### 2.1 概念分层（关键结论）

将"交易模式"与"离线兜底"解耦为三层：

1. 离线演示（Offline Mock）：后端不可达时的数据兜底，仅展示用。
2. 模拟盘（Paper）：真实后端 + 虚拟成交（后端链路已完整）。
3. 实盘（Live）：真实下单（当前仅占位）。

交易模式只在 2/3 之间切换；离线兜底是数据层降级，**离线时交易操作必须禁用**。

### 2.2 落点

| 层 | 落点 | 说明 |
| ---- | ---- | ---- |
| 类型 | shared/types.ts | 新增 `TradingMode`、`AccountSummary`、Live 相关类型 |
| 状态 | 新建 `stores/useTradingModeStore.ts` | 全局模式 + localStorage 持久化（`qt_trading_mode`） |
| UI | Layout.tsx 侧边栏品牌区/底部 | 模式切换器（分段控件）+ 状态徽标（模拟盘蓝 / 实盘红） |
| 页面 | SignalsPage.tsx | 按模式切换数据源与确认路由；新增账户摘要卡片 |
| API | api/client.ts | 按模式拼接端点；confirm 带 mode；live 不可用返回 403 |

## 3. 受影响与需新增文件清单

新增：

- `frontend/src/shared/types.ts`（改）：`TradingMode`、`AccountSummary`、Live 类型
- `frontend/src/renderer/stores/useTradingModeStore.ts`（新）
- `frontend/src/renderer/components/TradingModeSwitch.tsx`（新，可内联进 Layout）
- `frontend/src/renderer/pages/SignalsPage.tsx`（改）：模式路由 + 账户摘要 + 二次确认
- `frontend/src/renderer/styles.css`（改）：模式徽标/开关样式
- `frontend/tests/`（新）：模式 store 与路由逻辑单测（引入 vitest 可选）

不需要动：MarketPage / SentimentPage / ParamsPage（行情、情绪、参数与交易模式正交，仅离线兜底逻辑保持现状）。

## 4. 风险与坑

1. SignalsPage 硬编码 `/paper/*` 路径——需抽成按模式路由的封装。
2. 整体 try/catch 回退 mock——后端不可达时 UI 显示"模拟盘"数据但实际是假数据；徽标必须区分"Mock 数据"与"模拟盘"，交易操作禁用。
3. 无状态持久化——刷新后模式丢失；需 localStorage。
4. 无测试——模式路由/确认逻辑缺少保护网。
5. 切换到实盘缺少确认与风险提示——需模式切换确认 + 实盘操作二次确认。

## 5. 对计划的关键建议

1. 三层概念（离线演示/模拟盘/实盘）必须在类型与 UI 上显式区分。
2. 模式切换 UI 放侧边栏全局位置，持久化到 localStorage。
3. 实盘模式默认不可用（后端未启用时置灰），避免误操作。
4. 交易操作（确认/拒绝）在离线兜底时禁用。
5. 同步补最小单测，保护模式路由逻辑。
