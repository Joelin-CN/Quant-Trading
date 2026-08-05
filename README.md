# Quant-Trading

个人量化交易平台：Electron 桌面前端 + 独立后端，涵盖行情展示、策略回测与实盘交易。

> 当前状态：目录骨架与后端环境已就位，前后端代码待开发。

## 技术栈规划

| 模块 | 技术 | 状态 |
| ---- | ---- | ---- |
| 前端 | Electron + React + TypeScript | 待开发 |
| 后端 | Python FastAPI | 技术栈已确定，待开发 |
| 数据库 | MySQL 8（本机 3306） | 已就绪 |

## 项目结构

```text
Quant-Trading/
├── frontend/     # Electron 桌面前端（main / preload / renderer / shared）
├── backend/      # 后端服务（FastAPI + MySQL）
├── references/   # 本地开源项目参考库（不提交，仅保留索引）
├── docs/         # 文档中心（design / changelog / reports / sessions / validation / logs）
├── data/         # 项目数据（行情/导出/回测/日志，不入库）
├── .github/      # GitHub 工程化：CI/CD 工作流
├── README.md
├── AGENTS.md     # 开发协作规范
└── LICENSE       # MIT
```

各模块详细目录与职责见 [frontend/README.md](frontend/README.md) 与 [backend/README.md](backend/README.md)。

## 开发与协作

- 协作规范见 [AGENTS.md](AGENTS.md)（含 Git 工作流、提交信息规范、文档归档规则）
- GitHub 工程化配置见 `.github/`（CI / PR 模板 / Dependabot）

## 快速开始

> 待补充：启动命令（后端环境 `qt-backend` 已创建并装好依赖，见 [backend/README.md](backend/README.md)）。

## 文档

- [docs/](docs/README.md) — 设计文档与接口文档索引

## 许可证

[MIT](LICENSE)
