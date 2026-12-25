# -*- coding: utf-8 -*-
"""Build the four-task unified mini-paper from the template and existing R figures."""
from pathlib import Path
import re
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]   # final_task
TEMPLATE = ROOT / "模板.docx"
OUT_DOCX = ROOT / "四题综合小论文_股票收益预测与风险管理.docx"

TITLE_MAIN = "股票收益预测、尾部风险与违约预警"
TITLE_SUB = "——基于沪深300与国电南瑞的实证分析"
RUNNING_HEAD = "股票收益预测、尾部风险与违约预警：基于沪深300与国电南瑞的实证分析"

ABSTRACT = (
    "本文围绕“收益能否预测、风险如何度量、违约能否预警”三个相互衔接的问题，以沪深300成分股日线和国电南瑞个股数据为样本，构建从截面选股到极端风险建模的实证框架。第1题以八个量价与资金流因子构造滚动Rank-IC加权评分，在考虑停牌、调仓时点及双边千分之一费用后进行回测；第2题检验国电南瑞日收益率的分布形态、尾部特征、自相关与滚动波动；第3题以252日滚动负收益拟合零混合Weibull分布计算95%VaR，并以15个滞后技术指标建立违约Logit模型；第4题用ROC、CAP、阈值决策、概率校准及扩张窗口评价模型。研究发现：策略年化收益17.24%、夏普比率0.802、最大回撤−17.61%，优于前20%等权基准，但超额收益不显著，且最终持有一周净收益为−0.60%；国电南瑞日收益显著尖峰、右偏、厚尾，滚动实现波动率在6.39%—38.59%间变化；Weibull VaR的243日命中率为7.41%，总体覆盖未被拒绝，但18次违约全部集中于2026年1—7月；成交量对违约有显著正向排序能力，样本内AUC为0.802，0.50阈值几乎失效，Top20%名单可捕获55.6%的违约。初窗60日的时间外AUC降至0.759，复杂模型与岭回归未显示稳定增益。研究表明，量化模型的价值不在于给出确定预测，而在于以可复现的检验区分排序能力、概率可靠性与决策收益。"
)

KEYWORDS = "量化选股；横截面因子；Weibull分布；VaR回测；Logit模型；ROC–CAP评价"

# Each item: ("h1"/"h2"/"p", text). Table/figure commands are inserted in BUILD_STEPS.
MAIN = []

def h1(t): MAIN.append(("h1", t))
def h2(t): MAIN.append(("h2", t))
def p(t): MAIN.append(("p", t))

# ============================ 一、引言 ============================
h1("一、引言")
h2("（一）研究背景与现实意义")
p("资本市场的基本功能是发现价格、配置资源和管理风险。对投资者而言，核心问题是能否利用公开信息预测股票未来相对收益；对金融机构而言，仅判断“哪只股票可能上涨”还不够，还必须回答不利波动有多深、极端事件何时发生以及能否提前识别。经典资产定价理论将预期收益与系统性风险相联系，但大量实证研究表明，规模、价值、动量、流动性和短期反转等特征能够解释收益的横截面差异[1-4]。与此同时，金融时间序列的尖峰厚尾、波动聚集与尾部相依，使基于正态分布的方差—协方差风险度量常常低估极端损失[5-6]。因此，把收益预测、风险度量与预警评价串成一条完整链条，比孤立追求某一指标的高低更具现实意义。")
p("中国股市存在散户参与度高、风格切换较快、行业与市值结构变化明显等特征。单一因子、单期回测或只报告样本内准确率，容易把偶然相关误判为稳定规律。对量化研究而言，至少需要回答三个层次的问题：第一，策略在扣除交易成本后是否仍有经济收益，收益来自真实选股能力还是某种风险暴露；第二，极端损失的分布假设是否可靠，模型是否只在平均意义下“及格”；第三，违约预警的排序能力能否转化为可执行的名单或阈值，在时间推移后是否仍成立。本文的四个子问题正是围绕这条“预测—解释—度量—评价”的逻辑展开。")
h2("（二）研究内容与主要结论")
p("本文以沪深300成分股为横截面样本、以国电南瑞（600406）为个股样本开展四部分研究。第1题按题意构造八个因子，采用仅利用当时可得信息的滚动Rank-IC加权评分，在2024年1月12日至2026年12月11日共704个交易日进行日度盯市、按周期间调仓的回测，基准为前20%等权、全体等权及全体市值加权组合。策略累计收益55.94%，年化收益17.24%、年化波动23.20%、夏普比率0.802、最大回撤−17.61%；相对前20%等权基准收益更高、回撤略小，但回归Alpha在5%水平不显著，且最终一期（2026-12-02收盘买入至2026-12-11收盘卖出）净收益为−0.60%。")
p("第2至第4题聚焦国电南瑞的价格风险。第2题基于2023-12-01至2026-12-01共725个日简单收益，发现均值显著为正的证据不足，收益率显著右偏、尖峰、厚尾，正态分布会低估右尾极端上涨；日收益及其平方的线性自相关检验均未拒绝，但21日滚动年化波动率在6.39%至38.59%之间变化，说明“全样本标准差”不足以刻画时变风险。第3题用252日滚动负收益拟合零混合Weibull分布以预测95%VaR，243个目标日命中18次（7.41%），Kupiec检验不拒绝总体覆盖率，但违约在时间上高度集中；Logit筛查显示前一日对数成交量区分力最强，标准化系数为1.126，样本内AUC为0.802。第4题进一步说明，AUC高不等于概率可信：0.50阈值只预警3日且仅命中1次，Top10%和Top20%名单分别捕获38.9%和55.6%的违约；Brier分数仅较常数基准改善9.93%，初窗60日的时间外AUC降至0.759，复杂模型、岭回归与探索性相对量差特征均未表现出稳定的综合优势。")
h2("（三）研究特色与结构安排")
p("本文的特色主要有三点。其一，将通常分散在资产定价、金融计量与信用风险中的方法放在同一框架下，强调四题之间从“截面排序”到“尾部计量”、再到“分类评价”的对象差异。其二，严格执行信息隔离：最新信号日为2026-11-30，策略权重只使用标签在信号日已经实现的Rank-IC；2026-12-01之后的行情仅用于最终持有期结果计算，不进入因子、训练标签或模型选择。其三，所有数值、图形与结论均可由R语言单文件代码重复生成，正文不以复杂包装代替可验证的证据。")
p("全文余下部分安排如下：第二部分梳理相关文献并说明本文的分析框架；第三部分介绍数据、时间口径与四题方法；第四部分分题报告实证结果，并重点分析策略收益来源、尾部风险特征与评价结论；第五部分总结全文、提出改进方向并说明局限。")

# ============================ 二、文献综述与分析框架 ============================
h1("二、文献综述与分析框架")
h2("（一）收益预测与因子研究")
p("现代证券选择研究大体经历了从均衡定价到特征因子的发展。Sharpe提出的资本资产定价模型把预期超额收益归结为单一市场风险补偿[1]；Fama和French进一步指出规模与账面市值比等特征承载了横截面收益差异，推动多因子模型成为实证资产定价的标准语言[2]。此后，动量、反转、流动性与交易成本等研究不断扩展因子库：Jegadeesh与Titman发现中期赢家组合具有延续性[3]，Amihud以交易量对价格冲击的敏感度刻画非流动性溢价[4]。这些工作为量化选股提供了经济解释，但也提醒研究者：因子符号和溢价并非天然恒定，样本区间、交易制度、投资者结构及套利限制都会改变其表现。")
p("与把某个因子方向视为先验规律不同，本文第1题采用滚动Rank-IC对八因子加权。Rank-IC是因子值与未来收益排序之间的Spearman相关，其绝对值衡量信息含量，符号反映当期方向。该方法属于一种受约束的适应性组合：权重由最近的预测记录决定，不估计复杂的非线性映射，也不赋予单一因子永恒的正负号；缺点是窗口短时噪声较大，因子拥挤或状态切换时可能追涨杀跌。因此，后续必须同时检查因子IC、分层收益、交易成本、换手与Alpha显著性，而不能只凭最终净值判断策略优劣。")
h2("（二）尾部风险、波动聚集与违约预警")
p("金融时间序列往往表现出尖峰、厚尾和波动聚集。Engle的ARCH模型及后续GARCH族表明，条件方差会随过去冲击而变化[7]；McNeil等系统讨论了VaR、期望损失和极值分布在风险管理中的适用条件[8]。相对于直接假定收益服从正态分布，本文第2题先检验偏度、峰度、正态性与尾部经验分位，再考察线性相关及滚动实现波动，其意义在于先确认“分布错在哪里”，再决定风险模型。VaR的可靠性不能由预测精度单一指标说明，Kupiec无条件覆盖检验与Christoffersen独立性、条件覆盖检验分别考察违约频率是否等于名义水平、违约是否在时间上聚集[10-11]。Weibull分布以正支撑和形状参数刻画损失幅度，适合对条件负收益建模[9]，但其对称性或无记忆性假设仍可能不成立，所以本文只把它作为可回测的诊断模型，而非真实数据生成机制。")
p("信用违约预警常用Logit模型。Hosmer、Lemeshow和Sturdivant指出，二分类Logit以线性对数优势比把解释变量映射到违约概率，系数可转为优势比，适合中小样本的可解释建模[12]。技术指标如MACD、KDJ、OBV与CCI广泛用于交易，但它们是价格、成交量的确定性变换，并不自动包含增量信息；在违约事件稀少时，过多变量还会带来完全分离、共线性和过拟合风险。本文因此先做单变量筛查与信息准则比较，再以时间外检验判定模型能否从“表内显著”走向“稳定预警”。")
h2("（三）排序、概率与决策的评价框架")
p("评价违约预测至少需要区分三种能力：区分度、校准度和决策价值。ROC曲线以不同阈值下的真阳性率对假阳性率作图，其曲线下面积AUC可解释为随机抽取一个违约日和一个未违约日时前者得分更高的概率，Gini=2AUC−1是把随机基准平移至零的等价表达[13]。CAP曲线与ROC同源，但横轴是按得分排序后的样本比例、纵轴是累计捕获的违约比例，更贴近风险名单管理；在无并列时CAP曲线下面积与Gini存在恒等关系，可作为一致性校验。")
p("AUC对概率的单调变换不敏感，不能告诉我们“预测概率0.28”是否真的对应约28%的违约率。Brier分数是预测概率与0–1结果之间平方误差的均值，可同时惩罚方向错误与过度自信[14]，其相对常数基准的改善称为Brier skill。阈值层面则需报告召回率、精确率、F1和漏报/误报数量；最优阈值依赖业务成本，而不存在脱离场景的“0.5万能线”。最后，所有在同一个243日样本上筛选变量、估计系数并报告AUC的过程都带有选择偏差，只有严格按时间扩张、每次仅使用过去信息重估，才能模拟真实可得的样本外表现。")
h2("（四）本文分析框架")
p("综合上述文献，本文把四个子任务放在一条递进链上：第1题从多因子截面预测出发，检验公开量价与资金流信息能否形成正的经济收益，并讨论其风险补偿属性；第2题从边际分布与时间依赖出发，确认单资产收益的非正态性和波动时变性；第3题将“尾部损失”与“违约事件”联系起来，比较Weibull VaR与Logit的建模语言；第4题回到预测评价本身，用ROC/CAP、阈值、Brier与扩张窗口检验前一步的样本内结论能否经得住时间外考察。四个任务并非互不相干的计算题，而是同一研究问题在不同信息集、不同损失函数下的展开。")

