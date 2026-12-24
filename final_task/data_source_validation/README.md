# iFinD 替代数据源实测（2026-12-22）

> 2026-12-24 更新：已收到同花顺个股买卖不平衡数据（`个股买卖不平衡/`），并已完成沪深300日资金净流入的对齐，见第 7 节。上一节“资金流仍缺/该列留空”的结论只代表 2026-12-22 当时的状态。

背景：iFinD 终端能正常登录，但本机账号 `zjsutfs001` 的 SuperCommand 登录实测为
“登录失败! 错误代码：-1 原因：没有使用权限”；官方 R 包 iFinDR 1.1 也因同样原因不可用。
下面是在本机实际安装、实际联网取数后的结果，不只是查文档。

## 结论

| 数据源 | 实测结果 | 现在能否用于原作业 |
|---|---|---|
| Tushare | API 可达；没有 Token 时返回业务错误 `40101`，提示上传 Token；本机没有找到可用 Token | 暂不能实际取数；要注册账号并提供 Token，历史资金流还受积分门槛约束 |
| AkShare 1.20.88 | 个股历史行情成功；个股历史资金流成功，但只返回最近 120 个交易日；沪深300成分/权重成功；全市场实时快照触发东方财富限流 | 可作补充；不能把它当作稳定的三年历史资金流来源 |
| BaoStock 0.9.4 | 无需注册，一次拿到当前沪深300全部 300 只的日线，含换手率、OHLCV、复权信息 | 可以作为主力历史日线数据源；仍缺历史资金净流入与历史时点成分 |

**推荐当前方案：BaoStock 提供日线/换手/振幅/收益/均线因子；资金流用 AkShare 只够取最近 120 日，若要用完整的 2023–2026 回测窗口，需要 Tushare Token（`moneyflow` 等接口）、iFinD 的正式量化权限或其他有历史资金流的付费源。**

## 1. Tushare：接口通了，但缺 Token

- 用 Python 向 `https://api.tushare.pro` 发送 `api_name=daily` 的探针请求，HTTP 200，JSON 业务码 `40101`，`msg="您上传Token！"`，`data=null`。
- 这是业务认证失败，不是网络不通；没有 Token 就无法返回任何数据，也无法验证该账号的积分和接口权限。
- Tushare 官方接口文档给出的积分门槛（以官网当前规则为准）：`daily` 约 120 起，`daily_basic`、`moneyflow`、`index_weight` 等常见接口约 2000 起。`moneyflow` 才是对应的逐日资金流表，仅装 Python/R 包不能绕过认证。
- 没有替代依据，不建议在作业里写“Tushare 已验证可用”；准确说法是“需用户 Token，本次未进行真实取数”。

## 2. AkShare 1.20.88：可用，但东方财富接口限流很严格

安装在项目内 `E:\R\Rcode\.deps_data`，用 Python 3.13 调用。版本注意事项：1.20.88 中旧名 `stock_zh_a_hist` 已改为 `stock_zh_a_hist_em`；旧 `stock_individual_fund_flow` 已改为 `stock_fund_flow_individual_hist_em`，照旧教程直接跑会报 `AttributeError`。

### 2.1 实测成功

- `ak.stock_zh_a_hist_em(symbol="000001", period="daily", start_date="20261101", end_date="20261222", adjust="qfq")`
  - 0.46 秒，37 行×12 列；日期 2026-11-01 至 2026-12-22（最后一天是盘中未收盘数据）。
  - 字段：日期、股票代码、开盘、收盘、最高、最低、成交量、成交额、振幅、涨跌幅、涨跌额、换手率。等于**一次调用即可拿到 OHLCV + 振幅 + 换手率**，无需自己从分时构造。
