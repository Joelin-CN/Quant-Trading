# DATA_BACKEND_RESEARCH - 2026-08-06

> 范围：A 股场内 ETF 免费数据源（含分钟线深度）、新闻情绪数据与模型、回测框架、存储架构、调度与人工确认流程。

## 1. 行情数据源对比（免费）

| 来源 | ETF 日线 | ETF 分钟线 | 实时行情 | 风险点 |
| ---- | ---- | ---- | ---- | ---- |
| akshare（东财源） | 可用：`fund_etf_hist_sina`（日线）、`fund_em_etf_fund_daily`；分钟线 `fund_etf_hist_min_em` | 1/5/15/30/60 分钟，支持 qfq/hfq，可传起止日期；**实际深度需 P1 探测**（社区反馈东财分钟线历史有限，1 分钟约最近数日） | `fund_etf_spot_em` 全市场实时快照（含 IOPV、资金流） | 接口随上游变动、反爬限流；需固定版本 + 重试 + 限速 |
| 东方财富直连 | push2his kline（klt=101 日/周/月全量） | push2his kline（klt=1/5/15/30/60） | push2 push2delay | 限流：push2 约 3-4 请求/秒/IP，push2his 约 20-25 请求/IP（Apify 实测说明） |
| baostock | **无 ETF 数据**，且社区反馈维护停滞 | 仅 A 股 5/15/30/60 分钟 | 无 | 排除 |
| efinance | 东财封装，ETF 支持 | 东财分钟线封装 | 支持 | 与 akshare 重叠，作备用 |

来源：akshare ETF 文档 https://deepwiki.com/akfamily/akshare/4.4.1-etf-and-lof-funds ；使用示例 https://juejin.cn/post/7490701078721757203 ；baostock 官网 https://baostock.com/ （分钟线仅 A 股）；社区讨论 https://global.v2ex.co/t/913150 ；东财限流 https://apify.com/nexgendata/china-etf-flow-tracker/input-schema ；efinance https://github.com/Micro-sheep/efinance 。

### 关键结论：分钟线深度
- 免费源无法提供 5 年完整 ETF 1 分钟历史（2023 年 V2EX 讨论与社区实测均指向这一点）。
- **应对策略**：① 回测以日线为主（日线 5 年+ 完整可得）；② 项目启动后每日增量自建分钟库（东财 klt=1 每日收盘后全量拉最近可用区间，落 parquet，长期累积）；③ 分钟线用于盘中信号确认与日内分析；④ P1 首周做"数据源探测任务"，实测 1/5/15/30/60 分钟各周期的真实深度与断点，据此定稿采集策略。

## 2. 新闻情绪数据与模型

| 来源 | 接口/说明 | 限制 |
| ---- | ---- | ---- |
| 东财个股新闻 | akshare `stock_news_em`：按标的关键词返回东财资讯，当日最近约 20 条 | 每标的当日 20 条，需每日定时增量入库 |
| 财联社电报 | akshare `stock_info_global_cls`（7x24 快讯）；2026 年 6 月社区反馈老接口下线、RSSHub 等社区方案在维护 | 接口易变，需做降级：失败时退回东财/新浪 |
| 新浪财经 | 滚动新闻/搜索接口，作备用源 | 需要自解析 |

来源：stock_news_em 说明 https://cloud.tencent.cn/developer/article/1799131 ；财联社电报接口现状 https://openeuler.csdn.net/6a26b2fb10ee7a33f279650f.html 、接口汇总 https://www.xiaohongshu.com/discovery/item/69ee01c80000000035027ab6 。

### 情感分析模型

| 方案 | 说明 | 成本/风险 |
| ---- | ---- | ---- |
| yiyanghkust/finbert-tone-chinese（HuggingFace） | 基于 bert-base-chinese 微调的中文金融情感三分类，测试准确率 0.88 | 需 transformers + torch CPU（约 2GB 依赖），CPU 批量推理可接受（每日数百条新闻） |
| SnowNLP | 轻量，无需大依赖 | 金融语料针对性弱，仅作降级 |
| 规则词典（负面关键词计数） | 零依赖，可解释 | 精度有限，作兜底 |

来源：https://huggingface.co/yiyanghkust/finbert-tone-chinese ；中文金融新闻 FinBERT 框架论文 https://ieeexplore.ieee.org/abstract/document/10699096 。

**推荐**：主用 FinBERT-Chinese（torch CPU），SnowNLP/词典为降级链路；模型输出映射为 [-1, 1] 情绪分并每日聚合（按新闻条数加权）。

### 市场结构代理情绪（P0 主方案，不依赖 NLP）