# ============================ 三、数据与方法 ============================
h1("三、数据与方法")
h2("（一）数据来源、样本与时间口径")
p("原始数据为课程提供的Baostock沪深300日线面板，字段包括开盘、最高、最低、收盘、成交量、成交额、换手率、交易状态、涨跌幅、总股本及主力净流入等，共覆盖300只成分股。为避免把未来信息混入历史决策，本文约定“今天”为2026-12-01，“昨日”为2026-11-30，“最近10天”为截至昨日的十个交易日2026-11-17至2026-11-30，“持有一周”为12-02至12-11共八个交易日。第1题使用截至2026-12-11的行情，但将11-30之后的交易数据仅用于计算已约定的最终持有期结果，绝不用于因子或权重估计；第2、3题的价格样本均截至2026-12-01，第3、4题读取原始表后先删除12-01之后的记录。如此既保留课程要求的最终一周回测，又保证选股信号只依赖2026-11-30收盘及以前可得的信息。四个子问题的研究对象与评价口径汇总于表2。")
p("第1题的股票池为信号日数据完整的沪深300成分股，每个调仓期再按可投资状态剔除无法建仓或卖出的样本。日收益按连续复权收盘价close_tr计算，市值代理采用入场日成交均价（成交额/成交量）乘以总股本，选用入场日市值而非信号日市值是为了与成交价格保持一致。第2至4题以国电南瑞（600406）为共同标的：其726个交易日收盘价有效且无缺失，交易状态均为正常交易；主价格序列为连续复权总收益价，原始收盘价仅用于稳健性对照。")

h2("（二）第1题：八因子构造与滚动Rank-IC加权")
p("八个因子按题目要求全部由原始字段用R代码构造，具体见表1。日度因子经过横截面排序后转成正态分数：z_{i,k,t}=Φ⁻¹((rank_{i,k,t}−0.5)/N_t)，使量纲和极端值对打分的影响受到控制。策略不预先规定各因子方向，而是在每个信号日t用过去21个“预测记录”的Rank-IC均值作为权重w_{k,t}，再计算综合分S_{i,t}=Σ_k w_{k,t}z_{i,k,t}。由于第1题要求信号日后第2个交易日收盘买入、第9个交易日收盘卖出，某日因子与未来收益形成的IC要到第9个交易日收盘后才完全可知，所以计算t日权重时只纳入这些标签已经实现的IC观测，避免前视偏差。")
p("组合每8个交易日生成一次信号，选取综合分最高的20%股票并按其入场日市值权重配置。交易成本按买入、卖出各0.1%计，买入时从现金扣除费用，卖出时从所得扣除费用；股票停牌则不能交易，卖出遇停牌时继续持有至复牌。回测以2024-01-12为净值起点，首个信号日为2024-01-11，每期按真实持仓与现金逐日盯市，共完成88个信号槽位，其中85期实际建仓。除策略外，构造三个比较组合：得分前20%的等权组合、全体合格股票等权组合和全体合格股票市值加权组合，用以区分“因子选股能力”与“等权/小市值风格”的贡献。")

# table 1 factors here

h2("（三）第2题：分布特征、依赖结构与波动")
p("设P_t为连续复权收盘价，则日简单收益率r_t=P_t/P_{t−1}−1，共有725个有效观测。除均值、中位数、标准差、分位数和最大回撤外，采用样本偏度与超额峰度描述非正态形态，以Jarque–Bera和Shapiro–Wilk检验检验正态性[6,15]。为区分“尖峰”与“尾部概率偏大”，将经验分布与相同均值、标准差的正态分布比较±1σ、±2σ、±3σ以外的观测数；Q–Q图用于观察偏离主要发生在左尾还是右尾。进一步以极大似然拟合单变量Student-t分布，用AIC比较正态与t的相对拟合；t分布仅作为厚尾诊断，不把它视为真实数据生成过程。")
p("时间依赖方面，对r_t及中心化收益平方r_t²分别做滞后5、10、20阶的Ljung–Box检验，二者分别对应线性均值预测和ARCH型条件异方差[5,7]；同时计算过去21个交易日收益的样本标准差并年化，得到每个交易日的实现波动率路径。以对数收益、原始收盘价简单收益重复计算主要统计量，检验偏度、峰度与波动结论是否依赖价格口径或复权处理。")

h2("（四）第3题：零混合Weibull VaR与违约Logit")
p("直接对全部收益拟合Weibull分布并不合适，因为Weibull仅定义在正数上，而收益既有正又有负、还有零收益。本文把下跌概率质量与下跌幅度分开：在每个目标日t，用此前252个完整日收益估计下跌概率π=P(r<0)，再仅对负收益的损失L=−r|r<0拟合两参数Weibull(k,λ)，其条件生存函数为P(L>x|L>0)=exp[−(x/λ)^k]。因此无条件超过概率为P(L>x)=π·exp[−(x/λ)^k]。令其等于置信水平1−α=0.05，可解出VaR_{0.95}(t)=λ[−ln(0.05/π)]^{1/k}；若π≤0.05，则取VaR=0。估计用极大似然，约束k、λ为正，每个窗口采用四组初值择优并检查收敛；243个窗口均正常收敛。")
p("令D_t=1{L_t>VaR_{0.95}(t)}，即损失严格大于预测VaR才算违约。采用Kupiec似然比检验实际违约率是否等于5%，以Christoffersen检验一阶转移独立性及条件覆盖联合原假设[10-11]；同时报告逐月违约次数与所有违约日的收益、VaR和损失超出幅度。需要强调，π与条件损失幅度分层估计，零收益和正收益不进入极端值样本，但仍通过π影响无条件VaR。")
p("违约预警模型的目标变量与VaR回测完全一致。解释变量只取目标日前一交易日可得的15个技术指标：前一交易日对数成交量、当日振幅、20日量比、20日已实现波动率、1/5/20日收益率、MACD的DIF与柱状值占价格比、OBV的20日斜率与20日标准分、KDJ的J/K/D及CCI(14)。所有指标按建模日样本均值与标准差标准化后进入Logit；先逐一双变量拟合筛查判别力，再比较仅成交量、加入振幅、量价四因子、六因子扩展、全15变量等事先设定的规格。最终依据AIC/BIC与简约性选择仅含滞后对数成交量的M1，并用双向逐步回归验证。报告中的截距−38.37与斜率1.969为原始尺度估计，OR按优势比解释，不能把截距理解为成交量接近零时的实际违约概率。")

h2("（五）第4题：ROC、CAP、阈值与时间外验证")
p("第3题的预测概率p̂_t在这里固定不变，不再用全样本重新拟合。ROC曲线枚举全部阈值，以TPR=TP/(TP+FN)对FPR=FP/(FP+TN)作图，AUC用秩和公式计算，并以保留类别样本量的分层配对bootstrap（B=2000）给出95%置信区间。CAP曲线把样本按p̂从高到低排序，横轴为名单比例，纵轴为累计违约捕获率；以梯形法计算曲线下面积，定义归一化准确率AR=(AUC_CAP−0.5)/(1−π/2−0.5)，随机模型为0、完美模型为1。")
p("阈值评价比较六种规则：固定0.50、约登指数J=TPR−FPR最大、F1最大、固定复核产能Top10%与Top20%，以及漏报代价是误报10倍时的贝叶斯阈值p*=C_FP/(C_FP+C_FN)=1/(1+10)=0.0909。除混淆矩阵外，还按预测概率从低到高等分十组，比较平均预测概率与实际违约率；Brier分数与相对常数基准π(1−π)的改善衡量概率质量。时间外验证从最初60个建模日开始逐日扩张：预测第61个目标日时只用前60日估计标准化参数与Logit系数，预测第62日时加入第61日的已实现标签后重估，得到183个严格时序预测。再以初窗40、50、60、80、100日重复，检查AUC与Brier结论对起点是否敏感；复杂度比较包括加振幅、量价四因子、六因子、对数成交量的二次函数及15指标岭惩罚Logit。")

# table 2 definitions

