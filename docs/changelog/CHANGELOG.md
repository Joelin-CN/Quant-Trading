# Changelog

版本变更历史，遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 格式，版本号遵循语义化版本（见 AGENTS.md）。

## [Unreleased]

### Added
- **交易模式骨架（Phase 0）**：全局"模拟盘 / 实盘"模式（前端 `qt_trading_mode` 持久化 + 侧边栏切换器，标签为 **Mock 交易 / 真实交易**）；`GET /trading/mode`；信号确认携带 `mode`，实盘未启用返回 403 + 审计；`LiveBroker` 适配器接口占位。
- **模拟盘训练增强（Phase 1）**：`POST /paper/reset`（可配置初始资金，默认 1000）、`GET /paper/performance`（净成本绩效：收益/回撤/胜率/夏普/换手/多空盈亏）。
- **策略优化模块（Phase 1，借鉴 EP004）**：`POST/GET /backtest/optimize`（异步线程执行 + 状态轮询）；统一目标函数 `-(valid_sharpe - 0.5*max(0, train-valid))` + 最低交易数守卫（低频口径默认 train≥20 / valid≥12，可配置回 EP004 的 30/50）；全量试验 JSON + DSR（trial valid_sharpe 方差）+ 平台/成簇选参（argmax vs 邻域中位数）+ 留出期独立揭盲；`alpha_beta_decompose` / `lookahead_check`（未来函数自动检测）。
- **指标扩展**：`sortino / calmar / profit_factor / sharpe_net_of_costs / turnover_per_year / long_short_pnl`。
- **实盘通道占位与护栏（Phase 2）**：`/live/status|account|positions|orders`（无 `LIVE_ENABLED` 一律 403）；交易时段校验（09:30-11:30 / 13:00-15:00 CST）、熔断后禁单、审计按账户；`live_account / live_positions / live_orders` 表；`RiskEngine` 抽象为按账户（paper/live）；实盘信号确认二次确认（前端）+ 占位订单记录。
- **前端**：模拟盘绩效卡片 + 重置账户（二次确认）；实盘危险操作高亮；vitest + happy-dom 单测（`npm test`，8 用例）。

### Changed
- 后端 pytest 配置增加 `norecursedirs`（references / data / frontend / node_modules 等），避免 `references/` 下开源仓库的测试文件被 pytest 收集导致 CI 失败
- 优化任务的交易数守卫默认值按项目低频约束（≤4 次/月）校准；`dsr` 对平坦净值曲线不再产生 NaN
- 后端测试增至 **57 passed**；前端新增 vitest 测试脚本

### Added
- `references/` 参考库扩充：7 个开源仓库（ETF 轮动 × 5、回测稳健性 × 3，其中 pypbo 两个镜像）与 4 份论文/研报（上财 2020、申万宏源 2025/2026、NBER TSM）；索引见 `references/README.md`
- 后端量化审查与重构建议书：`docs/reports/analysis/BACKEND_QUANT_REVIEW_2026-08-06.md`

> 本轮仅审查与资料整理，未发布新版本；重构（Phase A-D）待用户确认后按语义化版本发布。

## [0.5.0] - 2026-08-06

### Changed
- **成本主口径改为“万 0.5 无最低”**：`DEFAULT_PARAMS.strategy.fee_scenario` 默认 `optimistic`（ETF 常见佣金口径），保守档（最低 5 元/笔）保留为压力测试
- **回测引擎接入风险 overlay**：单只仓位 ≤60%、止损 -8%、账户熔断 -15%，默认开启，与模拟盘规则一致；`risk_enabled` 可关闭
- **停牌持仓按最后有效收盘价估值**，未上市前导 NaN 不再污染权益
- **换手口径改为单边**（min(买,卖)/平均权益/年），与基金惯例一致
- 版本升至 **0.5.0**（backend 0.5.0；frontend package.json 同步）

