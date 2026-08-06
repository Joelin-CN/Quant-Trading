# Frontend Sentiment Fix Report - 2026-08-06

## Problem Description

情绪监控页热词云无内容（其余图表正常）。后端 `GET /sentiment/words` 实测返回 30 个词（增长 12 / 上涨 9 / 回购 8 / 净利 7…），数据侧正常。

## Root Cause

前端 `echarts-wordcloud` 依赖已安装但从未 `import` 注册；`SentimentPage.tsx` 中 series `type: "wordCloud"` 属于未注册系列类型，ECharts 静默不渲染。

## Fix Solution

在 `frontend/src/renderer/components/EChart.tsx` 增加 `import "echarts-wordcloud";`，在图表封装层统一注册插件。

## Files Modified

- `frontend/src/renderer/components/EChart.tsx`（新增一行 import）

## Verification Method

- `npx tsc -p tsconfig.json --noEmit`：0 错误。
- `npm run build`：通过（vite，产物 `dist/assets/index-*.js` 中包含 `wordCloud` 插件代码）。
- Electron 应用重启后窗口正常（进程响应中）；热词云应显示接口返回的 30 个词典词。

## Impact Analysis

- 仅影响情绪页热词云渲染；后端接口、其他图表、其他页面无改动。
- 附带收益：图表封装层注册后，未来任何页面使用 `wordCloud` 系列均可直接生效。

## Related Analysis

- 详见 `docs/reports/analysis/SENTIMENT_ANALYSIS_2026-08-06.md`（含时间线单点不可见的另一问题，待另行修复）。
