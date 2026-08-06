# 部署说明 - deployment.md

## 1. 环境要求

- Windows 10/11 + PowerShell；Node v24 + npm 11；MySQL 8.0（本机 3306）。
- 后端 conda 环境 `qt-backend`（Python 3.13.14，E:\Softwares\Anaconda\envs\qt-backend）。

## 2. 后端

```powershell
conda activate qt-backend
cd backend
python -m pip install -e ".[dev]"
Copy-Item .env.example .env   # 填 DATABASE_URL
python scripts/init_db.py     # 建库 + alembic upgrade head
python scripts/seed_defaults.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

日常任务由 APScheduler 内嵌（随 uvicorn 启动）：15:35 采集+情绪+信号、09:15 盘前情绪/风控、16:00 净值记录。备选：Windows 计划任务运行 `python scripts/run_daily.py`（后续可加）。

### 交易模式相关环境变量（`backend/.env`）

- `TRADING_MODE=paper`：当前交易模式（paper/live）。
- `LIVE_ENABLED=false`：实盘硬开关；**置为 true 前必须已接入真实券商适配**（当前 /live/* 仅为占位数据）。未启用时任何 live 操作返回 403。

## 3. 前端

```powershell
cd frontend
npm install
npm run dev              # 开发
npm run build            # 生产构建（dist/ + dist-electron/）
npm run build:electron   # electron-builder 打包（release/，nsis + portable）
```

## 4. CI（.github/workflows/ci.yml）

- 前端：`npm ci && npm run build`（Node 24）。
- 后端：`pip install -e ".[dev]" && pytest`（Python 3.13；测试用 SQLite，无需 MySQL）。

## 5. 数据与运维

- 行情 parquet 于 `data/market/`，回测结果于 `data/backtest/`，均不入库不提交；定期归档 `data/exports/`。
- 敏感配置仅 `backend/.env`；`.env.example` 提供模板。
- 免费数据源接口易变：所有 akshare 调用带 3 次重试 + 15s 硬超时；失败自动降级并写 audit_logs。
- `POST /backtest/optimize` 为异步执行（worker 线程），大预算搜索不阻塞 HTTP；结果通过 `GET /backtest/optimize/{id}` 轮询（status: running → done/failed）。
