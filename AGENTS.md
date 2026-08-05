# AGENTS.md 工作指南

本文档记录与 Codex / Claude 等 AI 代理协作开发本项目的工作模式、规范和最佳实践。

---

## 项目概况

- 量化交易平台 monorepo：`frontend/`（Electron 桌面应用）与 `backend/`（FastAPI + MySQL）放在同一仓库。
- 前端按 Electron 进程划分：`main`（主进程）/ `preload`（预加载）/ `renderer`（渲染进程）/ `shared`（共享层）。
- 后端技术栈已确定：Python FastAPI + MySQL，当前为规划结构，骨架待搭建。

---

## 工作模式

### 多 Agent 协作模式（推荐）

本项目采用 **主持人-分发-总结** 的工作模式，适用于复杂的多步骤任务：

```
用户 → 主持人 Codex
       ↓
       ├─ 分析 Agent（问题定位 / 架构分析） → 返回报告，等待确认
       ├─ 前端 Agent（Electron / renderer / main） → 独立完成，返回结果
       ├─ 后端 Agent（API / 策略 / 风控） → 独立完成，返回结果
       └─ 文档 Agent（汇总修改，更新 README / CHANGELOG / docs） → 收尾
```

#### 典型工作流程

**阶段 1：问题分析与任务分解**
- 主持人接收用户需求
- 深入分析问题范围和依赖关系
- 将复杂任务拆解为独立子任务
- 明确各子任务的输入 / 输出

**阶段 2：并行 / 串行执行**
- 启动多个专项 Agent
- 各 Agent 独立完成特定领域的工作（代码修改、分析、验证）
- 主持人监控进度，协调依赖关系；存在依赖时改为串行执行

**阶段 3：文档同步**
- 所有代码修改完成后，启动文档 Agent
- 读取所有修改记录，统一更新 CHANGELOG、README、接口文档等
- 创建会话总结与验证清单

#### 本项目规划示例（首轮开发）

```
Phase 1 (P0 工程基础):
  ├─ 前端 Agent: Electron + Vite + React 脚手架搭建
  └─ 后端 Agent: FastAPI + MySQL 服务骨架搭建（技术栈已定）

Phase 2 (P1 核心链路):
  ├─ 前端 Agent: K 线页面 + 行情接口接入
  └─ 后端 Agent: 行情数据采集与 API 实现

Phase 3 (P2 文档同步):
  └─ 文档 Agent: 更新 README / docs/changelog/CHANGELOG.md / docs/design/architecture.md
```

---

## 目录与文件组织规范

### 核心目录结构

```
项目根目录 (F:\Quant Trading)/
├── AGENTS.md                 # 本文件 - 协作指南
├── README.md                 # 项目主文档
├── LICENSE                   # MIT 许可证
├── .gitignore                # 忽略规则
├── .gitattributes            # 换行符规则
│
├── frontend/                 # Electron 桌面前端
│   ├── src/main/             # 主进程：窗口、生命周期、托盘、快捷键
│   ├── src/preload/          # 预加载：渲染进程与主进程的安全桥（IPC）
│   ├── src/renderer/         # 渲染进程：用户界面（api/components/pages/stores/hooks/utils/types/assets）
│   ├── src/shared/           # 主进程 / 渲染进程共用的类型与常量
│   ├── resources/            # 打包资源：应用图标等
│   ├── tests/                # 前端测试
│   ├── package.json          # 依赖与版本（后续创建）
│   └── electron-builder.yml  # 打包配置（后续创建）
│
├── backend/                  # 后端服务：Python FastAPI + MySQL
│   ├── app/                  # 应用主目录
│   │   ├── main.py           # 应用入口（后续创建）
│   │   ├── api/              # HTTP 接口层（路由，只做转发）
│   │   ├── core/             # 配置（pydantic-settings）、数据库连接、鉴权
│   │   ├── models/           # SQLAlchemy ORM 数据模型（对应 MySQL 表）
│   │   ├── schemas/          # Pydantic 入参 / 出参校验
│   │   ├── services/         # 业务逻辑层
│   │   ├── repositories/     # 数据库读写层
│   │   ├── data/             # 行情采集、清洗、存储
│   │   ├── strategies/       # 策略编写与回测
│   │   ├── execution/        # 实盘下单、订单管理
│   │   ├── risk/             # 风控：仓位、止损、熔断
│   │   └── workers/          # 定时任务、异步队列
│   ├── alembic/              # MySQL 数据库迁移（schema 版本管理）
│   ├── tests/                # pytest 测试
│   ├── scripts/              # 初始化数据库、启动、部署脚本
│   ├── pyproject.toml        # 依赖与版本（后续创建）
│   └── .env.example          # 环境变量样例（后续创建）
│
├── docs/                     # 文档中心：每个子目录一个用途
│   ├── README.md             # 文档索引（唯一入口）
│   ├── design/               # 常青设计文档：architecture / api / data / deployment
│   ├── changelog/            # 版本变更：CHANGELOG.md
│   ├── reports/              # 过程报告（带日期）
│   │   ├── analysis/         # 分析报告
│   │   ├── fixes/            # 修复报告
│   │   └── updates/          # 更新记录
│   ├── sessions/             # 会话总结
│   ├── validation/           # 验证清单
│   └── logs/                 # 开发日志
│
├── data/                     # 项目数据：行情/导出/回测/运行日志（git 忽略）
│   ├── market/               # 行情数据（K线、tick 原始与缓存）
│   ├── exports/              # 导出文件（CSV / Excel / 报表）
│   ├── backtest/             # 回测结果与报告
│   ├── logs/                 # 运行日志（应用运行时产生）
│   └── tmp/                  # 临时文件
│
├── references/               # 本地开源项目参考库（不提交，仅索引入库）
└── .github/                  # GitHub 工程化（CI / PR 模板 / Dependabot）
```

