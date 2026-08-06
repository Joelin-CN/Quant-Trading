# Quant-Trading

个人量化交易平台：A 股场内 ETF 低频轮动。Electron 桌面前端 + FastAPI/MySQL 后端，覆盖行情展示、情绪监控、策略研究（回测）、信号生成、模拟盘验证与实盘接口预留。

> 当前状态：**交易模式（Mock 模拟盘 / 真实实盘）+ 后端训练能力已完成并通过自测**：Phase 0 模式骨架、Phase 1 模拟盘重置/绩效 + 策略优化模块（异步、EP004 方法论）、Phase 2 实盘占位通道与护栏（LIVE_ENABLED 硬开关、时段校验、熔断禁单、按账户风控与审计）（2026-08-06）。

## 项目范围

- 目标市场：A 股场内 ETF（宽基 / 成长 / 防守 / 另类 / 债券 / 跨境）
- 本金：1000 元人民币；候选池 8 只；同时最多持仓 2 只
- 交易频率：低频，调仓最高一日一次；自动出信号 + 模拟盘验证，下单前人工确认
- 数据源：免费源（akshare：Sina 日线/分红、财联社电报、东财全球快讯、北向资金汇总）
- 风控：单只仓位 ≤60%、单只止损 -8%、账户总回撤 -15% 熔断（全部可调、持久化）

## 技术栈

| 模块 | 技术 | 状态 |
| ---- | ---- | ---- |
| 前端 | Electron 33 + Vite 6 + React 18 + TypeScript | ✅ 已实现，`npm run build` 通过 |
| 图表 | lightweight-charts（K 线，Apache-2.0）+ ECharts（情绪图） | ✅ |
| 后端 | Python 3.13 FastAPI 0.141 + SQLAlchemy 2.0 + Alembic | ✅ 已实现，pytest 57 用例通过 |
| 数据库 | MySQL 8（本机 3306，`quant_trading`，15+1 张表：新增 optimization_runs / live_account / live_positions / live_orders） | ✅ 迁移已应用 |
| 数据 | akshare 1.18.81；行情 parquet 于 `data/market/` | ✅ 8 只日线全史已采集 |
| 回测 | 自研轻量引擎（T+1 / 整手 / 双档佣金 / 滑点 / 涨跌停） | ✅ 无未来函数单测通过 |
| 调度 | APScheduler（15:35 采集+信号、09:15 情绪、16:00 净值） | ✅ |

## 项目结构

```text
Quant-Trading/
├── frontend/     # Electron 桌面端（main / preload / renderer / shared）
├── backend/      # FastAPI 后端（api/core/models/schemas/services/repositories/data/strategies/execution/risk/workers）
├── references/   # 本地开源项目参考库（不提交）
├── docs/         # 文档中心（design / changelog / reports / sessions / validation / logs）
├── data/         # 行情 / 回测 / 日志（不入库，git 忽略）
├── .github/      # CI（npm run build + pytest）、Dependabot、PR 模板
├── README.md
├── AGENTS.md     # 开发协作规范
└── LICENSE       # MIT
```

## 快速开始

### 后端

```powershell
conda activate qt-backend
cd backend
python -m pip install -e ".[dev]"   # 首次
Copy-Item .env.example .env         # 填写 DATABASE_URL（模板占位）
python scripts/init_db.py           # 建库 + Alembic 迁移
python scripts/seed_defaults.py     # 灌入 ETF 池与默认参数
python scripts/probe_data_sources.py #（可选）重探数据源
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 前端

```powershell
cd frontend
npm install
npm run dev        # 开发模式（Vite + Electron）
npm run build      # 生产构建（tsc + vite）
```

### 验证

- 后端测试：`cd backend && python -m pytest`（57 用例）
- 前端测试：`cd frontend && npm test`（8 用例）
- 端到端演示：`cd backend && python scripts/run_e2e_demo.py`（采集→情绪→信号→确认→撮合→持仓/净值/风控）
- 策略验证：`cd backend && python scripts/run_validation.py`（结果写入 `data/backtest/validation_results.json`）

## 页面

- **行情看板** `/market`：K 线（1/5/15/30/60 分钟与日/周/月；近 1 周~1 年），8 只池内切换
- **情绪监控** `/sentiment`：0-100 综合情绪仪表 + 时间线 + 新闻条数/正负占比 + 情绪-价格叠加 + 热词云
- **参数面板** `/params`：策略/风控/数据/情绪分组表单 + 预设 + 校验 + 持久化 + 审计
- **信号与模拟盘** `/signals`：待确认信号卡片（确认/拒绝）+ 账户摘要 + 绩效指标（收益/回撤/胜率/夏普/换手）+ 重置账户 + 持仓 + 成交 + 净值曲线 + 通知；实盘模式（真实交易）下危险操作高亮并二次确认

## 交易模式与训练能力（2026-08-06 新增）

- **模式切换**：侧边栏 **Mock 交易（模拟盘，虚拟资金）/ 真实交易（实盘，真实下单）**；实盘默认禁用（后端 `LIVE_ENABLED=false` 时置灰），启用后切换与信号确认均需二次确认；模式持久化于 `qt_trading_mode`。
- **模拟盘训练**：`POST /paper/reset`（重置账户、可配置初始资金）、`GET /paper/performance`（净成本绩效）。
- **策略优化**：`POST /backtest/optimize`（异步）+ `GET /backtest/optimize/{id}`；统一目标函数 + 最低交易数守卫 + 全量试验 JSON + DSR + 平台/成簇选参 + 留出期独立揭盲；数据按训练/验证/留出三段切片，**留出期永不参与优化**。
- **实盘护栏（Phase 2）**：`LIVE_ENABLED` 硬开关；交易时段校验；熔断后禁单；审计按账户；`/live/*` 为占位数据（真实券商适配后续接入）。

## 关键结论（2026-08-06 验证）

- **成本主口径改为“万 0.5 无最低”**（ETF 常见佣金，0.5.0 起默认）；保守档（最低 5 元/笔）保留为压力测试。
- **0.5.0 重构后**：S1 双动量 OOS 年化 +4.62%、PBO 0.24、熊市回撤 -15.7%，但邻域平坦度未达标（25.6%），尚未完全收敛；S0 双均线主口径年化 +13.4% 但月均调仓 5.14 次超约束，待策略迭代（详见 [量化重构实施报告](docs/reports/analysis/BACKEND_QUANT_REFACTOR_2026-08-06.md)）。
- **数据源**：Sina 日线/分红、财联社电报、东财全球快讯、北向资金汇总可用；东财分钟线/快照/涨停池当前网络不可达，分钟线累积管线已就绪待接口恢复（详见 [数据源探测报告](docs/reports/analysis/DATA_SOURCE_PROBE_2026-08-06.md)）。

## 文档

- [文档索引](docs/README.md)
- [项目计划书](docs/reports/analysis/PROJECT_PLAN_2026-08-06.md)
- [架构设计](docs/design/architecture.md) / [接口设计](docs/design/api.md) / [数据设计](docs/design/data.md) / [部署说明](docs/design/deployment.md)
- [变更记录](docs/changelog/CHANGELOG.md)
- [验证清单](docs/validation/VALIDATION_AFTER_2026-08-06.md)

## 开发与协作

- 协作规范见 [AGENTS.md](AGENTS.md)（含 Git 工作流、Conventional Commits、文档归档规则）
- GitHub 工程化：`.github/`（CI / PR 模板 / Dependabot）
