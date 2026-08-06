# FRONTEND_RESEARCH - 2026-08-06

> 范围：Electron + React + TypeScript 桌面前端的三块核心功能调研——K 线行情图（时间尺度切换）、新闻/市场情绪可视化、可调参数面板（持久化），以及可借鉴的开源量化前端项目。

## 1. 图表库对比

| 库 | 性能/体积 | 时间尺度切换 | 离线（Electron） | React 集成 | 许可证 | 结论 |
| ---- | ---- | ---- | ---- | ---- | ---- | ---- |
| TradingView lightweight-charts | 极佳，Canvas，体积小 | 支持任意时间粒度数据（分钟/日/周/月），缩放平移内置 | 完全本地渲染，无网络依赖 | 官方 API + 社区 React 封装（@ukorvl/lightweight-charts-react-components） | Apache-2.0（需保留 TradingView 署名） | **首选** |
| ECharts | 良好，功能全 | dataZoom 组件成熟（缩放/滚动/窗口），K 线 + 大量图型 | 本地渲染 | 官方 echarts-for-react | Apache-2.0 | 情绪图/仪表盘首选，K 线备选 |
| KLineChart（klinecharts） | 良好，专为 K 线设计，内置指标 | 时间粒度切换 + 指标齐全 | 本地渲染 | 有社区封装 | MIT | 备选，内置指标省事 |
| exeria-charts | 高性能金融图表 | 支持批量历史 + 实时流 | 本地 | 文档示例 | source-available（自托管） | 观察项，验证后再评估 |
| TradingView Charting Library（完整版） | 最强 | 完整产品级 | 本地 | — | 专有许可，禁止个人/私有项目免费使用 | ❌ 桌面私有应用不采用 |

来源：lightweight-charts 官方仓库 https://github.com/tradingview/lightweight-charts ；React 封装 https://jsr.io/@ukorvl/lightweight-charts-react-components ；ECharts dataZoom 说明 http://m.imooc.com/wiki/echarts-datazoom ；exeria-charts https://github.com/efixdata/exeria-charts 。

## 2. 时间尺度切换方案

- **推荐做法**：前端只做交互，后端按 `symbol + period(klt) + 起止时间` 返回聚合后的 OHLCV。周期枚举：`1/5/15/30/60`（分钟）、`101/102/103`（日/周/月，东财 klt 约定）。前端"近1周/近1月/3月/半年/1年"按钮仅决定请求的起止日期，数据粒度由可见范围自动选择（短区间用分钟线，长区间用日线），避免前端本地聚合的时区/复权坑。
- 备选：前端 dataZoom 只做窗口缩放（ECharts 或 lightweight-charts 自带），数据一次性加载；仅当单标的单周期数据量 < 5 万根时采用。

## 3. 情绪可视化方案

- 主图：**情绪分数时间线**（ECharts line/area，[-1, 1] 区间，叠加 0 轴与正负色带），支持按"全网 / 标的池"切换。
- 辅图：每日新闻条数柱状图 + 正/中/负占比堆叠，极端情绪（单日分数超阈值）高亮。
- 仪表盘：0-100 综合情绪指数仪表/进度条（参考恐慌贪婪指数九分项框架，但只用免费接口）。
- 关联视图：情绪指数（次坐标轴）叠加 K 线/净值曲线，直接观察情绪与走势背离；按池聚合的热词云（ECharts word cloud）。
- 数据契约：`GET /sentiment?symbol=&days=` 返回 `[{date, score, pos, neu, neg, news_count}]`，前端零计算。
- 参考：JBAC-Strategy-Foundry（FinBERT 情绪 + 实时仪表盘）https://github.com/JaiAnshSB26/JBAC-Strategy-Foundry ；Quantis（FastAPI + React 量化分析平台）https://github.com/QuantSingularity/Quantis 。

## 4. 可调参数面板 + 持久化

- 前端：Zustand 管理参数表单状态（策略参数组 / 风控参数组 / 数据参数组），React Hook Form 做校验。
- 持久化：`GET/PUT /params` 保存到 MySQL `params` 表（按 group + key，带版本号与更新时间），前端启动时拉取；Electron 离线降级用 localStorage 缓存。
- 保存流程：面板修改 → 校验（如 0 < 单只仓位 ≤ 100%）→ PUT → 后端记录 audit 日志 → 返回成功 → 前端 toast；策略参数变更后可选"触发一次回测预览"。
- 预设方案：支持多套命名预设（保守/均衡/激进）一键切换；参数范围/步进校验（如动量窗口 5-120 日），非法值拒绝提交。
- 生效机制：低频场景下参数保存后在下一次信号生成（每日定时）自动生效，UI 明确提示"参数将在下次信号计算时生效"。

## 5. 开源参考项目

| 项目 | URL | 借鉴点 |
| ---- | ---- | ---- |
| vnpy_webtrader | https://github.com/vnpy/vnpy_webtrader | REST + WebSocket 服务端管理接口模式，交易管理界面思路 |
| Quantis | https://github.com/QuantSingularity/Quantis | FastAPI 后端 + React 仪表盘的工程结构 |
| JBAC-Strategy-Foundry | https://github.com/JaiAnshSB26/JBAC-Strategy-Foundry | 情绪分析 + 模拟盘 + 多渠道告警一体化设计 |
| ema-sharpe-dashboard | https://github.com/zaydabash/ema-sharpe-dashboard | 多策略回测仪表盘：绩效指标 + 蒙特卡洛 + 成本/滑点配置 |
| alpha-engine | https://github.com/Leotaby/alpha-engine | walk-forward 优化 + 交互式仪表盘 |
| streametf | https://github.com/yingxincui/streametf | ETF 回测/动量/技术分析的可交互图表形态 |
| OpenTerminalUI | https://github.com/Hitheshkarthan/OpenTerminalUI | 行情 + 图表 + 组合管理一体化终端布局 |
| jiuzhang-algor（A 股多智能体投研终端） | https://github.com/Ksyniko/jiuzhang-algor | 自选 ETF 池、情绪/资金流面板、筛选回测一体 |
| bytemanxie/light-weight-charts | https://github.com/bytemanxie/light-weight-charts | K 线实时更新、十字光标、OHLC 图例实现 |
| OsafAliSayed/crypto-dashboard | https://github.com/OsafAliSayed/crypto-dashboard | Electron 壳 + 自动刷新 + 打包配置的工程参考 |
| Robot-Dog/ETF-Strategies | https://github.com/Robot-Dog/ETF-Strategies | 参数面板模式（按策略动态显示参数输入）+ 回测指标展示 |

## 6. 结论摘要

- K 线：lightweight-charts（Apache-2.0）为主，ECharts 兜底情绪类图表；时间尺度切换走后端聚合接口。
- 情绪页：综合情绪仪表 + 情绪-价格叠加曲线 + 每日条数/正负占比 + 热词云，数据由后端提供契约化结构。
- 参数面板：Zustand + React Hook Form + `/params` API + MySQL 持久化 + audit 日志 + 命名预设，离线 localStorage 兜底。
- 推送：信号/情绪更新用 WebSocket 轻推送，行情不做实时流（低频场景）；K 线署名遵守 Apache-2.0 attribution 要求（attributionLogo）。
