"""Build the task-2 Word report from the completed R outputs.

All numbers come from task2/outputs. Python is used only for layout/typesetting;
the statistical computation and figures are produced by task2/run_task2.R.
"""
from __future__ import annotations

from pathlib import Path
import math

import pandas as pd
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from docx_helpers import (
    ALT, BRICK, CREAM, FONT, GOLD, GRID, MUTED, NAVY, NAVY2, NEG, POS, TEAL,
    TEAL_LIGHT, TEAL_PALE, TEXT, WHITE, add_bullet, add_callout, add_figure,
    add_lead, add_p, add_small_note, add_spacer, add_table, add_table_caption,
    heading, page_break, set_cant_split, set_cell_border, set_cell_margins,
    set_col_widths, set_paragraph_bottom_border, set_run_font, set_table_fixed,
    setup_document, shade_cell,
)


TASK_DIR = Path(__file__).resolve().parents[1]
OUT = TASK_DIR / "outputs"
FIG = TASK_DIR / "figures"
OUT_DOCX = TASK_DIR / "第2题_国电南瑞日收益率统计分析报告.docx"
MINUS = "−"

desc = pd.read_csv(OUT / "descriptive_statistics.csv", encoding="utf-8-sig")
D = {str(r.metric): r.value for r in desc.itertuples(index=False)}
norm = pd.read_csv(OUT / "normality_tests.csv", encoding="utf-8-sig")
fits = pd.read_csv(OUT / "distribution_fit.csv", encoding="utf-8-sig")
quant = pd.read_csv(OUT / "quantile_comparison.csv", encoding="utf-8-sig")
tail = pd.read_csv(OUT / "tail_exceedances.csv", encoding="utf-8-sig")
ac = pd.read_csv(OUT / "autocorrelation_tests.csv", encoding="utf-8-sig")
rob = pd.read_csv(OUT / "robustness_comparison.csv", encoding="utf-8-sig")
extreme = pd.read_csv(OUT / "extreme_days.csv", encoding="utf-8-sig")
daily = pd.read_csv(OUT / "price_returns_daily.csv", encoding="utf-8-sig")
rv = daily["ret_simple"]


def f(key: str) -> float:
    return float(D[key])


def pct(x: float, digits: int = 2, signed: bool = False) -> str:
    v = float(x) * 100.0
    if not math.isfinite(v):
        return "—"
    sign = "+" if v > 0 and signed else (MINUS if v < 0 else "")
    return f"{sign}{abs(v):.{digits}f}%"


def num(x: float, digits: int = 3, signed: bool = False) -> str:
    v = float(x)
    if not math.isfinite(v):
        return "—"
    sign = "+" if v > 0 and signed else (MINUS if v < 0 else "")
    return f"{sign}{abs(v):.{digits}f}"


def pp(x: float, digits: int = 2, signed: bool = True) -> str:
    v = float(x) * 100.0
    sign = "+" if v > 0 and signed else (MINUS if v < 0 else "")
    return f"{sign}{abs(v):.{digits}f} 个百分点"