- `ak.stock_fund_flow_individual_hist_em(symbol="000001", market="sz")` 两次成功
  - 0.44 秒/0.34 秒，固定返回 120 行×13 列，日期 **2026-06-29 至 2026-12-21**，120 个唯一日期，主力净流入无缺失。
  - 字段包括日期、收盘价、涨跌幅、主力净流入-净额/净占比、超大单/大单/中单/小单净流入及占比。
  - 样例已存 `raw/akshare_000001_fund_flow_em.csv`。按该文件给平安银行计算最近 10 个交易日主力净流入合计 = **-368,325,147 元**，说明“10日净流入”可由逐日字段滚动求和。
  - 口径提醒：东财“主力”= 超大单+大单，与 iFinD“主力”未必完全同口径，报告中应写明实际字段。
- `ak.index_stock_cons_weight_csindex(symbol="000300")` 成功：300 行、300 个唯一代码、日期 **2026-11-30**、权重合计 99.991%（为数据源四舍五入）。已存 `raw/csi300_weights_csindex.csv`。
- `ak.index_stock_cons_csindex("000300")` 也成功，为 **2026-12-21** 的 300 只成分快照；沪深300权重和成分可用于当前股票池/市值加权。

### 2.2 失败与限制

- `stock_zh_a_spot_em()` 的全市场快照请求被东方财富断开，抛 `Push2RateLimitError`：
  “东方财富 push2 行情服务器断开了连接，通常是短时间内请求过多，当前 IP 被临时限流。首次限流一般约 5 分钟后恢复，反复触发后可能需要 40 分钟以上；等待期间不要重复调用东方财富的行情接口，否则会延长限流。”
- 冷却超过 5 分钟后，**第一个**资金流请求恢复成功；紧接着的历史行情请求又立刻被同一限流挡住。因此它适合低频、少量股票补充，不适合直接写循环抓 300 只×多年。
- **资金流只有最近 120 个交易日**（2026-06-29 起），只够最新截面/最近半年，不足以直接构造 2023-12 至 2026-12 的滚动“近10日净流入”历史因子。这是比限流更关键的口径限制；不要假定多翻页或多传 `lmt=0` 就能拿到三年。
- 未把实时快照算作成功来源，也未对 300 只逐一抓资金流（保护 IP、避免触发更长限流）。

## 3. BaoStock 0.9.4：本次最实用的历史日线来源

`bs.login()` 实测 `error_code="0"`，只需免注册登录，无 Token。单只验证成功后再批量抓取当前沪深300全体，**300/300 成功，failed={}**。

### 3.1 全量数据质量

- 文件：`raw/baostock_csi300_daily.csv.gz`（gzip CSV，约 22.45 MB，UTF-8）。
- 下载范围参数 `start=2022-10-01, end=2026-12-22`；实际覆盖 **2022-10-10 至 2026-12-21**，覆盖作业要求的 2023-12-01 至 2026-12-01。2026-12-22 是当日未收盘，BaoStock 未返回该日。
- **303,806 行、300 只股票、1,021 个交易日**；`(code,date)` 重复 0；跨股票代码与权重文件 100% 对应；最后交易日 300 只全部有记录。
- 原始字段：`date, stock_code, stock_name, code, open, high, low, close, preclose, volume, amount, adjustflag, turn, tradestatus, pctChg, isST`。
- 分析辅助字段：`close_tr, ret1_from_pct`（见 3.3 复权质量处理）。
- 单只最长 1021 行；均值 1012.69 行、最少 255 行。8 只因上市较晚不足 1021 行：

| 代码 | 名称 | 起始日 | 行数 |
|---|---|---|---:|
| 001280 | 中国铀业 | 2025-12-03 | 255 |
| 600930 | 华电新能 | 2025-07-16 | 349 |
| 001391 | 国货航 | 2024-12-30 | 479 |
| 603296 | 华勤技术 | 2023-08-08 | 817 |
| 688472 | 阿特斯 | 2023-06-09 | 857 |
| 688506 | 百利天恒 | 2023-01-06 | 958 |
| 601136 | 首创证券 | 2022-12-22 | 968 |
| 301165 | 锐捷网络 | 2022-11-21 | 991 |

