# 开源参考实现消化笔记

日期：2026-08-06
说明：本笔记由主持人按“参考消化”子任务边界执行（原计划派独立 Agent，协作通道故障，见 QUANT_REVIEW_UPDATE）。所有仓库仅本地学习参考，AGPL-3.0 与无 LICENSE 项目不复制代码。

## 1. 总表

| 仓库/文件 | 可吸收点 | 建议落点 | 许可证注意 |
| ---- | ---- | ---- | ---- |
| ETF-Mega7-Strategy/factor_engine.py | 多周期（1/3/6 月）动量等权平均 + 波动率倒数调整 + 量能因子（短/长期成交量比，[0.5, 2] 截断） | strategies.py S2/S3 | 无 LICENSE，不复制代码，仅借鉴公式 |
| ETF-Mega7-Strategy/config.py | 月度/周/季度调仓频率参数化、决策日=月末、成交日=次日 | backtest.py / param_service.py 增加 rebalance 参数 | 同上 |
| ETF-Mega7-Strategy/backtest_engine.py | 决策日序列生成（W-FRI / M / Q）+ searchsorted 映射最近交易日 + 次日执行 | validation.py WFO 与回测引擎 | 同上 |
| quanStrategy/etf.py | 对数价格线性回归斜率年化 × R² 作为动量得分（趋势强度 × 拟合优度） | strategies.py 新增评分变体 | 无 LICENSE，仅借鉴 |
| quanStrategy/etf.py | 上午 09:54 下单、下午 14:45 观察排名（日内两段式决策节奏） | workers/scheduler.py | 同上 |
| ETF_Strategy/src/momentum_strategy.py | 全负动量时按绝对值选“波动最大”的防守逻辑；等权 1/N 目标仓位 | strategies.py S1 空仓分支 | 无 LICENSE，仅借鉴 |
| ETF_Strategy/src/genetic_algorithm.py | 遗传算法参数寻优（种群/变异/交叉） | 仅作为 Phase C 参数寻优备选，必须配 PBO | 无 LICENSE，仅借鉴 |
| quant-research-framework/backtester/dsr.py | 严格 DSR：E[max SR] = sqrt(V[SR_n]) × ((1-γ)Φ⁻¹(1-1/N) + γΦ⁻¹(1-1/(Ne))) | validation.py dsr() 重写 | Apache-2.0，可参考实现思路 |
| quant-research-framework/backtester/pbo.py | CSCV（S=8 默认 70 折、S=16 共 12870 折），logit 相对排名，PBO=λ≤0 比例 | validation.py 新增 pbo() | Apache-2.0 |
| quant-research-framework/backtester/multitest.py | Bonferroni / Holm / BH-FDR 多重检验，trial Sharpe → p 值 | validation.py 输出层 | Apache-2.0 |
| quant-research-framework/backtester/objectives.py | 多目标 IS 评分：Sortino − corr_penalty×|corr| − turnover_penalty×turnover | run_validation.py 参数优选目标 | Apache-2.0 |
| quant-research-framework/backtester/metrics.py | Sortino（下行半方差）、turnover（|Δpositions| 合计） | metrics.py 补充指标 | Apache-2.0 |
| pypbo/pypbo/pbo.py | PBO/CSCV 参考实现（S 偶数、logits 分布、概率 OOS loss） | 仅算法对照 | AGPL-3.0，禁止复制代码 |

## 2. 各仓库要点

### 2.1 ETF-Mega7-Strategy（多周期风险调整动量 + 量能因子）

- `factor_engine.calculate_risk_adj_momentum_and_vol`：对 1/3/6 月多个 lookback 分别算区间累计收益，取均值后除以波动率，得到风险调整动量；再乘量能因子 `short_vol_avg / long_vol_avg`（截断到 [0.5, 2]）。
- 与本项目对照：S2 目前是“20 日收益 / 20 日波动”，S3 是“0.4×1 月 + 0.6×3 月”。可吸收点：a) 多 lookback 等权平均更稳；b) 量能因子把“缩量上涨/放量上涨”区分开；c) 波动率窗口与动量窗口解耦。
- `config.py`：`momentum_lookback_months_list=[1,3,6]`、`rebalance_frequency='monthly'`、`max_single_stock_weight`、`weighting_method`（equal / factor_value / inverse_volatility）。这些正好对应本项目“降频 + 可调仓位”的方向。
- `backtest_engine.py`：用 `date_range(freq='M')` + `searchsorted(side='right')-1` 把决策日对齐到最近交易日，次日执行。本项目如果做月度调仓，可照这个模式生成 target，避免每日计算。
- 注意：该仓库面向美股，池子/数据加载不能直接用；且无 LICENSE，只借鉴公式与接口设计。