### 文档归档规则

- 每个目录最多保留一个 `README.md` 作为入口，外层不散落其他 md 文件。
- 除 README 外的文档一律按类型归档到 `docs/` 对应子目录。
- 带日期的过程文档命名格式见下表。

### 文档命名规范

| 类型 | 命名格式 | 示例 | 位置 |
|------|---------|------|------|
| 架构文档 | `architecture.md` | `architecture.md` | `docs/design/` |
| 接口文档 | `api.md` | `api.md` | `docs/design/` |
| 数据设计 | `data.md` | `data.md` | `docs/design/` |
| 部署文档 | `deployment.md` | `deployment.md` | `docs/design/` |
| 版本变更 | `CHANGELOG.md` | `CHANGELOG.md` | `docs/changelog/` |
| 分析报告 | `<MODULE>_ANALYSIS_YYYY-MM-DD.md` | `KLINE_ANALYSIS_2026-08-06.md` | `docs/reports/analysis/` |
| 修复报告 | `<MODULE>_FIX_YYYY-MM-DD.md` | `EXECUTION_FIX_2026-08-06.md` | `docs/reports/fixes/` |
| 更新记录 | `<MODULE>_UPDATE_YYYY-MM-DD.md` | `STRATEGY_UPDATE_2026-08-06.md` | `docs/reports/updates/` |
| 会话总结 | `SESSION_LOG_YYYY-MM-DD.md` | `SESSION_LOG_2026-08-06.md` | `docs/sessions/` |
| 验证清单 | `VALIDATION_AFTER_*.md` | `VALIDATION_AFTER_2026-08-06.md` | `docs/validation/` |
| 开发日志 | `YYYY-MM-DD_<topic>.md` | `2026-08-06_kline_debug.md` | `docs/logs/` |

### 语言规范

- 面向用户的说明（README、docs、AGENTS.md）以中文为主。
- 代码与代码注释以英文为主。

---

## Agent 任务设计原则

### 1. 单一职责原则

每个 Agent 应该：
- 专注于一个明确的技术领域（如"K 线性能优化"、"行情数据链路分析"）
- 有清晰的输入和输出定义
- 不依赖其他 Agent 的中间结果（如有依赖，使用串行执行）

### 2. Agent 类型分类

| 类型 | 特征 | 示例 |
|------|------|------|
| 分析型 Agent | 只读分析，生成报告，不修改代码 | 行情链路深度分析 |
| 修复型 Agent | 修改代码，解决特定问题 | K 线分页加载修复 |
| 前端型 Agent | 完成 Electron / UI 相关开发 | 下单面板实现 |
| 后端型 Agent | 完成 API / 策略 / 风控相关开发 | 回测服务实现 |
| 文档型 Agent | 汇总修改，更新所有文档 | 版本收尾文档更新 |

### 3. Agent Prompt 设计要点

**必须包含的信息：**
- 背景信息（当前项目状态、之前的工作）
- 具体任务（要做什么、不要做什么）
- 文件范围（需要读取 / 修改哪些文件）
- 输出要求（生成什么文档、修改哪些代码）
- 验证标准（如何确认任务完成）

**典型结构：**

