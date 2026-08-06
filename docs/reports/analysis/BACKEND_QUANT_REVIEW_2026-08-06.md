# 后端量化逻辑审查与重构建议书

日期：2026-08-06
作者：主持人 Agent（原计划由独立 Agent 并行执行，协作通道故障，改为主持人串行执行并在更新记录中保留任务边界）

## 1. 审查范围与方法

- 代码审查：`backend/app/strategies/`（backtest.py / strategies.py / metrics.py / validation.py）、`backend/app/services/`（signal_service.py / backtest_service.py / param_service.py）、`backend/app/risk/engine.py`、`backend/app/execution/paper.py`、`backend/scripts/run_validation.py`。
- 数据链路验证：重新执行 `pytest`（28 passed）与 `scripts/run_validation.py`（8 只 ETF 日线 2019-01-02 至 2026-08-05，约 85 秒跑完）。
- 外部参考：下载 7 个 GitHub 仓库与 4 份论文/研报到 `references/`，详见 `references/README.md`。

## 2. 已验证的现状（证据）

### 2.1 回测引擎（backtest.py）

- 信号仅用 T 日收盘及之前数据，成交在 T+1 开盘（含滑点），整手取整，双档佣金，涨跌停开盘不可成交，停牌（缺失 bar）跳过；无未来函数由单测 `test_backtest.py::test_no_lookahead_buy_uses_next_open` 与 `test_t_plus_1_blocks_same_day_sell` 覆盖。
- 本轮回测结果（全周期 2019-01-02 至 2026-08-05，初始 1000 元）：

| 策略 | 保守档年化 | 乐观档年化 | 保守档最大回撤 | 乐观档月均调仓 | 乐观档年换手 |
| ---- | ---- | ---- | ---- | ---- | ---- |
| S0 双均线 | -24.72% | +4.33% | -89.64% | 3.30 | 20.15 |
| S1 双动量（主） | -29.28% | +0.60% | -92.83% | 4.90 | 38.44 |
| S2 风险调整动量 | -26.78% | +5.63% | -92.31% | 5.50 | 44.03 |
| S3 多周期动量 | -26.61% | -1.67% | -90.77% | 4.61 | 36.54 |

- 收敛检查（S1 最优参数，保守档）：PSR（货币基金基准）= 0.0，DSR（50 trials）= 0.0，蒙特卡洛正收益概率 = 0.0；邻域平坦度 rel_diff = 8.17%（"平坦"但整体为负，无意义）；月均调仓 2.12 次、年换手 26.87 次（全周期最优参数下达标，但分段和乐观档多次超标）。
- WFO：仅 2 折；测试段年化 -32.74% / -26.04%，第 2 折月均调仓 4.75 次、年换手 39.43 次（超约束）。
- 分段稳健性：牛/熊/修复三段年化全部为负（-27.5% / -38.1% / -25.1%），熊市回撤 -61.4%。
- 随机基准（50 组）：均值 -28.24%，P90 -26.64%，最优网格 -26.74%，说明当前参数面整体无 alpha。

结论与 `STRATEGY_VALIDATION_2026-08-06.md` 一致：**保守佣金档（万 0.5 + 最低 5 元/笔）下策略未收敛**；乐观档勉强接近零/微正，但调仓约束普遍超标。

## 3. 核心问题清单（按优先级）

### P0 正确性 / 方法论

