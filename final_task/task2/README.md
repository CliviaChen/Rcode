# 第2题：国电南瑞（600406）日收益率统计分析

## 1. 本题目交付物

| 文件 | 用途 |
|---|---|
| `第2题_国电南瑞日收益率统计分析报告.docx` | 主报告（22页，可编辑），含研究设计、统计图表、风险解释、局限、AI 使用声明；附录B内嵌R完整源码 |
| `第2题_国电南瑞日收益率统计分析报告.pdf` | 主报告的只读版，版式已核对 |
| `第2题_国电南瑞日收益率统计结果.xlsx` | 交互明细工作簿，10个工作表：概览、日度数据、描述统计、频率分布、极端日、分布检验、尾部诊断、自相关检验、滚动波动、口径对照 |
| `run_task2.R` | 全部数据筛选、计算、检验和绘图的唯一 R 主脚本 |
| `outputs/` | R 生成的 11 个 CSV、运行日志 |
| `figures/` | R 生成的 5 张 PNG（直方图/QQ图/滚动波动率等） |
| `reporting/` | Python 排版代码；读取 R 输出并生成 docx/xlsx，不重算统计量 |

## 2. 标的选择与数据口径

- **标的**：用户选定国电南瑞（股票代码 600406，报告内写 600406.SH）作为后三题共同分析对象。第2题只研究其历史日收益率的统计规律，不把三年历史涨幅当作未来三年预测，也不给目标价。
- **数据来源**：课程提供的 `data_source_validation/use_raw_final/baostock_csi300_daily_with_shares_and_main_inflow.csv`，筛选 `stock_code=600406`；不引用其他行情、财务数据或外部预测。
- **价格窗口**：2023-12-01 至 2026-12-01，共 726 个交易日收盘价；全部为有效交易，不补缺失、不删除极端值。
- **主口径**：连续复权总收益价 `close_tr` 的日简单收益率，`r_t = close_tr_t / close_tr_{t-1} - 1`，共 725 个。连续复权的含义是复权因子/收益再投资；它不同于未复权收盘价，也不能直接理解为当日券商委托价。
- **稳健性对照**：`ln(P_t/P_{t-1})` 对数收益、原始 `close` 的简单收益。三者结论一致。
- **年化约定**：算术年化=日均收益×252；年化波动=日样本标准差×√252；几何年化=(1+区间累计收益)^(252/725)−1；无风险利率取 0（本报告是描述统计，不用于超额收益评价）。
- **无前视**：只使用上述固定历史窗口；样本外 2026-12-02 之后行情不参与。

## 3. 主要结果（R 输出核对值）

| 指标 | 结果 |
|---|---:|
| 区间复权价格 | 20.286 → 24.400 元 |
| 区间累计价格收益 | +20.28% |
| 算术年化 / 几何年化 | +9.37% / +6.63% |
| 日均简单收益 / 中位数 | +0.0372% / −0.0457% |
| 日均收益 95% t 置信区间 | [−0.0749%, +0.1493%]，跨 0 |
| 上涨 / 下跌 / 平盘 | 343 / 370 / 12（上涨日 47.31%） |
| 日样本标准差 / 年化波动 | 1.5371% / 24.40% |
| 最小 / 最大单日收益 | −4.2891%（2024-04-26） / +7.3770%（2026-01-19） |
| 样本偏度 / 超额峰度 | +0.649 / +2.055 |
| 最大回撤 | −29.81%（2026-03-09 至 2026-07-09） |
| Jarque–Bera | 175.396，df=2，p=8.19×10⁻³⁹，拒绝正态 |
| Shapiro–Wilk | W=0.9680，p=1.70×10⁻¹¹，拒绝正态 |
| Student-t MLE（仅诊断） | df≈4.39，AIC −4046.90；正态矩估计 AIC −3993.67 |
| 日收益 Ljung–Box（5/10/20） | p=0.676 / 0.644 / 0.462，不拒绝无自相关 |
| 平方收益 Ljung–Box（5/10/20） | p=0.106 / 0.191 / 0.698，证据不足以确认 ARCH |
| 21日滚动年化波动区间 | 约 6.39%–38.59%，最新 19.67%（前值口径为21日样本） |

