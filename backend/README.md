# backend — 后端服务

技术栈：**Python FastAPI + MySQL 8**（本机 MySQL 8.0.45，运行于 3306 端口，数据目录 `E:\MySQLData`）。

> 当前状态：目录为规划结构，服务骨架待搭建。

## 目录职责

| 目录 | 职责 |
| ---- | ---- |
| app/main.py | 应用入口（后续创建） |
| app/api/ | HTTP 接口层（路由，只做转发） |
| app/core/ | 配置（pydantic-settings）、数据库连接、登录鉴权 |
| app/models/ | SQLAlchemy ORM 数据模型（对应 MySQL 表） |
| app/schemas/ | Pydantic 入参 / 出参校验 |
| app/services/ | 业务逻辑层 |
| app/repositories/ | 数据库读写层 |
| app/data/ | 行情采集、清洗、存储 |
| app/strategies/ | 策略编写与回测 |
| app/execution/ | 实盘下单、订单管理 |
| app/risk/ | 风控：仓位限制、止损、熔断 |
| app/workers/ | 定时任务、异步队列 |
| alembic/ | 数据库迁移（schema 版本管理） |
| tests/ | pytest 测试 |
| scripts/ | 初始化数据库、启动、部署脚本 |

## 分层调用关系

```text
api → services → repositories → MySQL（SQLAlchemy）
         ↓
     strategies / execution / risk / data / workers
```

## 开发约定

- 后端环境：conda `qt-backend`（已创建，Python 3.13.14，位于 `E:\Softwares\Anaconda\envs\qt-backend`），激活方式 `conda activate qt-backend`。
- 已安装依赖：FastAPI 0.141、Uvicorn 0.52、SQLAlchemy 2.0 + PyMySQL、Alembic、pydantic-settings、python-dotenv、pytest；完整依赖清单在骨架搭建时固化到 `pyproject.toml`。
- 项目数据统一放根目录 `data/`（行情、导出、回测、运行日志），不入库。
- MySQL schema 变更一律通过 Alembic 迁移执行，不手工改表。
- 敏感配置（数据库密码等）放 `.env`，不提交到仓库。
