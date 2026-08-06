# STRATEGY_RESEARCH - 2026-08-06

> 范围：A 股场内 ETF 低频策略调研（GitHub 开源项目 + 券商研报 + 学术文献），面向"1000 元本金、持仓最多 2 只、交易频率 ≤1 次/日"的约束。

## 1. 调研来源清单

| 类型 | 名称 | URL | 一句话结论 |
| ---- | ---- | --- | ---- |
| 开源文章 | dao-quant-research：板块轮动量化（四维度/六模型） | https://github.com/laozdao/dao-quant-research/blob/main/articles/M03-volume-price-engine/M03-07-sector-rotation-quantification.md | 系统梳理动量轮动、均值回归、相对强弱 RSI、均线能量、宏观因子、多策略融合六类模型，附 ETF 实战与回测框架 |
| 开源策略 | goldcoast/quanStrategy（聚宽策略：ETF 核心资产轮动） | https://github.com/goldcoast/quanStrategy | 基于动量得分 + 市场情绪的 ETF 轮动，聚宽平台可直接参考 |
| 开源策略 | promise1121/ETF-Mega7-Strategy（风险调整后动量轮动） | https://github.com/promise1121/ETF-Mega7-Strategy | 多周期动量（短/中/长）合成 + 风险调整后排序，比单一动量更稳 |
| 开源策略 | RT19702/etf（实时 ETF 轮动） | https://github.com/RT19702/etf | 动量 + 波动率轮动，集成信号过滤、风控、市场情绪 |
| 策略社区 | BigQuant：动量阈值止损 ETF 轮动 | https://bigquant.com/square/f8e10c5e-aabc-4228-aa97-5d8b0c01cbda | 创业板/纳指/黄金三类低相关资产 + 动量 + 止损 |
| 策略社区 | BigQuant：ETF 多因子动量轮动（12 只 ETF 池） | https://bigquant.com/square/ai/b10f475d-f8ac-cdd9-08be-2bb6b6f6b8e4 | 0.4×1月动量 + 0.6×3月动量，20 日均线趋势过滤（跌破强制出局），等权持仓 |
| 券商研报 | 《由宏观周期下行业轮动策略引发的思考：行业动量策略的改进与ETF组合落地》 | https://stock.finance.sina.com.cn/stock/go.php/vReport_Show/kind/11/rptid/792253905082/index.phtml | 等权 ETF 行业轮动 2018 年底以来扣费年化 18.46%、夏普约 0.90；行业动量近年有衰减 |
| 券商研报 | 《指数化配置系列研究(6)：相对旋转图 RRG 框架下的行业和 ETF 轮动策略》 | http://stockfinance.sina.cn/stock/go.php/paper/reportid/833015476574/index.phtml | RRG 相对旋转图 + 扩散指标做行业/ETF 轮动，进阶可选 |
| 券商研报 | 《基于ETF的A股因子配置研究：从风格ETF到ETF风格》 | https://stock.finance.sina.com.cn/stock/go.php/vReport_Show/kind/search/rptid/807900795577/index.phtml | 红利低波 ETF 组合与指数相关系数 93.88%，防守属性好 |
| 学术论文 | 《On the Reason for "Weak Monthly Momentum Effect" in the Chinese Stock Market》（上财，2020） | https://qks.sufe.edu.cn/J/CJYJ/Article/Details/A67fdee67-f823-44ad-8489-d42bcfae03ae | A 股月度动量弱源于 T+1 隔夜折价，但日内/隔夜存在动量 |
| 学术论文 | Momentum effect and contrarian effect in China's A-share market（Pacific-Basin Finance Journal，2023） | https://www.sciencedirect.com/science/article/abs/pii/S0927538X2300197X | A 股存在短期动量效应，注册制改革后动量/反转结构有变化 |
| 学术论文 | Salience and return reversals: Evidence from China（2025） | https://www.sciencedirect.com/science/article/abs/pii/S0927538X25003749 | A 股反转效应显著，凸显趋势类策略需带择时过滤 |
| 学术论文 | 基于低拥挤度的行业 ETF 动量策略研究 | https://s.wanfangdata.com.cn/paper?q=作者:"卞雯瑞" | 拥挤度过滤可改善行业 ETF 动量策略 |
| 开源工具 | yingxincui/streametf（Streamlit ETF 回测分析） | https://github.com/yingxincui/streametf | 组合/定投/动量回测与指标分析的成熟参考实现 |
| 开源策略 | Robot-Dog/ETF-Strategies（多策略 ETF 回测系统） | https://github.com/Robot-Dog/ETF-Strategies | 双均线 + 市场情绪策略、T+1 与费用建模、夏普/回撤/胜率/SQN 指标体系 |
| 开源工具 | JazCz/ETF_Strategy（动量轮动 + 遗传算法寻优） | https://github.com/JazCz/ETF_Strategy | 参数寻优工程化参考（本项目以网格 + WFO 为主） |
| 开源工具 | TonyMa1/walk-forward-backtester | https://github.com/TonyMa1/walk-forward-backtester | Walk-Forward 优化参考实现 |
| 开源工具 | DaruFinance/quant-research-framework | https://github.com/DaruFinance/quant-research-framework | 防前视校验、DSR/PSR 过拟合诊断、费用/滑点现实约束 |
| 开源策略 | tmacsyf/syf_quant-trading（RSI 均值回归等） | https://github.com/tmacsyf/syf_quant-trading | 均值回归候选策略模板 |
| 学术经典 | Jegadeesh & Titman (1993), Journal of Finance | — | 动量效应经典：过去 3-12 个月表现好的资产继续跑赢 |
| 学术经典 | Moskowitz & Grinblatt (1999), Journal of Finance | https://www.aqr.com/insights/research/journal-article/do-industries-explain-momentum | 行业动量解释大部分个股动量 → 行业/板块 ETF 轮动有学术基础 |
| 学术经典 | Faber (2007) A Quantitative Approach to Tactical Asset Allocation | https://www.gestaltu.com/2013/05/dynamic-asset-allocation-for-practitioners-part-1-the-many-faces-of-momentum-2.html/ | 200 日均线择时 + 相对强弱轮动显著降回撤 |
| 学术论文 | 杨凯琳 (2026)《基于动量与风险优化双重视角的ETF行业轮动策略研究》 | https://www.hanspub.org/journal/paperinformation?paperid=137774 | 动量 + 协方差收缩月度轮动，2021.6-2025.12 累计收益 74.81%、夏普 0.567，稳健性检验显示不依赖特定参数 |
| 学术论文 | Empirical study of portfolio rebalancing strategies in the Chinese ETF market (2026) | https://www.sciencedirect.com/science/article/abs/pii/S1544612326006471 | 2015.1-2025.5 中国 ETF 双基金定期再平衡研究，与本项目直接相关 |