# ============================ 四、实证结果与分析 ============================
h1("四、实证结果与分析")
h2("（一）第1题：八因子策略的收益、风险与来源")
p("从单因子表现看，八个指标并不都是稳定的收益信号。按全部684个有效Rank-IC日计算，ret1、turn1、ma60dist、amp1、ret10、amp10、turn10与inflow10的平均Rank-IC分别为−0.006、−0.028、−0.014、−0.032、0.001、−0.028、−0.025和0.003，绝大多数幅度很小且正IC占比接近一半。换手、振幅及10日换手的结果在方向上更接近“低换手、低波动、低关注度”获得补偿，但t值多在−1至−3.5之间，说明因子溢价随阶段变化，不能据此认为某个指标具有独立因果作用。")
p("策略将这种时变信息含量转成动态权重。最终权重中，turn1、turn10、amp10、amp1分别为−0.161、−0.157、−0.121、−0.107，ma60dist、inflow10、ret10分别为0.160、0.074、0.073，显示近期评分偏向长期趋势较强、资金净流入、短期低换手与低振幅的股票。分位数组合提供了另一视角：按评分从低到高五组的平均每期收益依次为0.149%、0.267%、0.450%、0.536%、0.732%，最高组正期比例为56.47%，排序总体单调，说明综合分确实包含横截面信息，但仍是统计关联而不是被识别的因果机制。")

# fig1 cumulative, fig2 quintiles

p("表3报告回测表现。策略累计净值由1.0000升至1.5594，累计收益55.94%，按(1+累计收益)^(252/704)−1折算的年化收益17.24%，年化波动23.20%，夏普比率0.802，样本最大回撤−17.61%，最大回撤区间为2024-10-08至2025-04-07。与得分前20%等权组合相比，策略累计多出7.40个百分点，年化波动高0.45个百分点，最大回撤小0.77个百分点；与全体等权、全体市值加权相比，超额更明显。分年度看，策略2024年、2025年、2026年分别上涨16.57%、20.48%、11.03%，而前20%等权基准分别为18.48%、17.69%、6.53%，可见2024年并非最佳年份，收益优势主要来自2025年与2026年；这也说明单一自然年的排名不可靠。")

# table 3 strategy performance

p("收益来源需要结合风险暴露解释。首先，策略在三个可比基准中跑赢最相似的前20%等权组合，说明动态加权相对静态等权有一定增量；但全体等权组合年化仅5.74%，前20%等权15.22%，可见较大一部分收益来自“高分股票组”整体及小市值、等权倾斜，而非全市场选股神准。其次，最终组合明显偏向大权重蓝筹但数量较集中，前五大权重合计39.88%，前十大52.60%，有效只数仅17.43；这种集中度既可能来自因子偏好，也使单只银行、石油股的大幅波动显著影响净值。再次，以日收益对同期Fama–French式市场因子和市值因子做回归，策略相对等权基准的年化Alpha为13.50%（t=1.17，p=0.244），相对市值基准为12.17%（t=1.14，p=0.254），均不显著；R²分别约30.5%和41.1%，表明收益与市值、市场风格存在关联，不能把全部17.24%称为选股能力。")
p("成本和可执行性同样重要。每期双边0.1%费用使最终一期毛收益−0.4013%变为净−0.6004%，费用拖累约0.199个百分点；整个样本中频繁换仓削弱了净值。最终一期前五大权重为中国石油、工商银行、农业银行、贵州茅台、华能水电，权重合计39.88%，其中银行、能源类权重较高，这一周的下跌说明因子权重在特定风格逆风下并不保证短期正收益。更一般地，若用更高换手、更长历史或不同停牌处理，净收益都可能变化，实盘前必须再检验容量、冲击成本和成本敏感性。")

h2("（二）第2题：国电南瑞收益分布的尖峰、右偏与厚尾")
p("国电南瑞在样本期内的复权价格由20.286元升至24.400元，区间累计上涨20.28%，年化几何收益6.63%，但期间最大回撤达−29.81%，价格一度从2026-03-09高点回落至2026-07-09低谷。取得正的总收益并不意味着过程平稳：日简单收益均值仅0.0372%，中位数为−0.0457%，样本标准差1.5371%，按252日年化的波动率24.40%。均值95%置信区间为[−0.0749%,0.1493%]，包含零；343个上涨日对370个下跌日，上涨日占比47.31%，说明“平均收益为正”主要由少数大涨日拉动，并非多数交易日都赚钱。")

# fig3 histogram density

p("形态检验一致拒绝正态分布。样本偏度0.649，为正偏；超额峰度2.055，呈尖峰厚尾。Jarque–Bera统计量175.40（p=8.19×10⁻³⁹），Shapiro–Wilk的W=0.968（p=1.70×10⁻¹¹），在1%水平均拒绝。表外比较显示，超出均值±2倍标准差的交易日37个（5.10%），略高于正态的4.55%；±3倍之外9个（1.24%），约为正态0.27%的4.6倍，而且这9个全部是上涨日。右尾99%经验分位+4.948%，比同均值、同标准差正态的+3.613%高1.334个百分点；左尾1%经验分位−3.526%与正态−3.539%接近，极端左尾甚至没有正态外推得深。由此可见，尖峰并不等于左右两侧同样危险，本样本更突出的问题是右尾极端上涨，左尾的常见损失则可由波动范围说明。")
p("单变量Student-t极大似然给出自由度4.390，AIC由正态的−3993.67降至−4046.90，改善53.24，说明它比正态更贴近中心峰值和右尾；但t分布对左右对称，不能刻画正偏，因此只能作为厚尾诊断，不能据此宣称找到了真实分布。以对数收益或原始收盘价重算，偏度和超额峰度方向一致、数值接近，说明复权与对数变换不是结论来源。")

# fig4 rolling vol

p("时间维度上，日收益的Ljung–Box在5、10、20阶的p值分别为0.676、0.644、0.462，未拒绝无线性自相关；中心化收益平方的p值分别为0.106、0.191、0.698，也未在5%水平拒绝无ARCH效应。应避免把“不显著”解读为收益独立或不存在波动聚集：样本只有725日，检验功效有限，且21日滚动年化波动率从2025-08-22附近约6.39%升至2026-03-20附近约38.59%，最新2026-12-01约19.67%，高低相差约六倍。视觉上的明显时变与平方收益低阶自相关不显著并不矛盾，后者说明缺少足够强的线性ARCH证据，前者提示条件波动模型应作为候选项。正态方差—协方差法只使用单一平均波动，难以同时适应低波和高波阶段。")

h2("（三）第3题：滚动Weibull VaR与成交量违约模型")
p("以252个交易日为滚动窗口估计零混合Weibull分布，243个预测日的下跌概率π介于48.81%—53.17%，形状参数k介于1.066—1.355，尺度参数λ介于0.89%—1.39%，对应95%VaR在1.92%—2.61%之间，均值2.31%。k接近1时条件损失分布接近指数分布，k大于1时尾部风险随超过阈值幅度上升；λ在样本后期上升，使VaR阈值总体扩大。VaR的预测不是单次静态估计，而是每个交易日用之前窗口重估：前期阈值较低，随波动上升逐步调整，体现滚动模型对风险水平的跟踪。")

# fig5 var forecast

p("回测结果见表4。243个目标日实际有18日损失严格超过VaR，违约率7.41%，比5%高2.41个百分点，期望违约12.15次，实际多5.85次。Kupiec LR=2.599（p=0.107），不能拒绝总体覆盖率为5%；单边二项概率0.064，也只是边际不显著，不能宣称模型精确。Christoffersen独立性检验LR=0.108（p=0.742），转移计数为n00=207、n01=17、n10=17、n11=1，只有1次违约后次日继续违约，没有显著一阶聚集；条件覆盖联合检验p=0.258亦不拒绝。因此从预设的统计检验看，VaR的“平均命中次数”和“相邻依赖性”均过关。")
p("不过，统计上未拒绝不等于风险控制完成。18次违约全部落在2026-01-14至2026-07-24，其中2026年1—7月139个交易日内有18次（12.95%），而2025年12月、2026年8—12月的104个交易日没有任何违约。月度最高为3月5次、5月4次；一旦把后半年81天视作近似独立，零违约的概率约(0.95)^81≈1.56%，这与前半年的密集越界形成反差。阈值在后期约2.4%—2.6%，相对前期的约2.0%更高；这既可能是波动上升后模型更保守，也可能是风险真的下降。无论哪种解释，单看全样本7.41%会掩盖条件风险差异。")

p("在违约Logit部分，15个候选指标中前一日对数成交量最有区分力：仅用它做一元Logit，标准化系数β=+1.126（Wald z=4.15），样本内AUC=0.802，Brier=0.0618；加入振幅的AUC约0.800，当日振幅单独AUC0.741，20日已实现波动率0.685，而KDJ的D、K、J单变量AUC仅0.532—0.571。成交量、振幅和波动率在指标间高度相关（振幅与对数成交量相关系数约0.78，20日波动率与对数成交量约0.63），因此多变量模型中其余系数不显著不意味着它们毫无关联，只是条件于成交量后的增量有限。")

# fig6 univariate auc

p("信息准则支持简约M1。原始尺度模型为logit(p_t)=−38.370+1.969·ln(Volume_{t−1})：斜率标准误0.474，z=4.15，p=3.26×10⁻⁵；成交量每增加一个自然对数单位，违约优势比OR=exp(1.969)=7.16，95%置信区间2.83—18.14；每增加一个样本标准差，标准化OR=3.08（95%CI 1.81—5.24）。在样本中位对数成交量17.922处，预测违约概率约4.40%；若成交量翻倍，ln增加0.693，预测概率由曲线映射约升至15.27%。这是模型内的非线性概率映射，不是“成交量翻倍必然使违约率上升10.9个百分点”的因果效应；预测概率最高的一日（2026-01-20，lnVolume≈19.63）当日实际并未违约，也提醒高成交量并不等于违约。样本内AUC=0.802与McFadden R²=0.158属于中等区分、有限解释力，不能外推为未来一年精确概率。")

