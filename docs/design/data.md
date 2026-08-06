# 数据设计 - data.md

## 1. 存储策略

- **行情**（日线/分钟线）：`data/market/` 下 parquet，不入 MySQL。
  - 日线：`data/market/daily/{symbol}.parquet`，列 `date, open, high, low, close, volume, amount`（qfq 前复权）。
  - 分钟线：`data/market/minute/{symbol}_{period}m.parquet`，列 `datetime, open, high, low, close, volume, amount`（增量累积，待东财接口可达后启用）。
- **业务数据**：MySQL `quant_trading`，schema 由 Alembic 管理（初始迁移 `c692b5332633`，后续 `ab3d9f1c2e01` / `c3d4a5b6c7d8`）。
- **回测/日志**：`data/backtest/`、`data/logs/`，不入库。

## 2. MySQL 表

| 表 | 用途 | 关键字段 |
| ---- | ---- | ---- |
| etf_pool | 候选池 | symbol, name, category, enabled, weight |
| params | 参数持久化 | group, key, value(JSON), version |
| signals | 交易信号 | trade_date, symbol, action, score, reason, status(pending/confirmed/rejected/filled) |
| orders | 模拟盘订单 | signal_id, symbol, side, price, qty, fee, status |
| paper_positions | 模拟盘持仓 | symbol, qty, avg_cost, market_price, stop_loss_price |
| paper_account | 模拟盘账户 | initial_capital, cash, equity, nav |
| paper_nav_history | 净值历史 | nav_date, cash, market_value, equity, nav |
| news_articles | 新闻原文 | source, title, content, content_hash(唯一), url, published_at |
| sentiment_scores | 情绪聚合 | symbol('ALL'全网/'POOL'池内汇总/具体代码), score_date, score, pos/neu/neg, news_count, news/structure/heat_score |
| backtest_runs | 回测记录 | params_json, result_json, cost_scenario, status |
| optimization_runs | 策略优化运行 | request_json, result_json, status(running/done/failed) |
| live_account | 实盘账户（占位） | initial_capital, cash, equity, nav |
| live_positions | 实盘持仓（占位） | symbol, qty, avg_cost, market_price, stop_loss_price |
| live_orders | 实盘订单（占位） | signal_id, symbol, side, price, qty, fee, status(demo_pending) |
| audit_logs | 审计 | user_action, detail(JSON), created_at |
| notifications | 应用内通知 | level, title, body, read |

> 模拟盘/实盘完全隔离（独立表）；`optimization_runs.result_json` 保存全量试验记录与留出期揭盲指标。

## 2.1 训练数据切片纪律

- 日线 parquet 按 **训练期 / 验证期 / 留出期** 三段切片；参数只在训练期拟合、验证期选参。
- **留出期永不参与优化**，指标在最佳参数选定后单独揭盲（`holdout_metrics`）。
- 588000 上市于 2020-11，其历史不足 6 年，训练窗口须按上市日期裁剪。

## 3. 数据源（2026-08-06 实测）

| 数据 | 主源 | 状态 | 深度 |
| ---- | ---- | ---- | ---- |
| 日线 | Sina `fund_etf_hist_sina` | ✅ | 8/8 标的，2011-2026 全史 |
| 分红 | Sina `fund_etf_dividend_sina` | ✅ | 5 只标的有分红记录 |
| 新闻 | 财联社电报 + 东财全球快讯 + 东财个股新闻（直连）+ 新浪/同花顺/富途/财经早餐/财新/上海有色 | ✅ | 合计 800-1000 条/日（实测单次 1425 条） |
| 北向/涨跌家数 | `stock_hsgt_fund_flow_summary_em` | ✅ | 4 行/日 |
| 分钟线 | 东财 `fund_etf_hist_min_em` | ❌ 当前网络不可达 | 管线已就绪 |
| 涨停池/热度/快照 | 东财 | ❌ 当前网络不可达 | 重模式探测已实现 |

## 4. 情绪指数（P0）

`综合情绪(0-100) = 新闻词典打分×40% + 市场结构×40% + 热度×20%`（权重存 params 可调）。

- 新闻打分：内置中文金融情感词典（正/负词表，`app/data/resources/sentiment_lexicon.py`），按条数加权聚合。
- 市场结构：北向资金净流入方向 + 全市场涨跌家数；缺项取中性 50。
- P1：FinBERT-Chinese 复核（降级链 SnowNLP / 词典）。

## 5. 关键词提取（0.2.0）

- 主方案：DeepSeek LLM（`deepseek-v4-flash`，OpenAI 兼容 `https://api.deepseek.com/chat/completions`，JSON 输出）——从近 3 天新闻（最多 80 条、截断至 8000 字符）提取 8-15 个去冗余关键词，含重要度（0-100）与情绪倾向。
- 降级方案：内置中文金融词典子串计数（原有 P0 逻辑），无 `DEEPSEEK_API_KEY` 或调用失败时自动切换。
- 缓存：按自然日 + limit 内存缓存 10 分钟。
- 密钥：仅存 `backend/.env`（`DEEPSEEK_API_KEY`），`.env.example` 留空模板。

## 5.1 新闻归属与情绪分类（0.4.0）

- 归属：先按 `ETF_KEYWORDS`（代码/名称/主题词）子串匹配；未归属新闻在配置 DeepSeek Key 时由 LLM 批量分类到 8 只池内 ETF 或 NONE（宁可少归，不要误归）。
- 情绪：单只 ETF 新闻情绪用 DeepSeek 三分类（positive/neutral/negative）按条数加权合成 0-100，失败/无 Key 时降级为词典法；ALL 仍用词典法。
- 缓存：归属与情绪分类均按自然日内存缓存 10 分钟。

## 6. 磁盘容量估算（0.2.0 实测）

当前占用（2026-08-06）：分钟线 3.25MB（40 个 parquet）、日线 1.02MB、`data/` 全目录 4.39MB。

增长估算（分钟线为主）：

- 每交易日每标的增量：1m 240 + 5m 48 + 15m 16 + 30m 8 + 60m 4 ≈ 316 行；8 标的 ≈ 2,528 行/日。
- parquet 列式压缩约 50-80 字节/行 → 约 0.2MB/交易日 → 每年（250 交易日）约 50MB，5 年约 250MB。
- 加日线、新闻、回测结果，5 年总量预计 300-500MB。

结论：对现代磁盘无压力（普通机械盘即可）；`data/` 不入库不提交，可按需归档到 `data/exports/`。
