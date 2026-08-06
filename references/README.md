# 参考项目库

本目录用于存放从 GitHub / 公开渠道下载的开源项目与论文资料，仅供本地学习参考，**不提交到本仓库**（已在 `.gitignore` 中忽略，仅保留本索引文件）。

## 使用方式

- 按分类将项目克隆到对应子目录：`etf_rotation/`（ETF 轮动策略）、`backtest_validation/`（回测稳健性验证）、`papers/`（论文与研报）。
- 克隆后建议删除项目内 `.git` 目录作为静态快照；如需长期跟踪上游更新，改用 git submodule。
- 保留每个项目的 LICENSE；AGPL-3.0（如 pypbo）等协议的代码不能直接复制进本项目，仅作算法参考。

## 索引

| 分类 | 项目/资料 | 来源 | 参考点 | 许可证 | 状态 |
| ---- | ---- | ---- | ---- | ---- | ---- |
| etf_rotation | dao-quant-research | https://github.com/laozdao/dao-quant-research | A 股"双引擎四层融合"评分框架（基本面 60% + 量价 25% + 风控 15%），199 篇中文量化研究文章 | MIT | 已下载 |
| etf_rotation | ETF-Mega7-Strategy | https://github.com/promise1121/ETF-Mega7-Strategy | 多周期风险调整动量 + 量能因子（短/长期成交量比），可增强 S2/S3 | 无 LICENSE | 已下载 |
| etf_rotation | quanStrategy | https://github.com/goldcoast/quanStrategy | 动量得分 + 市场情绪的 ETF 核心资产轮动 | 无 LICENSE | 已下载 |
| etf_rotation | streametf | https://github.com/yingxincui/streametf | Streamlit ETF 组合回测 / 定投 / 动量 / 技术指标功能参考 | 无 LICENSE | 已下载 |
| etf_rotation | ETF_Strategy | https://github.com/JazCz/ETF_Strategy | 动量轮动 + 遗传算法参数寻优（T+1），注意需配合 PBO 防过拟合 | 无 LICENSE | 已下载 |
| backtest_validation | pypbo | https://github.com/plaintext-capital/pypbo | Probability of Backtest Overfitting（CSCV，S=16）参考实现 | AGPL-3.0（仅参考） | 已下载 |
| backtest_validation | pypbo-esvhd | https://github.com/esvhd/pypbo | PBO 的另一个 Python 实现（对照用） | AGPL-3.0（仅参考） | 已下载 |
| backtest_validation | quant-research-framework | https://github.com/DaruFinance/quant-research-framework | 严格 DSR（trial Sharpe 方差）、MinTRL、Bonferroni/Holm/BH、PBO、haircut、invariant tests | Apache-2.0 | 已下载 |
| papers | 中国股票市场月频动量效应消失之谜（上财 2020） | https://qks.sufe.edu.cn/mv_html/j00001/202004/67fdee67-f823-44ad-8489-d42bcfae03ae_WEB.htm | T+1 隔夜折价解释 A 股月频动量失效；支持改用日内收益（open-to-close）构建动量 | 期刊公开页 | 已下载 HTML |
| papers | The Disposition Effect and Monthly Momentum in China's A-share Market（2026） | https://www.sciencedirect.com/science/article/abs/pii/S0927538X26002714 | 处置效应与彩票型偏好导致 A 股月频动量失效；提出修正策略 | Elsevier（付费墙） | 摘要页无法直连下载，已记录 URL |
| papers | 行业动量策略的改进与 ETF 组合落地（申万宏源 2025-02） | https://stock.finance.sina.com.cn/stock/go.php/vReport_Show/kind/11/rptid/792253905082/index.phtml | 月度调仓等权 ETF 行业轮动 2018 底以来扣费年化 18.46%、夏普 0.90；不等权 25.23%、夏普 1.14 | 研报公开页 | 已下载 HTML |
| papers | 动量行业轮动策略拓展：择时分段的应用（2026-06） | http://vip.stock.finance.sina.com.cn/q/go.php/vReport_Show/kind/lastest/rptid/835357654792/index.phtml | 空仓阶段配置黄金/原油/纳指/日经等低相关 ETF，降低回撤 | 研报公开页 | 已下载 HTML |
| papers | Time Series Momentum（Moskowitz, Ooi, Pedersen 2012） | https://www.nber.org/system/files/working_papers/w17269/w17269.pdf | 时间序列动量（绝对趋势 + 波动率目标） | NBER 工作论文 | 已下载 PDF |

> 新增项目时在本表追加一行，并在"参考点"写明当初为什么下载它。
