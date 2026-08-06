# Market Minute Fix Report - 2026-08-06

## Problem Description

行情看板 1/5/15/30/60 分钟周期无走线，仅日/周/月正常。

## Root Cause

1. `data/market/minute/` 目录不存在——分钟线从未成功采集：采集器主源为东财 `fund_etf_hist_min_em`，而本网络下东财接口被阻断（连接被重置/超时）。
2. 边界小 bug：`GET /market/bars` 对 `end` 参数按"当日 00:00"比较，即使有数据也会把当天的分钟线排除。

## Fix Solution

1. 验证并采用 Sina `stock_zh_a_minute` 作为分钟线主源（1/5/15/30/60 全周期可用，含深市 ETF，datalen=1970 滑动窗口），Eastmoney 降级为备选；新增列归一化（`day`→`datetime`、补齐 `amount`）。
2. 采集 8 只标的 × 5 周期共 40 个 parquet（每文件 1970 行，覆盖至 2026-08-06 盘中）。
3. 修复日期边界过滤：`start`/`end` 改为按日期比较。

## Files Modified

- `backend/app/data/fetchers.py`（fetch_minute 主源切换 + `_normalize_sina_minute`）
- `backend/app/services/market_service.py`（日期边界过滤）
- `backend/tests/test_fetchers.py`（新增归一化单测 2 例）

## Verification Method

- pytest：19 passed（新增 2 例）。
- API 实测：1m=856、5m=173、15m=58、30m=29、60m=15 根（2026-08-03 ~ 08-06），末根为当日盘中。
- 前端无需改动：切换周期即取到数据。

## Impact Analysis

- 行情看板分钟周期恢复正常；分钟线为不复权数据（回测仍用 qfq 日线，不受影响）。
- 每日 15:35 采集任务将按 Sina 增量累积，长期自建分钟库。

## Follow-up: 实时更新（live refresh，同日）

### 问题

分钟/日线视图此前为静态快照（仅采集时/切换时拉取），1min 挡位看到的数据停在上次采集时刻，前端无轮询。

### 方案

- 后端：`GET /market/bars?live=true` —— 分钟周期实时调用 Sina 拉最新并合并进 parquet（`collector.refresh_minute_live`，按 symbol+period 60 秒缓存）；日/周/月周期用分钟数据聚合出当日实时 bar（`_today_bar_from_minute`）。
- 前端：行情页每 60 秒轮询（`document.hidden` 时暂停），并显示"最新K线时间（每 60 秒自动刷新）"。

### 验证

- 1m live：最新 bar 2026-08-06 13:33（当时时钟 13:32）；1d live：出现当日 bar（close 4.691）。
- pytest 20 passed（新增今日聚合单测）；前端 tsc 0 错误、build 通过。

### 说明

- 数据仍为"近实时"（60 秒级），非逐笔 tick；低频场景足够。

### Follow-up 2: 图表时区显示（同日）

用户反馈 1min 挡位"只能看到今早 6 点"的数据，但接口最新数据为 13:33+08:00。根因：lightweight-charts v4 默认时间格式化器基于 UTC（`getUTCFullYear/getUTCMonth/getUTCDate`），13:33 北京 = 05:33 UTC，被显示成"早上 6 点"。

修复：

- 后端 bar 序列化显式携带 `+08:00`（`_fmt_datetime`），时间语义无歧义。
- 前端 `KLineChart` 提供 `localization.timeFormatter`，用 `Intl.DateTimeFormat(..., { timeZone: "Asia/Shanghai" })` 强制按北京时间显示。

验证：Node 实测 2026-08-06T13:33:00+08:00 → 北京时间显示 2026/08/06 13:33（UTC 显示 05:33）；接口返回 `2026-08-06T13:38:00+08:00`；tsc 0 错误、build 通过、界面已重启。
