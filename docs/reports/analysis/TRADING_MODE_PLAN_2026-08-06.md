# 前端"交易模式"改造计划（模拟盘/实盘） - 2026-08-06（待用户审核）

> 本计划基于三份只读分析报告：`FRONTEND_MODE_ANALYSIS_2026-08-06.md`、`BACKEND_TRADE_MODE_ANALYSIS_2026-08-06.md`、`QUANT_REPO_REVIEW_2026-08-06.md`（均在 docs/reports/analysis/）。批准前不写业务代码、不做 git 提交。

## 1. 目标

在前端引入明确的"交易模式"概念：

- 模拟盘模式（Paper）：默认，用于验证/训练 —— 真实后端 + 虚拟成交。
- 实盘模式（Live）：真实交易通道，默认禁用，需显式启用与多级确认。
- 与现有"离线 Mock 数据兜底"（后端不可达时的演示数据）明确区分，互不混淆。

## 2. 需求拷问（grill-me）与推荐决策

> 用户已于 2026-08-06 审核确认：Q1~Q5 全部采用推荐方案。

| # | 问题 | 已确认决策 |
| ---- | ---- | ---- |
| Q1 | 模式粒度 | 全局模式切换；实盘信号确认时二次确认 |
| Q2 | 实盘范围 | 本期只做 UI + 确认流程 + 后端占位/门禁；券商接入后续 |
| Q3 | 训练能力 | 可配置初始资金、重置账户、绩效统计；历史回放/时间加速 P2 |
| Q4 | 账户模型 | 模拟盘/实盘独立账户（独立表/接口），风控按账户 |
| Q5 | 离线兜底 | 三层分离：离线演示 → 模拟盘 → 实盘；离线时禁用交易操作 |

> 2026-08-06 补充确认：参考仓库作者声明可自由参考使用，LICENSE 顾虑撤销；并要求深度分析其"数据训练"方法论以加强后端能力，详见 TRAINING_METHOD_DEEP_DIVE_2026-08-06.md。

## 3. 现状结论（摘要）

- 前端：SignalsPage 硬编码 `/paper/*`；无模式类型/状态；无账户摘要；无测试。mock 兜底为整体 try/catch。
- 后端：paper 链路完整（确认 → 次日开盘撮合 → 持仓/净值/审计）；live 纯占位；无模式概念；风控只认 paper 账户；无鉴权。
- 参考仓库：Freqtrade `dry_run` 模拟盘语义 + EP004 评测方法论（三段划分/统一目标函数/DSR/蒙卡/未来函数检测/alpha-beta 归因）最值得借鉴；作者声明可自由参考使用。
- 后端对照：我们已有 walk-forward、PSR/DSR、PBO、蒙特卡洛、费用场景、T+1 无未来函数结构；差距在统一目标函数、试验记录、DSR 联动、防未来函数自动检测、alpha/beta 归因、指标扩展、账户重置。

## 4. 总体设计

### 4.1 概念与数据流

```mermaid
flowchart LR
  subgraph 前端
    SW[模式切换器 Layout] --> TS[TradingModeStore]
    TS --> API[api 层按模式路由]
    API --> PG[GET /paper/* | confirm mode=paper]
    API --> LG[GET /live/* | confirm mode=live]
  end
  PG --> B[FastAPI]
  LG --> B
  B --> PE[PaperEngine 完整]
  B --> LE[LiveBroker 占位/门禁]
  B --> RE[RiskEngine 按账户]
```

- 模式状态：paper（默认）/ live；localStorage 持久化（`qt_trading_mode`）。
- 离线兜底（usingMock）与交易模式正交：`usingMock=true` 时交易操作禁用，仅展示。

### 4.2 类型与契约

- `shared/types.ts` 新增：`type TradingMode = "paper" | "live"`、`AccountSummary`（initial_capital/cash/equity/nav）、Live 相关类型。
- 后端新增 `GET /trading/mode`；`POST /signals/{id}/confirm` body 增加 mode。

## 5. 分阶段执行计划

### Phase 0（P0 工程基础，模式骨架）

前端：

- shared/types.ts 增加 `TradingMode` / `AccountSummary` 类型
- 新建 `useTradingModeStore`（持久化 `qt_trading_mode`）
- Layout 增加模式切换器 + 状态徽标（模拟盘蓝 / 实盘红）
- SignalsPage 增加账户摘要卡片（`/paper/account`），数据源按模式路由封装
- 离线时禁用确认/拒绝；切换到 live 时确认弹窗

后端：

- config 增加 `trading_mode` / `live_enabled`（默认 false）
- 新增 `GET /trading/mode`
- signals confirm 支持 mode 字段并校验；live 未启用时返回 403
- `execution/live.py` 抽出适配器接口（place_order/get_account/get_positions），保留未实现

验收：

- `npm run build` 通过；`pytest` 通过
- 前端切换模式、刷新后保持；live 不可用时置灰
- `confirm(mode=live)` 在后端被 403 拦截；audit 记录模式切换

