# Validation Checklist - 2026-08-06

## P0（必须）
- [x] 前端构建通过（`npm run build`，frontend/）：tsc（electron）+ vite build 成功
- [x] 后端测试通过（`pytest`，backend/）：13 passed（health/params/signals/paper/backtest/market/sentiment/回测规则/策略 smoke）
- [x] MySQL 迁移可执行：`alembic upgrade head` 成功，13 张表（含 alembic_version）就绪
- [x] 真实数据可采集入库：8 只标的日线全史 parquet（2011/2013/2019/2020 起至 2026-08-05）；新闻 220+ 条；情绪快照入库
- [x] 回测无未来函数：代码审查（信号 T 收盘→T+1 开盘）+ 单测（构造暴涨数据验证不提前买入、T+1 卖出限制）
- [x] 收敛报告存在且结论明确：`STRATEGY_VALIDATION_2026-08-06.md`——保守佣金档未收敛，附数据与建议
- [x] 端到端演示可走通：`scripts/run_e2e_demo.py`——采集→情绪→信号→确认→撮合→持仓/净值/风控（持仓 500 份、仓位 58.8%≤60%、净值 0.989）
- [x] 阶段记录 / 验证清单 / 会话总结齐备：updates 4 份 + 本清单 + SESSION_LOG