### Added
- **WFO warm-up**：指标在完整历史上计算，消除折叠冷启动偏差；每折输出 OOS 权益
- **PBO/CSCV**：`/validation` 新增 `pbo()`（S=8 默认 70 折）
- **DSR 支持 trial Sharpe 方差**（Bailey & López de Prado 2014）
- PSR/DSR/蒙特卡洛改为基于 WFO OOS 链式权益
- 随机基准默认 100 组；网格与 WFO 选参均加约束可行域过滤（月均 ≤4 次、年换手 ≤30）
- `run_validation.py` CLI：`--cost-scenario` / `--random-n` / `--pbo-splits` / `--params-source` / `--start`
- strategy/risk `max_holdings` 交叉一致性校验（422）
- 回测结果 `schema_version=2` 与 `risk_overlay` 字段
- 新增单测 11 个（风控/估值/rank/换手/DSR/PBO/WFO/参数一致性）

### Fixed
- `_rank_top` 缓冲逻辑 keep-first 缺陷：旧持仓不再顶掉排名更高的新标的
- 移除误导字段 `gross_annual_return`（原返回值实际等于扣费后收益）
- 回测结果 JSON 增加 schema 版本，便于历史兼容

### Removed / Deferred
- Phase C 外部参考策略（月度等权、日内动量、防守资产）按用户指示暂不引入

## [0.2.0] - 2026-08-06

### Added
- **LLM 关键词提取**：`/sentiment/words` 接入 DeepSeek API（`deepseek-v4-flash`，JSON 输出），从近 3 天新闻提取 8-15 个简练去冗余的关键词，并返回情绪倾向（positive/negative/neutral）与重要度（0-100）
- 无 API Key 或调用失败时自动降级为内置金融词典法（原有行为不变），响应头 `X-Keyword-Method` 标识当前提取方式（llm / lexicon）
- 关键词服务带 10 分钟缓存，避免前端轮询重复调用 LLM
- 前端词云按情绪着色（正面红 / 负面绿 / 中性灰）并附图例与提取方式说明

### Changed
- 版本号升至 **0.2.0**（MINOR：向后兼容的功能新增；`/sentiment/words` 响应新增可选 `sentiment` 字段）
- 配置新增 `DEEPSEEK_API_KEY` / `DEEPSEEK_BASE_URL` / `DEEPSEEK_MODEL` / `DEEPSEEK_TIMEOUT`（密钥仅存 `.env`）
- 分钟线数据源：主源切换为 Sina `stock_zh_a_minute`（当前网络下东财不可达），Eastmoney 为备选；1/5/15/30/60 分钟数据可采集与展示
- 行情看板实时性：`GET /market/bars?live=true` 分钟周期按需从 Sina 拉最新并合并（60s 缓存），日/周/月聚合当日实时 bar；前端每 60 秒自动轮询（后台标签页暂停）

### Fixed
- 修复 `GET /market/bars` 分钟线日期边界：`end=当日` 不再把当天分钟线全部过滤掉
- 修复 K 线图时区显示：lightweight-charts 默认按 UTC 格式化时间轴，北京时间的 K 线被显示为相差 8 小时（如 13:33 显示成 05:33）；后端时间串显式带 `+08:00`，前端 `timeFormatter` 强制按 Asia/Shanghai 显示

## [0.3.0] - 2026-08-06

### Added
- **按 ETF 逐只查看情绪**：`/sentiment` 支持 symbol=ALL（全网）/ POOL（池内汇总）/ 具体代码（8 只池内 ETF）
- 新闻自动打标到具体标的：全球快讯按池内关键词（代码/名称/主题词，如"黄金""纳斯达克"）归属到对应 ETF，未归属的新闻只计入全网
- 情绪快照按日持久化 ALL + POOL + 8 只 ETF 共 10 行（`sentiment_scores.symbol` 维度）
- 前端情绪页新增标的/全网/池内选择器；情绪-价格叠加改用所选 ETF 的真实日线收盘价（替代示例假价）
- 情绪数据不足 2 天时显示"逐日累积中"提示