```markdown
你的任务是[具体任务描述]。

## 背景信息
[项目当前状态，相关历史]

## 你的任务
### 第 1 步：[步骤名]
[详细说明]

### 第 2 步：[步骤名]
[详细说明]

## 输出要求
1. [文档 / 代码 A]
2. [文档 / 代码 B]

## 验证标准
- [ ] 检查项 1
- [ ] 检查项 2
```

### 4. 文档 Agent 的特殊职责

文档 Agent 是最后执行的 Agent，负责：
- **读取所有修改记录**（从其他 Agent 的输出文档）
- **统一更新核心文档**：
  - `docs/changelog/CHANGELOG.md` — 添加新版本条目
  - `README.md` — 更新技术栈、示例、最近修改
  - `docs/design/api.md` — 同步接口变更
  - `docs/design/architecture.md` — 同步架构变更
- **创建会话总结**：`docs/sessions/SESSION_LOG_YYYY-MM-DD.md`
- **创建验证清单**：`docs/validation/VALIDATION_AFTER_*.md`

---

## 版本管理规范

### Semantic Versioning

本项目遵循语义化版本 `MAJOR.MINOR.PATCH`：

| 版本位 | 变更类型 | 示例 |
|--------|---------|------|
| MAJOR | 不兼容的 API / 架构变更 | 2.0.0 |
| MINOR | 向后兼容的功能新增 | 1.3.0 |
| PATCH | 向后兼容的问题修复 | 1.2.1 |

### 版本记录位置

- 前端版本记录于 `frontend/package.json`。
- 后端版本记录于 `backend/pyproject.toml`（骨架搭建时创建）。
- 版本变更统一记录于 `docs/changelog/CHANGELOG.md`。
- 尚未发布正式版本前，开发阶段可标记为 `0.x.y`。

---

## Git 工作流规范

### 分支模型

- 个人开发阶段：直接在 `main` 上开发与提交。
- 进入多人协作或功能复杂后：改用 feature 分支 + PR 合入，并开启 main 分支保护。

### 提交信息规范（Conventional Commits）

| 前缀 | 用途 | 示例 |
| ---- | ---- | ---- |
| feat | 新功能 | `feat: 新增 K 线页面` |
| fix | 缺陷修复 | `fix: 修复行情推送重连` |
| docs | 文档变更 | `docs: 补充接口文档` |
| chore | 工程杂项 | `chore: 初始化 CI` |
| refactor | 重构（行为不变） | `refactor: 拆分行情服务` |
| test | 测试相关 | `test: 补充回测单测` |

- 主题行简洁（建议 ≤ 72 字符），需要时在正文说明背景与影响。

### 提交前检查

- 用 `git status` 确认只包含本次变更相关文件。
- `data/`、`references/` 内容不得误加入提交。
- 涉及接口或架构变更时，先同步 `docs/design/` 对应文档。

### 版本发布流程

1. 更新 `docs/changelog/CHANGELOG.md`（把 Unreleased 内容整理为新版本条目）。
2. 更新版本号（`frontend/package.json` 或 `backend/pyproject.toml`）。
3. 提交并打 tag：`git tag v0.1.0`。
4. 推送提交与 tag：`git push origin main --tags`。

### CI 与依赖更新

- `.github/workflows/ci.yml`：推送 / PR 到 main 时自动构建与测试（前端 `npm run build`、后端 `pytest`；对应代码文件存在时才会生效）。
- `.github/dependabot.yml`：npm / pip 依赖更新由 Dependabot 自动开 PR。
- 新增 CI 步骤时，同步更新本文件与 `.github/README.md`。

---

## 开发环境与工具

### 前端环境
- **运行时**: Node.js v24 + npm 11
- **包管理**: 统一使用 npm（本机未安装 yarn / pnpm / bun）
- **技术规划**: Electron + React + TypeScript

### Python 后端环境
- **环境**: conda `qt-backend`（已创建，Python 3.13.14，位于 `E:\Softwares\Anaconda\envs\qt-backend`）
- **框架**: FastAPI 0.141 + Uvicorn 0.52（已安装）
- **数据库**: MySQL 8.0（本机 3306 端口，数据目录 `E:\MySQLData`），ORM 用 SQLAlchemy 2.0 + PyMySQL，schema 迁移用 Alembic（均已安装）
- **配置与测试**: pydantic-settings、python-dotenv、pytest（均已安装）
- **依赖管理**: `backend/pyproject.toml`（骨架搭建时创建），统一用 `pip`
- **调用方式**: `conda activate qt-backend` 后使用 `python` / `pip`
- **项目数据**: 行情、导出、回测、运行日志统一放根目录 `data/`（不入库）

