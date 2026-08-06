# NEWS_PIPELINE_UPGRADE_2026-08-06

## 阶段与内容

### P0 数据源扩容
- 东财个股新闻直连（绕过 akshare `stock_news_em` 的 `\u3000` 正则 bug）：`fetch_news_em_direct(symbol, page_size=50)`，JSONP 动态解析 + `<em>` 清理。
- 接入 6 个已实测源：新浪（20）、同花顺（20）、富途（50）、东财财经早餐（400）、财新（100）、上海有色网（10）。
- 全源 `content_hash` 去重（批内 seen + 批次间 flush，修复同会话重复插入）。

### P1 质量提升
- `ETF_KEYWORDS` 扩充（金价/现货黄金/科创板/高股息/利率债/纳指ETF/创业板指等）。
- `app/data/news_classifier.py`：
  - `classify_symbols`：DeepSeek 对未归属新闻批量归属 8 只 ETF 或 NONE（宁可少归）。
  - `classify_sentiment`：单只 ETF 新闻 DeepSeek 三分类（positive/neutral/negative）→ 0-100 情绪分。
  - 均带 10 分钟按日缓存；无 Key/失败自动降级。
- `sentiment.py`：`backfill_news_symbols` 两段式（关键词 → LLM）；`_snapshot_for` 对单标的情结做 LLM 覆盖。

## 验证

- [x] pytest 27 passed（新增 JSONP 解析、LLM 归属/情绪解析与降级、批内去重相关用例）
- [x] 真实采集：1425 条（全部唯一）；来源分布：eastmoney_global 403 / cjzc 400 / eastmoney_etf 369 / caixin 100 / cls 49 / futu 49 / sina 24 / ths 20 / shmet 11
- [x] 8 只 ETF 归属条数：518880×31、588000×21、159915×13、511010×11、513100×10、510300×5、510500×2、512890×2（无零归属）
- [x] 情绪快照 10 行，单标的情结分由 LLM 三分类驱动（如 518880 news_score=72、510300/588000=90）
- [x] LLM 调用无降级告警（uvicorn 日志）；`/sentiment?symbol=<代码>` 正常返回

## 备注

- 财新无发布时间字段，按采集日计入（已注释说明）。
- 成本：DeepSeek flash 按日批量分类（归属 ~4-6 次调用 + 情绪 8 次调用），单日成本可忽略；有缓存控制。
