# 参考仓库"数据训练"方法论深挖与后端强化方案 - 2026-08-06

> 深挖 frank-quant/ai-trading-videos（重点 EP003/EP004）"如何用数据训练策略"，对照我们后端现有能力，给出后端强化落地建议。只读分析，未修改业务代码。

## 1. 仓库训练方法全景

仓库的训练方法论可以概括为一句话：**把数据切成三段、用统一目标函数搜索、严防未来函数、以成本为中心、用鲁棒性检验防过拟合、最后诚实交付**。

### 1.1 三段数据划分（EP003 / EP004）

| 段 | 用途 | 纪律 |
| ---- | ---- | ---- |
| TRAIN | hyperopt 在这里拟合/优化 | 只做参数搜索 |
| VALID | 只回测、不拟合，用来**选参** | 不参与优化过程本身 |
| TEST | 最终考卷 | **物理隔离**（数据放在模型工作目录之外），优化全程不许访问 |

核心教训：VALID 是"选参"段而不是"训练"段；TEST 是"揭盲"段。EP003 特别指出——"看到两个结果再挑好看的那个"本身就是在测试集上做选择，是被批判的做法。

### 1.2 统一目标函数（EP004ValidLoss）

```text
loss = -(valid_sharpe - 0.5 * max(0, train_sharpe - valid_sharpe))
```

要点：

- **按 VALID 打分 + 惩罚训练/验证落差**：训练好但验证差 = 失败模式，被罚。
- **最低交易数守卫**：全段 `MIN_TRADES=30`、验证段 `MIN_VALID_TRADES=50`，防止用超低频把 Sharpe 刷成统计噪音。
- **每日资金曲线口径 Sharpe**（daily PnL / 初始资金，按日补齐 0 收益，`sqrt(365)` 年化），而不是"每笔交易"口径——多仓重叠时每笔口径会虚高。
- 验证段交易不足时重罚但保留梯度（`loss = 100 - train_sharpe`），避免搜索空间变成常数。

### 1.3 搜索纪律

- **epochs 预算**：上限 2000，实际四家只跑 300~500；DSR 会惩罚搜索次数，多搜 ≈ 过拟合。
- **不盲目取 argmax**：四家中三家主动放弃验证集最高分那组，理由是"argmax = 取 N 次抽样里最大的噪声"；改用**平台/成簇选参**（最优解附近参数成簇、loss 平滑的是平台，参数一动就崩的是尖峰，尖峰淘汰）。
- **三种损失函数交叉验证**（EP003）：Sharpe/Calmar/Sortino 各跑一次，按 VALID 表现与衰减选参。
- **防静默失效**：可优化参数不能放在 `populate_indicators`（hyperopt 不重算），要放 entry/exit 阶段，并用**参数签名做缓存 key**，参数一变必定重算。

### 1.4 防未来函数

- 脚手架强制 `shift(1)`：第 t 根决策只用 t-1 收盘时可知的信息。
- **`factor_causality_check.py`**：对同一时点 t，用"全量数据"和"截断到 t 的数据"各算一遍信号，结果不一致 = 用了未来数据。比 freqtrade 自带 lookahead-analysis 对横截面更可靠。
- 硬性禁止：`shift(-n)`、全样本归一化、全局 quantile、居中窗口、引用当根未收盘 K 线。

### 1.5 成本中心

- 统一 fee（0.06%/边），不许调低；资金费率真实计入。
- **换手控制**：`exit_buffer` 滞后带（掉出阈值+buffer 才卖）+ `min_hold` 最短持仓。
- **周期选择是最大杠杆**：同一因子 30m 一年 12,745 笔亏 44.7%；4h 436 笔反而赚 3.28%。

### 1.6 鲁棒性检验

- **DSR（Deflated Sharpe，Bailey & López de Prado）**：用 trial 的 valid_sharpe 方差估计"纯靠运气能刷出的最高夏普"，实际夏普必须显著高过它，DSR≥0.95 才算显著。
- **蒙特卡洛分块自助（block bootstrap）**：按块重采样重拼资金曲线，输出 `prob(profit)`、P5/P50/P95。
- **alpha/beta 分解**：逐日权益回归大盘 → beta / R² / 年化 alpha / 净敞口；多空盈亏分开看。
- **train/valid 相关性**：训练/验证夏普相关性可以提前预告样本外成败。

### 1.7 指标口径（metrics.json schema）

`ann_return / sharpe / sortino / calmar / max_drawdown / win_rate / profit_factor / turnover_per_year / n_trades / sharpe_net_of_costs`，TRAIN 与 VALID 各一套；固定 seed、固定 fee，指标全部**净成本**。

### 1.8 交付物纪律

