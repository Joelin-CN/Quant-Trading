# PHASE0_UPDATE - 2026-08-06

## 完成内容

### 后端（Phase 0）
- `backend/pyproject.toml`：依赖固化（fastapi/uvicorn/sqlalchemy/alembic/pymysql/pydantic-settings/pandas 3.0.5/pyarrow/akshare 1.18.81/apscheduler/httpx/requests/snownlp），`[dev]` 含 pytest/ruff。
- `backend/.env.example`（模板）与本地 `backend/.env`（不入库）。
- 配置层：`app/core/config.py`（pydantic-settings，含 data_dir 解析）、`db.py`（引擎/会话/健康检查）、`logging.py`、`defaults.py`（8 只候选池 + strategy/risk/data/sentiment 四组默认参数）。
- ORM 模型 12 张表全部建立并注册：etf_pool / params / signals / orders / paper_positions / paper_account / paper_nav_history / news_articles / sentiment_scores / backtest_runs / audit_logs / notifications。
- FastAPI 入口 + CORS + `/health`。
- Alembic 初始化 + 初始迁移 `c692b5332633`（已应用到本机 MySQL `quant_trading`）。
- 脚本：`scripts/init_db.py`、`scripts/seed_defaults.py`（已灌入 ETF 池与默认参数）。
- 测试骨架：conftest 用临时 SQLite 覆盖 DATABASE_URL，4 个用例通过。

### 前端（Phase 0，由前端 Agent 并行完成）
- 待前端 Agent 回报后补充。

## 验证结果
- [x] `pytest`：4 passed（tests/ 下，SQLite 测试环境）。
- [x] Alembic：`alembic upgrade head` 成功，MySQL 13 张表（含 alembic_version）就绪。
- [x] `python scripts/seed_defaults.py`：ETF 池 8 只 + 默认参数写入。
- [x] uvicorn 启动 `/health` 返回 200（database=ok）。
- [ ] 前端 `npm run build`：待前端 Agent 完成。

## 备注
- MySQL 连接信息仅存于 `backend/.env`（本地 root/123456），模板 `.env.example` 使用占位符。
- 环境：conda `qt-backend`（E:\Softwares\Anaconda\envs\qt-backend，Python 3.13.14）。