### Phase 1（P1 训练能力：模拟盘增强 + 策略优化模块）

后端（模拟盘训练）：

- `/paper/reset`（重置账户）；初始资金可配置
- 绩效统计接口（复用扩展后的 strategies/metrics.py）

后端（策略优化模块，借鉴 EP004 方法论）：

- 新增 `strategies/optimize.py`：统一目标函数 `-(valid_sharpe - 0.5*max(0, train_sharpe - valid_sharpe))` + 最低交易数守卫；搜索全量试验记录导出；DSR 联动（trial valid_sharpe 方差）；平台/成簇选参建议
- `metrics.py` 补齐 sortino / calmar / profit_factor / sharpe_net_of_costs / turnover_per_year / 多空盈亏
- `alpha_beta_decompose()`：逐日权益回归大盘 → beta/R²/alpha/净敞口
- `lookahead_check()`：全量 vs 截断对照（借鉴 factor_causality_check 思路）
- API：`POST /backtest/optimize`、`GET /backtest/optimize/{id}`；`optimization_runs` 表（alembic 迁移）
- 数据隔离纪律：训练期/验证期/留出期切片，留出期永不参与优化

前端：

- 模拟盘卡片显示绩效（收益/回撤/胜率/夏普/回撤）；重置按钮 + 确认

测试：

- 未来函数回归测试：PaperEngine `_next_open` 与策略信号全量 vs 截断对照

验收：

- 重置后净值/持仓归零；绩效指标与回测口径一致
- 优化模块输出：最佳参数 + VALID 指标 + DSR + 全量试验 JSON；留出期指标独立揭盲

### Phase 2（P2 实盘通道与高级训练）

后端：

- `/live/*` 独立路由与表（live_account/live_positions/live_orders，alembic 迁移）；RiskEngine 抽象为按账户
- 实盘护栏：`LIVE_ENABLED` 硬开关、二次确认、交易时段校验、熔断后禁单、审计按账户

前端：

- live 账户摘要/持仓/订单页；危险操作高亮
- 训练可选：历史回放/时间加速、多账户（多人训练）

验收：

- live 全流程仅模拟数据可跑；无 `LIVE_ENABLED` 时任何 live 操作 403

### Phase 3（P2 文档同步）

- 文档 Agent：更新 CHANGELOG / README / api.md / architecture.md；会话总结与验证清单

## 6. 参考仓库借鉴落地表

| 借鉴点 | 来源 | 落地位置 |
| ---- | ---- | ---- |
| 模拟盘 = 同一策略不同执行通道 + 可配置初始资金 | EP001/EP004 | 模式设计、/paper/account |
| 三段评测纪律 + 统一费用 | EP003/EP004 | 训练模式绩效统计（P1） |
| 统一目标函数（VALID 打分 + gap 惩罚 + 最低交易数） | EP004 EP004ValidLoss | strategies/optimize.py（P1） |
| 全量试验导出 + DSR 联动 + 平台/成簇选参 | EP003/EP004 | strategies/optimize.py（P1） |
| alpha/beta 归因 + 指标 schema 扩展 | EP004 REPORT/metrics.json | metrics.py / optimize.py（P1） |
| 防未来函数对照测试 | EP004 factor_causality_check | PaperEngine + 策略信号回归测试（P1） |
| 实盘门禁 + 全程 dry-run 合规 | EP001/EP004 | `live_enabled` 硬开关（P0/P2） |
| 诚实报告（不挑最好看结果） | EP003/EP004 | 训练报告模板 |
| 实盘门禁 + 全程 dry-run 合规 | EP001/EP004 | `live_enabled` 硬开关（P0/P2） |
| 诚实报告（不挑最好看结果） | EP003/EP004 | 训练报告模板 |

## 7. 风险与开放问题

1. Q2 实盘券商接入时间点（本期不接，需确认）。
2. Q3 训练是否需要历史回放（影响 P1/P2 范围）。
3. 无鉴权：live 落地前必须加本地授权（密码/系统密钥），单机桌面端也要防误触。
4. 模式切换时机：交易时段内切换是否有订单在途（paper fill_pending 与 live 委托并存）——P0 设计为切换时提示并禁用新操作，不迁移在途单。
5. 1000 元本金下实盘意义：由用户决策，默认仍以模拟盘为主。

## 8. 验证清单（实施后）

P0（必须）：

- [ ] `npm run build` 通过；`pytest` 通过
- [ ] 模式切换器可用、刷新持久化、live 未启用时置灰
- [ ] 离线兜底时交易操作禁用
- [ ] `confirm(mode=live)` 后端 403 + 审计记录

P1（重要）：

- [ ] 模拟盘重置/绩效统计可用；未来函数测试通过
- [ ] 优化模块可用：统一 loss 搜索 + DSR + 全量试验导出 + 平台选参建议
- [ ] 留出期指标独立揭盲（训练/验证/留出三段纪律）

P2（可选）：

- [ ] live 账户链路（占位数据）可展示；护栏全部生效