`run.md`（可复现命令）、固定 seed、`hyperopt_results.json`（**全量试验**：每轮 params + train/valid 分）、`design.md`、`self_assessment.md`（主动交代过拟合/未来函数风险点）。

## 2. 我们后端现状对照（差距分析）

| 能力 | 参考仓库 | 我们现状（backend/app/strategies/） | 差距 |
| ---- | ---- | ---- | ---- |
| 三段划分 | TRAIN/VALID/TEST 物理隔离 | `walk_forward`（滚动 train+test，全历史预热） | 无独立 VALID 选参段；无物理隔离留出期 |
| 统一目标函数 | VALID 打分 + train/valid gap 惩罚 + 最低交易数 | 按 train `annual_return` 选参 + 可行性过滤（月度≤4、年换手≤30） | 无 gap 惩罚；无最低交易数守卫 |
| 参数搜索 | hyperopt 全量试验导出 | 网格搜索（walk_forward `grid`） | 无试验记录导出；无 epoch 预算概念 |
| DSR 联动 | 用 trial valid_sharpe 方差 | `dsr()` 已支持 `trial_sharpes`，但未接线 | 搜索过程没把每轮 valid sharpe 喂给 DSR |
| PBO | 未用 | `pbo()` CSCV 已有 | 已具备 |
| 防未来函数 | 自动检测脚本 | 结构保证（收盘信号 + T+1 开盘撮合） | 无自动检测工具/回归测试 |
| alpha/beta 归因 | 有 | 无 | 缺 |
| 指标集 | sortino/calmar/profit_factor/sharpe_net_of_costs | sharpe/max_dd/win_rate/turnover/monthly_trades | 缺 sortino/calmar/profit_factor/净成本口径 |
| 成本 | 统一 fee + 换手控制 + 周期选择 | fee 双场景 + 滑点 + 整手 + 换手限制 | 基本对齐 |
| 训练落地 | dry_run_wallet 可配置 + 可重置 | paper 固定 1000 元 | 缺重置/可配置初始资金 |

## 3. 后端强化方案（建议纳入交易模式计划的 Phase 1）

### 3.1 新增策略优化模块 `backend/app/strategies/optimize.py`

1. `run_optimize(panel, strategy_fn, param_space, train_range, valid_range, budget, seed, ...)`
   - 随机/网格搜索，逐 trial 跑 train+valid；
   - 统一 loss：`-(valid_sharpe - PENALTY * max(0, train_sharpe - valid_sharpe))`（PENALTY 默认 0.5）；
   - 最低交易数守卫（train≥30、valid≥50）；
   - 记录**全量 trials**（params / train_sharpe / valid_sharpe / loss）→ 导出 `hyperopt_results.json` 等价物；
   - 搜索后自动算 DSR（用 trial valid_sharpe 方差）+ 平台/成簇分析（argmax vs 邻域中位数，给出"是否取 argmax"建议）；
   - 返回最佳参数 + VALID 完整指标。
2. `alpha_beta_decompose(equity, market)`：逐日权益回归大盘 → beta / R² / 年化 alpha / 净敞口；多空盈亏分解。
3. 指标扩展：`metrics.py` 增加 `sortino / calmar / profit_factor / sharpe_net_of_costs / turnover_per_year / long_short_pnl`。
4. `lookahead_check(strategy_fn, panel)`：全量 vs 截断对照（借鉴 `factor_causality_check.py` 思路），作为 pytest 回归测试 + API 可触发。

### 3.2 API 与存储

- `POST /backtest/optimize`（param_space / budget / train-valid 区间 / seed），`GET /backtest/optimize/{id}`；
- 新增 `optimization_runs` 表（alembic 迁移），或复用 `backtest_runs` 加 `type` 字段；
- 与模拟盘训练模式联动：`/paper/reset`、可配置初始资金；绩效统计复用扩展后的 `compute_metrics`。

### 3.3 数据隔离

- 日线数据按"训练期 / 验证期 / 留出期"切片；文档明确**留出期永不参与优化**（对齐 EP004 的物理隔离思想）。
- 我们结构上已无未来函数（收盘信号 + T+1 开盘撮合），但要写回归测试固化，防止未来改动破坏。

## 4. 与交易模式计划的衔接

- 模拟盘训练模式（Phase 1）＝ 账户重置/绩效统计 + 未来函数回归测试 + 上述优化模块，作为"训练"的核心后端能力。
- 实盘（Phase 2）只复用优化后的参数 + 门禁，不在实盘里做训练。
- 来源与合规：仓库作者 frank-quant 在视频教学中已声明可自由参考使用（用户确认）；实现时仍建议重写而非直接拷贝，并在报告中保留出处。