- 停牌记录 311 行、涉及 36 只，`tradestatus=0`，其 `volume,amount,turn,pctChg` 为空，其余 OHLC/preclose 有值。构造滚动因子时应显式把停牌日换手视为 0、收益沿用、流动性规则中剔除不可交易样本；不能把 311 个空值当作数据损坏直接删。
- 其他字段未见空值；价格均正；`volume` 单位是**股**、`amount` 元、`turn` 和 `pctChg` 单位是百分数。与 AkShare 混用时注意 AkShare 的成交量口径约为“手”（100股）。

### 3.2 一次必须记录的复权异常

请求参数是 `adjustflag="2"`（前复权），返回的 `adjustflag` 却有 303,236 行为 2、**570 行为 3（不复权）**。这 570 行全部属于 **`sz.302132` 中航成飞**，日期 2022-10-10 至 2025-02-14；2025-02-17 起该股返回 2。

若直接用 `close` 相除，2025-02-17 会得到 -7.0714%，而数据源官方 `pctChg` 是 -5.7772%，差异 1.294 个百分点；这是复权断点而非真实暴跌。处理方式：

- 用每只股票官方 `pctChg` 计算收益；对 302132 不使用跨断点的原始 `close` 做均线/10日收益。
- 在文件中新增 `close_tr`：以最后交易日实际收盘为锚，用 `pctChg/100` 向后复位的连续复权总收益价（停牌日收益按 0 延续）。所有 303,806 行 `close_tr` 无空值；逐日收益与 `pctChg` 最大差 `3.77e-14` 个百分点；最后一天 `close_tr` 与 `close` 一致。其日收益、MA60、区间收益可一致使用。`ret1_from_pct = pctChg/100`，停牌日保留空。

### 3.3 已在 R 中实际读入并复算

- R 4.6.1 + 已安装的 `data.table 1.18.6.1` 直接读 gzip 并运行 `verify_baostock_in_R.R`。没有安装新的 R 包；因为 `fread()` 直接读 gz 需要额外的 `R.utils`，脚本用 R 自带 `gzfile()` 解压后交给 `fread(text=...)`。
- 输出：`rows: 303806 | stocks: 300 | dates: 1021 | range: 2022-10-10 to 2026-12-21`；`duplicate(code,date): 0`；最后日 300 只；`missing_ma60: 0`、`missing_ret10: 0`。
- 复算字段：`ret1_pct`（昨日收益%）、`turn`（换手率%）、`amp1_pct=(high-low)/preclose*100`（昨日振幅%）、`ret10_pct`（基于 close_tr 的 10 日收益%）、`ma60`（close_tr 的 60 日均值）、`price_to_ma60=close_tr/ma60-1`。
- 产物 `raw/R_last_day_factors_check.csv` 为 2026-12-21 的 300 行截面因子检查文件，11 列无缺失。例如浦发银行当日 `close=10.50, turn=0.1394%, amp1=2.113%, ret1=0.8646%, ret10=0.768%, ma60=10.05066, price_to_ma60=4.47%`。这是数据质量与 R 可用性检查，不是完整作业模型。

## 4. 重要限制与后续建议

1. **这是“当前沪深300成分”股票池（权重日期 2026-11-30）**，不是 2023–2026 每个调仓日的历史成分。用它做全区间回测存在前视/生存者偏差；作业中必须披露“按当前沪深300样本股回看”，若要严格时点成分需要历史成分数据。
2. BaoStock 只解决量价因子；**历史逐日资金净流入仍缺口**。免费 AkShare 单只只有 120 日；Tushare 的 `moneyflow` 需要可用 Token 和积分。下一步若要完整作业，需要你提供 Tushare Token，或退而用最新120日截面/按可得数据缩短回测。
3. 取数脚本用 Python（AkShare/BaoStock 的官方现成封装），但落盘为 CSV；读入和因子计算已用 R 实测。若作业要求“全部代码必须R”，可在最终作业中把这几个取数步骤写成 R `reticulate`，或作为数据准备附录说明，不要把 Python 脚本伪装成 R。
4. 原作业变量“昨日收益率/换手率/振幅、10日收益/振幅/累计换手、60日均线距离”均可由当前文件算出；“10日净流入”只有 2026-06-29 以后的数据。iFinD 的 UI 导出仍可作为人工补充少量截面，但不属于 API。

