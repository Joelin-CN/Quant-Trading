# GitHub 工程化

本目录存放 GitHub 平台相关配置：

- `workflows/ci.yml` — CI：推送 / PR 到 main 时自动构建与测试（前端 `npm run build`、后端 `pytest`，对应代码存在时生效）
- `PULL_REQUEST_TEMPLATE.md` — PR 模板（含验证清单）
- `dependabot.yml` — 依赖自动更新（npm / pip）

新增 GitHub 相关配置时，在本文件登记用途。
