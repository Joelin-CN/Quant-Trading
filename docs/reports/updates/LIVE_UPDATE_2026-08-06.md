# LIVE_UPDATE - 2026-08-06

## 完成内容（Phase 2：实盘占位通道与护栏 + 优化模块增强）

### 实盘通道（占位）

- 新增 `live_account / live_positions / live_orders` 表（`backend/app/models/live.py`，alembic 迁移 `c3d4a5b6c7d8`）。
- 新增 `GET /live/status|account|positions|orders`（`backend/app/api/live.py` + `services/live_service.py`）；无 `LIVE_ENABLED` 一律 403。
- 实盘信号确认：启用后产生 `demo_pending` 占位订单并更新信号状态，审计按账户；未启用 403（原有）。

### 实盘护栏

- `LIVE_ENABLED` 硬开关（配置已有）。
- 交易时段校验：工作日 09:30-11:30 / 13:00-15:00（Asia/Shanghai），时段外确认返回 403 并审计。
- 熔断后禁单：`RiskEngine(mode="live")` 熔断时实盘确认返回 403。
- 审计按账户：`signal_confirm` / `signal_confirm_blocked` detail 含 mode / account / order_id。
- `RiskEngine` 抽象为按账户模式（paper/live），`GET /risk/status?mode=paper|live`。

### 优化模块增强（用户要求的优化轮）

- `/backtest/optimize` 改为**异步**：worker 线程执行，POST 立即返回 run_id，GET 轮询 status（running → done/failed）。
- 交易数守卫默认校准为低频口径（train≥20 / valid≥12；EP004 的 30/50 可显式传入），避免守卫在 ≤4 次/月约束下恒占优导致目标函数退化。
- DSR 区分度：新增 `dsr_argmax`、`valid_sharpe_percentile`、`train_valid_corr`、`elapsed_seconds`。
- 修复 `validation.dsr` 平坦净值曲线 0 除（返回 0）与窗口日期类型兼容。

### 前端

- 实盘模式红色警告横幅、确认按钮危险高亮（`danger-strong`）、信号确认二次确认弹窗。
- 账户摘要/持仓/成交按模式路由（paper ↔ live），实盘占位数据可直接展示。

## 验证结果

- 后端 pytest：57 passed（新增 live 门禁/占位流程/熔断/时段测试）。
- 前端 `npm test`：8 passed；`npm run build`：通过。
- 冒烟：live 未启用全部 403；启用后 account/positions/orders 200；时段外与熔断时确认 403 + 审计。

## 已知限制

- 实盘为占位数据，无真实券商执行；`LIVE_ENABLED=true` 仅用于演示。
- 实盘自动撮合（订单状态推进）未实现，`demo_pending` 为静态占位。