1. **回测与实盘风控不一致**：回测引擎直接按 target 满仓买入（剩余现金买满 top-N），没有应用单只 ≤60% 仓位上限、-8% 止损、-15% 熔断；而模拟盘 `PaperEngine` 和 `RiskEngine` 实现了这些规则。回测收益/回撤不能代表实盘规则下的表现。重构时应让回测走同一套风险 overlay。
2. **停牌持仓估值漏算**：`run_backtest` 中 `mv = sum(positions[valid] * closes_t[valid])`，停牌日 close 为 NaN 时该持仓市值被计为 0，造成假回撤；应前向沿用最后有效收盘价。
3. **WFO 无 warm-up**：`validation.run_on_range` 先把面板切成窗口再算均线/动量，折叠起点附近指标只用窗口内数据，导致 OOS 信号与全样本回测不一致，且训练/测试均受影响。应在完整历史上计算指标，仅对窗口内成交与权益计分（或显式带 warm-up 缓冲）。
4. **DSR/PSR 使用样本内权益且 DSR 公式简化**：`validation.dsr()` 只用 n_trials 推断期望最大夏普，未使用各 trial 夏普的样本方差 `V[SR_n]`（Bailey & López de Prado 2014 的正确做法见 quant-research-framework/backtester/dsr.py）；PSR/DSR/MC 均基于最优参数的全样本（样本内）权益，显著性被高估。应改为基于 WFO/OOS 序列，并把随机基准补足 100 组。
5. **`gross_annual_return` 字段造假**：`backtest.py` 返回的 `gross_annual_return` 实际就是扣费后的 `annual_return`，字段名误导；应真正计算毛收益（费用/滑点回加）或删除。
6. **`_rank_top` buffer 逻辑缺陷**：`keep` 按 `prev_holdings` 原顺序保留，`(keep + add)[:top_n]` 可能让排名靠后的旧持仓顶掉排名更高的新标的；应按"top-N ∪ 旧持仓"统一按分数重排再取前 N。
7. **通知文本乱码**：`signal_service.py`、`paper.py` 中中文通知字符串存在 GBK/UTF-8 混存乱码（如"鐔旀柇瑙﹀彂"），应改为英文或正确 UTF-8，并加单测。

### P1 稳健性

8. 回测/验证与生产参数脱节：`run_validation.py` 用 `DEFAULT_PARAMS`，与 DB 中可调参数可能不一致；策略、风险两组 `max_holdings` 重复定义且无交叉校验。
9. 最优参数只在保守档选择，乐观档同一参数全为负（滑点 0.05%-0.15% 下 -1.2% 至 -1.9%），成本档与选参逻辑需统一（在目标成本档上选参，并把调仓/换手约束作为可行域过滤而非事后报告）。
10. 指标口径不清晰：`annual_turnover` 按买卖合计/平均权益/年（双倍计算单边换手）；`win_rate` 只统计卖出 pnl>0。需文档化或修正。
11. 缺少 PBO/CPCV 与多重检验；DSR trials 仅 50（计划 100）；WFO 仅 2 折（历史长度限制，可通过 2 年训练 + 1 年测试或滚动重叠折增加样本）。
12. `PRICE_LIMIT` 对 518880/511010 设为 None，未覆盖黄金/国债 ETF 的涨跌停规则（待核实交易所规则）。

### P2 工程化

13. validation.py（DSR/PSR/MC/WFO）无单测；建议补单元测试并加入 CI smoke（小网格）。
14. 回测结果 JSON 未版本化，字段变更会影响前端/历史记录解析。
15. 分钟线容量：8 只 × 5 档 × 250 交易日 × 240 bar/日 × 5 列，约 1200 万行/年，parquet 压缩后约 0.5-1.5 GB/年，磁盘无压力，但查询需按 symbol+period 分区避免全表扫描（详见 data 设计）。

## 4. 外部参考资料与可借鉴点

| 来源 | 关键可借鉴点 |
| ---- | ---- |
| quant-research-framework（Apache-2.0） | 严格 DSR（用 trial Sharpe 经验方差）、MinTRL、Bonferroni/Holm/BH-FDR 多重检验、PBO/CSCV、haircut、invariant tests——直接对标本仓 validation.py |
| pypbo × 2（AGPL-3.0，仅参考） | CSCV/PBO 实现，S=16 时 12870 次组合拆分；算法可参考、代码不可复制 |
| ETF-Mega7-Strategy | 多周期（1/3/6/12 月）风险调整动量 + 短/长期量能比因子 |
| quanStrategy | 动量得分 + 市场情绪共同决策（与本项目情绪引擎结合） |
| streametf | 组合回测/定投/技术指标的产品功能参考 |
| ETF_Strategy | 动量轮动 + 遗传算法寻优（T+1）；注意必须配 PBO 防过拟合 |
| dao-quant-research | A 股"双引擎四层融合"评分框架与 199 篇研究文章，可作为候选池扩展与基本面评分的知识库 |
| 上财 2020《月频动量效应消失之谜》 | T+1 制度下日内/隔夜收益强反转，高风险股隔夜收益低——建议动量因子改用日内收益（open-to-close）做对照 |
| 申万宏源 2025《行业动量策略的改进与 ETF 组合落地》 | 月度调仓等权 ETF 组合扣费年化 18.46%、夏普 0.90；不等权 25.23%、夏普 1.14——支持低频等权组合而非高频 top-2 |
| 申万宏源 2026《动量行业轮动策略拓展》 | 择时为空仓时配置黄金/原油/纳指/日经等低相关 ETF（本项目即 518880/513100/511010 池内已有），降低回撤 |
| Moskowitz, Ooi & Pedersen 2012（NBER/SSRN） | 时间序列动量（绝对趋势方向）+ 波动率目标仓位 |
| Elsevier 2026《Disposition Effect and Monthly Momentum》 | 处置效应/彩票偏好解释 A 股月频动量失效；付费墙，仅记录 URL |

