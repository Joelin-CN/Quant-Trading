# KEYWORD_LLM_UPDATE - 2026-08-06

## 背景

原关键词提取为词典子串计数（P0），同一池内会同时出现"上涨/攀升/走高"等冗余表达与"上涨/下跌"并存，不够简练。用户决定改用 LLM 提取（DeepSeek API），并升级版本号。

## 方案

### 后端（工作包 1）
- 新增 `backend/app/services/keyword_service.py`：LLM 主路径 + 词典降级 + 10 分钟内存缓存。
- LLM 调用：`POST {DEEPSEEK_BASE_URL}/chat/completions`，模型 `deepseek-v4-flash`，`response_format={"type":"json_object"}`，system prompt 要求输出 8-15 个去冗余关键词（word/value/sentiment）。
- 输入：近 3 天新闻（最多 80 条，每条截断 160 字符，总量 ≤8000 字符）。
- 降级：无 API Key、网络失败、JSON 解析失败 → 回退词典法并记录日志；响应头 `X-Keyword-Method` 标识当前方式。
- `/sentiment/words` 响应项新增可选 `sentiment` 字段（向后兼容）。
- 配置：`DEEPSEEK_API_KEY`（仅 `.env`）、`DEEPSEEK_BASE_URL`、`DEEPSEEK_MODEL`、`DEEPSEEK_TIMEOUT`。

### 前端（工作包 2）
- 词云按情绪着色（正面红 / 负面绿 / 中性灰）+ 图例 + 提取方式说明。
- `SentimentWord` 类型与 mock 数据同步更新。

### 版本与文档（工作包 3）
- 版本号：backend 0.1.0 → **0.2.0**；frontend 0.1.0 → **0.2.0**（MINOR）。
- CHANGELOG：新增 [0.2.0] 条目；Phase 0-4 内容归档为 [0.1.0]。
- 更新 api.md / data.md 契约说明。

## 验证

- [x] 后端 pytest：17 passed（新增关键词服务 4 用例：LLM 解析、降级、缓存、无 key 词典路径）
- [x] 前端 `npx tsc --noEmit`：0 错误；`npm run build` 通过
- [x] 真实 DeepSeek 调用验证：`GET /sentiment/words` 返回 200，`X-Keyword-Method: llm`，输出 12 个简练主题词（人工智能/科技股/伊朗/霍尔木兹海峡/原油/黄金/美股/SpaceX/半导体…），无词典噪声
- [x] `/health` 版本号 0.2.0（统一 `app.__version__` 与 `settings.app_version`）
- [x] Electron 重启后界面正常（进程响应）

## 实现过程发现的问题（已修复）

1. `deepseek-v4-flash` 默认开启思考模式，推理 token 计入输出，`max_tokens=1000` 时正文可能被截断导致无 JSON → 显式 `"thinking":{"type":"disabled"}` + `max_tokens=2000`。
2. 响应头 `X-Keyword-Method` 原先按"是否有 Key"判断，与实际降级结果不一致 → 改为记录实际使用的提取方法。
3. `/health` 版本号取自 `settings.app_version`，与 `app.__version__` 不一致 → 统一为 0.2.0。

## 风险与备注

- LLM 输出不稳定：已做 JSON 容错解析、数值钳制（0-100）、情绪白名单归一化。
- 成本：`deepseek-v4-flash` 输入 ¥1/百万 tokens、输出 ¥2/百万 tokens（官方 2026-08 定价，官方提示近期将上调）；每日轮询由 10 分钟缓存控制。
- 密钥安全：API Key 仅写入 `backend/.env`（git 忽略），未进入代码、文档或 `.env.example`；本次对话中的明文 Key 建议在 platform.deepseek.com 定期轮换。