## P1（重要）
- [x] /health 返回 200（uvicorn 实测 database=ok）
- [x] API 冒烟：/market/bars、/market/quote、/sentiment、/sentiment/words、/params GET/PUT/reset、/signals、/paper/*、/backtest/run+results、/risk/status、/notifications 全部 200
- [x] 参数修改持久化：PUT /params 校验+version+1+audit；重置恢复默认
- [x] 信号确认/拒绝流程：pending→confirmed/rejected，重复确认 409
- [x] 风控熔断状态机：equity ≤ 85% 时熔断置位并通知（单测 + 演示验证）
- [x] 前端 Mock 降级：后端不可达时四页面可离线演示（Mock 标注）
- [x] 数据源探测报告：真实深度/断点/降级链记录

## P2（可选，记录为已知限制）
- [ ] 分钟线累积：东财接口当前网络不可达，管线就绪待启用
- [ ] 个股新闻（stock_news_em）：akshare 1.18.81 正则 bug，待上游修复
- [ ] 涨跌停池/热度榜/全市场快照：当前网络不可达，重模式已实现
- [ ] FinBERT 中文情绪复核（P1 规划，未安装 torch）
- [ ] 前端 WebSocket 实时刷新（预留 /ws，当前 30s 轮询）

## 手工验证步骤（复现）
1. 启动后端：`cd backend && python -m uvicorn app.main:app --port 8000`，浏览器打开 http://127.0.0.1:8000/health。
2. 运行演示：`python scripts/run_e2e_demo.py`。
3. 启动前端：`cd frontend && npm run dev`，查看四个页面与后端数据联动；停掉后端查看 Mock 降级。
4. 修改参数面板任一风控参数 → 保存 → GET /params 确认版本号 +1。
5. 信号页确认/拒绝信号 → /paper/orders 出现成交记录 → /paper/equity 出现净值点。

## 量化审查轮（2026-08-06 下午，审查 + 参考资料 + 验证，不涉及新功能）

### P0（必须）
- [x] 后端测试通过：`pytest` 28 passed（backend/，与上一轮 28 项一致）
- [x] 数据链路验证：`python scripts/run_validation.py` 完整跑通（8 标的、2019-01-02 至 2026-08-05、约 85s），产出 `data/backtest/validation_results.json`
- [x] 无未来函数复核：代码审查 + `test_backtest.py` 单测（T 收盘信号 / T+1 开盘成交 / T+1 卖出限制 / 整手 / 双档佣金）
- [x] 参考来源落地：7 个 GitHub 仓库 + 4 份论文/研报下载到 `references/`，索引 `references/README.md` 已更新
- [x] pytest 收集隔离：`references/` 下开源测试不再被收集（pyproject.toml `norecursedirs`）

### P1（重要）
- [x] 审查报告产出：`docs/reports/analysis/BACKEND_QUANT_REVIEW_2026-08-06.md`（P0-P2 问题清单 + 分阶段重构建议 + 待决策项）
- [x] 复现结论与既有收敛报告一致：保守档 S0/S1/S2/S3 年化全部为负，PSR/DSR/MC 正收益概率为 0
- [x] 阶段更新记录：`docs/reports/updates/QUANT_REVIEW_UPDATE_2026-08-06.md`（含任务拆分与 Agent 通道故障说明）

### 复现命令
```
cd backend
python -m pytest
python scripts/run_validation.py
```

## 0.5.0 量化重构轮（2026-08-06 晚）

### P0（必须）
- [x] 后端测试：`pytest` **39 passed**（新增风控 overlay/停牌估值/rank/换手/DSR/PBO/WFO/参数一致性单测）
- [x] 前端构建：`npm run build` 通过（仅 bundle 体积警告）
- [x] 数据链路验证：`python scripts/run_validation.py`（主口径 optimistic，约 160s）跑通，产出 schema_version=2 结果
- [x] 无未来函数：单测 + WFO warm-up 实现复核
- [x] 版本：backend/frontend 0.5.0，`/health` 返回 app_version=0.5.0（待重启验证）

### P1（重要）
- [x] 回测风险 overlay 与模拟盘一致：仓位 60% / 止损 8% / 熔断 15%（默认开启）
- [x] 参数交叉校验：strategy.max_holdings ≠ risk.max_holdings 时 PUT /params 返回 422
- [x] run_validation CLI：成本档 / 随机数 / PBO 折数 / 参数源（default|db）可用
- [x] S1 OOS 结果：年化 +4.62%、PSR(货基) 0.70、PBO 0.24、熊市回撤 -15.7%、约束达标；邻域平坦度 25.6% 不达标（未完全收敛，如实记录）

### 复现命令
```
cd backend
python -m pytest
python scripts/run_validation.py --cost-scenario optimistic --random-n 100 --pbo-splits 8
cd ../frontend && npm run build
```

## 交易模式 + 训练能力轮（2026-08-06 深夜，Phase 0-2）

### P0（必须）
- [x] 后端测试：`pytest` **57 passed**（新增 trading mode / paper reset / performance / optimize / live 测试）
- [x] 前端构建：`npm run build` 通过；`npm test` 8 passed（vitest）
- [x] 模式切换：侧边栏 **Mock 交易 / 真实交易**，localStorage 持久化，live 未启用置灰（DOM 取证 + 单测）
- [x] 离线兜底：usingMock 时确认/拒绝/重置按钮禁用
- [x] `confirm(mode="live")` 未启用 403 + 审计；启用后占位确认 + 审计按账户
- [x] 模拟盘重置：净值/持仓/成交/净值历史归零，初始资金可配置（默认 1000）
- [x] 优化模块：统一 loss + 交易数守卫 + 全量试验 JSON + DSR + 平台/成簇选参 + 留出期独立揭盲
- [x] 未来函数检测：lookahead_check 检出注入的未来函数，正常策略 clean

### P1（重要）
- [x] `/backtest/optimize` 异步执行（提交即返回 run_id，轮询 done），大 budget 不阻塞
- [x] 实盘护栏：`LIVE_ENABLED` 硬开关、交易时段校验、熔断后禁单、审计按账户（单测覆盖）
- [x] `/risk/status?mode=paper|live` 按账户计算
- [x] 绩效指标与回测口径一致（复用 compute_metrics：收益/回撤/胜率/夏普/换手/多空盈亏）

### P2（可选）
- [ ] 真实券商适配（LiveBroker 实现）与实盘自动撮合（后续）
- [ ] 优化多任务队列 / 任务取消（当前单机 worker 线程）

### 复现命令
```
cd backend && python -m pytest
cd frontend && npm test && npm run build
```