## 5. 文件与复现

- `fetch_baostock_csi300.py`：BaoStock 批量下载 + close_tr 构造脚本。全量下载用时约 931.5 秒（约 15.5 分钟）；重跑会重新访问 BaoStock，权重已有本地缓存则不重取。
  ```
  & 'C:\Program Files\Python313\python.exe' -X utf8 'E:\R\Rcode\final_task\data_source_validation\fetch_baostock_csi300.py'
  ```
- `verify_baostock_in_R.R`：R 读入、复算因子、输出 300 行检查 CSV。
  ```
  & 'C:\Program Files\R\R-4.6.1\bin\Rscript.exe' --vanilla 'E:\R\Rcode\final_task\data_source_validation\verify_baostock_in_R.R'
  ```
- `raw/baostock_fetch_status.json`：下载回执、行数、列和复权质量注记。
- Python 依赖在项目内 `E:\R\Rcode\.deps_data`；未写入系统 Python/R 的库目录。Python取数脚本运行时需要把该项目目录放到 `sys.path`（已写在脚本里）。
- AkShare 是公共网站封装而非付费数据服务，接口限流和上游字段口径变化会影响复现；本报告的 AkShare 结果是 2026-12-22 当次实测快照。BaoStock 结果已保存到本地，可离线复核。

## 6. BaoStock 部分增补导出：历史总股本、流通股本（资金流仍缺）

2026-12-22 追加：按“先导出 BaoStock 可补的部分”的要求，原日线文件保持不变，另存一个追加载荷的 gzip CSV。BaoStock 的 `query_profit_data` 季度回复含 `totalShare`（总股本）和 `liqaShare`（流通股本），不提供逐日历史股本，也不提供真正的主力资金净流入。

### 6.1 产物与验真

- 新文件：`raw/baostock_csi300_daily_with_shares_partial.csv.gz`，约 25.99 MB，**303,806 行 × 21 列、300 只股票、1,021 个交易日**，范围 2022-10-10 至 2026-12-21。
- **原文件只读**：`raw/baostock_csi300_daily.csv.gz` 的 SHA-256 前后均为 `c5a96688021371dd1f3497dfb42c7099a9544d474a200a86df7ac43cd7443f92`。独立流式比较确认新文件前 18 列在全部 303,806 行与原 CSV 字段逐一相同，原始代码前导零、复权标记、空值位置和文本数字格式都未被改写。
- 新文件 SHA-256：`0fc7fecf933439feb3750a947b44a2b2b9e7ea5ee930aed2883d2d81567aa386`。
- 仅追加三列：`total_share`（总股本，股）、`float_share`（流通股本估计，股）、`main_net_inflow_yuan`（主力资金净流入，元；本文件**整列为空，不是 0**）。
- 用独立脚本重新读完整文件及 gzip：21 列长度均正确、`(date, code)` 零重复；`total_share` 和 `float_share` 303,806 行全部为正整数，无缺失；`main_net_inflow_yuan` 303,806 行全部为空；无截断、无多行。
- 用 R 4.6.1 + `data.table 1.18.6.1` 实际读入并断言通过。`verify_shares_export_in_R.R` 显示 303,806×21、300 股、1,021 日，`total_share` 和 `float_share` 非缺失 303,806，`main_net_inflow_yuan` 在 R 中全列读成逻辑型 `NA`（CSV 空字段的表示，不是数值 0）。

### 6.2 历史股本是怎么得到的（近似序列，不是交易所逐日披露）

**报告数据回执**：BaoStock `query_profit_data` 查询 300 只 × 18 个季度（2022Q2–2026Q3）= **5,400 个股票-季度键**。其中 `found=1` 5,372 条（每条都有正 `totalShare`，30 条上市前/代码历史记录缺 `liqaShare`）；`found=0` 28 条均为字段全空，主要集中在 5 只较晚上市/代码历史变动股票的上市前季度（sz.001280 8 条、sh.600930 7 条、sz.302132 7 条、sz.001391 5 条、sh.601136 1 条），未收到 BaoStock 业务错误。原始回执保留为 `raw/baostock_profit_shares_quarterly.csv`，脚本缓存为 `cache/baostock_profit_shares_quarterly_raw.csv`。

