# 接口设计 - api.md

Base URL：`http://127.0.0.1:8000`；全部 JSON；WebSocket：`ws://127.0.0.1:8000/ws`。

## 系统

| 方法 | 路径 | 说明 |
| ---- | ---- | ---- |
| GET | /health | 健康检查：`{status, app, version, database, time}` |
| GET | / | 应用信息 |

## 行情

| 方法 | 路径 | 说明 |
| ---- | ---- | ---- |
| GET | /market/bars?symbol=&period=&start=&end=&live=true | OHLCV；period ∈ 1m/5m/15m/30m/60m/1d/1w/1M；`live=true` 时分钟周期实时从 Sina 拉最新并合并（60s 缓存），日/周/月用分钟聚合出当日实时 bar；响应 `{symbol, period, bars:[{datetime,open,high,low,close,volume}]}` |
| GET | /market/quote?symbol= | 最新收盘快照：`{symbol,name,price,change_pct,volume,updated_at}` |

## 情绪

| 方法 | 路径 | 说明 |
| ---- | ---- | ---- |
| GET | /sentiment?symbol=ALL\|POOL\|代码&days=30 | 情绪时间线：`{symbol, points:[{date,score(0-100),pos,neu,neg,news_count}]}`；symbol=ALL 全网 / POOL 池内汇总（8 只均值）/ 具体代码（如 518880）查看单只 ETF |
| GET | /sentiment/words?symbol=ALL\|POOL\|代码&limit=30 | 关键词：`[{word,value,sentiment?}]`（sentiment ∈ positive/negative/neutral）；`symbol` 决定词云范围（ALL=全网 / POOL=全部已归属 ETF 新闻 / 具体代码=该 ETF 专属新闻）；提取方式见响应头 `X-Keyword-Method`（llm=DeepSeek 提取 / lexicon=词典降级）；按 symbol+日期缓存 10 分钟 |

## 参数

| 方法 | 路径 | 说明 |
| ---- | ---- | ---- |
| GET | /params | `{version, groups:{strategy,risk,data,sentiment}}` |
| PUT | /params | 更新（校验范围/类型，version+1，写审计）；失败 422 |
| POST | /params/reset | 恢复默认参数 |

## 交易模式

| 方法 | 路径 | 说明 |
| ---- | ---- | ---- |
| GET | /trading/mode | `{current: "paper"\|"live", available: ["paper", "live"], live_enabled: bool}`；`live_enabled=false` 时 available 仅含 paper |

## 信号

| 方法 | 路径 | 说明 |
| ---- | ---- | ---- |
| GET | /signals?status=pending\|confirmed\|rejected\|filled\|all | 信号列表 |
| POST | /signals/{id}/confirm | body `{decision: confirm\|reject, mode?: "paper"\|"live"}`（mode 默认 paper）；实盘未启用 403；实盘已启用走占位订单（交易时段外/熔断时 403）；已处理返回 409 |

## 模拟盘

| 方法 | 路径 | 说明 |
| ---- | ---- | ---- |
| GET | /paper/account | `{initial_capital,cash,equity,nav}` |
| GET | /paper/positions | 持仓（含浮盈/止损价） |
| GET | /paper/orders | 成交记录 |
| GET | /paper/equity | 净值曲线：`[{date,equity,cash,nav}]` |
| GET | /paper/performance | 净成本绩效：收益/回撤/胜率/夏普/换手/多空盈亏等（复用 compute_metrics） |
| POST | /paper/reset | body `{initial_capital?}`；清空持仓/成交/净值历史并重置账户（默认 1000），写审计 |

## 实盘（占位，LIVE_ENABLED 门禁）

| 方法 | 路径 | 说明 |
| ---- | ---- | ---- |
| GET | /live/status | `{enabled, demo: true, broker: "placeholder"}` |
| GET | /live/account | `{initial_capital, cash, equity, nav, demo}`（确保演示账户存在） |
| GET | /live/positions | 实盘持仓（占位表） |
| GET | /live/orders | 实盘订单（占位表，确认信号后产生 demo_pending 记录） |
| GET | /live/performance | 实盘绩效（占位，接入券商前返回 `{}`） |

> 未设置 `LIVE_ENABLED=true` 时，任何 `/live/*` 与 `mode=live` 的操作均返回 403。交易时段校验：工作日 09:30-11:30 / 13:00-15:00（Asia/Shanghai）。

## 回测

| 方法 | 路径 | 说明 |
| ---- | ---- | ---- |
| POST | /backtest/run | body `{params_overrides?, cost_scenario?}` → `{run_id}`（同步执行） |
| GET | /backtest/results/{id} | `{metrics, equity_curve, trades, status}` |
| POST | /backtest/optimize | body `{param_space, budget, train_start/end, valid_start/end, holdout_start/end?, seed, penalty, min_train_trades, min_valid_trades, params?, cost_scenario, strategy}` → `{run_id}`（**异步**，worker 线程执行） |
| GET | /backtest/optimize/{id} | `{run_id, status: running\|done\|failed, result}`；result 含 best_params / train+valid+holdout 指标 / dsr / dsr_argmax / selection（平台-尖峰）/ trials（全量试验 JSON） |

> 0.5.0 起：默认成本档为 `optimistic`（万 0.5 无最低），`conservative` 作为压力测试；回测引擎默认开启风险 overlay（单只 ≤60%、止损 -8%、熔断 -15%），结果新增 `schema_version`（当前 2）与 `risk_overlay` 字段；原 `gross_annual_return` 字段已移除。

## 风控 / 通知 / 任务

| 方法 | 路径 | 说明 |
| ---- | ---- | ---- |
| GET | /risk/status?mode=paper\|live | 风控参数 + 持仓 + 熔断状态 + 提示（按账户模式计算；live 未启用返回 403） |
| GET | /notifications?limit= | 应用内通知 |
| POST | /notifications/{id}/read | 标记已读 |
| POST | /workers/run?job=collect\|sentiment\|signals\|fill_pending\|nav | 手动触发任务（演示/排障） |
| WS | /ws | 推送：`{type: signal_new\|signal_status\|notification\|sentiment_update, ...}` |

## 错误约定

- 400：参数错误；403：实盘未启用 / 交易时段外 / 熔断禁单；404：资源不存在；409：状态冲突；422：参数校验失败。
- 错误响应：`{"detail": "..."}`。
