# 系统架构 - architecture.md

## 1. 总览

```mermaid
flowchart LR
  subgraph 前端 Electron
    UI[React 页面: 行情/情绪/参数/信号]
    STORE[Zustand 状态]
    API[api 层 + Mock 降级]
  end
  subgraph 后端 FastAPI
    R[api 路由]
    S[services 业务层]
    D[data 采集: 行情/新闻/结构]
    STR[strategies 回测与信号]
    RISK[risk 风控]
    EX[execution 模拟盘/实盘占位]
    W[workers APScheduler]
  end
  subgraph 存储
    P[(data/market parquet 行情)]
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
  R -. WebSocket /ws .-> UI
```

## 2. 分层与职责

| 层 | 目录 | 职责 | 关键文件 |
| ---- | ---- | ---- | ---- |
| 路由 | `backend/app/api/` | 参数校验、转发、WS | market / sentiment / params / signals / trading / paper / live / backtest / risk / notifications / workers / ws |
| 业务 | `backend/app/services/` | 组合逻辑、审计、通知 | param_service / signal_service / market_service / sentiment_service / backtest_service / optimize_service / live_service |
| 采集 | `backend/app/data/` | 数据源封装、清洗、情绪 | fetchers / collector / store / cleaning / sentiment |
| 策略 | `backend/app/strategies/` | 回测引擎、S0-S3、验证、优化 | backtest / strategies / validation / metrics / optimize |
| 风控 | `backend/app/risk/` | 仓位/止损/熔断（按账户模式） | engine |
| 执行 | `backend/app/execution/` | 模拟盘撮合、实盘适配器占位 | paper / live |
| 调度 | `backend/app/workers/` | APScheduler 任务 | scheduler |
| 数据层 | `backend/app/models/` + `repositories/` | ORM 与 DB 访问 | 15 张表 + ParamRepo |

## 3. 数据流（日循环）

1. 15:35：采集日线（Sina 全量 + qfq）→ parquet；新闻（财联社 + 东财全球快讯）→ MySQL；市场结构（北向/涨跌家数）→ 情绪快照。
2. 收盘后：S1 双动量 + 趋势过滤 + 大盘过滤 + 风控覆盖（止损/熔断）→ 生成次日信号（pending）。
3. 前端/通知提醒 → 用户在信号页确认/拒绝。
4. 确认后模拟盘引擎按次日开盘价撮合（滑点 + 佣金 + 仓位上限），更新持仓/现金/净值。
5. 16:00 记录当日 NAV；所有关键动作写 audit_logs + notifications，WS 推送。

### 交易模式与训练数据流

1. 侧边栏切换 **Mock 交易（模拟盘）/ 真实交易（实盘）**，模式持久化 `qt_trading_mode`；`GET /trading/mode` 同步后端可用性（`LIVE_ENABLED`）。
2. 模拟盘确认 → PaperEngine（T+1 开盘撮合）；实盘确认 → LiveService 占位订单（时段校验 + 熔断禁单 + 按账户审计），无 `LIVE_ENABLED` 一律 403。
3. 优化：`POST /backtest/optimize` 异步线程执行（训练/验证/留出三段），`GET .../optimize/{id}` 轮询状态；留出期永不参与优化。

## 4. 关键设计决策

- **行情不入库**：日线/分钟线 parquet 于 `data/market/`，MySQL 只存业务结构数据。
- **无未来函数**：信号只用 T 日收盘及之前数据，T+1 开盘成交；引擎以单测约束。
- **成本双档**：conservative（万 0.5 + 最低 5 元）与 optimistic（万 0.5 无最低）由 `fee_scenario` 参数切换。
- **降级优先**：数据源失败 → 重试 → 备源 → 中性分项，不阻塞信号生成；前端后端不可达 → Mock 数据可演示。
- **实盘占位**：`app/execution/live.py` 仅保留接口与配置位，不接券商（计划约束）。
- **实盘护栏**：`LIVE_ENABLED` 硬开关、交易时段校验、熔断后禁单、审计按账户；`/live/*` 返回占位数据直至券商适配接入。
- **优化异步化**：`/backtest/optimize` 由 worker 线程执行并落库（status running→done/failed），避免大预算搜索阻塞请求。
- **三段数据纪律**：训练/验证/留出期切片，验证段只选参、留出段独立揭盲；优化默认按低频约束（≤4 次/月）设交易数守卫。

## 5. 扩展点

- 新策略：在 `app/strategies/strategies.py` 实现 `fn(closes, market, params) -> targets`，即可接入引擎与信号服务。
- 新通知渠道：在 `notification_service._channel_placeholders` 后追加微信/钉钉/邮件实现。
- FinBERT（P1）：替换 `app/data/resources/sentiment_lexicon.py` 打分，接口不变。