h2("（四）第4题：排序有效、概率谨慎与时间外衰减")
p("把第3题的预测概率固定，ROC曲线得到样本内AUC=0.8017，分层bootstrap 95%置信区间[0.7032,0.8926]，Gini=0.6035。下界仍高于0.5，说明区分能力不是偶然；但区间宽度约0.19反映只有18个违约事件，估计不确定性较大。CAP曲线图显示，按预测概率从高到低取前5%的13个预警日，可捕获4/18次违约，召回率22.2%、精确率30.8%、相对随机提升4.15倍；前10%的25日捕获7次，召回38.9%、精确率28.0%；前20%的49日捕获10次，召回55.6%、精确率20.4%。CAP曲线下面积为0.779，完美面积1−π/2=0.9630，随机面积0.500，归一化AR=0.6035，与Gini在无并列概率时理论上相等，数值完全一致，可视为实现正确性的交叉校验。")

# fig7 ROC baseline
# table 6 thresholds maybe after

p("阈值决策揭示出“会排序”与“会决定”的差异。表5中固定0.50只预警3日，命中1日、漏报17日、误报2日，召回率仅5.6%；原因是样本最高预测概率也只有0.5697，绝大多数违约日的预测概率低于0.5。按约登指数最优阈值0.0789则发出72日预警，命中14次、漏报4次，但精确率只有19.4%，超过八成预警日是假阳性；F1最优阈值0.1855预警21日，召回38.9%、精确率33.3%。若复核产能只能覆盖25日，Top10%规则命中7次、精确率28.0%，优于同样约25日的阈值方法在精确率与可解释性上的折中；若容量允许49日，Top20%可捕获10/18次。将漏报代价设为误报10倍时，贝叶斯阈值0.0909对应预警59日，召回55.6%、精确率16.9%。这些规则是同一目标年内的回溯性描述，阈值本身也来自样本，实盘应按误报和漏报的相对成本重新确定并通过滚动外推校准。")

# table6 inserted

p("概率校准比排名更弱。按预测概率十等分后，最高十分位25个交易日的平均预测概率28.49%，实际违约率28.00%（7/25），方向和量级尚可；但第8、9组各24日只有4次和3次违约，风险最低的五个十分位合计只出现1次违约。Brier分数0.0618，对比以样本违约率π为常数的基准π(1−π)=0.0686，只改善9.93%，属于温和提升；对数损失0.2222，总体校准曲线受少数事件主导。因而不能把0.285理解为“明日违约概率精确为28.5%”，也不能直接把0.5当监管阈值。")

p("时间外检验给出了更严格的答案。以目标日前60日作为最小训练窗，从第61个目标日起逐日扩张重估，共得到183个预测，其中14次违约。M1的时间外AUC降至0.7587（95%置信区间0.6310—0.8758），比样本内下降4.3个百分点；Brier由0.0618升至0.0653，排序和概率质量都变差。进一步按预测时期分段，样本内基线的AUC在前60日0.857、61—120日0.646、121—180日0.661，最后63日没有违约无法估计，说明总体AUC掩盖了事件密度和状态差异。初窗从40、50、60、80、100日变化时，M1时间外AUC分别为0.723、0.766、0.759、0.788、0.804，窗口越长表现越好一部分是因为事件更多、训练更充分，也与不同测试集组成有关；因此选择初窗60日的结果并非时间外最优保证。")

# figure8 temporal roc maybe
# table7 temporal model comparison

p("复杂度并没有换来稳健性。表6中量价四因子M4的样本内AUC最高，为0.8158，但时间外仅0.7358；六因子M5由0.8163降至0.5507，几乎失去排序力，Brier也恶化至0.0780。全15指标岭Logistic在λ网格上样本内AUC约0.839，但λ较小时早期滚动拟合不稳定、未获得完整时间外路径；λ≥0.5时时间外AUC最高只有0.6124，低于单变量M1，且Brier0.0686更高。探索性的相对成交量差vol_gap60=ln(Volume_{t−1})−过去60日ln(Volume)均值，单变量AUC0.695，与绝对量相关0.841；与对数成交量一起建模后样本内AUC升至0.830，但系数为−2.179，意味在绝对成交量相同时近期成交量高于均值反而降低违约概率，与“异常放量增加风险”的直觉相反。它只在初窗60/80/100的AUC上高于基线，40/50日反而更低，且所有初窗Brier都差于M1（表7），故只能作为待复核假设，不能据此宣称找到了新预警因子。")

# table8 sensitivity maybe optional. Could include.
p("综合四题，可以得到一条一致的方法论结论：第1题的策略在历史回测中赚钱，但超额收益的统计显著性不足，且最终一周亏损提醒短期表现高度依赖风格；第2题表明国电南瑞收益的偏态与厚尾意味着对称正态假设不充分；第3题的VaR覆盖率总体过关但时变明显，Logit排序则主要来自放大的成交量；第4题进一步说明高AUC不等于好概率、好名单不来自0.5阈值，时间外性能也会衰减。四题的共同启示是，实证模型的可靠性取决于样本外纪律、损失函数匹配与对机制边界的诚实说明，而不是单个漂亮指标。")

# ============================ 五、结论与改进建议 ============================
h1("五、结论与改进建议")
h2("（一）主要结论")
p("第一，滚动Rank-IC加权八因子策略在考虑调仓、停牌与双边千分之一费用后，样本区间累计收益55.94%，年化收益17.24%、年化波动23.20%、夏普比率0.802、最大回撤−17.61%，相对前20%等权及全体基准具有更高的累计收益和夏普比率，回测曲线稳健向上；但Alpha相对等权基准不显著，收益主要来自高分股票组的市值、低换手、低波动和资金流暴露，不能等同于稳定选股能力。最终一期在2026-12-02至12-11的实际持有中净亏0.60%，前五大权重接近四成，也说明集中持仓的短期脆弱性。")
p("第二，国电南瑞日收益并非近似正态。其均值0.0372%的95%置信区间包含零，上涨日不足一半，偏度0.649、超额峰度2.055，JB与Shapiro–Wilk均在1%水平拒绝正态；右尾显著厚于正态，±3σ外的9天全部上涨，而左尾的常见极端亏损并未比正态外推更深。t分布比正态更受欢迎但仍不能解释正偏。线性收益自相关不显著，平方收益也无5%显著的ARCH证据，但21日滚动实现波动率在6.39%到38.59%之间变化，表明风险随时间变化不可忽略。")
p("第三，滚动Weibull VaR的243日命中18次（7.41%），Kupiec、独立性及条件覆盖检验在5%水平均未拒绝，表明总体校准与一阶序列依赖没有严重失真；但命中集中于2026年1—7月且后期零违约，说明平均覆盖可能掩盖条件风险的阶段性差异。违约Logit的区分力主要来自前一交易日成交量，原始尺度OR=7.16、标准化OR=3.08；模型样本内AUC=0.802、Brier=0.0618，但只有18个正例，概率校准改善有限。第4题的ROC/CAP进一步显示，Top10%与Top20%名单分别捕获38.9%和55.6%的违约，0.50阈值仅捕获1/18，错误地把概率尺度当作业务阈值。时间外初窗60日的AUC下降到0.759、Brier上升，复杂模型及探索性Gap特征没有提供稳定综合优势。")
p("第四，四题之间还存在方法论上的呼应。第1题用Rank-IC动态加权，提醒因子有效性并非恒定；第2题的偏度与波动时变说明均值—方差分析不能覆盖全部风险；第3题用不同损失函数分别建模“尾部幅度”和“违约事件”；第4题用ROC、CAP、Brier与扩张窗口区分排序、校准和决策价值。一个模型在某个指标上优秀，不代表在其他任务中同样优秀；把模型放回明确的时间、损失函数和决策成本中，才能判断其真实可用性。")
h2("（二）对策略和模型的改进方向")
p("对量化选股策略，首先应进行严格的因子归因与风险中性化。可以在每个调仓日控制行业、市值与Beta暴露，检验策略是否只是小盘或银行股的风格押注；同时用Newey–West或块bootstrap给出因子IC与Alpha的置信区间。其次，考虑换手约束、持有期优化与成本敏感优化：当前单边0.1%的费用已使部分时期明显受损，可比较不同调仓频率、缓冲带和卖出优先级，或把冲击成本作为优化惩罚。再次，因子权重可采用更稳健的收缩估计或状态切换模型，避免最近21个IC观测的噪声被直接放大；组合构建可加入波动率目标、单票上限与流动性过滤，降低最终组合前五大权重约四成的集中风险。最后，因子扩展应在新数据上预先注册并做嵌套时间外验证，不能根据全样本回测结果反复追加指标。")
p("对收益分布与VaR模型，可用EWMA或GARCH(1,1)等条件波动模型更新尺度，再对标准化残差拟合Weibull或广义帕累托尾部，比较不同置信水平和滚动窗口的覆盖、独立性与资本消耗；同时报告ES等一致性风险度量，避免只关注分位点。由于本文发现右尾更厚且正偏，风险管理和收益预测不应共用同一正态分布假设：若关心下跌风险，应分别评估左尾严重性与极端上涨的机会成本。")
p("对违约预警模型，现实可行的第一步不是继续扩大Logit变量数，而是明确概率的使用场景：若只用于人工复核排序，固定Top10%或Top20%名单简单透明；若要给出概率阈值，应先在独立滚动窗口上做Platt scaling或isotonic校准，并按漏报/误报成本确定0.0x级别的阈值。其次，应扩大样本至多只股票、多个市场阶段，并以嵌套交叉验证或严格时间外评估模型；对于18次正例，任何远多于3—5个自由参数的结构都要报告不确定性。再次，可补充换手率、涨跌停、隔夜跳空、资金流、行业冲击与新闻情绪等非量价信息，但应事先说明经济机制并控制多重检验。最后，应联合监控VaR覆盖、AUC、Brier、召回率与校准曲线，在阈值与标签随波动变化时同步重估，防止“没有报警”被误读为“没有风险”。")
h2("（三）研究局限与展望")
p("本文至少有四方面局限。第一，样本期仅约三年、横截面为课程提供的300只沪深300成分股，夏普比率、AUC和极端分位均存在明显抽样误差；不能把2024—2026年的表现外推为长期收益承诺。第二，第1题以入场日均价×总股本代理市值，并采用停牌冻结、可选股票过滤等简化规则，未模拟最小交易单位、冲击成本、印花税变化与融资约束；策略规模扩大后容量可能迅速下降。第三，第2至4题仅研究国电南瑞单一股票、单一市场阶段，不能推广到其他公司或整个A股；第3题Logit的变量筛选、标准化与AUC均在同一个243日目标年上完成，仍带有选择偏差，所谓初窗60日的时间外检验只是同一历史样本内的滚动压力测试，不是真正的未来盲测。第四，Weibull与Logit均为简化参数模型，未纳入跳跃、制度切换、厚尾相依与宏观共同冲击；本文只说明它们在本样本中的行为，不能把统计显著解释为因果机制。未来可在更长历史、多股票面板和真正前瞻期上检验因子的可迁移性，并把波动率目标、信用阈值与成本纳入一个统一决策框架。")

