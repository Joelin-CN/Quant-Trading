# backend — 后端服务

技术栈：**Python FastAPI + MySQL 8**（本机 MySQL 8.0.45，3306 端口，数据库 `quant_trading`，Alembic 管理 schema）。

> 当前状态：**已实现**（Phase 0-3，2026-08-06）。分层结构、数据管线、回测引擎、核心 API、风控与模拟盘均已落地并通过自测。

## 目录职责

| 目录 | 职责 |
| ---- | ---- |
| app/main.py | FastAPI 入口（CORS、lifespan 启动 APScheduler） |
| app/api/ | HTTP 路由与 WebSocket（薄转发） |
| app/core/ | 配置（pydantic-settings）、数据库、默认参数 |
| app/models/ | SQLAlchemy ORM（12 张表） |
| app/schemas/ | Pydantic 入参/出参 |
| app/services/ | 业务逻辑（参数/信号/市场/情绪/回测/通知/审计） |
| app/repositories/ | 数据库读写层 |
| app/data/ | 采集、清洗、存储（parquet）、P0 情绪引擎 |
| app/strategies/ | 回测引擎、S0-S3 策略、验证套件 |
| app/execution/ | 模拟盘引擎（paper）+ 实盘占位（live） |
| app/risk/ | 风控引擎（仓位/止损/熔断） |
| app/workers/ | APScheduler 定时任务（15:35 / 09:15 / 16:00） |
| alembic/ | 数据库迁移 |
| tests/ | pytest（13 用例，SQLite 测试环境） |
| scripts/ | init_db / seed_defaults / probe_data_sources / collect_all / run_validation / run_e2e_demo |

## 快速开始

```powershell
conda activate qt-backend
python -m pip install -e ".[dev]"
Copy-Item .env.example .env   # 填 DATABASE_URL
python scripts/init_db.py     # 建库 + 迁移
python scripts/seed_defaults.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## 验证

- 测试：`python -m pytest`（13 passed）
- 端到端：`python scripts/run_e2e_demo.py`
- 策略验证：`python scripts/run_validation.py` → `../data/backtest/validation_results.json`

## 约定

- 环境：conda `qt-backend`（Python 3.13.14）；依赖统一 pip，写入 pyproject.toml。
- 行情/回测/日志放根目录 `data/`（不入库）；敏感配置只放 `.env`。
- schema 变更一律 Alembic 迁移；代码注释英文。

