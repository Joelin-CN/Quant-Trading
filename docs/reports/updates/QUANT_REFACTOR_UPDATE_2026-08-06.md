# 后端量化重构更新记录 - 2026-08-06

## 用户决策（本轮依据）

1. 成本主口径改为 ETF 常见“万 0.5 无最低”（optimistic），保守档作为压力测试。
2. 按 Phase A → B → C → D 依次实施。
3. Phase C 不引入外部参考资料里的策略方案（防守资产/低频等权等）。

## 执行说明

用户要求派遣全新 Agent 执行；本轮全新 spawn ref_digest / bug_evidence / cost_sensitivity 三个子 Agent，均只收到环境、未收到任务正文（与旧 Agent 现象一致），判定为协作通道故障。三个子任务由主持人接管：参考消化笔记（QUANT_REFERENCES_DIGEST）、问题证据与成本敏感性分析合并进重构实施与验证过程，未单独成文档。

## 已完成

### Phase A 正确性
- 回测引擎接入风险 overlay（60% 仓位 / 8% 止损 / 15% 熔断），默认开启，与模拟盘同规则
- 停牌持仓 ffill 估值 + 前导 NaN 置 0
- `_rank_top` 按分数重排修复
- 移除误导字段 `gross_annual_return`，结果增加 `schema_version=2` 与 `risk_overlay`
- 换手口径改为单边（min(买,卖)/平均权益/年）

### Phase B 验证方法论
- WFO 全历史 warm-up + 每折 OOS 权益
- DSR 支持 trial Sharpe 方差
- 新增 PBO/CSCV（S=8，70 折）
- PSR/DSR/蒙特卡洛基于 OOS 链式权益
- 随机基准 100 组；网格与 WFO 选参均加约束可行域过滤

### Phase C（约束内化，外部方案暂缓）
- 参数寻优必须满足月均调仓 ≤4、年换手 ≤30 才参与最优选择

### Phase D 工程化
- run_validation CLI（成本档/随机数/PBO 折数/参数源）
- strategy/risk max_holdings 交叉校验（422）
- validation.py 单测（DSR/PBO/WFO）
- 版本 0.5.0

## 验证结果

- pytest：39 passed
- run_validation：约 160s 跑完，S1 OOS 年化 +4.62%、PBO 0.24、回撤可控；邻域平坦度 25.6% 不达标（未完全收敛）
- npm run build：通过

## 产出

- `backend/app/strategies/backtest.py`、`validation.py`、`strategies.py`、`metrics.py`
- `backend/scripts/run_validation.py`、`backend/app/services/param_service.py`、`backtest_service.py`、`core/defaults.py`
- `backend/tests/test_backtest.py`、`tests/test_validation.py`、`tests/test_api.py`
- 报告：`docs/reports/analysis/BACKEND_QUANT_REFACTOR_2026-08-06.md`
- 参考消化：`docs/reports/analysis/QUANT_REFERENCES_DIGEST_2026-08-06.md`

## 未完成 / 待办

- S1 邻域平坦度收敛（0.6.0 候选）
- S0 降频到月均 ≤4 的微调实验
- Phase C 外部方案（月度等权/日内动量/防守资产）待用户指示
- git 提交待授权