## 2. A 股 ETF 低频策略全景

按 dao-quant-research 的框架，轮动可拆为四维度（行业、风格、大小盘、主题）与六类模型（动量、均值回归、相对强弱、均线能量、宏观因子、多策略融合）。对"2 只池子 + 日频"约束，最相关的是：

1. **动量轮动（双动量）**：绝对动量（是否跑赢无风险/现金）+ 相对动量（池内排序）。实现简单、参数少，是多数开源实现的基础。
2. **趋势过滤（择时）**：20/60 日均线、20 日新高、RSRS 等过滤熊市，避免动量在下跌段持续开仓。BigQuant 示例与券商研报都强调趋势过滤对 A 股动量至关重要。
3. **风险调整后动量**：用收益/波动率（或夏普）替代原始收益率排序，降低高波动标的入选概率。
4. **低波/红利防守**：红利低波 ETF 作为防御底仓或轮动候选之一，熊市表现稳健。
5. **均值回归/网格**：交易频繁、对成本敏感，1000 元资金下不推荐，仅作 P2 参考。

## 3. 候选策略对比（面向 1000 元 + 2 只持仓）

| 策略 | 机制 | 所需数据 | 参数（默认） | 优点 | 缺点 | 小资金适配 |
| ---- | ---- | ---- | ---- | ---- | ---- | ---- |
| S0 双均线交叉（基准对照） | 快线/慢线金叉买入、死叉卖出，池内逐只打分、最多持有 2 只 | 日线 5 年 | 快线 10、慢线 30/60 | 最简单透明 | 震荡市假信号多 | ★★★★☆ |
| S1 双动量轮动 + 趋势过滤 | 池内按 20 日动量排序，收盘价须在 20 日均线上方，选前 1-2 只；无标的满足则空仓 | 日线 5 年 | 动量周期 20/60、趋势 MA20、持仓数 1-2 | 简单透明、参数少、过拟合风险低 | 震荡市频繁换仓被成本侵蚀 | ★★★★★ |
| S2 风险调整后动量 | 按 20 日收益/20 日波动率（或夏普）排序 | 日线 5 年 | 回看窗口 20、波动率窗口 20 | 避免追高波动标的 | 计算略复杂 | ★★★★☆ |
| S3 多周期动量合成 | 0.4×1月 + 0.6×3月动量评分 + 20 日均线过滤 | 日线 5 年 | 权重、双周期、MA 过滤 | 信号更平滑，参考 BigQuant 实证 | 参数增多 | ★★★★☆ |
| S4 低波防守轮动 | 池内含红利低波/国债/黄金，按动量或风险平价切换 | 日线 5 年 | 风险平价窗口 | 熊市回撤小 | 牛市弹性不足 | ★★★★☆ |
| S5 RRG 相对旋转轮动 | 相对强度 + 领先/落后象限判断 | 日线 5 年（进阶） | RRG 窗口 | 机构级框架 | 实现复杂、参数多 | ★★★☆☆ |

> 一期排除：网格交易（与低频约束和最低佣金冲突）、配对交易/统计套利（A 股 ETF 无法做空，且持仓 ≤2 无法构成有效对冲组合）。

## 4. 1000 元资金的成本约束（关键）

