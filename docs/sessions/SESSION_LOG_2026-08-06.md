# SESSION_LOG - 2026-08-06

## 会话目标

按已批准计划全流程落实 A 股 ETF 低频量化平台（Phase 0-4），每阶段自测通过后直接进入下一阶段。

## 执行过程

### Phase 0 工程基础
- 后端骨架：pyproject.toml（依赖锁版）、pydantic-settings 配置、SQLAlchemy 2.0 + Alembic、12 张业务表模型、/health、pytest 骨架。
- MySQL `quant_trading` 建库 + 初始迁移 `c692b5332633` + seed（8 只池 + 默认参数）。
- 前端脚手架：Vite 6 + Electron 33 + React 18 + TS、main/preload/renderer/shared 四层、electron-builder。
- 验证：pytest 4 用例、alembic upgrade、uvicorn /health 200、npm run build。

### Phase 1 数据管线
- 编写并运行数据源探测脚本（每接口 15-25s 硬超时）：Sina 日线 8/8 全量、分红 5 只；财联社电报/东财全球快讯/北向可用；东财分钟/快照/涨停池/热度不可达（记录原因与降级链）。
- 采集器：日线全量 + qfq 复权落 parquet（8 只，3449/3252/3557/1388/1828/3166/3239/3163 行）；新闻入库 220+ 条（哈希去重）；市场结构 + 情绪快照（综合 65.0，新闻 72.2 / 结构 65.3 / 热度 50）。
- 产出《数据源探测报告》。

### Phase 2 回测与策略验证
- 自研回测引擎（NumPy 向量化）：T+1、整手、双档佣金、滑点、涨跌停不可成交、无未来函数（单测覆盖）。
- S0/S1/S2/S3 策略 + 25 组参数网格 + WFO（3y+1y）+ DSR/PSR + 蒙特卡洛 + 三段稳健性 + 随机基准。
- 结论：**保守佣金档下未收敛**（手续费吞噬全部收益），如实报告并建议降频/空仓/追加本金；模拟盘默认乐观佣金档并标注。
- 产出《策略验证与收敛报告》；测试 8 用例全绿。

### Phase 3 核心功能
- 后端：市场/情绪/参数/信号/模拟盘/回测/风控/通知 API + WebSocket /ws + APScheduler + 风控引擎（仓位 60%/止损 8%/熔断 15%）+ 模拟盘引擎（确认→次日开盘撮合，撮合按仓位上限封顶）。
- 前端：四个页面（lightweight-charts K 线、ECharts 情绪、参数表单、信号卡片/持仓/净值），Zustand + Mock 降级。
- 验证：pytest 13 用例、uvicorn 全端点冒烟、npm run build、run_e2e_demo.py 全链路（采集→情绪→信号→确认→撮合→持仓 500 份/净值 0.989）。

### Phase 4 文档与整体验证
- 更新 README、CHANGELOG、architecture/api/data/deployment 四份设计文档。
- 产出本会话总结与验证清单。

## 关键决策记录

1. 数据源：日线主用 Sina（东财日线本网络不可达）；新闻主用财联社+东财全球快讯；分钟线管线保留待接口恢复。
2. 策略收敛失败按计划预设处理：诚实报告 + 模拟盘用乐观档 + 建议实盘降频/空仓。
3. 模拟盘撮合发现并修复两处缺陷：flush 时序导致估值遗漏、买入未按 60% 仓位封顶。
4. git 未执行任何 add/commit（需用户授权）。

## 下一步建议

- 用户授权后按 Conventional Commits 提交（建议拆分为 docs / feat(backend) / feat(frontend) 等若干提交）。
- 网络条件改善后重跑探测脚本启用分钟线累积；等待 akshare 修复 `stock_news_em` 正则 bug。
- 如需继续实盘方向：接入券商接口（execution/live.py 占位）、追加本金后复验策略收敛。

### 量化审查轮（下午）

- 用户要求审查后端量化逻辑并检索开源参考（GitHub / Google Scholar / Google），下载到 `references/`，跑通数据链路验证后吸收。
- 计划按 4 个工作包拆分给独立 Agent；协作通道 7 次投递均失败（子 Agent 收不到任务正文），按 AGENTS.md 容错由主持人接管，任务边界记录在 `docs/reports/updates/QUANT_REVIEW_UPDATE_2026-08-06.md`。
- 完成：下载 7 仓库 + 4 份论文/研报；审查 `strategies/services/risk/execution`；`pytest` 28 passed；`run_validation.py` 复现保守档未收敛（S0 -24.7% / S1 -29.3% / S2 -26.8% / S3 -26.6%）。
- 关键发现：回测未接风控 overlay（与模拟盘不一致）、停牌估值漏算、WFO 无 warm-up、DSR 用样本内序列且公式未用 trial 方差、`_rank_top` 保留顺序缺陷、`gross_annual_return` 字段名误导、通知中文乱码。
- 产出：`docs/reports/analysis/BACKEND_QUANT_REVIEW_2026-08-06.md`（问题清单 + Phase A-D 重构建议 + 待决策项）。
- 未实施重构，等待用户确认优先级；git 未执行任何 add/commit。