### 2.2 quanStrategy（动量得分 + 市场情绪）

- `etf.py::get_rank`：对 20 日对数收盘价做线性回归，`score = 年化斜率收益 × R²`。这比单纯“区间涨幅”多了一个“趋势质量”维度：R² 低说明趋势不干净。
- 策略节奏：09:54 下单、14:45 观察排名，避免盘中噪音；`set_option("avoid_future_data", True)` 显式防未来函数。
- 可吸收：S1 的 `momentum` 排名可换成“斜率 × R²”得分；情绪引擎（新闻/结构）可作为同分标的的 tie-break。
- 注意：聚宽 API（attribute_history 等）依赖平台，代码不能直接移植；无 LICENSE。

### 2.3 ETF_Strategy（动量轮动 + 遗传算法）

- `momentum_strategy.py`：动量排序选 top N，等权 1/N 目标仓位；**全负动量时按 |momentum| 降序选标的**（防守逻辑：跌得多的波动大，反弹弹性大）。本项目 S1 全负时是空仓，两种思路可做对照实验。
- `genetic_algorithm.py`：用遗传算法在“选哪些 ETF”与参数上寻优（种群、变异率、交叉率）。可作为 Phase C 参数寻优的备选，但**必须配 PBO/CPCV** 防过拟合（见 2.4/2.5）。
- 注意：基于 backtrader，依赖重；无 LICENSE；遗传算法默认适应度是期末净值，容易选到过拟合个体。

### 2.4 quant-research-framework（WFO + 稳健性，Apache-2.0）

- `dsr.py`：完整版 DSR 用**各 trial 夏普的经验方差** `V[SR_n]` 计算期望最大夏普，比本项目“只用 n_trials 计数”的简化版更准确；还提供 MinTRL（最小跟踪长度）。这是 validation.py `dsr()` 的直接升级模板。
- `pbo.py`：CSCV 把时间轴切成 S 折，取所有 S/2 折组合做 IS/OOS，计算每个组合 IS 最优策略的 OOS 排名 logit，PBO = logit≤0 的比例。S=8 时 70 折、S=16 时 12870 折，几秒可跑完 N 千级别。
- `multitest.py`：Bonferroni / Holm / BH-FDR 三档多重检验，把 trial Sharpe 数组转成 p 值。适合给参数网格结果加“显著性过滤”。
- `objectives.py`：参数优选目标改成 `Sortino − corr_penalty×|corr(策略, 基准)| − turnover_penalty×turnover`，能直接惩罚“高换手过拟合”和“纯贝塔”参数。
- `metrics.py`：Sortino 半方差定义与 turnover 定义（|Δpositions| 合计）可并入 metrics.py，顺便修正本项目 turnover 口径。

### 2.5 pypbo / pypbo-esvhd（AGPL-3.0，仅对照）

- `pbo.py`：PBO 参考实现，特征与限制文档写得很清楚（CSCV 对强自相关序列不友好、S 需偶数、全部策略高 SR 时 PBO 可能失真）。可用来校验自研 PBO 实现的数值一致性，但**代码不可复制**（AGPL-3.0 传染）。

## 3. 不建议吸收的点

- pypbo 代码本体：AGPL-3.0，直接复制会让整个项目背上 AGPL 义务。
- 无 LICENSE 仓库的代码：只能借鉴公式与流程，不能逐行搬。
- ETF_Strategy 的遗传算法默认适应度（期末净值）：过拟合风险高，须换成 OOS 稳健指标（DSR/PBO）才可用。
- ETF-Mega7 的美股池与数据加载器：数据源完全不同，仅保留因子公式。
- quanStrategy 的聚宽 API 调用：依赖平台运行时，不可移植。

## 4. Top 5 可吸收点

1. **完整版 DSR**（trial Sharpe 方差 + MinTRL）替换简化版（validation.py）。
2. **CSCV/PBO**（S=8 起步，70 折）加入验证报告。
3. **多目标选参**：Sortino − 相关性惩罚 − 换手惩罚，替代纯年化选参。
4. **多周期动量 + 量能因子**（1/3/6 月等权 + 短/长量比），改造 S2/S3。
5. **月度调仓 + 月末决策日对齐 + 次日成交**，替代每日 top-2 高频轮动。
