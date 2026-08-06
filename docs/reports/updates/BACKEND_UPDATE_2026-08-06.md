# BACKEND_UPDATE - 2026-08-06

## 完成内容
- 工程基础（Phase 0）：FastAPI 分层骨架、配置、12 张业务表、Alembic 迁移、/health、seed 脚本。
- 数据管线（Phase 1）：Sina 日线/分红采集 + qfq、新闻入库（去重）、市场结构采集、P0 情绪引擎。
- 回测（Phase 2）：NumPy 向量化引擎 + S0-S3 + 验证套件（详见策略验证报告）。
- 核心功能（Phase 3）：13 个 REST 端点 + /ws + APScheduler（15:35/09:15/16:00）+ 风控引擎 + 模拟盘引擎 + 通知。
- 演示与工具：probe_data_sources.py、run_validation.py、run_e2e_demo.py、init_db.py、seed_defaults.py。

## 验证结果
- pytest：13 passed（SQLite 测试环境，无需 MySQL）。
- alembic upgrade head：成功（MySQL 13 表）。
- uvicorn 冒烟：全部端点 200；/backtest/run+results、/workers/run 可用。
- run_e2e_demo.py：全链路走通（持仓 500 份、仓位 58.8%、净值 0.98941）。

## 已知限制
- 东财分钟线/快照/涨停池/热度接口本网络不可达（管线保留，接口恢复自动启用）。
- `stock_news_em` akshare 正则 bug；实盘 broker 占位未实现（计划内）。

