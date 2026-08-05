# alembic — 数据库迁移

MySQL schema 版本管理。schema 变更一律通过 Alembic 迁移执行，不手工改表。

骨架搭建时生成：

- `alembic.ini` — 迁移配置
- `env.py` — 迁移运行环境
- `versions/` — 迁移脚本