**`total_share`（总股本）**：

- 基础口径是把季度末 `statDate` 的 `totalShare` 映射到日频：默认取不晚于交易日的最新一期；这是报告期归属，不是严格按公告日可得的 PIT。
- 8 只区间内较晚上市的股票（sz.301165、sh.601136、sh.688506、sh.688472、sh.603296、sz.001391、sh.600930、sz.001280）剔除上市前报告，回填最早可得上市后报告至其报告期末，避免把上市前股本赋给上市后早期。其余 292 只使用最新报告期基线。
- 季度点之间若发生转股/增发，单靠报告期末数会滞后。对相邻两期，仅当下一期 `liqaShare` 发生实质变化、且当日 `round(volume×100/turn)` 与下一期 `liqaShare` 的相对差不到与本期差的一半并落在换手率舍入允许域内，才把下一期报告的 `totalShare` 提前至日度代理匹配日。全量有 **13,267 行、184 只股票**因此提前使用下一期报告值（占 4.37%）；例如浦发银行 2025-09-30 当日映射为其 2025Q3 报告值 31,354,686,988 股。
- 仍有报告值明显追不上日度流通股本的情况（报告滞后超过换手率舍入允许误差）。此时不强行引用过高的未来报告值，而是把该日 `total_share` 置为 `ceil(float_share)` 的下限近似。全量 **1,238 行、29 只股票**（占 0.41%）为这种估计，主要集中在可转债转股、股权变动期间的大盘/银行/制造股；这些行在审计 JSON 的 `total_share.reported_total_replaced_examples` 中有示例。例：浦发银行 2025-07-10 报告口径 30,264,499,183 股已低于由成交量/换手反推的约 30,271,033,151 股，新文件用 30,271,033,151 作为总股本近似。
- 因此 `total_share` 是**带估算成分的日频近似序列**：跨季报告值 + 日度流通股代理修正。没有考虑仅影响非流通股且不影响流通股的期内变动；不应当作严格的逐日公司行动历史，也不是历史总市值。本文件还保留了前复权 `close`，**不要用 `close × total_share` 当作真实历史总市值**；若需严格市值/时点总股本，需要能提供逐日或公告日 PIT 股本的商业数据源。

**`float_share`（流通股本估计）**：

- BaoStock 日线 `volume` 单位为股、`turn` 为百分数，按 `round(volume × 100 / turn)` 逐日反推流通股本（整数股）。303,495 行原始成交量与换手率为正，直接计算；311 行停牌/无成交量无换手（`tradestatus=0`）在**同股票内**用最近一个前向值填充，无前导缺失需后向填充，最终 0 缺失、全为正整数。
- 与季度报告 `liqaShare` 做同季末校验：取每份有值的季报期末或之前最近交易日（距期末不超过10天）。共 4,756 个可比季度观测，绝对相对差中位数 0.00348%、P95 0.07856%；4,546 个（95.58%）在0.1%内、4,663（98.04%）在0.5%内、4,700（98.82%）在1%内。56 个超过1%，最大偏差 50.57%（sh.601328，2025-06-30 报告口径 26,072,439,569 股 vs 按当日量/换手反推 39,251,251,133 股），其余离群多为季末转股/股权变动或数据源时点差异（如 sh.600919、sh.601006、sh.600926、sh.600000）。因此日度 `float_share` 是量价反推的**估计值**，不是 BaoStock 直接披露的逐日官方流通股本，不应视为精确值。
- 对“总股本不能小于流通股本”做量级一致性校验：考虑换手率四舍五入到四位百分点，采用 `max(0.00001, 0.00006/turn)`（上限0.05，换手缺失时0.005）作为允许的相对误差；超容许误差的行数为 **0**。仍有 40,621 行由于四舍五入使反推流通股本略高于报告总股本，最大相对超出 0.121%，属于舍入噪声；因此这是数值一致性通过，不是断言每行都严格 `float <= total`。