### 量化重构轮（晚，0.5.0）

- 用户决策：1) 成本主口径改为“万 0.5 无最低”；2) 依次完成 Phase A-D；3) Phase C 外部参考策略暂不引入。
- 用户要求派全新 Agent：新 spawn ref_digest / bug_evidence / cost_sensitivity 三个子 Agent，仍全部收不到任务正文（通道故障确认与 Agent 新旧无关），由主持人接管执行。
- Phase A：回测接入风险 overlay（60%/8%/15%）、停牌 ffill 估值、`_rank_top` 修复、移除 `gross_annual_return`、单边换手口径。
- Phase B：WFO warm-up + OOS 链式统计、DSR trial 方差、PBO/CSCV、随机基准 100、约束可行域选参。
- Phase C：仅内化约束过滤，外部方案（月度等权/日内动量/防守资产）暂缓。
- Phase D：run_validation CLI、参数交叉校验、validation 单测、schema_version=2、版本 0.5.0。
- 验证：pytest 39 passed；npm run build 通过；run_validation 约 160s；S1 OOS 年化 +4.62%、PBO 0.24、熊市回撤 -15.7%、约束达标；邻域平坦度 25.6% 未达标 → 未完全收敛，如实记录。
- git 未执行任何 add/commit。

### 交易模式 + 后端训练能力轮（深夜，Phase 0-3）

- 用户审核通过"交易模式（模拟盘/实盘）+ 后端训练能力"计划（Q1~Q5 全部确认），要求按 Phase 0→1→2→3 分批实施、每批验证后汇报，并授权最后一轮全自动执行 + 推送到云端。
- Phase 0（模式骨架）：`trading_mode` / `live_enabled` 配置；`GET /trading/mode`；信号确认携带 `mode`（实盘未启用 403 + 审计）；`LiveBroker` 适配器接口；前端 `useTradingModeStore`（`qt_trading_mode` 持久化）+ 侧边栏切换器 + 账户摘要卡片 + 离线禁用交易按钮；vitest 单测 8 个。
- 用户反馈两点：①训练数据须至少覆盖 6 年（实测日线 8 标的覆盖 5.7-14.7 年，7/8 满足 6 年，588000 受上市日期限制）；②未看到"mock/真实交易"切换按钮（DOM 取证确认已渲染，原因是旧窗口/构建；随后按用户要求把标签改为 **Mock 交易 / 真实交易**）。
- Phase 1（训练能力）：`/paper/reset`（可配置初始资金）、`/paper/performance`；指标扩展（sortino/calmar/profit_factor/sharpe_net_of_costs/turnover_per_year/long_short_pnl）；`strategies/optimize.py`（统一目标函数 + 交易数守卫 + 全量试验 + DSR + 平台/成簇选参 + 留出期揭盲 + `alpha_beta_decompose` + `lookahead_check`）；`/backtest/optimize` + `optimization_runs` 表；前端绩效卡片 + 重置二次确认。
- 优化轮（用户要求）：`/backtest/optimize` 改**异步**（worker 线程 + 状态轮询）；交易数守卫默认校准低频口径（train≥20 / valid≥12）；DSR 增强（`dsr_argmax` / `valid_sharpe_percentile` / `train_valid_corr` / `elapsed_seconds`）；修复 `dsr` 平坦曲线 NaN。
- Phase 2（实盘占位与护栏）：`/live/status|account|positions|orders|performance`（无 `LIVE_ENABLED` 一律 403）；`live_account/live_positions/live_orders` 表；交易时段校验、熔断禁单、审计按账户；`RiskEngine` 按账户模式；实盘确认二次确认（前端）+ 占位订单。
- Phase 3（文档同步）：更新 CHANGELOG / README / api / architecture / data / deployment；新建 Phase 2 更新记录、会话总结（追加本节）、验证清单追加。
- 验证：后端 pytest **57 passed**；前端 `npm test` 8 passed、`npm run build` 通过；冒烟覆盖 /trading/mode、/paper/reset、/paper/performance、/backtest/optimize（异步轮询）、/live/*（占位与护栏）。
- 协作通道：本轮尝试分发后端/前端子 Agent 两次均收不到任务正文（与既往记录一致），由主持人直接实施。
- git：用户明确授权推送，按 Conventional Commits 提交后 `git push origin main`。