| 分项 | 免费接口（akshare） | 说明 |
| ---- | ---- | ---- |
| 涨跌停/炸板 | 涨停/跌停池接口 | 市场级情绪核心指标 |
| 涨跌家数占比 | 全市场快照聚合 | 上涨/下跌家数比 |
| 成交活跃度 | `fund_etf_spot_em` 聚合 | 全市场成交额相对 20 日均值 |
| 新高/新低 | 行情聚合计算 | 创 60 日新高的家数占比 |
| 北向资金 | 沪深港通接口 | 外资流向分项 |
| 热度榜 | `stock_hot_rank_em` 等 | 人气排名分项 |
| 全球财经快讯 | `stock_info_global_em` | 宏观快讯文本（供词典打分） |
| 千股千评 | `stock_em_comment` | 个股级评分（ETF 覆盖有限，作辅助） |

综合情绪指数（权重可调，默认）：**新闻文本情绪 40% + 市场结构情绪 40% + 热度 20%**。新闻打分一期用中文金融情感词典（如 SentimentDictionaries/CFSD，零依赖），二期用 FinBERT 复核。

来源：恐慌贪婪指数框架 https://github.com/Quantify-hp/Market-sentiment-index （其依赖 tushare 积分，本项目改用免费接口）；东财论坛情绪完整管线 https://github.com/ZijianWang1125/Stock-Market-Sentiment-Analysis （P2 参考）；多源新闻聚合 https://github.com/Howe813/QuickFinews 、https://github.com/fleetinglife/levistock ；金融情感词典 https://github.com/jqyaoxjtu/SentimentDictionaries 。

## 3. 回测框架对比

| 框架 | 优点 | 缺点 | 结论 |
| ---- | ---- | ---- | ---- |
| 自研轻量引擎（pandas） | 完全掌控 100 份整数手、T+1、最低佣金 5 元、滑点、walk-forward；代码量约 300-500 行 | 需要自己保证正确性（用基准测试交叉验证） | **首选** |
| vectorbt | 参数扫描极快（百万级订单毫秒级） | 学习曲线陡，自定义成交规则麻烦 | 可选：仅用于参数网格扫描加速 |
| backtrader | 事件驱动、成交撮合真实 | 参数扫描慢 60 倍左右，社区维护放缓 | 备选 |

来源：框架对比 https://pineify.app/resources/blog/backtrader-vs-vectorbt-vs-pineify-python-trading-framework-comparison-guide 、https://dev.to/pickuma/quantconnect-vs-backtrader-vs-vectorbt-which-to-start-with-in-2026-4954 。

## 4. 存储架构

- 遵循 AGENTS.md："行情、回测、日志统一放 `data/`，不入库"。
- **行情文件**：日线/分钟线存 `data/market/` 下 parquet（按 symbol/period 分文件），分析用 pandas/DuckDB 读取。
- **MySQL 只存结构化业务数据**：ETF 池元数据、参数、信号、订单、模拟盘持仓、新闻正文与情绪分、回测运行记录、审计日志。
- 数据量估算：5 只 ETF × 5 年日线 ≈ 6 千行，微不足道；1 分钟线若每天累积：5 只 × 240 根/日 ≈ 1 万行/日 ≈ 3 年约 500 万行 parquet（每行约 60B，约 300MB），完全可承受。
- 参考：parquet + DuckDB 本地行情数仓模式 https://github.com/joemccann/market-data-warehouse 。

## 5. 调度与人工确认流程

- 调度：FastAPI 进程内嵌 APScheduler（长期运行），三类任务：① 收盘后（15:35）增量采集行情 + 新闻；② 收盘后策略计算生成次日信号；③ 盘前 09:15 生成情绪快照与当日风控状态。备选 Windows 计划任务仅作兜底。
- 人工确认流程：信号入库（状态 pending）→ 前端/通知提醒 → 用户在信号页"确认"或"拒绝" → 确认后由模拟盘引擎按次日开盘价撮合（记录审计）→ 拒绝则记日志。实盘接口仅预留 `execution/` 目录与配置位，不接券商。

## 6. 交易成本规则要点（回测输入）

- ETF 免印花税、100 份起买、普通 ETF T+1；佣金主流"万 0.5 全佣 + 最低 5 元/笔"，监管禁止"免五"。
- 回测默认按"万 0.5 + 最低 5 元"（保守）与"万 0.5 无最低"（乐观）双档执行，参数面板可改。
- 来源：中山证券费率 https://www.zszq.com/tzzyd/article/9upFqTF7 ；佣金答疑 https://licai.cofool.com/ask/vipqa_7212445_42211782.html 。

## 7. 结论摘要

- 数据：akshare（东财）为主、直连东财为辅，baostock 排除；分钟线深度需 P1 探测，回测以日线为主、分钟线自建累积。
- 情绪：P0 用"市场结构代理 + 新闻词典打分"合成综合情绪指数（新闻 40% + 市场结构 40% + 热度 20%，权重可调）；P1 用 FinBERT-Chinese 升级新闻打分，SnowNLP/词典兜底；东财个股新闻 + 全球快讯 + 财联社电报（带降级）。
- 回测：自研轻量引擎 + 可选 vectorbt 加速扫描；成本双档敏感性必做。
- 存储：行情 parquet 于 data/，结构化业务数据入 MySQL；APScheduler 内嵌调度 + 信号人工确认流程。
