# FRONTEND_UPDATE - 2026-08-06

## 完成内容
- 脚手架：Vite 6 + React 18 + TS + Electron 33；main/preload/renderer/shared 四层；electron-builder（nsis/portable）。
- API 层：REST 客户端（12s 超时）+ 内置 Mock 降级；连接状态轮询。
- 页面：行情看板（lightweight-charts，8 标的/8 周期/5 时间尺度）、情绪监控（ECharts 仪表+时间线+占比+叠加+热词云）、参数面板（分组表单+预设+校验+保存/重置）、信号与模拟盘（信号卡片+确认/拒绝+持仓/成交/净值+通知）。
- 状态：Zustand 四组 store；30s 轮询。

## 验证结果
- `npm run build` 通过（tsc electron + vite，608 modules）。
- `npx tsc -p tsconfig.json --noEmit` 通过（渲染进程类型零错误）。

## 说明
- UI 中文、注释英文；深色金融主题；K 线署名遵循 Apache-2.0。
- WebSocket 客户端预留，当前用轮询。

