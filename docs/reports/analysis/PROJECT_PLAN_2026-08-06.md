# 项目总体实施计划 - 2026-08-06（待用户批准）

> 本文档为 A 股 ETF 低频量化平台（1000 元本金、场内 ETF、模拟盘）的总体规划。批准前不写任何业务代码、不做任何 git 提交。

## 1. 目标与已确认决策

| 决策点 | 结论 |
| ---- | ---- |
| 交易执行 | 只做自动出信号 + 模拟盘验证；实盘接口仅保留占位（execution/ 目录 + 配置位） |
| 策略方向 | 由调研确定（见策略报告），历史数据验证收敛后才定默认参数 |
| 数据源 | 仅免费源：akshare / 东方财富 / 新浪；baostock 无 ETF 数据，排除 |
| 自动化 | 全流程自动化（采集→信号→风控→提醒），下单前人工确认 |
| 数据粒度 | 低频交易，历史数据用分钟线；实际交易频率 ≤1 次/日。**现实约束**：免费源无 5 年 ETF 分钟线历史，回测以日线为主，分钟线自建累积（详见 8.2 开放问题） |
| 风控参数 | 默认：单只 ≤60%、单只 -8% 止损、总账户 -15% 熔断；全部可调、持久化 |
| 通知 | 默认应用内通知 + 日志，预留微信/钉钉/邮件接口 |
| 参数面板 | 策略 + 风控 + 数据参数全部可调、可持久化 |
| 持仓/池子 | 默认候选池 8 只（510300/510500/159915/588000/512890/518880/511010/513100），最多同时持仓 2 只；均可配置（待用户确认池子口径） |

## 2. 调研结论摘要

详细依据见三份报告：
- [策略调研报告](STRATEGY_RESEARCH_2026-08-06.md)
- [前端调研报告](FRONTEND_RESEARCH_2026-08-06.md)
- [数据与后端调研报告](DATA_BACKEND_RESEARCH_2026-08-06.md)

核心结论：主策略"双动量 + 趋势过滤"（池内动量排序 + 20 日均线过滤，含 Top2/Top3 缓冲与大盘过滤，空仓允许）；前端 K 线用 lightweight-charts、情绪图用 ECharts；自研轻量回测引擎 + walk-forward 收敛验证（含 DSR/PSR 与蒙特卡洛诊断）；行情存 data/（parquet），MySQL 只存业务结构数据；情绪指数分两级落地（P0 市场结构 + 词典，P1 FinBERT）；成本按"万 0.5 + 最低 5 元/笔"保守档验证——1000 元资金下交易成本是生命线。

## 3. 系统架构总览

```mermaid
flowchart LR
  subgraph 前端 Electron
    UI[React 页面: 行情/情绪/参数/信号]
    STORE[Zustand 状态]
    API[api 层]
  end
  subgraph 后端 FastAPI
    R[api 路由]
    S[services 业务层]
    D[data 采集: 行情/新闻]
    STR[strategies 回测与信号]
    RISK[risk 风控]
    EX[execution 模拟盘/占位]
    W[workers 调度]
  end
  subgraph 存储
    P[(data/ parquet 行情)]
    M[(MySQL 业务表)]
  end
  UI --> STORE --> API --> R
  R --> S
  S --> D
  S --> STR
  S --> RISK
  S --> EX
  W --> D
  D --> P
  S --> M
  W --> M
```

数据流（日循环）：收盘后采集（行情+新闻）→ 清洗落盘/入库 → 情绪计算 → 策略计算次日信号 → 风控校验 → 信号入库 pending → 前端提醒 → 用户确认 → 模拟盘撮合（次日开盘价）→ 审计日志 + 通知。

## 4. 数据库设计（MySQL，Alembic 迁移）

