# TRADING_MODE_UPDATE - 2026-08-06

## 完成内容（Phase 0：交易模式骨架）

### 后端

- backend/app/core/config.py：新增 trading_mode（默认 paper，Literal 校验）与 live_enabled（默认 False，实盘硬开关）。
- 新增 backend/app/schemas/trading.py：TradingMode / TradingModeInfo 契约。
- 新增 backend/app/api/trading.py：GET /trading/mode 返回 current / available / live_enabled；available 默认仅 paper，live_enabled 为 true 时追加 live；非法配置防御回退 paper。
- backend/app/schemas/signals.py：SignalConfirm 增加 mode 字段（默认 paper）。
- backend/app/api/signals.py：confirm 按模式路由。mode=live 且未启用时先审计 signal_confirm_blocked 再返回 403；已启用但执行未实现返回 501；paper 路径不变，审计 detail 增加 mode 字段。
- backend/app/execution/live.py：重构为 LiveBroker ABC 适配器接口（place_order / get_account / get_positions）+ LiveBrokerPlaceholder 占位实现。
- backend/app/api/__init__.py：注册 trading 路由。
- backend/.env.example：新增 TRADING_MODE 与 LIVE_ENABLED 配置示例。
- 新增 backend/tests/test_trading_mode.py：模式接口、live 403 与审计、默认 paper 审计、live 启用后 501，共 4 个测试。

### 前端

- frontend/src/shared/types.ts：新增 TradingMode / TradingModeInfo / AccountSummary / LivePosition / LiveOrder / LiveAccountSummary。
- 新增 frontend/src/renderer/stores/useTradingModeStore.ts：全局模式 + localStorage 持久化（qt_trading_mode）+ 从 /trading/mode 拉取可用性，失败回退 paper-only。
- frontend/src/renderer/api/client.ts：新增 tradingEndpoint(mode, path) 按模式拼接端点。
- 新增 frontend/src/renderer/components/TradingModeSwitch.tsx：侧边栏分段切换器、状态徽标（模拟盘蓝 / 实盘红 / 未启用灰）、切换到实盘二次确认弹窗。
- frontend/src/renderer/components/Layout.tsx：挂载时刷新模式可用性并渲染切换器。
- frontend/src/renderer/stores/useSignalsStore.ts：账户摘要 + 数据源按模式路由 + confirm 携带 mode + mock 兜底。
- frontend/src/renderer/pages/SignalsPage.tsx：账户摘要卡片（初始资金 / 现金 / 总资产 / 净值）、确认与拒绝携带 mode、离线兜底时禁用交易按钮。
- frontend/src/renderer/api/mock.ts：新增 mockAccount。
- frontend/src/renderer/styles.css：模式开关与徽标、账户摘要、模态框、按钮禁用样式。
- 工程化：新增 vitest + happy-dom 依赖与 npm test 脚本、vitest.config.ts、2 个测试文件（store 持久化与可用性同步、tradingEndpoint 路由）。

## 验证结果

- 后端 pytest：43 passed（基线 39 + 新增 4）。
- 前端 npm test：2 个测试文件 8 passed。
- 前端 npm run build：tsc + vite build 通过（仅既有 chunk 体积提示）。
- 后端冒烟：GET /trading/mode 返回 200 且结构符合前端契约；confirm(mode=live) 未启用时按 404 / 403 校验链拦截。

## 已知限制

- live 执行仍为占位，真实券商适配与 /live/* 独立表在 Phase 2 实现。
- 前端 live 数据源（/live/*）后端尚不存在；live 模式下信号页会回退 Mock 兜底并禁用交易按钮（预期行为，Phase 2 补齐）。
- 模式切换不迁移在途订单（按计划，切换时仅提示）。
