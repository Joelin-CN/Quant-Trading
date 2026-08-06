# TRAINING_UPDATE - 2026-08-06

## 完成内容（Phase 1：模拟盘增强 + 策略优化模块）

### 模拟盘训练

- `backend/app/execution/paper.py`：新增 `PaperEngine.reset(initial_capital)`（清空持仓/成交/净值历史，账户恢复初始资金，支持重新配置初始资金，默认 1000）与 `PaperEngine.performance()`（复用 `compute_metrics`，基于净值历史 + 成交记录）。
- `backend/app/api/paper.py`：新增 `POST /paper/reset`（可带 `initial_capital`，非正数 422，审计 `paper_account_reset` 含 mode=paper）与 `GET /paper/performance`（收益/回撤/胜率/夏普/换手等净成本指标）。
- `backend/app/schemas/paper.py`：新增 `PaperResetRequest`。

### 策略优化模块（借鉴 EP004 方法论）

- `backend/app/strategies/metrics.py`：补齐 `sortino` / `calmar` / `profit_factor` / `sharpe_net_of_costs` / `turnover_per_year` / `long_short_pnl`（多空盈亏）。
- 新增 `backend/app/strategies/optimize.py`：
  - `run_optimize(...)`：随机/网格搜索（预算内全网格，超出预算按 seed 随机抽样），统一目标函数 `loss = -(valid_sharpe - PENALTY * max(0, train_sharpe - valid_sharpe))`，最低交易数守卫（train≥30 / valid≥50，不足时重罚 `100 - train_sharpe` 保留梯度）；全量试验记录（params/train_sharpe/valid_sharpe/loss）；搜索后 DSR（用 trial valid_sharpe 方差）+ 平台/成簇选参建议（argmax vs 1-hop 邻域中位数，尖峰检测）；返回最佳参数 + VALID 完整指标 + 留出期揭盲。
  - `alpha_beta_decompose(equity, market)`：逐日权益回归大盘 → beta / R² / 年化 alpha / 净敞口（多头近似）。
  - `lookahead_check(strategy_fn, panel)`：全量 vs 截断对照，检测未来函数。
- 新增 `backend/app/services/optimize_service.py`（策略注册表 + 面板加载 + 落库）与 `backend/app/models/backtest.py::OptimizationRun`、alembic 迁移 `ab3d9f1c2e01`。
- `backend/app/api/backtest.py`：新增 `POST /backtest/optimize` 与 `GET /backtest/optimize/{id}`；`backend/app/schemas/backtest.py` 新增请求/响应契约。
- `backend/app/strategies/validation.py`：修复 `dsr` 平坦净值曲线 0 除（返回 0）；`run_window`/`run_on_range` 日期边界兼容 `datetime.date`。

### 前端

- `frontend/src/renderer/components/TradingModeSwitch.tsx`：切换按钮标签改为 **Mock 交易 / 真实交易**（tooltip 说明 Mock=模拟盘虚拟资金、真实=实盘真实下单），徽标显示"模拟盘（Mock）"/"实盘（真实）"，切换真实交易二次确认弹窗。
- `frontend/src/shared/types.ts`：新增 `PaperPerformance`。
- `frontend/src/renderer/stores/useSignalsStore.ts`：拉取 `/paper/performance`，新增 `resetPaper(mode)` 动作；`frontend/src/renderer/api/mock.ts` 新增 `mockPerformance` 兜底。
- `frontend/src/renderer/pages/SignalsPage.tsx`：新增"模拟盘绩效（净成本）"卡片（总收益/年化/最大回撤/胜率/夏普/年换手/交易次数/期末资产）+ 重置账户按钮 + 二次确认弹窗（离线兜底时禁用）。
- `frontend/src/renderer/styles.css`：绩效卡片与栅格样式。

## 数据隔离纪律（明确契约）

- 日线数据按 **训练期 / 验证期 / 留出期** 三段切片；参数只在训练期拟合、验证期选参。
- **留出期永不参与优化**：搜索过程只访问 train/valid 窗口，留出期指标在最佳参数选定后单独揭盲（`holdout_metrics`）。
- 588000 上市于 2020-11，其历史不足 6 年；训练窗口须按上市日期裁剪。

## 验证结果

- 后端 pytest：53 passed（Phase 0 后 43 + 新增 10）。
- 前端 `npm test`：2 个测试文件 8 passed；`npm run build`：tsc + vite build 通过。
- 后端冒烟：`POST /paper/reset`（initial_capital=2000）成功；`GET /paper/performance` 空账户返回 `{}`；`POST /backtest/optimize`（真实日线，3 trials）返回 run_id，结果含 best_params / dsr / selection（spike 检测）/ trials / holdout_metrics。
- ruff（本次新增/修改非既有模式文件）：All checks passed。

## 已知限制

- 优化执行同步阻塞（真实数据 + 大 budget 会耗时）；异步任务队列留待后续。
- 模拟盘绩效的"胜率/换手"口径与回测引擎一致（卖出侧已实现盈亏、单向换手）。
- live 数据源仍为占位（Phase 2）。