### 6.3 仍为空的一列及复现

- `main_net_inflow_yuan`：BaoStock 无主力/超大单/大单资金流接口，日线历史扩展字段 `moneyFlow/netMFAmount` 被拒绝 (`10004012`)，`query_cash_flow_data` 是会计现金流量表不是订单资金流。这里**没有用其他变量冒充，也没有补0**；列留空是为了日后合并真实来源（单位元）。所以本文件只完成了股本部分，原作业“昨日/近10日主力净流入”因子在这个新文件上仍不能由这一列计算。
- `build_baostock_shares_export.py`：生成并验真新 gzip 的组装脚本；审计信息保存在 `raw/baostock_shares_export_status.json`（行数/列/哈希/覆盖/估算行与示例/季度校验等）。
- `fetch_baostock_shares.py`：BaoStock 股本季度回执抓取脚本，默认 `--daily raw/baostock_csi300_daily.csv.gz --start-year 2022 --start-quarter 2 --end-year 2026 --end-quarter 3`；支持对已缓存的 `(code, request_year, request_quarter)` 断点续跑，重跑应跳过已抓记录。本次300只×18季完成用时约1089秒。
- 复现命令（PowerShell，在 `E:\R\Rcode\final_task\data_source_validation` 下）：

  ```powershell
  $py = 'C:\Program Files\Python313\python.exe'
  & $py -X utf8 -B .\fetch_baostock_shares.py
  & $py -X utf8 -B .\build_baostock_shares_export.py
  & 'C:\Program Files\R\R-4.6.1\bin\Rscript.exe' --vanilla .\verify_shares_export_in_R.R
  ```

- 结论：BaoStock 可补 **历史总股本的近似日频序列** 和 **可校验的日频流通股本估计**，已另存并验证；**不能补主力资金净流入**，该列明确留空。新的部分文件与原来的纯量价日线并存，原始文件未被覆盖。

## 7. 个股买卖不平衡 → 沪深300 日资金净流入（2026-12-24）

### 7.1 原始数据

- `个股买卖不平衡/` 下 6 个分块 `HF_BSImbalance*.csv`（全部 A 股）合计 **5,246,282 行 × 4 列**：`Stkcd`（证券代码）、`Trddt`（交易日期）、`B_Amount`（主动性买入成交金额，元）、`S_Amount`（主动性卖出成交金额，元）；字段释义见同目录 `HF_BSImbalance[DES][csv].txt`。
- 覆盖 5,825 只证券、966 个交易日、**2022-12-22 至 2026-12-21**；无空值，`(Stkcd, Trddt)` 无重复，金额均非负。
- 6 个文件行数分别为 1,000,000×5 + 246,282；输入文件的 SHA-256 记录在 `raw/main_inflow_alignment_audit.json`，处理前后未变。

### 7.2 处理口径

1. **股票池** = `baostock_csi300_daily_with_shares_partial.csv.gz` 中的 300 个 `stock_code`（当前沪深300样本，2026-11-30 权重口径）；按要求不按历史成分变化调整，因此沿用前文“按当前成分回看”的生存者偏差披露。
2. **代码变更对齐（新增 501 行）**：同花顺的买卖不平衡数据在 2022-12-22 至 2025-02-14 用旧代码 `300114`（中航电测），2025-02-17 起改用 `302132`（中航成飞）；BaoStock 则以 `302132` 贯穿全期。二者是同一家公司的连续历史（代码变更，不是成分调整），故把 `300114` 的 501 行并入 `302132`。若不并入，`302132` 将缺 2025-02-17 之前的 501 个交易日；并入后 `302132` 共 948 行。
3. **日资金净流入** = `B_Amount - S_Amount`（单位：元），用整数“千分之一元”相减，结果保留 3 位小数。新列名 `main_net_inflow_yuan`（与宽表原先的全空列同名）。
4. 对齐键：`(Trddt, Stkcd)` ↔ BaoStock 的 `(date, stock_code)`。