- ETF 免印花税、免过户费，100 份起买，普通 ETF 为 T+1，跨境/黄金等 T+0。
- 佣金：监管不允许"免五"，主流券商单笔最低 5 元；部分券商可申请万 0.5 全佣（含规费）但通常仍受最低 5 元约束。来源：中山证券费率页（https://www.zszq.com/tzzyd/article/9upFqTF7）、叩富网券商顾问答疑（https://licai.cofool.com/ask/vipqa_7212445_42211782.html、https://licai.cofool.com/ask/vipqa_6950785_41387405.html）。
- 量化影响：1000 元单笔买入，5 元最低佣金 = 单边 0.5%，双边约 1%。若每月轮动 2-4 次，年化成本可吞噬全部收益。因此：**策略必须低换手，且回测必须按"最低 5 元/笔"与"万 0.5 无最低"双场景做成本敏感性验证**；参数面板中佣金可配置。

## 5. 推荐组合

**默认主策略 = S1（双动量 + 趋势过滤），叠加社区验证的工程细节：Top2 持有、排名掉出 Top3 才调仓（缓冲带）；沪深300 < MA20 时整体空仓（大盘过滤）；个券要求收盘价 > MA60（趋势确认）。** S2/S3 为可选变体，S4 为防守配置开关，S0 双均线作基准对照。理由：A 股月度动量弱、反转强（上财 2020、PBFJ 2023 论文），纯动量不可靠，必须叠加趋势过滤；开源与研报实证均支持这一组合；参数少、可解释、易验证收敛；研报与论文均支持月频/低频调仓。

候选池默认 8 只覆盖大类（宽基/成长/防守/另类/跨境/债券）：510300（沪深300）、510500（中证500）、159915（创业板）、588000（科创50）、512890（红利低波）、518880（黄金）、511010（国债）、513100（纳指 QDII，注意溢价风险）。池子与持仓数均可在前端调整。

## 6. 验证与收敛协议

### 6.1 数据与基准
- 日线 5 年以上（2019-01 至今），覆盖 2019-2021 牛市、2022-2023 熊市、2024 至今震荡修复，分三段报告。
- 基准：沪深 300 全收益指数 + 货币基金（余额宝近似）收益。

### 6.2 回测引擎要求
- 支持 100 份整数手、T+1、佣金两档（万 0.5+最低 5 元 / 万 0.5 无最低）、滑点可配置（默认 0.1%）。
- 数据规范：统一后复权；停牌日跳过；涨跌停日按"无法成交"模拟；持仓按整手向下取整，剩余现金计息为 0。
- 无未来函数：信号只用 T 日收盘及之前数据，T+1 开盘价成交；代码层校验禁止 shift(-1) 泄漏。
- 指标：年化收益、年化波动、夏普、最大回撤、胜率、换手率、交易次数、扣费前后对比。

### 6.3 收敛与防过拟合
1. **样本内外**：前 70% 调参（in-sample），后 30% 只验证一次（out-of-sample）。
2. **Walk-forward**：以 3 年训练 + 1 年滚动测试，逐年外推。
3. **参数面分析**：对 2 个核心参数（动量窗口、MA 过滤窗口）做网格，输出收益/回撤热力图；判定"收敛"= 最优参数邻域平坦（邻域内绩效差异 < 15%）且与随机基准（参数随机抽样 100 组）相比有显著优势。
4. **成本敏感性**：两档佣金 + 滑点 ±0.05% 均需稳健。
5. **分段稳健性**：三段市场环境分别报告，策略在熊市段不允许出现 -40% 以上回撤。
6. **交易频次约束**：年换手 ≤ 30 次（低频约束硬性校验），超过则自动淘汰。
7. **过拟合诊断**：DSR/PSR 检验 + 蒙特卡洛重采样（对收益序列扰动后重估指标分布）。
8. **调仓频率**：月均调仓 ≤ 4 次（与最低 5 元佣金的成本承受力匹配）。

### 6.4 收敛判定标准（输出到验证报告）
- 满足 6.3 全部条件，且 out-of-sample 扣费后年化 > 货币基金基准 2% 以上，才允许进入模拟盘。

## 7. 分钟线数据需求说明

- 决策（日频调仓）只需日线即可完成绝大多数候选策略的验证。
- 分钟线用于：盘中信号确认（如收盘前 30 分钟趋势确认）、日内波动率估计、以及日线缺失时的补充；5 年完整 1 分钟历史免费源不可得（见 DATA_BACKEND_RESEARCH），因此回测以日线为主，分钟线自建累积库从项目启动日起增长。

## 8. 结论摘要

- 推荐"双动量 + 趋势过滤"为主策略，池内 6 只大类 ETF、最多持仓 2 只，全部参数可调。
- 1000 元资金下交易成本是生死线：回测必须做双档佣金敏感性，策略必须低换手。
- 验证采用 walk-forward + 参数面平坦度 + 分段稳健性，收敛后（扣费年化超货币基金 2%）才上模拟盘。