_SUP = str.maketrans("0123456789-+", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺")


def fmt_p(p: float, digits: int = 2) -> str:
    p = float(p)
    if p >= 1e-4:
        return f"{p:.{digits + 1}f}"
    s = f"{p:.{digits}e}"
    mant, exp = s.split("e")
    return f"{mant}×10{str(int(exp)).translate(_SUP)}"


def fmt_q(x: float) -> str:
    return pct(x, 3, signed=True)


def setup_cover(doc) -> None:
    band = doc.add_table(rows=1, cols=1)
    band.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_fixed(band)
    bc = band.cell(0, 0)
    bc.width = Cm(16.8)
    shade_cell(bc, NAVY)
    set_cell_margins(bc, top=105, bottom=105, left=150, right=150)
    p = bc.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run("R 语言期末大作业　·　第 2 题　　/　　FINANCIAL TIME-SERIES ANALYSIS")
    set_run_font(r, size=8.8, bold=True, color=TEAL_LIGHT)
    band.rows[0].height = Cm(0.95)
    band.rows[0].height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
    add_spacer(doc, 8)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    r = p.add_run("国电南瑞（600406）")
    set_run_font(r, size=29, bold=True, color=NAVY)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.05
    r = p.add_run("日收益率统计分析")
    set_run_font(r, size=29, bold=True, color=NAVY)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.16
    r = p.add_run("收益时序　·　分布形态　·　正态性检验　·　右尾与波动特征")
    set_run_font(r, size=12.0, bold=True, color=TEAL)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run("不把收益率当作钟形随机数：先看它如何涨跌，再判断能否使用正态假设。")
    set_run_font(r, size=9.5, italic=True, color=MUTED)

    deco = doc.add_paragraph()
    deco.paragraph_format.space_before = Pt(2)
    deco.paragraph_format.space_after = Pt(10)
    deco.paragraph_format.line_spacing = 1
    set_paragraph_bottom_border(deco, color=GOLD, size=18, space=2)

    cards = [
        ("区间累计价格收益", pct(f("total_return"), 2, True), "2023-12-01 → 2026-12-01　·　年化几何 " + pct(f("annualized_geometric")), BRICK, "FFF5EF"),
        ("日收益率均值", pct(f("mean_daily"), 4, True), "日标准差 " + pct(f("sd_daily"), 4) + "　·　中位数 " + pct(f("median_daily"), 4, True), TEAL, TEAL_PALE),
        ("年化波动率", pct(f("annualized_vol"), 2), "样本最大回撤 " + pct(f("max_drawdown"), 2, True) + "　·　252 日年化", NAVY2, "F1F4F8"),
        ("样本偏度 / 超额峰度", num(f("skew_sample"), 3) + " / " + num(f("excess_kurt_sample"), 3), "右偏　·　尖峰　·　右尾更厚　·　拒绝正态", BRICK, "FFF5EF"),
    ]
    t = doc.add_table(rows=2, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_fixed(t)
    for idx, (lab, val, sub, vcolor, bg) in enumerate(cards):
        cell = t.cell(idx // 2, idx % 2)
        shade_cell(cell, bg)
        set_cell_margins(cell, top=105, bottom=100, left=145, right=105)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.line_spacing = 1.05
        r = p.add_run(lab)
        set_run_font(r, size=8.3, bold=True, color=MUTED)
        p = cell.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(val)
        set_run_font(r, size=22 if idx != 3 else 19.2, bold=True, color=vcolor)
        p = cell.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.05
        r = p.add_run(sub)
        set_run_font(r, size=7.8, color=MUTED)
        set_cell_border(cell, top={"val": "single", "sz": 6, "color": vcolor, "space": 0})
    for row in t.rows:
        row.height = Cm(2.49)
        row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
    set_col_widths(t, [8.4, 8.4])

    add_spacer(doc, 8)
    meta = [
        ("研究标的", "国电南瑞（600406.SH）", "数据频率", "日度"),
        ("价格窗口", "2023-12-01 至 2026-12-01", "样本规模", "726 个收盘价；725 个日收益"),
        ("价格口径", "连续复权总收益价 close_tr", "实现工具", "R 4.6.1（data.table、ggplot2）"),
        ("报告完成", "2026-12-24", "用途声明", "课程研究 · 不构成投资建议"),
    ]
    mt = doc.add_table(rows=len(meta), cols=4)
    mt.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_fixed(mt)
    for i, (l1, v1, l2, v2) in enumerate(meta):
        for j, (txt, is_label) in enumerate([(l1, True), (v1, False), (l2, True), (v2, False)]):
            c = mt.cell(i, j)
            set_cell_margins(c, top=62, bottom=62, left=70, right=70)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(txt)
            set_run_font(r, size=8.2 if is_label else 8.9, bold=is_label, color=MUTED if is_label else NAVY2)
            shade_cell(c, TEAL_PALE if j in (0, 2) else WHITE)
            set_cell_border(c, bottom={"val": "single", "sz": 4, "color": GRID})
    set_col_widths(mt, [2.0, 5.4, 2.2, 7.2])
    add_spacer(doc, 7)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run("核心判断　")
    set_run_font(r, size=8.5, bold=True, color=GOLD)
    r = p.add_run("平均收益为正，但分布不是正态：盈利日略少于一半，均值更多由右尾大涨抬高，波动与回撤不可忽视。")
    set_run_font(r, size=9.1, bold=True, color=NAVY2)


def build_executive_summary(doc) -> None:
    heading(doc, "执行摘要", 1)
    add_lead(
        doc,
        "第 2 题以国电南瑞（600406）为研究标的，主口径为连续复权总收益价 close_tr。本报告使用课程提供的日线数据，取 2023-12-01 至 2026-12-01 共 726 个交易日收盘价，计算 725 个日简单收益率，回答三年价格如何演进、收益分布是否接近正态、厚尾与波动变化对风险建模意味着什么。",
    )
    heading(doc, "四条核心发现", 2)
    add_p(
        doc,
        f"**① 累计上涨，但路径并不平稳。** 复权价从 {num(f('start_price'), 3)} 元升至 {num(f('end_price'), 3)} 元，区间累计 **{pct(f('total_return'), 2, True)}**，折合年化几何收益 {pct(f('annualized_geometric'))}。同期日收益均值 **{pct(f('mean_daily'), 4, True)}**、标准差 {pct(f('sd_daily'), 4)}、年化波动 **{pct(f('annualized_vol'))}**；样本最大回撤 **{pct(f('max_drawdown'), 2, True)}**，从 {D['max_drawdown_peak_date']} 到 {D['max_drawdown_trough_date']}，说明价格曾从阶段高点大幅回落。",
    )
    add_p(
        doc,
        f"**② 均值显著为正的证据不足，且“涨的天数”不到一半。** 日均收益的 95% 置信区间为 [{pct(f('mean_ci_low'), 4)}, {pct(f('mean_ci_high'), 4)}]，跨过 0；正收益日 343 天、负收益日 370 天、零收益 12 天，上涨日占比 {pct(f('positive_rate'))}。中位数 {pct(f('median_daily'), 4, True)} 低于均值，正偏的右尾把少数大涨日放大到足以抬高算术平均，因此不能把 {pct(f('annualized_mean_arith'), 2)} 的算术年化均值当作可稳定重复的预期收益。",
    )
    add_p(
        doc,
        f"**③ 收益率显著偏离正态：尖峰、右厚尾、正偏。** 样本偏度 **{num(f('skew_sample'), 3)}**，超额峰度 **{num(f('excess_kurt_sample'), 3)}**；Jarque-Bera（p={fmt_p(f('jb_p'))}）与 Shapiro-Wilk（p={fmt_p(f('shapiro_p'))}）均在 1% 水平拒绝正态。超出均值 ±2 个标准差的交易日有 {int(tail.loc[1,'n_beyond'])} 天（{pct(tail.loc[1,'share_beyond'])}），正态预期 {pct(tail.loc[1,'normal_two_sided_prob'])}；其中右尾 {int(tail.loc[1,'n_above'])} 天、左尾 {int(tail.loc[1,'n_below'])} 天。右尾 99% 分位 +4.95%，远高于假想正态的 +3.61%。",
    )
    add_p(
        doc,
        f"**④ 线性自相关弱，但波动有时间变化。** 日收益的 Ljung-Box 在 5、10、20 阶均不显著（p={num(ac.loc[0,'p_value'],3)}、{num(ac.loc[1,'p_value'],3)}、{num(ac.loc[2,'p_value'],3)}）；中心化平方收益的 p 值分别为 {num(ac.loc[3,'p_value'],3)}、{num(ac.loc[4,'p_value'],3)}、{num(ac.loc[5,'p_value'],3)}，5% 水平也未拒绝，不能据此宣称已证明 ARCH。但 21 日滚动年化波动率介于约 6.39% 与 38.59% 之间，全样本 24.40%，说明风险并非沿时间恒定，仍需进一步比较 GARCH 或其他条件波动模型。",
    )
    add_callout(
        doc,
        "一句话结论",
        [
            "**均值近零、波动不小、右尾更厚。** 正态分布会低估极端上涨的厚度并忽略正偏与尖峰；只看年均值，又会把少数大涨误读为稳定回报。VaR、区间估计与仓位管理宜采用厚尾/右偏模型，并辅以滚动波动率与回撤压力测试。"
        ],
    )
    page_break(doc)


def build_section1(doc) -> None:
    heading(doc, "01　标的逻辑、样本与口径", 1)
    add_lead(
        doc,
        "第 2 题不是预测短期涨跌，而是先认识收益率的统计规律。国电南瑞由用户在多只候选股票中选定作为后续三题的共同标的；先说明选择的中长期逻辑，再给出之后全部计算使用的样本与口径。",
    )
    heading(doc, "1.1　为什么选国电南瑞：定性判断，而非历史收益外推", 2)
    add_p(
        doc,
        "国电南瑞处于电网自动化、继电保护、调度控制与电力数字化设备领域，主要服务电网建设与运行。我们认为其未来三年较大的研究价值，来自**新型电力系统建设对“看得见、控得住、调得动”的二次设备和软件服务的需求上升**；这是对行业方向的公司层面判断，不是依据本报告 725 个收益率观测推出来的盈利预测。",
    )
    add_bullet(
        doc,
        "**需求端：** 风电光伏高比例并网使源、网、荷、储协调与实时调度更重要，主网补强、配网数字化与新能源场站控制均需要自动化设备和系统集成能力。电网投资结构向数字化、智能化倾斜，有利于头部设备商的中长期订单空间。",
    )
    add_bullet(
        doc,
        "**公司能力：** 长期深耕电网侧，在继电保护、调度自动化、变电自动化等环节积累了产品谱系、现场经验、客户认证和技术服务网络；电网客户对稳定性与安全性的要求形成较高替换成本。我们选择它，看重的是持续的研发与交付壁垒，而不是把它当成低风险存款。",
    )
    add_bullet(
        doc,
        "**三年观察线索：** 重点看新型电力系统投资落地、电网数字化订单与回款质量、产品是否有较强定价权，以及海外业务能否形成增量。由于缺少经本报告核验的财务预测与分部数据，我们不给出目标价或三年涨幅——本报告的任务是描述其历史价格风险，而非给出投资评级。",
    )
    add_bullet(
        doc,
        "**主要反证与风险：** 电网资本开支节奏低于预期、招标降价或竞争加剧、客户集中和应收账款回收偏慢、研发方向判断失误、市场估值回落，都会削弱上述中长期逻辑。行业景气与公司竞争力不是同一概念，选择股票也不等于保证三年后获利。",
    )
    heading(doc, "1.2　数据、价格口径与日收益率的构造", 2)
    add_p(
        doc,
        "基础数据来自课程提供的 Baostock 沪深 300 日线、股本及资金流面板。本次从原面板筛选股票代码 600406，并限定价格日期在 **2023-12-01 至 2026-12-01**；不把窗口外的 12 月之后行情纳入本次任务。该窗口内 726 个交易日的 close_tr 均有效、无缺失，tradestatus 全部为 1。",
    )
    add_table(
        doc,
        ["项目", "设定", "说明"],
        [
            ["研究标的", "国电南瑞（600406.SH）", "原面板 stock_code=600406"],
            ["价格样本", "2023-12-01 至 2026-12-01", "共 726 个交易日，按日期升序"],
            ["主价格序列", "close_tr 连续复权总收益价", "避免分红送转造成的人为跳空"],
            ["日简单收益", "r_t = close_tr,t / close_tr,t−1 − 1", "首个价格无前值；725 个有效收益"],
            ["收益样本", "2023-12-04 至 2026-12-01", "周内完整交易，首日收益为构造性缺失"],
            ["稳健性对照", "对数收益；原始 close 简单收益", "仅作口径敏感性检查"],
            ["数据来源", "课程提供 CSV；本报告样本为 600406", "原始数据提供方为 Baostock"],
        ],
        [2.65, 6.45, 7.55],
        caption="表 1",
        title="第 2 题的数据样本与收益率口径",
        align=["left", "left", "left"],
        font_size=8.15,
        header_size=8.0,
        bold_rows={2},
        cell_colors={(2, 1): TEAL, (3, 1): TEAL},
        source="注：价格窗口含首尾 726 个交易日；收益率从第二个交易日开始。全程未对缺失值插补，因为收益率只由相邻有效收盘价决定。",
    )
    add_p(
        doc,
        "设 P_t = close_tr_t，则 **r_t = P_t / P_{t−1} − 1**。收益率的均值和方差都建立在这 725 个简单收益之上，而不是 726 个价格点。连续的复权价保留分红、送转再投资的影响，口径与第 1 题日终估值一致；原始 close 只用于稳健性比较，后文显示三种口径的偏度、峰度与波动结论几乎不变。",
    )
    add_p(
        doc,
        "本报告属于时间序列的描述统计与统计诊断：不估计未来三年目标价，不对均值做交易策略回测，也不把过去 20.28% 的价格涨幅线性外推。后文所有样本外含义都限于“该历史窗口呈现的风险特征”；是否在未来三年兑现，要回到公司基本面和产业趋势判断。",
    )


def build_section2(doc) -> None:
    page_break(doc)
    heading(doc, "02　价格路径与日收益率时序", 1)
    add_lead(
        doc,
        "先看完整价格轨迹，把收益放回时间中；再用逐日简单收益定位波动、极值与平均收益的来源。累计涨幅只是一条终点信息，不能替代路径上的波动与回撤。",
    )
    heading(doc, "2.1　复权价格走势：三年上涨，但中途出现深度回撤", 2)
    add_figure(
        doc,
        FIG / "fig1_close_price.png",
        16.25,
        "图 1",
        "国电南瑞复权收盘价走势（2023-12-01 至 2026-12-01）",
        "数据来源：task2/outputs/price_returns_daily.csv；close_tr 为连续复权总收益价，不是未来最新价，也不是交易价预测。",
    )
    add_p(
        doc,
        f"价格起点 {num(f('start_price'), 3)} 元，终点 {num(f('end_price'), 3)} 元，累计 **{pct(f('total_return'), 2, True)}**；复权财富从 1.00 变为 {num(1+f('total_return'), 4)}。但上涨并非单边：样本最低复权价为 2024-01-23 的 18.9659 元，最高复权价为 2026-03-09 的 30.6823 元。随后价格从高点回落，到 2026-07-09 形成最大回撤谷底，峰谷跌幅 **{pct(f('max_drawdown'), 2)}**；截至 2026-12-01 仍较历史最高净值低 20.48%。",
    )
    add_p(
        doc,
        "这说明长期研究价值与短期持有体验是两个维度：即便期末总收益为正，高位买入、低谷卖出的投资者也可能承受约三成的阶段性损失。后续的波动率、VaR 和仓位管理不能只看期末累计收益。",
    )
    heading(doc, "2.2　日收益率轨迹：均值很小，极端日不小", 2)
    add_figure(
        doc,
        FIG / "fig2_daily_returns.png",
        16.25,
        "图 2",
        "日简单收益率时序与均值 ±2 倍标准差区间",
        "数据来源：task2/outputs/price_returns_daily.csv；红点为超出均值 ±2 倍样本标准差的日子，共 37 天；红线为画图阈值，不是交易信号。",
    )
    add_p(
        doc,
        f"日收益均值仅 **{pct(f('mean_daily'), 4, True)}**，而标准差 {pct(f('sd_daily'), 4)}，后者是前者的约 41 倍；按 252 个交易日机械年化，算术均值折年 {pct(f('annualized_mean_arith'))}，年化波动 {pct(f('annualized_vol'))}。最大的单日涨幅出现在 2026-01-19，为 **+7.377%**；最大的单日跌幅出现在 2024-04-26，为 **−4.289%**。上涨极值幅度近乎下跌极值的两倍，是后文识别正偏和右尾的直接线索。",
    )
    heading(doc, "2.3　描述性统计：位置、离散与形状", 2)
    rows = [
        ["样本收益数 N", "725", "726 个价格；首日无前值"],
        ["算术均值", pct(f("mean_daily"), 4, True), "日均收益；不是可保证的年回报"],
        ["中位数", pct(f("median_daily"), 4, True), "半数交易日收益低于该值"],
        ["样本标准差", pct(f("sd_daily"), 4), "以 n−1 为分母；日波动"],
        ["样本方差", f"{f('variance_daily'):.8f}", "小数收益的平方；等价于 1.5371% 的平方"],
        ["最小值 / 最大值", "−4.2891% / +7.3770%", "2024-04-26 / 2026-01-19"],
        ["偏度（样本校正）", num(f("skew_sample"), 3, True), "正偏；右尾更长"],
        ["超额峰度（样本校正）", num(f("excess_kurt_sample"), 3, True), "相对正态峰度的超出部分"],
        ["均值 95% 置信区间", f"[{pct(f('mean_ci_low'), 4)}, {pct(f('mean_ci_high'), 4)}]", "普通 t 推断；包含 0"],
        ["上涨 / 下跌 / 持平", "343 / 370 / 12 天", "上涨日占比 47.31%，低于一半"],
        ["区间累计收益", pct(f("total_return"), 4, True), "终点复权价 / 起点复权价 − 1"],
        ["年化算术收益 / 年化几何收益", f"{pct(f('annualized_mean_arith'), 3)} / {pct(f('annualized_geometric'), 3)}", "前者 = 日均为均值×252；后者按复利"],
        ["年化波动率", pct(f("annualized_vol"), 3), "日标准差 × √252"],
        ["样本最大回撤", pct(f("max_drawdown"), 3, True), "2026-03-09 至 2026-07-09"],
    ]
    add_table(
        doc,
        ["统计量", "数值", "口径与解读"],
        rows,
        [5.05, 5.15, 6.45],
        caption="表 2",
        title="国电南瑞日简单收益率描述性统计（N=725）",
        align=["left", "center", "left"],
        font_size=8.05,
        header_size=8.0,
        cell_colors={(5, 1): BRICK, (7, 1): BRICK, (9, 1): NAVY2, (11, 1): POS},
        source="注：均值为小数收益的算术平均；方差与方差单位均基于小数收益。偏度、超额峰度用 n 校正的样本公式；JB 检验用总体矩版本，量级仅有末位差异。原始数据见 task2/outputs/descriptive_statistics.csv。",
    )
    add_p(
        doc,
        f"表 2 最值得注意的不是均值大小，而是 **均值 {pct(f('mean_daily'),4)} 小于中位数 {pct(f('median_daily'),4)}**，同时最小值的绝对值小于最大值：数据并非围绕均值对称。上涨日不到一半，却仍有正的算术平均，说明少数大涨日对均值贡献更大——这是右偏分布的典型表现，也提示我们进入分布形态检验。",
    )


def build_section3(doc) -> None:
    heading(doc, "03　分布形态：尖峰、右偏与右厚尾", 1)
    add_lead(
        doc,
        "描述统计指向非对称，下一步不能只凭“看起来不像钟形”下结论。我们用直方图、核密度、正态与 Student-t 拟合、正式检验、Q–Q 图与尾部分位交叉验证：正态假设在哪里失效，失效的方向是什么。",
    )
    heading(doc, "3.1　直方图、核密度与替代分布", 2)
    add_figure(
        doc,
        FIG / "fig3_hist_density.png",
        16.0,
        "图 3",
        "日收益率直方图、核密度、正态密度与 Student-t 拟合",
        "数据来源：task2/run_task2.R；直方图以 Freedman–Diaconis 规则分箱并按密度刻度绘制；核密度带宽用 Sheather–Jones；t 分布仅作厚尾替代诊断。",
    )
    add_p(
        doc,
        f"直方图与核密度在均值附近明显高于正态曲线，说明中间交易日更集中——即**尖峰**。峰值左侧（亏损侧）核密度在约 −0.8% 到 0% 略高于正态，右尾在 +4% 以上却有连续观测而正态曲线几乎贴地：这**不是左右对称的厚尾**，而是中心尖峰、右尾明显更长、正偏度 {num(f('skew_sample'),3)}、超额峰度 {num(f('excess_kurt_sample'),3)}。",
    )
    nrow, trow = fits.iloc[0], fits.iloc[1]
    add_table(
        doc,
        ["模型", "对数似然", "参数个数", "AIC", "自由度 df", "位置参数", "尺度参数"],
        [
            ["正态（样本均值、标准差）", num(nrow.logLik, 2), "2", num(nrow.AIC, 2), "—", num(nrow.location, 6), num(nrow.scale, 6)],
            ["Student-t（极大似然）", num(trow.logLik, 2), "3", num(trow.AIC, 2), num(trow.df, 3), num(trow.location, 6), num(trow.scale, 6)],
        ],
        [3.25, 1.75, 1.45, 1.85, 1.75, 2.25, 2.25],
        caption="表 3",
        title="替代分布拟合：Student-t 的诊断比较（样本内）",
        align=["left", "right", "center", "right", "center", "right", "right"],
        font_size=8.05,
        header_size=7.7,
        bold_rows={1},
        cell_colors={(1, 3): TEAL},
        source="注：t 分布为单变量位置–尺度 Student-t，自由度为估计参数；正态使用样本均值、标准差（矩估计）的对数似然作描述性对照。AIC 更小表示样本内拟合—复杂度权衡更优。",
    )
    add_p(
        doc,
        f"以极大似然比较，Student-t 估计的自由度 **{num(trow.df,3)}**，AIC 从正态的 {num(nrow.AIC,2)} 降至 {num(trow.AIC,2)}，样本内改进约 {num(nrow.AIC-trow.AIC,2)}。这支持“尾部比正态更厚”的判断，与 QQ 图上右端的弯曲方向一致；但 t 是对称厚尾模型，不能完全刻画右偏，故只是风险建模的起点，不是“真实数据生成分布”的证明。",
    )
    heading(doc, "3.2　正式正态性检验：两种检验均在 1% 水平拒绝", 2)
    add_table(
        doc,
        ["检验", "原假设", "统计量", "自由度", "p 值", "5% 水平结论"],
        [
            ["Jarque-Bera", "偏度=0 且超额峰度=0", num(norm.loc[0, "statistic"], 3), "2", fmt_p(norm.loc[0, "p_value"]), "拒绝正态"],
            ["Shapiro-Wilk", "样本来自正态分布", num(norm.loc[1, "statistic"], 4), "—", fmt_p(norm.loc[1, "p_value"]), "拒绝正态"],
        ],
        [2.55, 4.75, 2.05, 1.35, 2.45, 2.45],
        caption="表 4",
        title="日收益率正态性的两种检验",
        align=["left", "left", "right", "center", "right", "center"],
        font_size=8.2,
        header_size=7.9,
        bold_rows={0, 1},
        cell_colors={(0, 5): BRICK, (1, 5): BRICK},
        source="注：JB 统计量在原假设下渐近 χ²(2)；Shapiro-Wilk 对中小样本分布形状敏感。两个检验的原假设均为“正态”，小 p 值拒绝原假设；并不由此推出具体是哪个参数造成偏离。",
    )
    add_p(
        doc,
        f"JB 统计量 {num(f('jb_stat'),2)}、p 值仅 **{fmt_p(f('jb_p'))}**；Shapiro-Wilk 的 W={num(f('shapiro_stat'),4)}、p={fmt_p(f('shapiro_p'))}。两者一致拒绝正态。JB 直接汇总偏度与峰度的联合偏离，Shapiro-Wilk 比较经验分位与正态参照，因此分别对应后文的“偏/峰”与 Q–Q 图形。由于样本 N=725，检验功效较高，极小的偏离也可能显著；但这里偏度 {num(f('skew_sample'),2)}、超额峰度 {num(f('excess_kurt_sample'),2)} 并非可忽略的数值尾差，直方图与尾部比例也给出同方向证据，故不能把拒绝归因于“样本大”。",
    )
    heading(doc, "3.3　Q–Q 图、右偏与右厚尾的边界", 2)
    add_figure(
        doc,
        FIG / "fig4_qq_normal.png",
        11.5,
        "图 4",
        "日收益率的分位–分位图：右端大幅向上偏离正态参考线",
        "数据来源：task2/run_task2.R；横轴为按 (i−0.5)/N 计算的标准正态理论分位数，纵轴为排序后的日收益率（%），红色虚线由样本均值、标准差决定。",
    )
    add_p(
        doc,
        "Q–Q 图中，若收益率服从同一均值、方差的正态分布，散点应落在红色虚线上。左端（极端亏损）散点略高于参考线；中间段先低于参考线后逐渐接近；**从约 1.5 个标准差向右，散点明显加速上扬并远超参考线**。右尾最极端的观测约 +7.38%，对应参考线仅约 +4.7%，视觉与分位表都说明右尾比正态更厚。左尾不是“更厚亏损”，而是极端左端反而没有正态外推得那么深——这也解释了正偏的三阶矩。",
    )
    qrows = []
    qprobs = [0.01, 0.05, 0.25, 0.50, 0.75, 0.95, 0.99, 0.999]
    for p in qprobs:
        rr = quant.loc[(quant["prob"] - p).abs() < 1e-12].iloc[0]
        if p == 0.999:
            lab = "99.9%"
        else:
            lab = f"{p*100:g}%"
        qrows.append([lab, fmt_q(rr.empirical), fmt_q(rr.normal_expected), pp(rr.gap_emp_minus_normal, 3)])
    add_table(
        doc,
        ["分位水平", "经验分位", "假想正态分位", "经验 − 正态"],
        qrows,
        [3.1, 4.25, 4.65, 4.1],
        caption="表 5",
        title="经验分位与同均值、同标准差正态分布的比较",
        align=["center", "right", "right", "right"],
        font_size=8.15,
        header_size=8.0,
        cell_colors={(6, 1): POS, (6, 3): POS, (7, 1): POS, (7, 3): POS},
        source="注：经验分位用 R 的 type=7 分位数；假想正态为样本均值 + 样本标准差×Φ⁻¹(p)。分位差异用小数收益换算为百分点。正负号表示经验值高于/低于正态参照。",
    )
    add_p(
        doc,
        "表 5 将 Q–Q 的视觉差异量化：在 1% 左尾，经验值 −3.526% 与正态 −3.539% 很接近；在 5%、25% 等位置经验亏损反而更浅。但到了右尾，99% 经验值为 **+4.948%**，比正态参照 +3.613% 高约 **1.33 个百分点**；99.9% 经验值 +6.506% 比正态 +4.787% 高 1.72 个百分点。也就是说，正偏与峰度并非“两边一样更极端”：**本样本更突出的问题是右尾极端上涨比正态预期更常见。**",
    )
    trows = []
    for i, r in tail.iterrows():
        trows.append([
            f"±{int(r.k)}σ", f"{int(r.n_below)} 天", f"{int(r.n_above)} 天", f"{int(r.n_beyond)} 天",
            pct(r.share_beyond), pct(r.normal_two_sided_prob),
        ])
    add_table(
        doc,
        ["区间外", "低于下界", "高于上界", "合计", "实际占比", "正态预期占比"],
        trows,
        [2.15, 2.45, 2.45, 2.05, 3.55, 3.6],
        caption="表 6",
        title="均值 ±k 倍标准差之外的观测：尖峰与不对称尾部",
        align=["center", "right", "right", "right", "right", "right"],
        font_size=8.15,
        header_size=7.9,
        cell_colors={(0, 1): BRICK, (0, 2): POS, (2, 1): BRICK, (2, 2): POS, (2, 4): BRICK},
        source="注：下/上界分别为样本均值 ∓ k 倍样本标准差；正态预期为 2(1−Φ(k))，以样本均值、标准差作为正态参数。±1σ 外实际比例较低对应尖峰；±3σ 外 9 个全部在右尾。",
    )
    add_p(
        doc,
        f"表 6 中，±1σ 之外只有 {pct(tail.loc[0,'share_beyond'])} 的观测，少于正态的 {pct(tail.loc[0,'normal_two_sided_prob'])}，反映收益集中在均值附近（尖峰）；±2σ 之外有 {int(tail.loc[1,'n_beyond'])} 天，占 {pct(tail.loc[1,'share_beyond'])}，仅略高于正态的 {pct(tail.loc[1,'normal_two_sided_prob'])}，但方向已有 {int(tail.loc[1,'n_below'])} 个下跌、{int(tail.loc[1,'n_above'])} 个上涨；±3σ 之外 {int(tail.loc[2,'n_beyond'])} 天全部为上涨，占 {pct(tail.loc[2,'share_beyond'])}，约为正态 {pct(tail.loc[2,'normal_two_sided_prob'])} 的 4.6 倍。**峰度为正不等于左右两边一样危险；这里的“厚尾”主要由右尾制造。**",
    )
    add_callout(
        doc,
        "分布结论的使用边界",
        [
            f"① 不能把日收益当作独立同分布正态：尖峰、右偏与右厚尾已经同时得到描述统计、正式检验与图形支持。② 也不能把左尾说成“比正态更危险”：本样本极端亏损反而较正态外推更浅，但样本只有三年、仅有五个最大单日跌幅，不能据此认为国电南瑞不会出现极端下跌。③ Student-t(df≈{num(trow.df,2)}) 比正态更贴近峰值和右尾，却仍不能解释正偏，后续宜比较 skew-t、GARCH、EVT 或 bootstrap，而非只换一个对称厚尾分布就结束。",
        ],
    )


def build_section4(doc) -> None:
    heading(doc, "04　时间依赖、滚动波动与稳健性", 1)
    add_lead(
        doc,
        "边缘分布告诉我们“总体长什么样”，时间序列还关心“今天的信息能否预测明天”和“风险是否随时间变”。我们区分线性收益自相关、平方收益自相关与滚动实现波动率三个不同问题。",
    )
    heading(doc, "4.1　Ljung-Box 检验：弱线性相关，方差自相关证据有限", 2)
    arows = []
    for i, r in ac.iterrows():
        arows.append([
            str(r.series), str(int(r.lag)), num(r.statistic, 3), str(int(r.df)), num(r.p_value, 4),
            "不拒绝 H₀" if r.p_value >= 0.05 else "拒绝 H₀",
        ])
    t7 = add_table(
        doc,
        ["序列", "滞后阶数", "Q 统计量", "自由度", "p 值", "5% 水平结论"],
        arows,
        [4.35, 1.8, 2.55, 1.55, 2.05, 4.5],
        caption="表 7",
        title="日收益及其中心化平方的 Ljung-Box 自相关检验",
        align=["left", "center", "right", "center", "right", "center"],
        font_size=8.0,
        header_size=7.8,
        source="注：H₀ 为所检验序列前 1 至指定阶数自相关全部为 0；Q 统计量在原假设下渐近 χ²(滞后阶数)。平方收益的检验仅作 ARCH/波动聚集的初步诊断；不显著不等于无波动时变性，显著也不是 GARCH 建模充分的证明。",
    )
    for row in t7.rows[:-1]:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.keep_with_next = True
    add_p(
        doc,
        "前 3 行将**日简单收益本身**作为序列，5、10、20 阶 p 值分别为 "
        f"{num(ac.loc[0,'p_value'],3)}、{num(ac.loc[1,'p_value'],3)}、{num(ac.loc[2,'p_value'],3)}，均不拒绝“无自相关”。这意味着用昨天收益线性预测今天的平均收益没有明显统计证据；并不等于收益完全独立，也不能排除非线性或条件异方差。后 3 行对中心化收益的平方做同样检验，p 值 {num(ac.loc[3,'p_value'],3)}、{num(ac.loc[4,'p_value'],3)}、{num(ac.loc[5,'p_value'],3)}，在 5% 水平均未拒绝，只能表述为“本样本未提供足够强的 ARCH 线性证据”，不能直接宣布不存在波动聚集。",
    )
    heading(doc, "4.2　21 日滚动年化波动率：实现风险在时间上并不恒定", 2)
    add_figure(
        doc,
        FIG / "fig5_rolling_volatility.png",
        16.1,
        "图 5",
        "21 个交易日滚动年化波动率：低波动与高波动阶段交替",
        "数据来源：task2/outputs/rolling_volatility_21d.csv；每个时点计算过去 21 个交易日的样本标准差 ×√252；前 20 个收益日因窗口不足为空，不参与滚动图。",
    )
    add_p(
        doc,
        "图 5 展示的是实现风险，不是对未来波动的条件预测。滚动年化波动率在样本内从 2025-08-22 的约 **6.39%** 上升到 2026-03-20 的约 **38.59%**，高低相差约 6.0 倍；最新 2026-12-01 约为 19.67%，低于全样本 24.40%。图中可见几轮低波动后迅速放大的阶段，提示简单把全样本标准差当固定风险报价会忽视时点差异。不过 Ljung-Box 对平方收益未显著，说明这种视觉上的时变尚未在选定线性检验中达到 5% 显著性——更可能是样本有限或依赖关系非线性；本报告不把它夸大为已证实的 GARCH 过程。",
    )
    heading(doc, "4.3　三种收益口径的稳健性", 2)
    rrows = []
    for _, r in rob.iterrows():
        rrows.append([r["series"], pct(r["mean"], 4, True), pct(r["sd"], 4), num(r["skew"], 3, True), num(r["excess_kurt"], 3, True)])
    add_table(
        doc,
        ["收益序列", "均值", "标准差", "偏度", "超额峰度"],
        rrows,
        [5.9, 2.35, 2.25, 1.95, 2.15],
        caption="表 8",
        title="主口径、对数收益与原始收盘价的口径敏感性",
        align=["left", "right", "right", "right", "right"],
        font_size=8.0,
        header_size=7.7,
        bold_rows={0},
        source="注：对数收益 r=ln(P_t/P_{t−1})；原始 close 为未复权收盘价。三种序列观测数均为 725。偏度与超额峰度均为样本校正定义。",
    )
    add_p(
        doc,
        f"对数收益与主口径的偏度（{num(rob.loc[1,'skew'],3)} vs {num(rob.loc[0,'skew'],3)}）、超额峰度（{num(rob.loc[1,'excess_kurt'],3)} vs {num(rob.loc[0,'excess_kurt'],3)}）方向一致；原始收盘价简单收益的均值、标准差、偏度和峰度几乎逐位相同。说明正偏、尖峰和右尾并非由“是否取对数”“是否复权”某个口径单独制造，结论稳健。对数收益均值较小是复利/Jensen 关系及右尾大涨对数压缩的预期结果，并不与其他口径矛盾。",
    )
    add_callout(
        doc,
        "时间序列结论",
        [
            f"① 没有明显的一阶线性可预测性：历史收益方向难以靠简单自回归稳定预测。② 实现波动率高低相差数倍，全样本标准差只是平均风险，不是每个日子的风险。③ 平方收益的 Ljung-Box 未在 5% 水平拒绝，故对 ARCH 采取“证据尚弱”的保守表述；若进入下一题风险度量，可在同一窗口比较 GARCH(1,1)、t-GARCH、历史模拟与 EVT，而不是先验认定结论。",
        ],
        fill_color=CREAM,
        accent=GOLD,
        title_color="8A5B15",
    )


def build_section5(doc) -> None:
    heading(doc, "05　国电南瑞的风险画像、启示与局限", 1)
    add_lead(
        doc,
        "把前四部分的数字收拢成一份可被后续题目直接引用的“统计画像”：它适合做哪类资产假设、不能做什么假设、哪些问题仍需补数据或模型。",
    )
    heading(doc, "5.1　关于国电南瑞日收益率的六条判断", 1 + 1)
    add_bullet(
        doc,
        f"**波动不小、回撤真实。** 日标准差 {pct(f('sd_daily'),4)}，年化波动 {pct(f('annualized_vol'))}；三年内最大阶段回撤约 {num(abs(f('max_drawdown'))*100,1)}%。即使期末区间收益 +20.28%，持有体验远不平滑。",
    )
    add_bullet(
        doc,
        f"**算术平均为正不等于稳定预期收益。** 均值 {pct(f('mean_daily'),4)} 的 95% 置信区间跨 0，中位数却为 {pct(f('median_daily'),4)}，且 370/725 个交易日下跌。均值被少数大涨日拉高；做长期规划时应区分复利几何收益、基本面前景和样本均值。",
    )
    add_bullet(
        doc,
        f"**正态分布是一阶近似而非充分描述。** 偏度 {num(f('skew_sample'),2)}、超额峰度 {num(f('excess_kurt_sample'),2)}，JB 与 Shapiro 均在 1% 拒绝；正态会低估中心峰值及右尾极端上涨。",
    )
    add_bullet(
        doc,
        "**尾部风险不对称。** 本样本 ±3σ 之外的 9 天全部上涨，99% 经验分位高于正态约 1.33 个百分点；因此用对称正态分布做风险预算会抓错主要偏差方向。反过来，这也不表示下行保护可以省略。",
    )
    add_bullet(
        doc,
        "**线性可预测性弱，波动时而放大。** 日收益 Ljung-Box 不显著，不能靠简单动量/自回归预测；滚动年化波动 6.4%—38.6% 表明用单一常数标准差仍过于粗糙。",
    )
    add_bullet(
        doc,
        "**长期三年空间来自产业与公司，不来自 725 天样本。** 新型电力系统建设、自动化需求与公司竞争壁垒构成长逻辑；电网投资低于预期、招标降价、应收回收、技术迭代是反证。历史正收益不保证未来三年。",
    )
    heading(doc, "5.2　对后续风险度量的直接启示", 2)
    add_p(
        doc,
        "在风险价值（VaR）、预期损失或压力测试中，国电南瑞可作为单只风险资产的案例。不要直接用正态方差–协方差法并声称尾部准确：一方面右尾厚使买入持有者的上行机会更常出现，另一方面左尾在本样本虽不及正态外推，却存在 −29.8% 的回撤与数次 −3.5% 到 −4.3% 的日跌，极端事件的样本非常有限。更稳妥的路线是：先用历史模拟/块自助保留厚尾与波动聚集，再与 GARCH、t 或 skew-t、极值理论比较；若计算组合 VaR，还需估计与其他资产的相关性及极端相关性。",
    )
    add_p(
        doc,
        f"在仓位管理上，可把年化波动 {pct(f('annualized_vol'))} 作为总体风险预算的粗糙起点，再按滚动 21 日波动率动态缩放仓位；把最大回撤 {pct(f('max_drawdown'))} 作为单股集中度上限的压力参照。在组合选择上，不应因国电南瑞历史累计收益为正就把全部仓位集中于单一标的，也不应把日频标准差简单乘以√持有期后视为精确风险——收益的尖峰、厚尾与波动时变都会使平方根法则失效。",
    )
    heading(doc, "5.3　本报告的局限", 2)
    add_bullet(
        doc,
        "**样本长度有限。** 仅 2023-12-01 至 2026-12-01 约三年，725 个日观测远少于估计极端尾部所需的数据量；±3σ 之外只有 9 天。均值、峰度、t 自由度与滚动波动率的估计都有抽样不确定性，不能把样本内拟合视为未来精确分布。",
    )
    add_bullet(
        doc,
        "**单资产、单市场、单一历史阶段。** 结论只针对国电南瑞这一只股票的这一区间，不能推广到其他公司或整个沪深 300；未来若行业政策、公司盈利或市场结构变化，分布参数与相关性都可能漂移。",
    )
    add_bullet(
        doc,
        "**统计检验的假设有限。** Jarque-Bera/Shapiro 的原假设是正态；Ljung-Box 假定平稳因果序列，均不处理结构断点；平方收益未拒绝并不证明不存在 GARCH 效应；Student-t 只作为诊断而未做严格模型选择或滚动外推检验。",
    )
    add_bullet(
        doc,
        "**口径与策略未计。** close_tr 是复权价，不是可直接成交的交易所报价；本报告不扣佣金、印花税、冲击成本，也未做融资融券、做空或停牌交易规则模拟。这些是后续组合回测才应考虑的因素。",
    )
    add_bullet(
        doc,
        "**标的逻辑为定性判断。** 我们没有在本报告里引用未经原始数据核验的订单、盈利或目标价。新型电力系统需求、公司技术壁垒与风险均属可证伪的投资假说，不能从收益率统计直接推出；投资判断需结合年报、行业数据与估值进一步验证。",
    )
    add_callout(
        doc,
        "一句话记住国电南瑞这三年",
        [
            f"**一个“均值近零、波动很大、右偏右厚尾”的上涨序列。** 三年 +20.28% 的终点收益掩盖了约三成的阶段回撤；日均小幅为正掩盖了不到一半的上涨天数和右尾少数大涨的贡献；正态假设则掩盖了尖峰与 {num(f('skew_sample'),2)} 的正偏。对它，合理的下一步不是相信固定正态标准差，而是把基本面逻辑、滚动风险与尾部模型放在同一张桌子上。",
        ],
    )


def build_appendix(doc) -> None:
    page_break(doc)
    heading(doc, "附录　复现、文件索引与 AI 工具声明", 1)
    add_p(
        doc,
        "本报告的全部数值、检验与图形由 **R 4.6.1** 的 “task2/run_task2.R” 生成；脚本读取课程数据，自动定位相对路径，运行依赖 data.table、ggplot2、scales。报告排版与 Excel 格式化使用 Python 脚本，仅读取 R 输出，不重新计算或改动 R 的估计值。",
    )
    heading(doc, "A.1　一键复现与主要输出", 2)
    add_p(
        doc,
        "在仓库的 final_task 目录下执行：Rscript --vanilla task2/run_task2.R。计算完成后输出写入 task2/outputs/，图形写入 task2/figures/；随后可运行 python task2/reporting/build_report.py 和 python task2/reporting/build_excel.py 重建本报告与明细工作簿。",
        align=WD_ALIGN_PARAGRAPH.LEFT,
    )
    appendix_items = [
        "**计算脚本与逐日明细：** task2/run_task2.R（全文见附录 B）；task2/outputs/price_returns_daily.csv（726 行，含 close、close_tr、ret_simple、ret_log、ret_raw、wealth、drawdown 等）；task2/outputs/rolling_volatility_21d.csv。",
        "**统计表：** task2/outputs/ 下的 descriptive_statistics.csv、normality_tests.csv、distribution_fit.csv、quantile_comparison.csv、tail_exceedances.csv、extreme_days.csv、autocorrelation_tests.csv 与 robustness_comparison.csv。",
        "**图形：** task2/figures/fig1_close_price.png 至 fig5_rolling_volatility.png，分别对应复权价格、日收益时序、密度分布、正态 Q–Q 与滚动年化波动率；PNG 为 R 直接输出，不是屏幕截图。",
        "**提交件：** task2/第2题_国电南瑞日收益率统计分析报告.docx（本报告）、同名 PDF、task2/第2题_国电南瑞日收益率统计结果.xlsx（交互明细）与 task2/README.md。原始数据不变，所有衍生结果在 task2 目录。",
    ]
    for item in appendix_items:
        add_p(
            doc,
            "•  " + item,
            size=9.55,
            indent=False,
            align=WD_ALIGN_PARAGRAPH.LEFT,
            line_spacing=1.32,
            space_after=3,
        )
    heading(doc, "A.2　核心口径速查", 2)
    add_p(
        doc,
        "样本窗口：2023-12-01 至 2026-12-01；726 个交易日价格、725 个日简单收益；收益日期从 2023-12-04 开始。主口径为 close_tr；年化使用 252 个交易日，年化波动 = 日样本标准差×√252；最大值回撤按复权财富/滚动历史峰值−1 计算；分位数使用 R 默认 type=7。KS 等未用检验不替代已报告的 JB、Shapiro 与图形。",
    )
    page_break(doc)
    heading(doc, "A.3　AI 工具使用声明（可直接写入作业）", 2)
    add_callout(
        doc,
        "具体工具与边界",
        [
            "本次任务中，AI 工具具体为 **DeepSeek Harness 中的 deepseek-flash 模型**，用于辅助编写、调试 R 统计与绘图代码，以及协助整理报告结构、文字和排版。数据读取、统计计算、假设检验、图表数值均由 R 4.6.1 脚本实际运行产生；Python 只进行排版与文件导出。作者已对脚本、结果表、图形和结论进行核对，并对最终报告内容负责。",
        ],
        fill_color="F1F4F8",
        accent=NAVY2,
    )
    add_small_note(
        doc,
        "免责声明：本报告为 R 语言课程作业与统计研究，仅供学习交流，不构成证券研究报告、投资建议、估值意见或任何收益承诺。",
        size=8.3,
        before=5,
        after=0,
    )


def build_code_appendix(doc) -> None:
    """Append the executed R source so the submitted report contains its code."""
    page_break(doc)
    heading(doc, "附录B　R 语言完整源代码", 1)
    add_p(
        doc,
        "以下为 task2/run_task2.R 的源文件全文，由排版脚本按当前提交的脚本逐行读入；它也是生成第2题全部数值与图形的实际代码。文件采用 UTF-8 编码，可在 RStudio 中直接打开，或在 final_task 目录用 Rscript 运行。",
        align=WD_ALIGN_PARAGRAPH.LEFT,
    )
    add_small_note(
        doc,
        "代码颜色与底纹仅为阅读辅助。核心过程：读取数据并筛选 600406 → close_tr 复权收益 → 描述统计/分位/尾部 → JB 与 Shapiro 检验 → Normal/Student-t 拟合 → 三口径稳健性对照 → Ljung–Box → 五张图导出。",
        size=8.2,
        before=2,
        after=7,
    )
    code_text = (TASK_DIR / "run_task2.R").read_text(encoding="utf-8")
    for line in code_text.splitlines():
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing = 1.0
        pf.left_indent = Cm(0.08)
        pf.right_indent = Cm(0.03)
        ppr = p._p.get_or_add_pPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), "F7F9FC")
        ppr.append(shd)
        run = p.add_run(line if line else " ")
        set_run_font(run, size=7.25, color="1D2733", name="Consolas")
        run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")


def main() -> None:
    doc = Document()
    section = doc.sections[0]
    setup_document(doc, section)
    props = doc.core_properties
    props.title = "国电南瑞（600406）日收益率统计分析"
    props.subject = "R语言期末大作业 第2题"
    props.author = "R语言期末大作业"
    props.keywords = "国电南瑞,600406,日收益率,描述统计,正态性检验,QQ图,厚尾"
    props.comments = "数值由 task2/run_task2.R 生成；Python仅排版。"
    setup_cover(doc)
    page_break(doc)
    build_executive_summary(doc)
    build_section1(doc)
    build_section2(doc)
    build_section3(doc)
    build_section4(doc)
    build_section5(doc)
    build_appendix(doc)
    build_code_appendix(doc)
    doc.save(OUT_DOCX)
    print(f"Saved: {OUT_DOCX}")


if __name__ == "__main__":
    main()