### 编辑器与路径规范
- VSCode / JetBrains IDE 均支持
- 系统路径使用 Windows 风格：`F:\Quant Trading\...`
- 代码与文档中引用项目文件使用正斜杠：`frontend/src/renderer/...`

---

## 协作最佳实践

### 1. 修改前先分析
- 重大变更前，先启动只读分析 Agent
- 生成分析报告供用户确认
- 确认后再启动修复 Agent

### 2. 渐进式修改
- 按优先级分批执行（P0 → P1 → P2）
- 每批完成后等待用户确认
- 避免一次性修改过多文件

### 3. 保持文档同步
- 代码修改后立即更新对应文档
- 文档 Agent 应在所有代码修改完成后执行
- 确保 CHANGELOG、README、接口文档三者一致

### 4. 验证驱动开发
- 每次修改后创建验证清单
- 明确 P0（必须）、P1（重要）、P2（可选）验证项
- 提供可执行的测试步骤与预期结果（前端构建 / 后端测试 / 回测对照）

### 5. 问题追溯
- 重要修复必须创建带日期的报告文档
- 记录问题发现、根因分析、修复方案、验证方法
- 便于未来回溯和知识传承

### 6. 边界与安全
- 执行 git 操作（init / add / commit / push / 分支 / tag）前需用户明确授权；获得授权后按"Git 工作流规范"执行
- `references/` 下的第三方代码仅供本地参考，不修改、不提交
- `data/` 下的行情数据、运行日志等不入库；需要共享的数据导出到 `data/exports/` 后另行处理
- `.env`、密钥等敏感文件绝不写入代码或文档

---

## 典型工作流示例

### 场景：用户报告"K 线图行情不更新"

**Step 1: 问题确认与分析**
```
用户："K 线图行情不更新"
↓
主持人 Codex：
1. 询问具体现象（所有标的都不更新，还是单个？有无报错？）
2. 询问是否最近改过接口或数据结构
3. 检查前端 api 层与后端日志
```

**Step 2: 启动分析 Agent（可选，复杂问题推荐）**
```
Agent（只读分析）:
- 读取 frontend/src/renderer/api/ 与 backend/app/data/、workers/ 相关代码
- 分析数据链路（采集 → 存储 → API → WebSocket → 前端渲染）
- 生成分析报告：可能的 3 个原因
↓
用户确认：原因 2 最可能
```

**Step 3: 启动修复 Agent**
```
Agent（修复型）:
- 修改对应代码（后端推送逻辑或前端订阅逻辑）
- 更新注释
- 创建修复报告 docs/reports/fixes/<MODULE>_FIX_YYYY-MM-DD.md
```

**Step 4: 启动文档 Agent**
```
Agent（文档型）:
- 读取修复报告
- 更新 docs/changelog/CHANGELOG.md 与 docs/design/api.md
- 创建验证清单 docs/validation/VALIDATION_AFTER_*.md
```

**Step 5: 用户验证**
```
用户按验证清单执行（启动前后端、观察行情更新）
→ 通过：由用户执行提交（或明确授权 Codex 执行）
→ 失败：回滚修改，重新分析
```

---

## 文档模板

### 修复报告模板

```markdown
# [Module] Fix Report - YYYY-MM-DD

## Problem Description
[问题描述]

## Root Cause
[根因分析]

## Fix Solution
[修复方案]

## Files Modified
[修改文件列表]

## Verification Method
[验证方法]

## Impact Analysis
[影响分析]
```

### 验证清单模板

```markdown
# Validation Checklist - YYYY-MM-DD

## P0（必须）
- [ ] 前端构建通过（npm run build）
- [ ] 后端测试通过（pytest，backend/ 下）

## P1（重要）
- [ ] 手工验证关键路径（如行情刷新、下单流程）

## P2（可选）
- [ ] 边界场景（断网重连、异常数据、大成交量）
```

---

## 注意事项

### Token 预算管理
- 大型分析 / 重构任务预留充足上下文，必要时分阶段执行
- 如遇上下文不足，将任务拆分为多个独立子任务分批完成

### 工具错误处理
- 遇到环境或工具错误时，先简化任务重试
- 仍失败则拆分子任务，或由主持人直接接管完成
- 记录错误类型，便于未来规避

### 文件路径规范
- 系统路径使用反斜杠：`F:\Quant Trading\...`
- 代码与文档中引用项目文件使用正斜杠：`frontend/src/renderer/...`

---

**文档版本**: 0.1
**创建日期**: 2026-08-06
**最后更新**: 2026-08-06