| 表 | 用途 | 关键字段（示意） |
| ---- | ---- | ---- |
| etf_pool | 候选池 | symbol, name, category, enabled, weight |
| params | 参数持久化 | group, key, value, version, updated_at |
| signals | 交易信号 | trade_date, symbol, action, score, status(pending/confirmed/rejected), created_at |
| orders | 模拟盘订单 | signal_id, side, price, qty, fee, status, confirmed_at |
| paper_positions | 模拟盘持仓 | symbol, qty, avg_cost, stop_loss_price, updated_at |
| news_articles | 新闻原文 | source, title, content_hash, url, published_at |
| sentiment_scores | 情绪聚合 | symbol（'ALL' 全网 / 具体 ETF 池级）, date, score, pos, neu, neg, news_count |
| backtest_runs | 回测运行记录 | params_json, result_json, cost_scenario, status, created_at |
| audit_logs | 审计 | user_action, detail, created_at |

行情数据（日线/分钟线）不落库，存 `data/market/*.parquet`。

## 5. 接口设计（FastAPI REST）

| 模块 | 端点 | 说明 |
| ---- | ---- | ---- |
| 行情 | GET /market/bars?symbol=&period=&start=&end= | OHLCV（分钟/日/周/月聚合） |
| 行情 | GET /market/quote?symbol= | 实时快照（盘中使用） |
| 情绪 | GET /sentiment?symbol=&days= | 情绪分数时间线 + 正负占比 |
| 参数 | GET/PUT /params | 分组参数读写（含校验 + audit） |
| 信号 | GET /signals?status= | 信号列表 |
| 信号 | POST /signals/{id}/confirm | 人工确认/拒绝 |
| 回测 | POST /backtest/run | 提交回测（参数可覆盖） |
| 回测 | GET /backtest/results/{id} | 绩效指标 + 曲线数据 |
| 风控 | GET /risk/status | 当前仓位/止损/熔断状态 |
| 系统 | GET /health | 健康检查 |

## 6. 前端页面设计

| 页面 | 内容 |
| ---- | ---- |
| 行情页（仪表盘） | lightweight-charts K 线；时间尺度按钮：近1周/1月/3月/半年/1年 + 周期切换（1/5/15/30/60 分钟、日/周/月）；标的切换（池内下拉） |
| 情绪页 | 0-100 综合情绪仪表 + ECharts 情绪面积图（全网/池内切换）+ 情绪-价格叠加曲线 + 每日新闻条数与正负占比 + 热词云、极端情绪高亮 |
| 参数页 | 分组表单（策略/风控/数据），保存到后端 + 本地缓存；风控参数实时校验 |
| 信号页 | 待确认信号卡片（标的/动作/理由/预估成本），确认/拒绝按钮；模拟盘持仓与订单历史 |

## 7. 分阶段执行计划

### Phase 0：工程基础（预计 3-5 个工作日）
- 后端：pyproject.toml（akshare/pandas/pyarrow/APScheduler/transformers 等依赖按需锁版）、FastAPI 应用入口、pydantic-settings 配置、SQLAlchemy 引擎 + Alembic 初始化、health 接口、pytest 骨架。
- 前端：Vite + Electron + React + TS 脚手架、main/preload/renderer 三层 IPC、基础布局与路由、electron-builder 配置。
- 验收：`npm run build` 通过、`pytest` 通过、`uvicorn` 启动返回 /health 200、MySQL 迁移可执行。

### Phase 1：数据管线（预计 5-7 个工作日）
- 数据源探测任务（首周）：实测 ETF 日线深度、1/5/15/30/60 分钟真实深度与断点、实时快照、新闻接口稳定性，产出探测报告并定稿采集策略。
- 采集器：日线全量 + 分钟线每日增量落 `data/market/`；新闻采集（东财个股 + 财联社电报 + 降级）；市场结构情绪数据（涨跌停/涨跌家数/成交活跃度/热度榜/北向资金）；新闻词典打分（P0），预留 FinBERT（P1）；清洗与完整性校验（缺失、断点、除权处理 qfq）。
- 入库：etf_pool / news_articles / sentiment_scores 表 + 采集审计。
- 验收：5 只池标的 5 年日线完整；分钟线按探测结论可累积；新闻采集 3 个工作日无中断（含降级路径）。