REFERENCES = [
    "Sharpe W F. Capital asset prices: A theory of market equilibrium under conditions of risk[J]. The Journal of Finance, 1964, 19(3): 425-442.",
    "Fama E F, French K R. Common risk factors in the returns on stocks and bonds[J]. Journal of Financial Economics, 1993, 33(1): 3-56.",
    "Jegadeesh N, Titman S. Returns to buying winners and selling losers: Implications for stock market efficiency[J]. The Journal of Finance, 1993, 48(1): 65-91.",
    "Amihud Y. Illiquidity and stock returns: cross-section and time-series effects[J]. Journal of Financial Markets, 2002, 5(1): 31-56.",
    "Ljung G M, Box G E P. On a measure of lack of fit in time series models[J]. Biometrika, 1978, 65(2): 297-303.",
    "Jarque C M, Bera A K. A test for normality of observations and regression residuals[J]. International Statistical Review, 1987, 55(2): 163-172.",
    "Engle R F. Autoregressive conditional heteroscedasticity with estimates of the variance of United Kingdom inflation[J]. Econometrica, 1982, 50(4): 987-1007.",
    "McNeil A J, Frey R, Embrechts P. Quantitative Risk Management: Concepts, Techniques and Tools[M]. Princeton: Princeton University Press, 2015.",
    "Weibull W. A statistical distribution function of wide applicability[J]. Journal of Applied Mechanics, 1951, 18(3): 293-297.",
    "Kupiec P H. Techniques for verifying the accuracy of risk measurement models[J]. Journal of Derivatives, 1995, 3(2): 73-84.",
    "Christoffersen P F. Evaluating interval forecasts[J]. International Economic Review, 1998, 39(4): 841-862.",
    "Hosmer D W, Lemeshow S, Sturdivant R X. Applied Logistic Regression[M]. 3rd ed. Hoboken: John Wiley & Sons, 2013.",
    "Fawcett T. An introduction to ROC analysis[J]. Pattern Recognition Letters, 2006, 27(8): 861-874.",
    "Brier G W. Verification of forecasts expressed in terms of probability[J]. Monthly Weather Review, 1950, 78(1): 1-3.",
    "Shapiro S S, Wilk M B. An analysis of variance test for normality (complete samples)[J]. Biometrika, 1965, 52(3/4): 591-611.",
]

# ============================ 表格与图 ============================
TABLE1_CAPTION = "表1 八个候选因子的经济含义与构造方式"
TABLE1_HEAD = ["代码", "因子含义", "构造方式", "经济解释"]
TABLE1_ROWS = [
    ["ret1", "昨日收益率", "close_tr(t)/close_tr(t−1)−1", "短期反转、止盈兑现"],
    ["turn1", "昨日换手率", "当日换手率（原始字段）", "交易活跃度与分歧"],
    ["ma60dist", "60日乖离率", "close_tr(t)/mean₆₀(close_tr)−1", "中期趋势是否过度延展"],
    ["amp1", "当日振幅", "(复权最高价−复权最低价)/前收盘价", "日内信息冲击与风险"],
    ["ret10", "10日收益率", "close_tr(t)/close_tr(t−10)−1", "短期动量或反转"],
    ["amp10", "10日振幅", "max₁₀(高)/min₁₀(低)−1", "区间波动与情绪"],
    ["turn10", "10日换手率", "Σ₁₀ 当日换手率", "流动性、关注度与筹码交换"],
    ["inflow10", "10日主力净流入", "Σ₁₀ 主力净流入额（元）", "资金流方向与需求"],
]
TABLE1_NOTE = "注：高、低价格按同一复权比例调整；因子方向不预先固定，由滚动Rank-IC的符号决定。"

TABLE2_CAPTION = "表2 四个子问题的研究设计"
TABLE2_HEAD = ["题目", "核心问题", "方法与样本", "主要输出"]
TABLE2_ROWS = [
    ["第1题", "横截面收益能否被八因子打分预测？", "滚动Rank-IC；300只沪深300成分股；2024-01-12—2026-12-11，704个交易日", "策略与基准净值、回撤、因子归因"],
    ["第2题", "国电南瑞收益分布与波动有什么特征？", "725个日收益；偏度峰度、JB/Shapiro–Wilk、Ljung–Box、21日滚动波动", "分布检验、尾部比较、波动率路径"],
    ["第3题", "尾部损失与违约能否度量并预警？", "252日滚动零混合Weibull；243日、18次违约；15指标Logit", "VaR命中、违约概率、系数与AUC"],
    ["第4题", "模型排序、概率与决策价值如何？", "ROC/CAP、六种阈值、Brier、初窗60日扩张窗口", "AUC、AR、名单召回率、时间外结果"],
]

TABLE3_CAPTION = "表3 第1题策略与基准组合的回测绩效"
TABLE3_HEAD = ["组合", "累计收益", "年化收益", "年化波动", "夏普比率", "最大回撤"]
TABLE3_ROWS = [
    ["策略（动态权重、市值加权）", "55.94%", "17.24%", "23.20%", "0.802", "−17.61%"],
    ["前20%等权基准", "48.54%", "15.22%", "22.75%", "0.736", "−18.38%"],
    ["全体等权基准", "16.88%", "5.74%", "18.14%", "0.398", "−19.52%"],
    ["全体市值加权基准", "15.19%", "5.19%", "13.98%", "0.432", "−17.54%"],
]
TABLE3_NOTE = "注：2024-01-12至2026-12-11，共704个交易日；策略计入双边各0.1%费用，夏普按无风险利率0、252日年化。"

TABLE5_CAPTION = "表4 滚动Weibull 95% VaR的样本内回测"
TABLE5_HEAD = ["指标", "数值", "口径或结论"]
TABLE5_ROWS = [
    ["预测日数 / 违约次数", "243 / 18", "实际违约率7.41%，名义水平5%"],
    ["VaR范围 / 均值", "1.92%—2.61% / 2.31%", "预测期内正的损失阈值"],
    ["Kupiec无条件覆盖LR", "2.599（p=0.107）", "不拒绝总体覆盖率等于5%"],
    ["Christoffersen独立性LR", "0.108（p=0.742）", "不拒绝一阶序列独立"],
    ["条件覆盖联合LR", "2.707（p=0.258）", "不拒绝覆盖与独立联合原假设"],
]
TABLE5_NOTE = "注：VaR为损失率正数，实际每日损失L_t=−r_t；仅损失严格大于VaR才计为违约。"

TABLE6_CAPTION = "表5 不同预警阈值规则的样本内表现（N=243，18次违约）"
TABLE6_HEAD = ["规则", "阈值 / 名单", "预警日", "命中/漏报", "召回率", "精确率", "F1"]
TABLE6_ROWS = [
    ["固定阈值", "p≥0.50", "3", "1/17", "5.6%", "33.3%", "0.095"],
    ["约登指数最优", "p≥0.0789", "72", "14/4", "77.8%", "19.4%", "0.311"],
    ["F1最优", "p≥0.1855", "21", "7/11", "38.9%", "33.3%", "0.359"],
    ["固定产能Top10%", "25日", "25", "7/11", "38.9%", "28.0%", "0.326"],
    ["固定产能Top20%", "49日", "49", "10/8", "55.6%", "20.4%", "0.299"],
    ["代价比FN:FP=10:1", "p≥0.0909", "59", "10/8", "55.6%", "16.9%", "0.260"],
]
TABLE6_NOTE = "注：本表全部为同一预测序列的回溯性描述；阈值与Top10%/20%名单均由同一样本确定，不能当作独立样本外最优规则。"

TABLE7_CAPTION = "表6 初窗60日扩张窗口的模型比较（183个时间外预测）"
TABLE7_HEAD = ["模型", "变量数", "样本内 AUC", "时间外 AUC", "时间外 Brier"]
TABLE7_ROWS = [
    ["M1 仅滞后对数成交量", "2", "0.802", "0.759", "0.0653"],
    ["M2 加当日振幅", "3", "0.800", "0.734", "0.0659"],
    ["M4 量价四因子", "5", "0.816", "0.736", "0.0667"],
    ["M5 六因子扩展", "7", "0.816", "0.551", "0.0780"],
    ["Gap 绝对量＋相对量差", "3", "0.830", "0.775", "0.0674"],
    ["对数成交量二次项", "3", "0.802", "0.754", "0.0658"],
]
TABLE7_NOTE = "注：M1为第3题基线；Gap与二次项属探索性扩展。所有183个时间外滚动拟合均收敛，时间外Brier使用各目标日之前的训练历史。"

TABLE8_CAPTION = "表7 相对成交量差候选的初窗敏感性"
TABLE8_HEAD = ["初窗", "外推日数", "违约数", "基线AUC", "Gap AUC", "基线Brier", "Gap Brier"]
TABLE8_ROWS = [
    ["40", "203", "16", "0.723", "0.723", "0.0679", "0.0703"],
    ["50", "193", "15", "0.766", "0.760", "0.0662", "0.0688"],
    ["60", "183", "14", "0.759", "0.775", "0.0653", "0.0674"],
    ["80", "163", "10", "0.788", "0.820", "0.0527", "0.0533"],
    ["100", "143", "8", "0.804", "0.845", "0.0475", "0.0471"],
]
TABLE8_NOTE = "注：每个初窗均从次一目标期起扩张重估；不同初窗的测试集长度与违约数不同，AUC与Brier差异只能作为稳健性线索。"

