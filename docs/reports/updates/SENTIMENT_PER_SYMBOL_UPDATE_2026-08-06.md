# SENTIMENT_PER_SYMBOL_UPDATE - 2026-08-06

## 背景

情绪监控面板此前只有"全网/池内"两个按钮，且"池内"实际只查 510300（前端写死）；后端 `sentiment_scores` 也仅存 ALL 一行，无法查看池内单只 ETF 的情绪走向。

## 方案

### 后端
- `app/core/defaults.py`：新增 `ETF_KEYWORDS`（8 只 ETF 的代码/名称/主题关键词，如 518880→黄金、513100→纳指/纳斯达克）。
- `app/data/sentiment.py`：
  - `tag_news_symbol`：把全球快讯按关键词归属到具体 ETF（代码优先，其次主题词）；`backfill_news_symbols` 对存量无归属新闻做回填（幂等）。
  - `news_score_frame` 支持按 symbol 过滤；`compute_sentiment_snapshot` 每次写入 ALL + POOL（8 只均值）+ 8 只 ETF 共 10 行。
- `app/data/collector.py`：新入库新闻自动打标（symbol 为空时）。

### 前端
- 情绪页选择器：全网 / 池内汇总 / 8 只 ETF 任意切换。
- 情绪-价格叠加：改用所选 ETF 的真实日线收盘价（对齐情绪日期，向前填充；ALL/POOL 不叠加价格）。
- 情绪数据 <2 天时显示"逐日累积中"提示。

## 验证

- [x] pytest 22 passed（新增 2 例：新闻打标、逐标的快照落库 ALL/POOL/8 ETF）
- [x] 前端 tsc 0 错误、npm run build 通过
- [x] 版本号 0.2.0 → **0.3.0**（MINOR），CHANGELOG/api.md/data.md 已同步
- [ ] 真实数据验证：重启后端后触发情绪任务，检查 `/sentiment?symbol=518880` 返回单只数据（见后续执行）

## 说明

- 单只 ETF 情绪主要由"能归属到该标的的新闻"驱动（新闻 40%），市场结构/热度为共享分项；无归属新闻时取中性 50。
- 历史情绪仍从项目启动日（2026-08-06）起累积，无法回填更早（免费源无历史新闻全量）。

## 追加（热词云按标的，同日）

- `/sentiment/words?symbol=`：ALL=全网、POOL=全部已归属 ETF 新闻、具体代码=该 ETF 专属新闻；缓存键含 symbol。
- 前端切换标的时同步请求对应词云；无关键词时显示"该标的暂无专属新闻关键词"。
- 实测：ALL=农业板块/涨停/种子板块；POOL=黄金/上涨/贵金属；518880=黄金/金价上涨/美联储降息预期；588000=科创板/半导体/ETF；510300=ETF资金流入/中小盘风格/指数增强策略。