### Phase 2：回测引擎与策略验证（预计 5-7 个工作日）
- 自研轻量回测引擎（100 份整数手、T+1、双档佣金、滑点、walk-forward）。
- 数据规范：统一后复权、停牌跳过、涨跌停不可成交、整手取整、无未来函数校验。
- 过拟合诊断：DSR/PSR + 蒙特卡洛重采样；月均调仓 ≤4 次硬约束。
- 实现 S1/S2/S3 候选策略；跑参数网格 + 成本敏感性 + 分段稳健性。
- 产出《策略验证与收敛报告》：收敛判定（参数面平坦、样本外扣费年化 > 货币基金 2%）、默认参数定稿。
- 验收：全部验证标准满足才进入 Phase 3；否则回到调研/调参。

### Phase 3：核心功能开发（预计 7-10 个工作日）
- 后端：行情/情绪/参数/信号/回测/风控接口；策略服务接入默认参数；风险引擎（仓位/止损/熔断）；模拟盘执行 + 人工确认；APScheduler 日常任务；通知接口（应用内 + 日志，预留渠道）。
- 前端：四个页面实现 + 时间尺度切换 + 参数持久化 + 信号确认交互。
- 验收：端到端演示——采集→信号→确认→模拟盘成交→情绪/持仓展示；参数修改后信号重算生效；风控触发熔断并通知。

### Phase 4：文档同步与整体验证（预计 2-3 个工作日）
- 文档 Agent 职责：更新 `docs/changelog/CHANGELOG.md`、`README.md`、`docs/design/api.md`、`docs/design/architecture.md`、`docs/design/data.md`、`docs/design/deployment.md`。
- 产出 `docs/sessions/SESSION_LOG_2026-08-06.md` 与 `docs/validation/VALIDATION_AFTER_2026-08-06.md`（P0/P1 清单）。
- 验收：验证清单全部勾选，演示录像/截图存档。

## 8. 风险与开放问题

### 8.1 风险
- 免费数据源接口变动/反爬：采集层必须版本锁定 + 重试 + 多源降级（东财/新浪互备）。
- 新闻接口（财联社）不稳定：已设计降级链路。
- 1000 元下成本敏感：若保守佣金档下策略扣费后不达标，将诚实报告并建议"降频/空仓等待"而非强行交易。
- FinBERT 依赖 torch 体积较大：安装失败时自动降级 SnowNLP。

### 8.2 待用户确认
1. 池子口径："最多 2 只"指**同时持仓最多 2 只**（候选池可多于 2 只）？计划默认候选池 8 只、持仓 ≤2。
2. 分钟线约束：免费源无法提供 5 年 ETF 分钟线历史，回测改以日线为主 + 分钟线自建累积，是否接受？（不接受则需引入 tushare 等付费源，与你"只用免费源"冲突）
3. 佣金假设：默认保守档"万 0.5 + 最低 5 元/笔"做验证，是否接受？（实际佣金可在参数面板调整）

## 9. 协作与提交规范

- 按 AGENTS.md 多 Agent 模式推进：每阶段结束由文档 Agent 同步文档并产出验证清单；**全流程自测模式下，每阶段自测通过并记录后直接进入下一阶段，仅在遇到需要用户拍板的事项时暂停**。
- **上下文 80% 交接规则（强制）**：当上下文窗口使用量达到约 80%（或出现内容被压缩/遗忘迹象）时，立即停止推进新功能，撰写交接文档 `docs/sessions/HANDOFF_YYYY-MM-DD.md`，内容必须包含：当前阶段与进度、已完成工作与验证结果、未完成事项与下一步具体任务、关键文件清单、环境与启动方式、风险与注意事项、待用户决策问题；随后明确告知用户"开新线程并粘贴交接文档继续"，不得在上下文紧张时继续写业务代码或执行 git 操作。
- git 操作（add/commit/push/分支/tag）需用户明确授权后按 Conventional Commits 执行。
- 数据/回测/日志只进 `data/`，不入库、不提交。