FIGURES = [
    ("task1/figures/fig1_cumulative_wealth.png", "图1 第1题策略与基准的累计净值（2024-01-12—2026-12-11）",
     "数据来源：task1/outputs/daily_nav.csv；由task1/run_task1.R绘制。"),
    ("task1/figures/fig5_quintile_returns.png", "图2 第1题评分五分位的平均每期收益",
     "数据来源：task1/outputs/quintile_returns.csv；横轴Q1—Q5由低分到高分。"),
    ("task2/figures/fig3_hist_density.png", "图3 国电南瑞日收益率分布：直方图、核密度、正态与Student-t拟合",
     "数据来源：task2/outputs/price_returns_daily.csv；由task2/run_task2.R绘制。"),
    ("task2/figures/fig5_rolling_volatility.png", "图4 国电南瑞21日滚动年化波动率",
     "数据来源：task2/outputs/rolling_volatility_21d.csv；前20日因窗口不足为空。"),
    ("task3/figures/fig1_var_forecast.png", "图5 滚动Weibull 95% VaR与实际收益、18个违约日",
     "数据来源：task3/outputs/var_forecast.csv；红线为预测−VaR，红点为损失严格超过VaR的日期。"),
    ("task3/figures/fig5_univariate_auc.png", "图6 15个候选技术指标的样本内单变量AUC",
     "数据来源：task3/outputs/univariate_logit_screening.csv；该排序属建模筛查，不是独立样本外评价。"),
    ("task4/figures/fig1_roc_baseline.png", "图7 第3题M1的ROC曲线（样本内AUC=0.802）",
     "数据来源：task3/outputs/logit_predictions_insample.csv；由task4/run_task4.R绘制。"),
    ("task4/figures/fig4_temporal_roc.png", "图8 初窗60日扩张窗口的ROC：样本内与时间外对比",
     "数据来源：task4/outputs/temporal_predictions.csv与roc_curve_baseline.csv。"),
]

# Figure anchors: keyed by heading text; inserted immediately after that paragraph.
# Simpler: we will inject figures by exact paragraph prefix in builder.
FIG_AFTER = {
    "最近21个": None,
}

# Concise final wording for paragraphs that were expanded in the first draft.
# The user asked for a mini-paper of 8,000–10,000 Chinese characters, so the
# build uses these tightened versions without changing any empirical result.
COMPACT = {
    3: "中国股市散户参与度高、风格切换较快，单一因子、单期回测或只看样本内准确率，容易把偶然相关误判为稳定规律。本文因此同时考察扣费后的经济收益、收益来源与模型时间外表现。",
    9: "全文安排如下：第二部分梳理文献与分析框架；第三部分介绍数据、口径与方法；第四部分报告四题实证结果；第五部分总结结论、改进方向与局限。",
    13: "与把某因子方向视为先验规律不同，本文第1题采用滚动Rank-IC对八因子加权。Rank-IC衡量因子与未来收益的排序相关，权重由最近的预测记录决定，不预设正负号。该方法简单透明，但短窗口噪声大，因子拥挤或风格切换时可能追涨杀跌；因此还需结合IC、分层收益、费用与Alpha显著性评价。",
    15: "金融时间序列常呈尖峰厚尾和波动聚集。Engle的ARCH及后续GARCH族说明条件方差随冲击变化[7]；McNeil等讨论了VaR、期望损失与极值模型[8]。本文第2题先检验偏度、峰度、正态性与经验分位，再考察线性相关与滚动波动。VaR的可靠性须用Kupiec和Christoffersen检验考察命中频率、独立性及条件覆盖[10-11]；Weibull正支撑适合条件损失建模[9]，故仅作可回测诊断，而非真实数据生成机制。",
    21: "综合上述文献，本文形成递进链条：第1题从多因子截面预测检验公开信息能否形成扣费后收益；第2题确认单资产收益的非正态与时变波动；第3题分别对尾部损失与违约事件建模；第4题以ROC/CAP、阈值、Brier和扩张窗口评价排序、校准与决策价值。四题面对不同信息集和损失函数，共同强调样本外纪律。",
    24: "原始数据为课程提供的Baostock沪深300日线面板，包含开高低收、成交量、成交额、换手率、交易状态、涨跌幅、总股本及主力净流入等300只成分股字段。本文约定“今天”为2026-12-01、“昨日”为2026-11-30、“最近10天”为2026-11-17至11-30十个交易日、“持有一周”为12-02至12-11八个交易日。第1题仅用11-30及以前信息估计，12月行情只计最终持有期结果；第2、3题价格截至12-01，第3、4题先删除12-01之后的记录，保证选股和训练只用当时可得信息。四个子问题的设计见表2。",
    45: "交易成本不可忽视：每期双边各0.1%费用使最终一期毛收益−0.4013%变为净−0.6004%，费率拖累约0.199个百分点，频繁换仓也侵蚀样本期净值。最终一期前五大权重为中国石油、工商银行、农业银行、贵州茅台、华能水电，合计39.88%，银行、能源占比较高，说明因子权重在风格逆风时不能保证短期正收益；容量、冲击成本和停牌处理仍会改变实盘结果。",
    66: "第一，滚动Rank-IC八因子策略在计入调仓、停牌与双边各0.1%费用后，累计收益55.94%，年化收益17.24%、波动23.20%、夏普0.802、最大回撤−17.61%，高于前20%等权基准；但回归Alpha不显著，收益含明显风格暴露，最终一期净亏0.60%。",
    67: "第二，国电南瑞日收益均值0.0372%的置信区间含零，上涨日不足一半；偏度0.649、超额峰度2.055，JB与Shapiro–Wilk均在1%水平拒绝正态，右尾更厚，±3σ外9天全部上涨。线性自相关及平方收益ARCH检验均不显著，但21日滚动波动在6.39%—38.59%之间，显示时变风险不可忽略。",
    68: "第三，滚动Weibull VaR的243日命中18次（7.41%），Kupiec、独立性与条件覆盖在5%水平均未拒绝；但违约集中于2026年1—7月。Logit主要靠前一日成交量，标准化β=1.126、样本内AUC=0.802、Brier=0.0618；初窗60日时间外AUC降至0.759，复杂模型和探索性Gap特征未提供稳定增益。",
    69: "第四，四题的方法论呼应在于：因子有效性并非恒定，均值—方差不能覆盖全部风险，排序能力、概率校准与决策价值也需分别检验。把模型放回明确的时间、损失函数和决策成本中，才能判断其真实可用性。",
    71: "对量化选股，应在调仓日控制行业、市值与Beta暴露，并用Newey–West或块bootstrap检验IC与Alpha；比较调仓频率、缓冲带和换手约束，将冲击成本纳入优化。因子权重可用收缩估计或状态切换模型缓解21日IC噪声，并加入波动率目标、单票上限和流动性过滤，降低前五大权重近四成的集中度。",
    72: "对收益分布与VaR，可用EWMA或GARCH(1,1)更新波动尺度，再对标准化残差拟合Weibull或广义帕累托尾部，比较不同窗长和置信水平下的覆盖、独立性与资本消耗，并报告ES。右尾偏厚与左尾风险应分开建模。",
    73: "对违约预警，若仅作人工复核排序，固定Top10%/Top20%名单已简单透明；若直接报概率或定阈值，应先做时间外Platt或isotonic校准并按漏报、误报成本决策。应扩展到多股票、多阶段并采用嵌套时间外验证，正例稀少时限制参数数量；还可检验换手、跳空、资金流与行业冲击等增量信息，并同步监控VaR、AUC、Brier与校准。",
    75: "本文的局限主要有四：样本仅约三年、横截面为300只沪深300成分股，夏普、AUC与极端分位存在抽样误差；第1题以入场日均价×总股本代理市值，未模拟最小交易单位、冲击成本、印花税变化与融资约束；第2至4题仅研究国电南瑞，Logit的筛选、标准化与AUC在同一目标年完成，初窗60日的时间外检验仍属历史内滚动压力测试，而非真正未来盲测；Weibull与Logit也未纳入跳跃、制度切换、极端相关与宏观冲击。未来需在更长历史、多股票面板和真正前瞻期检验可迁移性，并把波动率目标、信用阈值与成本纳入统一决策框架。",
}
for _i, _txt in COMPACT.items():
    assert MAIN[_i][0] == "p", _i
    MAIN[_i] = ("p", _txt)

# Second-pass tightening to keep the complete paper safely within the requested
# 8,000–10,000-character range, including the abstract.
ABSTRACT = (
    "本文围绕“收益能否预测、风险如何度量、违约能否预警”，以沪深300成分股与国电南瑞为样本，构建从截面选股到极端风险预警的实证框架。第1题以八个量价与资金流因子构造滚动Rank-IC评分，在双边千分之一费用后回测；第2题检验日收益的形态、尾部、自相关与滚动波动；第3题以252日滚动负收益拟合零混合Weibull分布计算95%VaR，并以15个滞后技术指标建立违约Logit；第4题用ROC、CAP、阈值、Brier与扩张窗口评价。结果显示：策略年化收益17.24%、夏普0.802、最大回撤−17.61%，优于前20%等权基准，但超额收益不显著，最终一周净收益−0.60%；日收益尖峰、右偏、厚尾，滚动波动率介于6.39%—38.59%；VaR命中率7.41%，总体覆盖未被拒绝但违约集中于2026年1—7月；成交量有正向排序力，样本内AUC0.802，0.50阈值几乎失效，Top20%名单捕获55.6%的违约，时间外AUC降至0.759。模型价值在于区分排序能力、概率可靠性与决策收益，并以严格检验约束结论。"
)
for _i, _txt in {
    44: "收益来源需结合风险暴露解释。策略虽跑赢最相似的前20%等权基准，说明动态加权相对静态等权有增量；但全体等权年化5.74%、前20%等权15.22%，可见较大一部分收益来自高分股票组整体及小市值、等权倾斜，而非全市场选股神准。最终组合前五大权重合计39.88%、前十52.60%，有效只数17.43，集中度使银行、石油等大权重股显著左右净值。以日收益对市场因子和市值因子回归，策略相对等权基准年化Alpha13.50%（t=1.17，p=0.244），相对市值基准12.17%（t=1.14，p=0.254），均不显著；R²约30.5%和41.1%，说明收益与市值、市场风格相关，不能把全部17.24%称为选股能力。",
    56: "信息准则支持简约M1。原始尺度模型为logit(p_t)=−38.370+1.969·ln(Volume_{t−1})，斜率标准误0.474、z=4.15、p=3.26×10⁻⁵；成交量每增一个对数单位，违约优势比OR=7.16（95%CI 2.83—18.14），每增一个样本标准差OR=3.08（95%CI 1.81—5.24）。中位成交量17.922处预测违约概率4.40%，成交量翻倍时曲线映射至15.27%；这是模型内概率映射，并非因果效应。预测概率最高日2026-01-20（lnVolume≈19.63）实际未违约，也说明高成交量不等于违约。样本内AUC=0.802、McFadden R²=0.158，属中等区分、有限解释力，不能外推为未来精确概率。",
}.items():
    assert MAIN[_i][0] == "p", _i
    MAIN[_i] = ("p", _txt)