### 7.3 产出文件（均未覆盖原文件）

| 文件 | 内容 |
|---|---|
| `个股买卖不平衡/沪深300_个股买卖不平衡_含日资金净流入.csv` | 筛选并做代码对齐后的买卖不平衡表：**287,224 行 × 5 列**（`Stkcd, Trddt, B_Amount, S_Amount, main_net_inflow_yuan`）；300 只、966 个交易日、2022-12-22 至 2026-12-21；按 `Trddt, Stkcd` 排序；17,437,437 bytes |
| `raw/baostock_csi300_daily_with_shares_and_main_inflow.csv` | 原 with_shares 宽表的新 CSV：**303,806 行 × 21 列**；前 20 列与源 gzip 逐字段文本完全一致（已全量比对），原全空的 `main_net_inflow_yuan` 填入 **287,224 行**、**16,582 行为空**；61,886,310 bytes |
| `raw/main_inflow_coverage_by_date.csv` | 每日 `baostock_rows / filled_rows / missing_rows / complete` |
| `raw/main_inflow_coverage_gaps.csv` | 16,582 条空白的逐行原因 |
| `raw/main_inflow_zero_side_anomalies.csv` | 25 条 B 或 S 为 0 的异常提示（见 7.5） |
| `raw/main_inflow_alignment_audit.json` | 输入输出哈希、行数、缺口原因与质量核对 |

脚本：`merge_bs_imbalance_to_csi300.py`（生成上述 CSV）、`verify_main_inflow_in_R.R`（R 复核，已运行通过）。

### 7.4 覆盖率与缺口（留空，不补 0）

- 全区间 303,806 行中 **287,224 行有值（94.54%）**、16,582 行为空。空白原因：
  - **15,499 行**：早于买卖不平衡源起点 2022-12-22（BaoStock 从 2022-10-10 开始）；
  - **598 行**：2 个全市场整日缺失的交易日——`2025-05-15`（298 行）、`2026-04-30`（300 行）；源数据在这两天整日无任何记录；
  - **283 行**：BaoStock `tradestatus=0` 的停牌日，源无记录；
  - **202 行**：BaoStock 显示正常交易但源恰无该股该日记录（例如 2025-01-27 缺 112 行、2025-05-06 缺 10 行、2024-10-08 缺 7 行，其余为零散）。
- 从 2022-12-22 起的 966 个交易日中，**679 天全覆盖，289 天有缺口**。缺口一律保留为空白（NA），没有拿 0 填充；逐行原因见 `raw/main_inflow_coverage_gaps.csv`。

### 7.5 数据质量提示

- 用 BaoStock 的 `amount` 与 `B_Amount + S_Amount` 做数量级核对：比值中位数 0.9876、P1 0.8610、P99 0.9988、合计 0.9789。二者口径并不完全相同（主动买入+主动卖出不等于全部成交额），仅作参考，**没有用 amount 改动任何数值**。
- **25 行**（19 行 `B_Amount=0`、6 行 `S_Amount=0`）的买卖不平衡金额几乎为 0，而同日 BaoStock 成交额很大（多在涨跌停、大幅异动日，如 601136 首创证券 2022-12-22、302132 中航成飞 2023-02-06）。已按题面公式照算并保留，仅列入 `raw/main_inflow_zero_side_anomalies.csv`；后续建模前建议按异常值处理（置缺失/剔除/缩尾）并在报告中说明。
- R 复核结果：筛选表 287,224 行、300 只、966 日、无重复键；`main_net_inflow_yuan = B_Amount - S_Amount` 的浮点残差最大 3.7e-06 元；宽表 303,806 行中非空 287,224、空 16,582，且与筛选表逐键一致。

复现（PowerShell，目录 `C:\Users\cbxss\Desktop\R\Rcode\final_task\data_source_validation`）：

```powershell
$py = 'C:\Users\cbxss\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py -X utf8 -B .\merge_bs_imbalance_to_csi300.py
& 'C:\Program Files\R\R-4.6.1\bin\Rscript.exe' --vanilla .\verify_main_inflow_in_R.R
```