### Changed
- 版本号升至 **0.3.0**（MINOR：向后兼容的功能新增）

## [0.4.0] - 2026-08-06

### Added
- **P0 数据源扩容**：东财个股新闻直连接口（绕过 akshare 1.18.81 正则 bug，`fetch_news_em_direct`，每标的 50 条/日）；新增 6 个全球源（新浪/同花顺/富途/东财财经早餐/财新/上海有色网）；全源 content_hash 去重
- **P1 新闻归属增强**：`ETF_KEYWORDS` 扩充（金价/现货黄金/科创板/高股息/利率债/纳指ETF 等）；DeepSeek 对关键词无法归属的新闻做 ETF 归属分类（仅配置 API Key 时启用）
- **P1 单标的情结复核**：单只 ETF 新闻情绪改用 DeepSeek 三分类（positive/neutral/negative），词典法兜底；按日缓存避免重复调用

### Changed
- 版本号升至 **0.4.0**（MINOR：向后兼容的功能新增）
- 新闻日增量从约 220 条提升到 800-1000 条（实测单次入库 1425 条，8 只 ETF 全部有专属新闻归属）

### Fixed
- 新闻入库批内重复导致 content_hash 唯一索引冲突（同会话批次间 flush + 批内去重）
- 热词云不随标的切换：`/sentiment/words` 增加 `symbol` 参数（ALL/POOL/具体代码），前端切换 ETF 时按标的请求；无专属新闻时显示空态提示

## [0.1.0] - 2026-08-06

### Added
- 初始化项目骨架：README、AGENTS.md、目录结构
- Git 工作流：CI（`workflows/ci.yml`）、Dependabot、PR 模板、`.gitattributes`
- **Phase 0 工程基础**：FastAPI 分层骨架（api/core/models/schemas/services/repositories/data/strategies/execution/risk/workers）、pydantic-settings 配置、SQLAlchemy 2.0 + Alembic 迁移（12 张业务表）、`/health`、pytest 骨架；Vite + Electron + React + TS 前端脚手架（main/preload/renderer/shared 四层）、electron-builder 配置
- **Phase 1 数据管线**：数据源探测脚本与报告、日线全量采集（8 只、qfq 复权、parquet）、分钟线增量采集（管线就绪）、新闻采集入库（哈希去重）、市场结构采集、P0 情绪引擎（新闻 40% + 结构 40% + 热度 20%）
- **Phase 2 回测与策略验证**：自研轻量回测引擎（T+1、整手、双档佣金、滑点、涨跌停不可成交、无未来函数单测）、S0-S3 策略、参数网格 + Walk-Forward + DSR/PSR + 蒙特卡洛 + 分段稳健性，《策略验证与收敛报告》
- **Phase 3 核心功能**：行情/情绪/参数/信号/回测/风控/通知 REST API、WebSocket `/ws`、APScheduler 日常任务、风控引擎（仓位/止损/熔断）、模拟盘引擎（确认→次日开盘撮合→净值）、前端四个页面（行情/情绪/参数/信号）
- **Phase 4 文档与验证**：README、设计文档（architecture/api/data/deployment）、会话总结、验证清单

### Changed
- 数据源策略按探测结论定稿：日线主用 Sina（东财日线当前网络不可达），新闻主用财联社电报 + 东财全球快讯（个股新闻接口有 akshare 正则 bug 待修复）
- 模拟盘默认成本场景设为乐观档（万 0.5 无最低），并在 UI/文档标注保守档"最低 5 元/笔"在 1000 元本金下的不可行性

### Fixed
- 模拟盘撮合：新持仓行 flush 时序导致估值遗漏（market_price 恒为 0）
- 模拟盘撮合：买入数量按风控单只仓位上限封顶（≤60%）
- 新闻入库：`published_at` NaT 导致 MySQL 写入失败

### Security
- 敏感配置仅存 `backend/.env`（git 忽略），模板 `.env.example` 使用占位符