# ============================ 排版与导出 ============================
BODY_EN = "Times New Roman"
BODY_CJK = "宋体"
CODE_EN = "Consolas"
CODE_CJK = "等线"


def set_run_fonts(run, en=BODY_EN, cjk=BODY_CJK):
    run.font.name = en
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.rFonts
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), en)
    rfonts.set(qn("w:hAnsi"), en)
    rfonts.set(qn("w:eastAsia"), cjk)
    rfonts.set(qn("w:cs"), en)


def set_style_fonts(style, en=BODY_EN, cjk=BODY_CJK):
    style.font.name = en
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.rFonts
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), en)
    rfonts.set(qn("w:hAnsi"), en)
    rfonts.set(qn("w:eastAsia"), cjk)
    rfonts.set(qn("w:cs"), en)


def ensure_paragraph_style(doc, name, size, *, bold=False, italic=False, color=None,
                           align=WD_ALIGN_PARAGRAPH.LEFT, before=0, after=0,
                           line=1.0, first_indent=0.0, left_indent=0.0,
                           keep_with_next=False, keep_together=False,
                           en=BODY_EN, cjk=BODY_CJK):
    try:
        st = doc.styles[name]
    except KeyError:
        st = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        st.base_style = doc.styles["Normal"]
    set_style_fonts(st, en, cjk)
    st.font.size = Pt(size)
    st.font.bold = bold
    st.font.italic = italic
    if color is not None:
        st.font.color.rgb = RGBColor(*color)
    pf = st.paragraph_format
    pf.alignment = align
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line
    pf.first_line_indent = Cm(first_indent)
    pf.left_indent = Cm(left_indent)
    pf.right_indent = Cm(0)
    pf.keep_with_next = keep_with_next
    pf.keep_together = keep_together
    pf.widow_control = True
    return st


def add_rich(par, text, *, size=None, bold=False, en=BODY_EN, cjk=BODY_CJK,
             color=None):
    """Add text with bold spans, numeric citations and simple math scripts."""
    tokens = re.split(r"(\*\*.*?\*\*|\[\d+(?:[-,–]\d+)*\])", text)
    math_token = re.compile(
        r"(?<![A-Za-z])([A-Za-zΣ])_([A-Za-z0-9]+)|_\{([^{}]+)\}|\^\{([^{}]+)\}"
    )

    def add_math_runs(body, *, is_bold, is_cite):
        pos = 0
        for mm in math_token.finditer(body):
            if mm.start() > pos:
                plain = par.add_run(body[pos:mm.start()])
                set_run_fonts(plain, en, cjk)
                plain.bold = bool(bold or is_bold)
                if size is not None:
                    plain.font.size = Pt(size)
                if color is not None:
                    plain.font.color.rgb = RGBColor(*color)
                if is_cite:
                    plain.font.superscript = True
            if mm.group(1) is not None:
                base = par.add_run(mm.group(1))
                set_run_fonts(base, en, cjk)
                base.bold = bool(bold or is_bold)
                if size is not None:
                    base.font.size = Pt(size)
                if color is not None:
                    base.font.color.rgb = RGBColor(*color)
                script = par.add_run(mm.group(2))
                set_run_fonts(script, en, cjk)
                script.bold = bool(bold or is_bold)
                input_size = Pt(size) if size is not None else None
                if input_size is not None:
                    script.font.size = input_size
                script.font.subscript = True
            else:
                braced = mm.group(3) is not None
                script = par.add_run(mm.group(3) if braced else mm.group(4))
                set_run_fonts(script, en, cjk)
                script.bold = bool(bold or is_bold)
                if size is not None:
                    script.font.size = Pt(size)
                if color is not None:
                    script.font.color.rgb = RGBColor(*color)
                if braced:
                    script.font.subscript = True
                else:
                    script.font.superscript = True
            pos = mm.end()
        if pos < len(body):
            tail = par.add_run(body[pos:])
            set_run_fonts(tail, en, cjk)
            tail.bold = bool(bold or is_bold)
            if size is not None:
                tail.font.size = Pt(size)
            if color is not None:
                tail.font.color.rgb = RGBColor(*color)
            if is_cite:
                tail.font.superscript = True

    for tok in tokens:
        if not tok:
            continue
        is_bold = tok.startswith("**") and tok.endswith("**")
        is_cite = re.fullmatch(r"\[\d+(?:[-,–]\d+)*\]", tok) is not None
        add_math_runs(tok[2:-2] if is_bold else tok, is_bold=is_bold, is_cite=is_cite)
    return par


def clear_template_body(doc):
    body = doc.element.body
    for child in list(body):
        if child.tag != qn("w:sectPr"):
            body.remove(child)


def set_cell_margins(cell, top=35, bottom=35, left=75, right=75):
    tcPr = cell._tc.get_or_add_tcPr()
    old = tcPr.find(qn("w:tcMar"))
    if old is not None:
        tcPr.remove(old)
    mar = OxmlElement("w:tcMar")
    for tag, val in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement("w:" + tag)
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tcPr.append(mar)


def set_table_three_line(table):
    tblPr = table._tbl.tblPr
    old = tblPr.find(qn("w:tblBorders"))
    if old is not None:
        tblPr.remove(old)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement("w:" + edge)
        if edge in ("top", "bottom"):
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), "12")
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), "000000")
        else:
            el.set(qn("w:val"), "nil")
        borders.append(el)
    tblPr.append(borders)
    # Bottom rule under the header row.
    for cell in table.rows[0].cells:
        tcPr = cell._tc.get_or_add_tcPr()
        old2 = tcPr.find(qn("w:tcBorders"))
        if old2 is not None:
            tcPr.remove(old2)
        tcb = OxmlElement("w:tcBorders")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "6")
        bottom.set(qn("w:space"), "0")
        bottom.set(qn("w:color"), "000000")
        tcb.append(bottom)
        tcPr.append(tcb)