**结论的性质**：这段上涨的算术平均为正但统计上不稳健：均值置信区间包含0、上涨日不到一半、单日右尾极端涨幅拉高均值。分布显著尖峰、右偏、右尾厚；不能直接使用正态分布做精确风险度量。收益线性自相关弱，但实现波动率在样本内大幅时变；平方收益自相关未达5%显著，因此对 GARCH/ARCH 只写“证据尚弱、后续再比较”，不宣称已证明存在条件异方差。

## 4. 一键复现

在仓库的 `final_task` 目录（`E:\R\Rcode\final_task`）运行。推荐 R 4.6.1、Python 3.12。

```powershell
# 1) R：读数据、统计、检验、绘图、导出输出；约数秒
& 'C:\Program Files\R\R-4.6.1\bin\Rscript.exe' --vanilla task2/run_task2.R

# 2) （可选，重新生成排版文件时）
$env:PYTHONUTF8 = '1'
$python = 'C:\Users\cbxss\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $python task2/reporting/build_report.py
& $python task2/reporting/build_excel.py
```

- 当前 R 原始输出已保存在 `task2/outputs`、`task2/figures`；只查看报告无需重跑。
- R 依赖：`data.table`、`ggplot2`、`scales`，均使用基础 R 和已安装包；分布 MLE 用 `optim`，正态检验用 `jarque.bera.test`/`shapiro.test`，自相关检验用 `Box.test`。
- `reporting/build_report.py` 需要 `python-docx`、`pandas`；`build_excel.py` 需要 `openpyxl`、`pandas`。排版脚本只做格式/版式读取，不回写原始数据。
- Word→PDF 用 LibreOffice；如拷到另一台机器，字体/Office 版本可能造成轻微分页差异，以当前 PDF 为版式基准。

## 5. 文件与审计对应

- `outputs/price_returns_daily.csv`：726 行日度价格/收益/财富/回撤/成交等；首行为缺失收益的起点。
- `outputs/descriptive_statistics.csv`：36 项描述统计（均值、sd、分位、偏度、峰度、回撤、置信区间等）。
- `outputs/return_histogram_bins.csv`：R `hist(..., breaks="FD")` 的 bins、count、frequency、累计频率（Excel“频率分布”来源）。
- `outputs/quantile_comparison.csv`、`tail_exceedances.csv`、`extreme_days.csv`：左尾/右尾不对称、经验分位 vs 正态、极值日。
- `outputs/normality_tests.csv`、`distribution_fit.csv`：JB/Shapiro、Normal vs Student-t 拟合。
- `outputs/autocorrelation_tests.csv`、`rolling_volatility_21d.csv`：线性/平方自相关和时变实现波动。
- `outputs/robustness_comparison.csv`：三种收益构造/两口径的敏感性。
- `outputs/run_task2_console.log`：最近一次 R 运行的控制台摘录。
- 报告正文由 `reporting/build_report.py` 从 CSV 组装；数值与上述 R 输出一致。若修改 R 分析，先重跑 R，再重跑两个排版脚本，最后重新导出 PDF。

## 6. 局限与 AI 声明

- 只研究单只股票、单市场、单一 2023-12-01 至 2026-12-01 历史窗口（725 个日观测）；不能外推到其他股票、其他阶段或未来收益。
- 均值 t 推断、JB、Shapiro 等依赖样本性质；极值少，±3σ 外只有约 9 天，峰度、t 自由度和 VaR/ES 尾部估计抽样误差大，正态方差-协方差法会低估右尾、又可能对左尾过于悲观。
- 本报告对后续题目的意义是“统计画像”：收益并非正态钟形，存在右偏厚尾、少数大涨主导均值、阶段回撤明显；VaR/ES 应采用历史模拟、块自助、GARCH/t/skew-t/EVT 等稳健方法并与回撤/压力测试并用，而不能把全样本标准差当每日固定风险。
- **AI 工具使用声明**：本次任务使用 DeepSeek Harness 中的 deepseek-flash 模型辅助编写、调试 R 统计与绘图代码及整理报告结构、文字、排版；数据读取、统计量、检验、图表数值均由 R 4.6.1 脚本实际运行产生；Python 只排版和生成 Excel/Word。作者已核对脚本、结果表、图形和结论。本报告仅用于课程研究，不构成投资建议。