## 5. 重构建议（分阶段）

### Phase A 正确性修复（建议优先，小改动、有单测）

1. 回测引擎接入风险 overlay（单只 ≤60%、止损 -8%、熔断 -15%），与模拟盘共用 `RiskEngine` 规则；
2. 停牌持仓按最后有效收盘价估值（ffill）；
3. 修复 `_rank_top` 重排缺陷并补单测；
4. 修正 `gross_annual_return` 或删除字段；
5. 修复通知乱码；
6. 明确 turnover / win_rate 口径并补文档。

### Phase B 验证方法论加固

7. WFO 支持 warm-up（指标在完整序列计算，窗口内评估）；
8. DSR 升级为 trial-Sharpe 方差版，PSR/DSR/MC 全部改到 OOS 序列，随机基准补 100；
9. 引入 PBO/CPCV（S=8 起步，参考 pypbo 与 quant-research-framework）；
10. 选参在目标成本档上进行，调仓/换手约束作为可行域过滤；费用敏感性加入 min_commission × 换手热力图。

### Phase C 策略改进（建议与用户确认后实施）

11. 月度调仓 + 等权/非等权组合（研报 1），持仓 2-4 只，年调仓 ≤12 次；
12. 动量因子做 open-to-close（日内）版本对照（上财论文）；
13. 多周期动量 + 量能因子（ETF-Mega7）、波动率目标仓位（TSM）；
14. 市场过滤为空仓时允许持有 511010/518880 防守资产（研报 2）；
15. 参数寻优结果必须同时满足约束，才进入收敛判定。

### Phase D 工程化

16. `run_validation.py` 参数源改为 DB 或显式传入，统一 strategy/risk 参数定义；
17. validation.py 补单测，CI 增加小网格 smoke；
18. 回测结果 JSON 增加 schema_version。

## 6. 本轮验证结果

- [x] `pytest`：28 passed（backend/）
- [x] `scripts/run_validation.py`：完整跑通，产出 `data/backtest/validation_results.json`
- [x] 无未来函数：代码审查 + `test_backtest.py` 单测覆盖
- [x] 参考资料：7 仓库 + 4 份本地论文/研报已下载到 `references/`，索引已更新
- [x] pytest 排除 `references/`：pyproject.toml 增加 `norecursedirs`（防止参考仓库测试被收集）

## 7. 待用户决策

1. 保守档"万 0.5 + 最低 5 元/笔"与 1000 元本金是否保留为硬约束？当前证据表明该组合下策略几乎不可能收敛（一手 400 元时单边费率 1.25%）。可选：a) 维持并强制降频/空仓为主；b) 调整为 ETF 实际常见费率（如万 0.5 无最低）作为主口径，保守档仅作压力测试。
2. 是否批准 Phase A 正确性修复（回测风控对齐 / 停牌估值 / rank bug / 乱码）？预计 PATCH 级变更（0.4.1）。
3. Phase C 策略方向优先级：低频等权组合 vs 现有 top-2 高频轮动？是否引入防守资产（511010/518880）？
4. 是否需要把 DSR/PBO 等验证增强纳入 0.5.0（MINOR）一起发布？
