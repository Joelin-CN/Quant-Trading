# 后端"模拟盘/实盘模式"能力分析报告 - 2026-08-06

> 只读分析报告（未修改任何业务代码）。

## 1. 现状能力矩阵

| 能力 | 模拟盘 Paper | 实盘 Live |
| ---- | ---- | ---- |
| 执行引擎 | `execution/paper.py` PaperEngine：确认 → 次日开盘撮合（滑点/费用/整手/单仓上限） | `execution/live.py` LiveBroker 占位：`enabled=False`，`place_order` 抛 NotImplementedError |
| 接口 | `GET /paper/account`、`/positions`、`/orders`、`/equity` | 无 |
| 数据表 | `paper_account`、`paper_positions`、`paper_nav_history`（models/paper.py） | 无 |
| 信号确认 | `POST /signals/{id}/confirm` 固定走 PaperEngine.confirm | 无 |
| 风控 | `risk/engine.py` 只绑定 PaperAccount / PaperPosition | 无 |
| 调度 | `workers/scheduler.py` 的撮合/净值任务只跑 PaperEngine | 无 |
| 审计 | `audit_service.log`（无账户/模式维度） | — |

## 2. 关键结论

1. 模拟盘链路完整可用：信号确认 → 次日开盘价撮合（`_next_open` 天然防未来函数）→ 持仓/净值/审计/通知。
2. 实盘是纯占位：无 broker 适配、无账户/持仓/订单模型、无启用开关（仅代码常量 `enabled=False`）。
3. "模式"概念在后端不存在：confirm 路由、risk engine、scheduler 全部硬编码 paper。

## 3. 模式建模与 API 契约建议

### 3.1 方案对比

- 方案 A（推荐，P0）：全局 `trading_mode` 配置 + confirm 请求带 mode，路由到 PaperEngine 或 LiveBroker 适配层。改动集中在 `api/signals.py`、`core/config.py`、`execution/live.py`。
- 方案 B（P1，实盘落地时）：独立 `/live/*` 路由 + `live_account`/`live_positions`/`live_orders` 表，与 paper 完全隔离；RiskEngine 抽象为"按账户计算"。
- 方案 C（不推荐）：只在现有表加 mode 字段共表——paper/live 语义与生命周期不同，共表会污染模拟盘数据。

### 3.2 推荐契约（P0 先落地，B 预留）

| 端点 | 说明 |
| ---- | ---- |
| `GET /trading/mode` | 返回 `{ current: "paper"|"live", available: ["paper"], live_enabled: false }` |
| `POST /signals/{id}/confirm` | body 增加 `mode` 字段（默认 `"paper"`），服务端校验该模式可用 |
| `GET /paper/account` 等 | 保持（已存在） |
| `GET /live/account` 等 | P1 提供（先 501/占位） |
| `GET /risk/status?mode=paper` | 风控按账户模式计算 |

### 3.3 实盘安全护栏缺口

- 缺：`LIVE_ENABLED` 环境变量硬开关（默认 false）、模式切换审计、实盘确认的二次校验、交易时段校验、熔断后禁止任何 live 下单。
- 已有可复用：signals 人工确认、`audit_service`、risk engine 熔断/止损、notification。

## 4. 受影响与需新增文件清单

- `backend/app/core/config.py`（改）：`trading_mode`、`live_enabled`
- `backend/app/api/trading.py`（新）：`/trading/mode`
- `backend/app/api/signals.py`（改）：confirm 支持 mode
- `backend/app/execution/live.py`（改）：适配器接口 `place_order/get_account/get_positions`，保留未实现
- `backend/app/schemas/trading.py`（新）
- `backend/app/risk/engine.py`（改）：账户维度抽象（P1）
- alembic 迁移（P1：live 表）
- `backend/tests/`（新）：mode 路由与 confirm 路由测试

## 5. 风险与坑

1. risk engine 只认 PaperAccount——live 落地时必须抽象。
2. scheduler 的 fill_pending 只跑 paper——live 自动撮合需独立实现（P1）。
3. Order / PaperPosition 无 mode 字段，共表会混淆——采用独立表。
4. 无鉴权——单机桌面端可接受，但 live 下单必须加本地授权确认。

## 6. 对计划的关键建议

1. P0 只做"模式契约 + 路由 + 门禁"，实盘执行保持占位。
2. live 用环境变量硬开关（默认关闭），前端从 `/trading/mode` 读取可用性。
3. 模拟盘保持 1000 元初始资金；训练用"重置账户"接口（P1）。
4. 确认操作在服务端再次校验模式与风控，不能只依赖前端。