def main():
    doc = Document(TEMPLATE)
    clear_template_body(doc)
    doc.core_properties.title = TITLE_MAIN
    doc.core_properties.subject = TITLE_SUB
    doc.core_properties.author = "R语言期末大作业"
    doc.core_properties.comments = "四题综合小论文；正文与R图、表格均可由同目录脚本复现。"

    # Keep the template's page decorations, but replace its running title and
    # add dedicated styles for figures, tables and source code.
    sec = doc.sections[0]
    hp = sec.header.paragraphs[0]
    hp.text = RUNNING_HEAD
    hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for r in hp.runs:
        set_run_fonts(r)
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    ensure_paragraph_style(doc, "图表题", 10.0, bold=True,
                           align=WD_ALIGN_PARAGRAPH.CENTER, before=5, after=2,
                           line=1.0, keep_with_next=True, keep_together=True)
    ensure_paragraph_style(doc, "图注", 8.5, color=(0x59, 0x59, 0x59),
                           align=WD_ALIGN_PARAGRAPH.CENTER, before=0, after=7,
                           line=1.0, keep_together=True)
    ensure_paragraph_style(doc, "表注", 8.3, color=(0x55, 0x55, 0x55),
                           align=WD_ALIGN_PARAGRAPH.LEFT, before=2, after=6,
                           line=1.0, keep_together=True)
    ensure_paragraph_style(doc, "代码", 6.9, align=WD_ALIGN_PARAGRAPH.LEFT,
                           before=0, after=0, line=1.0, first_indent=0,
                           left_indent=0, keep_together=True,
                           en=CODE_EN, cjk=CODE_CJK)
    # Use fixed leading for the appendix so that wrapped source lines remain
    # compact while still being selectable and copyable.
    doc.styles["代码"].paragraph_format.line_spacing = Pt(7.9)

    # ----- title block, abstract and keywords -----
    tp = doc.add_paragraph(style="总标题")
    tr1 = tp.add_run(TITLE_MAIN)
    tr1.add_break(WD_BREAK.LINE)
    tr2 = tp.add_run(TITLE_SUB)
    for rr in (tr1, tr2):
        set_run_fonts(rr)
        rr.bold = True
    ap = doc.add_paragraph(style="摘要")
    add_rich(ap, "摘要：", bold=True)
    add_rich(ap, ABSTRACT)
    kp = doc.add_paragraph(style="摘要")
    add_rich(kp, "关键词：", bold=True)
    add_rich(kp, KEYWORDS)

    # ----- tables and figures -----
    table_widths = {
        1: [2.55, 3.0, 6.0, 3.85],
        2: [2.1, 3.2, 5.95, 4.15],
        3: [3.45, 2.25, 2.4, 2.4, 2.45, 2.45],
        4: [4.7, 3.9, 6.8],
        5: [2.75, 2.5, 2.1, 2.3, 2.05, 1.9, 1.8],
        6: [4.55, 2.25, 2.65, 2.75, 3.2],
        7: [1.85, 2.15, 2.05, 2.25, 2.15, 2.5, 2.45],
    }
    tables = {
        1: (TABLE1_CAPTION, TABLE1_HEAD, TABLE1_ROWS, TABLE1_NOTE),
        2: (TABLE2_CAPTION, TABLE2_HEAD, TABLE2_ROWS, "注：四题的数据集、损失函数和评价指标不同；第1题样本为横截面股票池，第2至4题为国电南瑞时间序列。"),
        3: (TABLE3_CAPTION, TABLE3_HEAD, TABLE3_ROWS, TABLE3_NOTE),
        4: (TABLE5_CAPTION, TABLE5_HEAD, TABLE5_ROWS, TABLE5_NOTE),
        5: (TABLE6_CAPTION, TABLE6_HEAD, TABLE6_ROWS, TABLE6_NOTE),
        6: (TABLE7_CAPTION, TABLE7_HEAD, TABLE7_ROWS, TABLE7_NOTE),
        7: (TABLE8_CAPTION, TABLE8_HEAD, TABLE8_ROWS, TABLE8_NOTE),
    }

    def add_figure(idx, width=14.4):
        rel, caption, source = FIGURES[idx]
        path = ROOT / rel
        if not path.exists():
            raise FileNotFoundError(path)
        ip = doc.add_paragraph()
        ip.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf = ip.paragraph_format
        pf.first_line_indent = Cm(0)
        pf.left_indent = Cm(0)
        pf.right_indent = Cm(0)
        pf.space_before = Pt(5)
        pf.space_after = Pt(1)
        pf.line_spacing = 1.0
        pf.keep_with_next = True
        run = ip.add_run()
        run.add_picture(str(path), width=Cm(width))
        doc.add_paragraph(caption, style="图表题")
        doc.add_paragraph(source, style="图注")

    def add_table(idx):
        caption, head, rows, note = tables[idx]
        widths = table_widths[idx]
        assert abs(sum(widths) - 15.4) < 0.011, (idx, sum(widths))
        doc.add_paragraph(caption, style="图表题")
        table = doc.add_table(rows=1 + len(rows), cols=len(head))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        table.allow_autofit = False
        set_table_three_line(table)
        # Header row repeated if a long table ever crosses a page boundary.
        trPr = table.rows[0]._tr.get_or_add_trPr()
        tblHeader = OxmlElement("w:tblHeader")
        trPr.append(tblHeader)
        for i in range(1 + len(rows)):
            trPr_i = table.rows[i]._tr.get_or_add_trPr()
            trPr_i.append(OxmlElement("w:cantSplit"))
        fsize = 9.2 if len(head) <= 5 else 8.4
        for r_i, vals in enumerate([head] + rows):
            for c_i, val in enumerate(vals):
                cell = table.cell(r_i, c_i)
                cell.width = Cm(widths[c_i])
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                set_cell_margins(cell)
                par = cell.paragraphs[0]
                par.paragraph_format.first_line_indent = Cm(0)
                par.paragraph_format.left_indent = Cm(0)
                par.paragraph_format.right_indent = Cm(0)
                par.paragraph_format.space_before = Pt(0)
                par.paragraph_format.space_after = Pt(0)
                par.paragraph_format.line_spacing = 1.0
                par.alignment = WD_ALIGN_PARAGRAPH.CENTER
                par.paragraph_format.keep_with_next = True
                run = par.add_run(str(val))
                set_run_fonts(run)
                run.font.size = Pt(fsize)
                run.bold = (r_i == 0)
        for j, w in enumerate(widths):
            table.columns[j].width = Cm(w)
        doc.add_paragraph(note, style="表注")

    # ----- main text with figures/tables placed at their planned anchors -----
    for i, (kind, text) in enumerate(MAIN):
        if kind == "h1":
            if text == "四、实证结果与分析":
                add_table(2)
            doc.add_paragraph(text, style="一级标题")
        elif kind == "h2":
            doc.add_paragraph(text, style="二级标题")
        elif kind == "p":
            # Figures that precede a paragraph.
            if text.startswith("时间维度上"):
                add_figure(3, width=14.2)
            par = doc.add_paragraph(style="Normal")
            add_rich(par, text)
            # Tables and figures that follow a paragraph.
            if text.startswith("八个因子按题目要求"):
                add_table(1)
            if text.startswith("策略将这种时变信息含量"):
                add_figure(0, width=14.3)
                add_figure(1, width=13.7)
            if text.startswith("表3报告回测表现"):
                add_table(3)
            if text.startswith("国电南瑞在样本期内"):
                add_figure(2, width=14.2)
            if text.startswith("以252个交易日"):
                add_figure(4, width=14.3)
            if text.startswith("回测结果见表4"):
                add_table(4)
            if text.startswith("在违约Logit部分"):
                add_figure(5, width=14.3)
            if text.startswith("把第3题的预测概率固定"):
                add_figure(6, width=13.3)
            if text.startswith("阈值决策揭示"):
                add_table(5)
            if text.startswith("时间外检验给出了"):
                add_table(6)
                add_figure(7, width=13.8)
            if text.startswith("复杂度并没有换来稳健性"):
                add_table(7)
        else:
            raise ValueError(kind)

    # ----- references -----
    ref_head = doc.add_paragraph("参考文献", style="一级标题")
    ref_head.paragraph_format.page_break_before = True
    for i, ref in enumerate(REFERENCES, start=1):
        rp = doc.add_paragraph(style="Normal")
        rp.paragraph_format.first_line_indent = Cm(0)
        rp.paragraph_format.left_indent = Cm(0.65)
        rp.paragraph_format.first_line_indent = Cm(-0.65)
        rp.paragraph_format.space_before = Pt(0)
        rp.paragraph_format.space_after = Pt(2.5)
        rp.paragraph_format.line_spacing = 1.0
        rp.alignment = WD_ALIGN_PARAGRAPH.LEFT
        rp.paragraph_format.keep_together = True
        rr = rp.add_run(f"[{i}] {ref}")
        set_run_fonts(rr)
        rr.font.size = Pt(9.3)

    # ----- appendix: the complete, tested, single-file R implementation -----
    code_text = (ROOT / "all_tasks.R").read_text(encoding="utf-8")
    code_lines = code_text.splitlines()
    app_head = doc.add_paragraph("附录  四题完整R代码", style="一级标题")
    app_head.paragraph_format.page_break_before = True
    intro = doc.add_paragraph(style="Normal")
    add_rich(intro, "以下为与配套文件all_tasks.R逐行一致的全部实现代码：四个任务在同一文件中顺序运行，公共流程、数据清洗、因子构造、回测、统计检验和绘图均不省略。运行命令为Rscript --vanilla all_tasks.R。")
    for line in code_lines:
        cp = doc.add_paragraph(style="代码")
        rr = cp.add_run(line)
        set_run_fonts(rr, CODE_EN, CODE_CJK)
        rr.font.size = Pt(6.9)
    # Round-trip check: the appendix paragraphs must reproduce all_tasks.R.
    appendix_text = "\n".join(p.text for p in doc.paragraphs if p.style.name == "代码")
    if appendix_text.strip() != code_text.strip():
        raise AssertionError("Appendix code does not match all_tasks.R")

    doc.save(OUT_DOCX)
    cjk_count = len(re.findall(r"[\u4e00-\u9fff]", "".join(t for _, t in MAIN) + ABSTRACT))
    token_count = cjk_count + len(re.findall(r"[A-Za-z0-9]+", "".join(t for _, t in MAIN) + ABSTRACT))
    print(f"Saved: {OUT_DOCX}")
    print(f"Main text: CJK characters={cjk_count}, CJK+alnum-token estimate={token_count}")
    print(f"Appendix R lines={len(code_lines)}; references={len(REFERENCES)}; figures=8; tables=7")


# Final trimming leaves headroom for headings, captions and table text in the
# word-processor count, while retaining every empirical result.
for _i, _txt in {
    6: "第2至第4题聚焦国电南瑞。第2题基于2023-12-01至2026-12-01的725个日简单收益，发现均值显著为正的证据不足，收益率右偏、尖峰、厚尾，正态分布会低估右尾极端上涨；线性自相关不显著，但21日滚动年化波动率在6.39%至38.59%间变化。第3题用252日滚动负收益拟合零混合Weibull分布预测95%VaR，243个目标日命中18次（7.41%），Kupiec检验不拒绝总体覆盖，但违约高度集中；Logit筛查显示前一日对数成交量区分力最强，标准化系数1.126、样本内AUC0.802。第4题表明高AUC不等于概率可信：0.50阈值只预警3日且仅命中1次，Top10%和Top20%名单分别捕获38.9%和55.6%的违约；Brier仅较常数基准改善9.93%，初窗60日时间外AUC降至0.759，复杂模型、岭回归与相对量差均无稳定优势。",
    38: "阈值评价比较六种规则：固定0.50、约登指数最大、F1最大、Top10%/Top20%固定产能，以及漏报代价为误报10倍时的贝叶斯阈值0.0909。同时按预测概率十等分比较平均预测与实际违约率，以Brier分数衡量概率质量。时间外验证从最初60日起逐日扩张：预测第61个目标日只用前60日估计标准化参数与Logit系数，以后每日加入已实现标签后重估，共183个严格时序预测；再以初窗40、50、60、80、100日重复，并比较加振幅、量价四因子、六因子、二次项及岭Logistic等扩展。",
    60: "概率校准比排名更弱。最高十分位25个交易日的平均预测概率28.49%，实际违约率28.00%（7/25）；第8、9组各24日只有4次和3次违约，风险最低五组合计仅1次违约。Brier分数0.0618，较常数基准0.0686仅改善9.93%，属温和提升，且受少数事件主导。因此不能把0.285理解为精确的28.5%违约概率，也不能直接把0.5当监管阈值。",
}.items():
    assert MAIN[_i][0] == "p", _i
    MAIN[_i] = ("p", _txt)


if __name__ == "__main__":
    main()
