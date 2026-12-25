"""Build the task-3 Word report from completed R outputs (layout only)."""
from __future__ import annotations

import math
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.table import WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from docx_helpers import (
    ALT, BRICK, CREAM, FONT, GOLD, GRID, MUTED, NAVY, NAVY2, NEG, POS, TEAL,
    TEAL_LIGHT, TEAL_PALE, TEXT, WHITE, add_bullet, add_callout, add_figure,
    add_lead, add_math, add_p, add_small_note, add_spacer, add_table,
    add_table_caption, heading, page_break, set_cell_border, set_cell_margins,
    set_col_widths, set_paragraph_bottom_border, set_run_font, set_table_fixed,
    setup_document, shade_cell,
)

TASK_DIR = Path(__file__).resolve().parents[1]
OUT = TASK_DIR / "outputs"
FIG = TASK_DIR / "figures"
OUT_DOCX = TASK_DIR / "第3题_国电南瑞滚动VaR与违约Logit模型报告.docx"
MINUS = "−"

var = pd.read_csv(OUT / "var_forecast.csv", parse_dates=["date"])
vtests = pd.read_csv(OUT / "var_backtest_tests.csv")
V = {str(r.metric): float(r.value) for r in vtests.itertuples(index=False)}
vparam = pd.read_csv(OUT / "var_parameter_summary.csv")
monthly = pd.read_csv(OUT / "monthly_defaults.csv")
uni = pd.read_csv(OUT / "univariate_logit_screening.csv")
models = pd.read_csv(OUT / "logit_model_comparison.csv")
lm = pd.read_csv(OUT / "logit_final_metrics.csv")
M = {str(r.metric): float(r.value) for r in lm.itertuples(index=False)}
coefs = pd.read_csv(OUT / "logit_final_coefficients.csv")
step = pd.read_csv(OUT / "logit_stepwise_selection.csv")
pred = pd.read_csv(OUT / "logit_predictions_insample.csv")
pred["date"] = pd.to_datetime(pred["date"])
breaches = var[var["default"] == 1].copy()
corr = pd.read_csv(OUT / "feature_correlation_matrix.csv").set_index("variable")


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


_SUP = str.maketrans("0123456789-+", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺")


def fmt_p(p: float, digits: int = 2) -> str:
    p = float(p)
    if p >= 1e-4:
        return f"{p:.{digits + 1}f}"
    s = f"{p:.{digits}e}"
    mant, exp = s.split("e")
    return f"{mant}×10{str(int(exp)).translate(_SUP)}"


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
    r = p.add_run("R 语言期末大作业　·　第 3 题　　/　　MARKET RISK & DEFAULT LOGIT")
    set_run_font(r, size=8.8, bold=True, color=TEAL_LIGHT)
    band.rows[0].height = Cm(0.95)
    band.rows[0].height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
    add_spacer(doc, 8)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    r = p.add_run("滚动 Weibull VaR")
    set_run_font(r, size=29, bold=True, color=NAVY)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.05
    r = p.add_run("与违约 Logit 模型")
    set_run_font(r, size=29, bold=True, color=NAVY)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.16
    r = p.add_run("国电南瑞（600406）　·　左尾风险度量　·　违约识别　·　成交量的预警角色")
    set_run_font(r, size=11.6, bold=True, color=TEAL)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run("先把下跌左尾刻成阈值，再把越过阈值的日子当作可学习的标签。")
    set_run_font(r, size=9.5, italic=True, color=MUTED)

    deco = doc.add_paragraph()
    deco.paragraph_format.space_before = Pt(2)
    deco.paragraph_format.space_after = Pt(10)
    deco.paragraph_format.line_spacing = 1
    set_paragraph_bottom_border(deco, color=GOLD, size=18, space=2)

    cards = [
        ("VaR 回测违约", f"{int(V['n_default'])} / {int(V['n_forecast'])}",
         f"违约率 {pct(V['default_rate'])}　·　95% 名义阈值 5%", BRICK, "FFF5EF"),
        ("Kupiec 无条件覆盖检验", f"p = {num(V['kupiec_p'], 3)}",
         "不拒绝 5% 覆盖率；点估计略偏乐观", TEAL, TEAL_PALE),
        ("Logit 主变量", "ln(成交量)",
         f"标准化 β = +{num(uni.iloc[0]['beta_std'], 3)}　·　OR/SD = 3.08", NAVY2, "F1F4F8"),
        ("样本内 AUC（描述）", num(M["AUC_apparent"], 3),
         f"n = {int(M['n'])}　·　违约事件 {int(M['events'])} 日", BRICK, "FFF5EF"),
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
        set_run_font(r, size=22 if idx != 2 else 19.5, bold=True, color=vcolor)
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
        ("研究标的", "国电南瑞（600406.SH）", "VaR 预测期", "2025-12-01 至 2026-12-01"),
        ("VaR 滚动窗口", "每个预测日前 252 个交易日", "预测与回测日数", "243 个交易日"),
        ("Logit 样本", "243 日；违约 18 日、非违约 225 日", "特征时点", "目标日前一交易日 t−1"),
        ("实现工具", "R 4.6.1（data.table、ggplot2）", "报告完成", "2026-12-24"),
    ]
    mt = doc.add_table(rows=len(meta), cols=4)
    mt.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_fixed(mt)
    for i, (l1, v1, l2, v2) in enumerate(meta):
        for j, (txt, is_label) in enumerate([(l1, True), (v1, False), (l2, True), (v2, False)]):
            c = mt.cell(i, j)
            set_cell_margins(c, top=62, bottom=62, left=68, right=68)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(txt)
            set_run_font(r, size=8.0 if is_label else 8.65, bold=is_label,
                         color=MUTED if is_label else NAVY2)
            shade_cell(c, TEAL_PALE if j in (0, 2) else WHITE)
            set_cell_border(c, bottom={"val": "single", "sz": 4, "color": GRID})
    set_col_widths(mt, [2.15, 5.25, 2.1, 7.2])
    add_spacer(doc, 7)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run("核心判断　")
    set_run_font(r, size=8.5, bold=True, color=GOLD)
    r = p.add_run("VaR 的总体覆盖率没有显著失真，但早期低估与后期零违约透露出条件风险；Logit 的区分力主要来自放大的成交量。")
    set_run_font(r, size=9.0, bold=True, color=NAVY2)


def build_executive_summary(doc) -> None:
    heading(doc, "执行摘要", 1)
    add_lead(
        doc,
        "第 3 题分两步完成：先以 2025-12-01 前的一年为滚动窗口，对国电南瑞的日度损失左尾拟合 Weibull 分布，逐日预报 2026-12-01 前的 95% VaR 并判定违约；再从成交量、价格振幅、收益率、MACD、KDJ、OBV、CCI 七类技术指标中构造 15 个候选变量，建立目标日违约的 Logit 模型。",
    )
    heading(doc, "四条核心发现", 2)
    add_p(
        doc,
        f"**① 95% VaR 的总体频率接近目标，但略偏乐观。** 243 个预测日的 VaR 介于 **{pct(var.VaR95.min())}—{pct(var.VaR95.max())}**，均值 {pct(var.VaR95.mean())}。实际有 **{int(V['n_default'])} 日**跌幅超过当日 VaR，占 **{pct(V['default_rate'])}**；按 5% 应约 {num(V['expected_default'],2)} 日。Kupiec 无条件覆盖检验 LR={num(V['kupiec_lr'],3)}，p={num(V['kupiec_p'],3)}，在 5% 水平不能拒绝“覆盖率为 5%”，但二项上尾 p={num(V['binomial_upper_p'],3)} 只是边际不显著，不能据此宣称模型完美。",
    )
    add_p(
        doc,
        f"**② 违约并非均匀发生：早期集中、后期消失。** {int(V['n11'])} 个前一日违约的交易日中仅 1 日继续违约，Christoffersen 独立性检验 p={num(V['christoffersen_p_ind'],3)}，没有显著的高阶一阶聚集；但 18 次违约全部落在 2026-01-14 至 2026-07-24，2026 年 1—7 月违约率约 **12.95%**，而 2025-12 与 2026-08 至 12-01 的 104 个交易日为 0 次。总体通过掩盖了时段间的条件风险差异。",
    )
    add_p(
        doc,
        "**③ 15 个候选指标中，前一交易日成交量最有区分力。** 所有指标只用目标日 t 之前可知的数据；t−1 日成交量的对数在单变量 Logit 中标准化系数为 **+1.126**（Wald p=3.26×10⁻⁵），样本内 AUC=0.802；当日振幅的 AUC=0.741。成交量、振幅和波动率高度相关，同时放入多个指标没有改善信息准则：AIC/BIC 双向逐步筛选都只保留对数成交量。",
    )
    add_p(
        doc,
        "**④ 主模型是简洁、可解释的成交量预警器，但尚不能称为已验证的样本外模型。** 原始尺度 Logit 为 logit(p)=−38.370+1.969·ln(Volume₋₁)；每增加 1 个对数单位，违约优势比 OR=7.164（95%CI 2.830—18.139），每增加 1 个样本标准差 OR=3.083。AIC=112.002、BIC=118.988，McFadden R²=0.158，样本内 AUC=0.8017、Brier=0.0618。这里的显著性和 AUC 都来自同一目标年，只是建模诊断；留待第 4 题做严格的 ROC/CAP 评价与改进。",
    )
    add_callout(
        doc,
        "一句话结论",
        [
            "**覆盖率的“及格”不是风险控制的“完成”。** Weibull VaR 提供可复现的日度左尾阈值，Logit 把越界事件与前一日异常放大的成交量联系起来：前者刻画尾部幅度，后者排序尾部概率。",
        ],
    )
    page_break(doc)


def build_section1(doc) -> None:
    heading(doc, "01　问题链、样本与时间对齐", 1)
    add_lead(
        doc,
        "第 3 题不是两个互不相干的练习：滚动 VaR 先定义“什么算违约”，Logit 再把违约做成可由前一日市场状态预测的二元标签。因此，时点对齐与信息边界比模型形式更先决定结果是否可信。",
    )
    heading(doc, "1.1　从风险度量到信用事件", 2)
    add_p(
        doc,
        "设目标日 t 的简单日收益率为 rₜ=close_trₜ/close_trₜ₋₁−1，损失幅度为 Lₜ=−rₜ。题目要求“若某日跌幅超过 VaR 预测值则判违约”，因此定义 **Dₜ=1{Lₜ>VaR₀.₉₅(t)}**，严格大于才算违约，恰好等于不算。VaR 始终写成正的风险额度，实际比较时使用其相反数 −VaR 作为左尾收益阈值。",
    )
    add_p(
        doc,
        "题目要求把 2025-12-01 前的一年作为滚动窗口，预测至 2026-12-01。本报告不把这解释为“只估计一次、使用一年”，而是每天用截至前一交易日的 252 个收益重估分布，再预测下一天的 VaR，共得到 243 个动态预测。这既符合“滚动计算”，也避免使用待预测量。",
    )
    add_table(
        doc,
        ["阶段", "日期 / 数量", "用途与边界"],
        [
            ["原始行情截取", "2022-10-10 至 2026-12-01；1,007 行", "筛选 600406；原始文件 2026-12-01 之后的 14 行全部丢弃"],
            ["VaR 滚动窗口", "每个 t 前的 252 个收益", "首窗口 2024-11-18—2025-11-28；末窗口 2025-11-17—2026-11-30"],
            ["VaR 预测与回测", "2025-12-01 至 2026-12-01；243 日", "首日即进入评估；每日一个 VaR、一个损失与一个 Dₜ"],
            ["Logit 建模", "同一 243 个目标日；18 个违约", "特征取 t−1 日收盘后可算的指标；标签取 t 日是否越过 VaR"],
        ],
        widths_cm=[2.9, 6.15, 7.55],
        caption="表 1",
        title="第 3 题的数据切片、滚动窗口与标签时点",
        font_size=8.1,
        header_size=8.0,
        align=["left", "left", "left"],
        source="注：数据来自课程 Baostock 面板；本报告只使用 2026-12-01 及以前的信息。停牌日样本中不存在，收益均为连续交易日简单收益。",
    )
    heading(doc, "1.2　收益与价格的计入口径", 2)
    add_p(
        doc,
        "日收益采用 **close_tr** 的相邻交易日比：它按官方 pctChg 构造，是用于稳定计算日收益与跨期收益的连续复权总收益价。使用原始 close 会把分红、送转造成的除权缺口当作真实亏损，从而污染左尾。为让振幅与收益使用同一价格尺度，本报告定义 high_adj=high×close_tr/close、low_adj=low×close_tr/close；成交量与成交额不做复权。",
    )
    add_p(
        doc,
        "全样本价格从 2022-10-10 开始，给 MACD 的 12/26/9 日递归、KDJ 的 9 日高低点、CCI 的 14 日典型价格均值及 60 日指标预热留足历史。所有指标只向后看，目标日 t 的模型输入取 **t−1 日** 的指标值，在 t−1 日收盘后即可计算；目标日收益 rₜ 只用来确定标签 Dₜ。2026-12-01 当天的收益只用于最后一天的 VaR 回测，不进入任何预警特征。",
    )
    add_callout(
        doc,
        "两条防泄漏规则",
        [
            "**VaR：** 预测 t 日时只使用 t−1 及以前的 252 个日收益；t 日收益只用来判断是否违约。",
            "**Logit：** 目标日 t 的解释变量全部是 t−1 日已经实现的指标；不使用 t 日收益、振幅、成交量或任何之后的数据。",
        ],
        fill_color=TEAL_PALE,
        accent=TEAL,
    )
    heading(doc, "1.3　为什么保留两个模型，而不是只留一个", 2)
    add_p(
        doc,
        "VaR 模型回答的是“正常情况下，明天最坏的 5% 情景会有多深”，它给出连续的损失阈值；Logit 回答的是“在给定前一日技术状态下，明天越过该阈值的概率有多大”，它把二维的阈值比较压成一个可排序的概率。两者对象不同：一个衡量尾部幅度，一个分类尾部事件。后面的评估必须分别检查 VaR 的覆盖率与违约概率的排序能力，不能拿平均 AUC 代替 VaR 检验。",
    )
    page_break(doc)


def build_section2(doc) -> None:
    heading(doc, "02　滚动 Weibull VaR：先刻画下跌左尾", 1)
    add_lead(
        doc,
        "收益率的右尾可以很厚，但风险在左尾。Weibull 分布只定义在正数上，恰好适合描述“已经下跌时，会跌多深”。关键不是把全部收益硬塞进正支撑分布，而是先把零收益与正收益作为无损失质量，再对负收益的损失幅度拟合条件 Weibull。",
    )
    heading(doc, "2.1　损失变量的零混合—Weibull 模型", 2)
    add_p(
        doc,
        "在每个窗口内，先估计下跌的概率质量 π=P(r<0)=P(L>0)。条件于真的发生下跌，令损失幅度 Z=−r|r<0 服从两参数 Weibull(k,λ)，其生存函数为：",
    )
    add_math(doc, "P(L > x | L > 0) = exp{ −(x / λ)^k },   x > 0,  k > 0,  λ > 0", "（1）")
    add_p(
        doc,
        "于是对任意正阈值 x，无条件左尾超过概率为 π 乘以条件生存概率：",
    )
    add_math(doc, "P(L > x) = π · exp{ −(x / λ)^k }", "（2）")
    add_p(
        doc,
        "令该概率等于 1−置信水平=0.05，可解出闭式的日度 VaR：",
    )
    add_math(doc, "VaR₀.₉₅(t) = λ · [ −ln(0.05 / π) ]^(1/k)", "（3）")
    add_p(
        doc,
        "若 π≤0.05，则零损失端的累积概率已经达到 95%，公式中的括号无实数解，应取 VaR=0；本样本每窗 π 在 48.81%—53.17% 之间，不触发该边界。这里的 π 不是“所有损失高于零的概率”，也不是违约概率；它只调节条件左尾到无条件左尾的权重。比如 π≈0.51、λ≈0.0113、k≈1.17 时，VaR 由条件尾搜索到整个收益分布左侧 5% 的位置。",
    )
    heading(doc, "2.2　逐日估计、窗口与数值实现", 2)
    add_p(
        doc,
        "对 t 日的预测，取 t−1 及以前共 252 个完整日收益。先数负收益日得到 π̂=n₋/252，再仅对严格负的收益取其损失 Lᵢ>0 做极大似然估计：",
    )
    add_math(doc, "ℓ(k,λ) = n log(k) − n k log(λ) + (k−1) Σ log(zᵢ) − Σ(zᵢ/λ)^k", "（4）")
    add_p(
        doc,
        "其中 zᵢ=Lᵢ，λ 的量纲是收益率的小数。R 的 optim 对 log(k)、log(λ) 无约束优化，并令 k、λ 指数还原以保证正性；每窗采用四组不同初值（k、λ 从近似指数到尖峰形态），取负对数似然最小且收敛码为 0 的解。243 个窗口全部正常收敛，所有 λ、k 与 VaR 均为有限正数。用数值分位数核对时，Weibull 的闭式解与直接解 P(L>x)=0.05 一致到小数点后十位以上。",
    )
    add_small_note(
        doc,
        "实现对应：task3/run_task3.R 的 fit_weibull() 与逐日循环；窗口边界、亏损样本数、π、k、λ、对数似然、收敛码和违约标签均保存在 outputs/var_forecast.csv，可逐步重算。",
        size=8.1,
    )
    heading(doc, "2.3　滚动结果：阈值在 1.92%—2.61% 之间", 2)
    rows = []
    names = [("pi_neg", "下跌概率质量 π", "pct1"), ("shape_k", "形状参数 k", "num3"),
             ("scale_lambda", "条件尺度 λ", "pct2"), ("VaR95", "95% VaR（正风险额度）", "pct2")]
    for v, lab, fmt in names:
        r = vparam[vparam.variable == v].iloc[0]
        if fmt == "pct1":
            vals = [pct(r[c], 1) for c in ["min", "q25", "median", "mean", "q75", "max"]]
        elif fmt == "pct2":
            vals = [pct(r[c], 2) for c in ["min", "q25", "median", "mean", "q75", "max"]]
        else:
            vals = [num(r[c], 3) for c in ["min", "q25", "median", "mean", "q75", "max"]]
        rows.append([lab] + vals)
    add_table(
        doc,
        ["参数", "最小值", "25%分位", "中位数", "均值", "75%分位", "最大值"],
        rows,
        widths_cm=[4.25, 2.02, 2.02, 2.02, 2.02, 2.02, 2.02],
        caption="表 2",
        title="243 个滚动窗口的 Weibull 参数与 95% VaR",
        font_size=8.1,
        header_size=8.0,
        align=["left", "right", "right", "right", "right", "right", "right"],
        source="注：π 是窗口内负收益日占比；k、λ 是条件于负收益的 Weibull 参数；λ 与 VaR 以收益率百分比列示。分位数为 R 的 type=7，均值与中位数可不同，说明参数并非恒定。",
    )
    add_figure(
        doc, FIG / "fig1_var_forecast.png", 16.2,
        "图 1", "实际日收益、预测 −VaR 阈值与 18 个违约日",
        source="数据来源：outputs/var_forecast.csv。蓝线为 rₜ；红线为 −VaR₀.₉₅(t)；红点为损失严格大于阈值的日子。VaR 为正数，图中画成负阈值是为了与收益直接比较。",
    )
    add_p(
        doc,
        f"表 2 显示 r 的左尾并不存在一个固定刻度：VaR 最低 **{pct(var.VaR95.min())}**（{var.loc[var.VaR95.idxmin(),'date']:%Y-%m-%d}），最高 **{pct(var.VaR95.max())}**（{var.loc[var.VaR95.idxmax(),'date']:%Y-%m-%d}），最高约为最低的 1.36 倍。图形上红阈值先低后高：2026 年 3—5 月股价下跌时阈值仍只有约 2.0%—2.2%，而到 10 月升至约 2.6%。这说明用去年固定标准差或一次历史模拟会错过风险随时间的变化。参数 k 全年在 **{num(vparam.loc[vparam.variable=='shape_k','min'].iloc[0],2)}—{num(vparam.loc[vparam.variable=='shape_k','max'].iloc[0],2)}**，λ 在 **{pct(vparam.loc[vparam.variable=='scale_lambda','min'].iloc[0],2)}—{pct(vparam.loc[vparam.variable=='scale_lambda','max'].iloc[0],2)}**；两者在 7 月后同步上升，VaR 上升更多来自尺度 λ 的扩大以及下跌概率质量的变化。",
    )
    add_figure(
        doc, FIG / "fig2_rolling_parameters.png", 15.9,
        "图 2", "滚动 Weibull 的形状 k 与尺度 λ：参数也在漂移",
        source="数据来源：outputs/var_forecast.csv。每个点对应当日滚动窗口；k 越接近 1 越接近指数型，λ 扩大表示条件损失幅度的尺度变大。",
    )
    add_callout(
        doc,
        "建模选择的价值",
        [
            "**用负收益的损失幅度建模，而不是直接对含负值的收益率拟合 Weibull。** 这样既满足 Weibull 的正支撑，又保留零收益与正收益对尾部概率的稀释；π 与 (k,λ) 分层估计，参数的经济含义清楚，极端行情的阈值可以随波动扩大。",
        ],
    )
    page_break(doc)


def build_section3(doc) -> None:
    heading(doc, "03　VaR 回测：覆盖率过了统计检验，但没有通过时间稳定性", 1)
    add_lead(
        doc,
        "回测的规则必须事前固定：若第 t 日实际收益 rₜ<−VaR₀.₉₅(t)，记违约 Dₜ=1；95% VaR 的目标是长期约有 5% 的交易日违约，并希望违约不集中。前者用无条件覆盖检验，后者用独立性检验，两者都不能仅凭最终计数下结论。",
    )
    heading(doc, "3.1　实际违约率 7.41%，略高于 5% 的名义水平", 2)
    add_table(
        doc,
        ["指标", "数值", "读法"],
        [
            ["预测日数 T", f"{int(V['n_forecast'])}", "2025-12-01 至 2026-12-01，共 243 个交易日"],
            ["实际违约数 / 违约率", f"{int(V['n_default'])} 日 / {pct(V['default_rate'])}", "损失严格超过当日 VaR；名义目标 5%"],
            ["期望违约数", f"{num(V['expected_default'],2)} 日", "T×0.05=243×0.05"],
            ["Kupiec POF 检验", f"LR={num(V['kupiec_lr'],3)}；p={num(V['kupiec_p'],3)}", "原假设：真实违约率=5%；5%水平不拒绝"],
            ["二项上尾概率", f"{num(V['binomial_upper_p'],3)}", "原假设下观察到至少18次违约的概率；仅边际不显著"],
        ],
        widths_cm=[3.5, 4.15, 8.95],
        caption="表 3",
        title="95% VaR 的无条件覆盖回测",
        font_size=8.15,
        header_size=8.0,
        align=["left", "center", "left"],
        source="注：似然比 LR_POF=−2[ln L(α)−ln L(π̂)]，在 H₀:α=0.05 下渐近 χ²(1)。这里 π̂=18/243=7.407%，LR=2.599；不拒绝并不等于证明覆盖率恰好为5%，尤其样本只有243日。",
    )
    add_p(
        doc,
        "18/243 的点估计是 **7.41%**，比名义 5% 高 2.41 个百分点，也比期望的 12.15 日多 5.85 日。但抽样波动足以容纳这个偏差：Kupiec 统计量 2.599 小于 5% 临界值 3.841，p=0.1069。若换一个更直观的角度，在真实违约率 5% 时，243 日中至少出现 18 次违约的概率约为 6.39%，属小概率而非不可能。因此正式结论是“在 5% 水平未拒绝”，而不是“VaR 准确”。",
    )
    heading(doc, "3.2　违约的时序与月度分布", 2)
    add_p(
        doc,
        f"把 Dₜ 与其前一交易日 Dₜ₋₁ 配成转移：n₀₀={int(V['n00'])}、n₀₁={int(V['n01'])}、n₁₀={int(V['n10'])}、n₁₁={int(V['n11'])}，即 17 次“平静→违约”、17 次“违约→次日恢复”、仅 1 次“违约→连续违约”。转移矩阵估计 π₀₁=7.59%、π₁₁=5.56%；Christoffersen 独立性 LR={num(V['christoffersen_lr_ind'],3)}，p={num(V['christoffersen_p_ind'],3)}，不能拒绝一阶独立性。把无条件覆盖与独立性合并的条件覆盖 LR={num(V['christoffersen_lr_cc'],3)}，p={num(V['christoffersen_p_cc'],3)}，在 5% 也不拒绝。",
    )
    add_p(
        doc,
        "然而“不显著”不是“没有变化”。从月度表与图 3 可见，违约并非全年均匀：2025 年 12 月 0 次，2026 年 1—7 月的 139 个交易日有 18 次违约（12.95%），8 月至样本末的 81 个交易日为 0 次；3 月 5 次、5 月 4 次。若把 8—12 月共 81 天视作独立同分布 5%，出现零违约的概率约 (0.95)^81≈1.56%，与前半年的密集违约形成明显反差。这只是描述性对比，但提示模型的 VaR 可能未及时适应波动状态切换：它在 1—7 月实际风险比阈值更深时低估，在 8 月后则可能偏保守。",
    )
    add_figure(
        doc, FIG / "fig3_monthly_defaults.png", 14.2,
        "图 3", "月度实际违约数 vs 按 5% 名义率的期望违约数",
        source="数据来源：outputs/monthly_defaults.csv。2026-12 仅含 12-01 一个交易日，因此期望为 0.05 日；月份柱按交易日数，不按自然日。",
    )
    heading(doc, "3.3　18 个违约日逐日列示", 2)
    breach_rows = []
    for r in breaches.itertuples(index=False):
        breach_rows.append([r.date.strftime("%Y-%m-%d"), num(r.ret * 100, 3, True) + "%",
                            pct(r.VaR95, 2), num(r.excess_loss * 100, 3)])
    add_table(
        doc,
        ["目标日 t", "当日收益率", "当日 VaR", "损失超出 VaR（百分点）"],
        breach_rows,
        widths_cm=[3.6, 3.9, 3.0, 5.3],
        caption="表 4",
        title="全部 18 个 VaR 违约日（按日期升序）",
        font_size=7.9,
        header_size=7.8,
        align=["center", "right", "right", "right"],
        cell_padding_top=22, cell_padding_bottom=22, body_line_spacing=1.0,
        source="注：VaR 为正的损失额度；“超出”=损失率−VaR，单位为百分点。最大单日损失 2026-07-09 的 −3.6873% 超过当日 VaR 2.4641%；最大超出发生在 2026-03-13，达 1.3313 个百分点。",
    )
    page_break(doc)


def build_section4(doc) -> None:
    heading(doc, "04　从七类技术指标到 15 个可比较的候选变量", 1)
    add_lead(
        doc,
        "题目允许从交易量、价格振幅、收益率、MACD、KDJ、OBV、CCI 中选取特征。本报告不是只挑名称好听的指标，而是把七类技术指标都按原日线/成交量落成可复算的数值，再在统一时点下比较其解释违约的能力。",
    )
    heading(doc, "4.1　指标构造与参数", 2)
    add_p(
        doc,
        "下面所有指标都遵循标准技术分析定义，并做两项必要的可比较处理。第一，价格类递推使用复权收盘价 close_tr，日内高低点按同一复权因子缩放；第二，MACD 的 DIF 与柱体、OBV 的绝对水平都依赖价格/成交量尺度，因此分别除以 close_tr 或做 20 日标准化，避免把“股票名义价格或成交量单位”误当预测信息。KDJ、CCI 采用常见参数 9 日与 14 日；这些参数并未根据违约结果调优，只作事先设定的常用默认值。",
    )
    feature_rows = [
        ["交易量", "log_volume", "ln(volumeₜ₋₁)"],
        ["交易量", "volume_ratio20", "volume / SMA₂₀(volume)"],
        ["价格振幅", "amplitude", "(high_adj−low_adj)ₜ₋₁ / close_trₜ₋₂"],
        ["收益率", "ret1", "close_trₜ₋₁/close_trₜ₋₂ − 1"],
        ["收益率", "ret5", "close_trₜ₋₁/close_trₜ₋₆ − 1"],
        ["收益率", "ret20", "close_trₜ₋₁/close_trₜ₋₂₁ − 1"],
        ["收益率", "vol20", "SD₂₀(ret1)（20 日滚动样本标准差）"],
        ["MACD", "macd_dif_pct", "100×(EMA12−EMA26)/close_tr"],
        ["MACD", "macd_hist_pct", "100×2×(DIF−DEA)/close_tr；DEA=EMA9(DIF)"],
        ["KDJ", "kdj_k", "初始 50；K=⅔Kprev+⅓RSV₉"],
        ["KDJ", "kdj_d", "D=⅔Dprev+⅓K；RSV₉=(C−minLow₉)/(maxHigh₉−minLow₉)×100"],
        ["KDJ", "kdj_j", "J=3K−2D"],
        ["OBV", "obv_z20", "(OBV−SMA₂₀OBV)/SD₂₀OBV"],
        ["OBV", "obv_slope20", "(OBVₜ₋₁−OBVₜ₋₂₁)/Σ₂₀volume"],
        ["CCI", "cci14", "(TP−SMA₁₄TP)/(0.015×MeanDev₁₄TP)，TP=(H+L+C)/3"],
    ]
    add_table(
        doc,
        ["类别", "变量", "构造（预测目标日 t 时取 t−1 日值）"],
        feature_rows,
        widths_cm=[1.9, 2.75, 11.95],
        caption="表 5",
        title="15 个候选技术指标的操作化定义",
        font_size=7.6,
        header_size=7.9,
        align=["left", "left", "left"],
        source="注：下标为交易日；OBV 初始为 0，逐日累加 sign(ret1)×volume；MACD 的 EMA 从样本首日开始递推；KDJ 的 RSV 在预热不足时以 50 填充后正常递推。所有数值已存 outputs/technical_features_daily.csv。",
    )
    add_p(
        doc,
        "建模前对 243 个预测日的 t−1 指标做横截面—时间序列意义上的标准化 z=(x−x̄)/s，均值与标准差仅据这 243 个建模日估计，使不同量纲的 Logit 系数可以比较。标准化是仿射变换，不改变单个指标的顺序或单变量 AUC，只影响系数的尺度。由于目标是同一只股票的时间序列而非横截面，z 的描述是“相对本样本均值偏离多少个标准差”，用于解释，不用于外推。",
    )
    heading(doc, "4.2　单变量筛选：成交量最强，经典震荡指标偏弱", 2)
    add_p(
        doc,
        "对每个候选指标单独拟合一个标准化 Logistic 回归，方向由数据估计而非预先假设。表 6 按 Wald p 值排序，图 5 给出同样排序的样本内 AUC。最突出的结果是：**越靠近违约日，前一日的成交量和振幅越大、短期收益和波动越高**；这些关系不是“已经下跌所以预测下跌”，而是异常活跃的市场状态先于或伴随下一日的尾部越界。",
    )
    uni_rows = []
    for r in uni.itertuples(index=False):
        uni_rows.append([r.label, r.family, num(r.beta_std, 3, True), fmt_p(r.p_wald, 2), num(r.auc_apparent, 3)])
    add_table(
        doc,
        ["候选指标", "类别", "标准化 β", "Wald p", "样本内 AUC"],
        uni_rows,
        widths_cm=[5.05, 2.1, 2.55, 2.65, 2.55],
        caption="表 6",
        title="15 个候选指标的一元 Logit 筛查（每个模型 n=243）",
        font_size=7.55,
        header_size=7.9,
        align=["left", "center", "right", "right", "right"],
        source="注：β 为仅含该标准化指标时的 Logit 斜率；p 为普通 Wald z 检验，未作多重比较校正；AUC 为同一数据上的表观判别力。全部结果只是建模筛选，不是独立样本外证据。",
    )
    add_figure(
        doc, FIG / "fig5_univariate_auc.png", 15.5,
        "图 4", "15 个候选指标的样本内单变量 AUC 排序",
        source="数据来源：outputs/univariate_logit_screening.csv。AUC=0.5 无区分力，0.8 在单变量中最高的是对数成交量；当日振幅 0.741、20日波动 0.685 跟随其后。",
    )
    add_p(
        doc,
        f"具体看区分力：对数成交量 AUC={num(uni.iloc[0].auc_apparent,3)}，当日振幅 {num(uni[uni.variable=='amplitude'].iloc[0].auc_apparent,3)}，20日已实现波动 {num(uni[uni.variable=='vol20'].iloc[0].auc_apparent,3)}；KDJ 的 D、K、J 三个指标仅 0.532—0.571，方向价值有限。违约日前一日的对数成交量均值为 {num(uni.iloc[0].mean_default,2)}、未违约日为 {num(uni.iloc[0].mean_nodefault,2)}；当日振幅均值 {pct(uni[uni.variable=='amplitude'].iloc[0].mean_default,2)} vs {pct(uni[uni.variable=='amplitude'].iloc[0].mean_nodefault,2)}，20日波动 {pct(uni[uni.variable=='vol20'].iloc[0].mean_default,2)} vs {pct(uni[uni.variable=='vol20'].iloc[0].mean_nodefault,2)}。这些差异说明违约日往往在市场活跃度较高时出现，但并非每个高成交量日都违约。",
    )
    heading(doc, "4.3　共线性：十五个指标并不提供十五份独立信息", 2)
    add_p(
        doc,
        f"技术指标相互依赖的程度很高：KDJ-K 与 KDJ-D 的相关系数为 {num(corr.loc['lag_kdj_k','lag_kdj_d'],3)}，20日收益与 MACD DIF占价格比相关 {num(corr.loc['lag_ret20','lag_macd_dif_pct'],3)}，对数成交量与当日振幅相关 {num(corr.loc['lag_log_volume','lag_amplitude'],3)}，与20日波动相关 {num(corr.loc['lag_log_volume','lag_vol20'],3)}。因此把全部指标同时放入会稀释每个系数的可解释性，并增加参数方差；18 个违约事件也不允许无约束地估计十几个参数，平均每个参数只有约 1.2 个事件。",
    )
    page_break(doc)


def build_section5(doc) -> None:
    heading(doc, "05　违约 Logit：选择、估计与解释", 1)
    add_lead(
        doc,
        "二元违约的预测目标是概率 pₜ=P(Dₜ=1|Xₜ₋₁)。Logit 将概率的 log-odds 写成特征线性函数，系数取指数就是优势比。但“能放进模型”不等于“应该放进模型”：在 18 次事件下，简洁性不仅是审美，更是方差控制。",
    )
    heading(doc, "5.1　模型形式与估计", 2)
    add_p(
        doc,
        "对第 t 个目标日，设 pₜ=P(Dₜ=1|Xₜ₋₁)，采用二元 Logistic 回归：",
    )
    add_math(doc, "logit(pₜ) = ln[pₜ / (1−pₜ)] = β₀ + β₁x₁,ₜ₋₁ + … + βₖxₖ,ₜ₋₁", "（5）")
    add_p(
        doc,
        "等价地 pₜ=1/[1+exp(−Xₜ₋₁β)]。参数由最大化伯努利对数似然 ∑[Dₜ ln pₜ+(1−Dₜ)ln(1−pₜ)] 得到；全部模型以 R 的 glm(family=binomial()) 拟合，并用普通极大似然的标准误作 Wald z 检验。由于样本量不大，报告同时给出 AIC、BIC、McFadden 伪 R²、Brier 分数与 AUC，避免只盯单个 p 值。",
    )
    add_p(
        doc,
        "标准化的全样本 β 与原始尺度系数关系为 β_std=β_raw×sₓ，其中 sₓ 为相应 t−1 指标在 243 个目标日的样本标准差。主模型的原始尺度变量是 lag_log_volume，单位为“对数成交量”；标准化后的变量是 z_log_volume，1 个单位就是该指标的一个样本标准差。",
    )
    heading(doc, "5.2　从 15 个候选到 1 个主变量", 2)
    add_p(
        doc,
        "除一元筛查外，还比较了事先设定的若干多变量规格。M1 只用对数成交量；M2 加入当日振幅；M3 加入 OBV 斜率；M4 再加波动率与量比；M5 为六因子扩展；M6 把全部 15 个标准化候选一起放入。结果显示信息准则并不奖励“越复杂越好”：全 15 变量 AIC=129.218，虽略优于零模型的 130.329，却比 M1 的 112.002 高 17.216；表观 AUC 虽升至 0.838，但比 M1 仅高 0.036，代价是多用 14 个参数，信息准则明显变差。",
    )
    model_rows = []
    for r in models.itertuples(index=False):
        model_rows.append([r.model, str(int(r.n_predictors)), num(r.loglik, 3),
                           num(r.aic, 3), num(r.bic, 3), num(r.auc_apparent, 3)])
    add_table(
        doc,
        ["模型规格", "变量数", "对数似然", "AIC", "BIC", "样本内 AUC"],
        model_rows,
        widths_cm=[5.05, 1.55, 2.25, 2.2, 2.3, 2.65],
        caption="表 7",
        title="候选 Logit 规格的比较（n=243，事件=18）",
        font_size=7.8,
        header_size=7.8,
        align=["left", "center", "right", "right", "right", "right"],
        source="注：M1—M6 均用极大似然；对数似然越大越好，AIC/BIC 越小越好。M1 的 BIC=118.988、AIC=112.002 均为候选规格中最低。AUC 为样本内表观值，不能当作样本外预期。",
    )
    add_p(
        doc,
        f"此外，从全 15 变量模型出发做双向逐步筛选：AIC 准则保留 {step.loc[step.criterion=='AIC','selected'].iloc[0].replace('z_','')}，BIC 准则也保留 {step.loc[step.criterion=='BIC','selected'].iloc[0].replace('z_','')}。两种不同复杂度的惩罚得到同一个单变量，且单变量 M1 的 AIC/BIC 在所有设定中最低；因此最终主模型定为 **Dₜ ~ lag_log_volume**。这并不表示振幅、波动率或 OBV 毫无信息——它们与成交量高度共线，只是条件于成交量后在本样本中没有足够增量。",
    )
    heading(doc, "5.3　主模型的估计结果与经济解释", 2)
    add_p(
        doc,
        "原始尺度模型为 **logit(pₜ)=−38.370+1.969×ln(Volumeₜ₋₁)**；等价地，pₜ=1/(1+e^−ηₜ)，ηₜ=−38.370+1.969×ln(Volumeₜ₋₁)。截距的绝对值很大，是因为 ln(Volume) 的样本均值约 17.94，而非成交量接近零；不要把 −38.37 直接解读为“初始违约概率的 logit”或对截距做孤立的实际解释。",
    )
    coef_rows = []
    for r in coefs.itertuples(index=False):
        if pd.isna(r.odds_ratio):
            coef_rows.append(["截距 β₀（原始尺度）", num(r.estimate, 3, True), num(r.std_error, 3),
                              num(r.z_value, 2), fmt_p(r.p_value, 2), "—", "—"])
        else:
            name = "β₁：ln(Volumeₜ₋₁)（原始尺度）" if "lag_" in r.parameter else "β₁：z(log_volume)（每 +1 SD）"
            ci = f"{num(r.or_ci_low, 3)}—{num(r.or_ci_high, 3)}"
            coef_rows.append([name, num(r.estimate, 3, True), num(r.std_error, 3),
                              num(r.z_value, 2), fmt_p(r.p_value, 2), num(r.odds_ratio, 3), ci])
    add_table(
        doc,
        ["参数", "估计", "标准误", "z", "p", "优势比 OR", "OR 95%CI"],
        coef_rows,
        widths_cm=[4.55, 1.75, 1.75, 1.45, 2.0, 2.1, 2.5],
        caption="表 8",
        title="一元 Logit 主模型：原始尺度与标准化尺度",
        font_size=7.75,
        header_size=7.8,
        align=["left", "right", "right", "right", "center", "right", "center"],
        source="注：普通极大似然 SE 与 Wald z，未作稳健或聚类调整，也未做多重比较；这里 p 值仅作建模描述。原始尺度 OR 指 ln(Volume) 每增加 1 个对数单位；标准化 OR 指相对样本均值每增加 1 个标准差。",
    )
    add_p(
        doc,
        f"从原始尺度看，ln(Volume) 的斜率 **+{num(coefs.iloc[1].estimate,3)}**（SE={num(coefs.iloc[1].std_error,3)}，z={num(coefs.iloc[1].z_value,2)}，p={fmt_p(coefs.iloc[1].p_value)}）；OR={num(coefs.iloc[1].odds_ratio,3)}，其 95%CI 为 {num(coefs.iloc[1].or_ci_low,3)}—{num(coefs.iloc[1].or_ci_high,3)}，不跨 1。换成标准化尺度，β={num(coefs.iloc[2].estimate,3)}，OR={num(coefs.iloc[2].odds_ratio,3)}（95%CI {num(coefs.iloc[2].or_ci_low,3)}—{num(coefs.iloc[2].or_ci_high,3)}），即前一交易日成交量每高出均值一个标准差，违约优势约乘 3.08。成交量翻倍对应 ln 增加 ln2，预测概率的 logit 增加 1.969×0.693=1.365，违约优势约变成 3.92 倍。",
    )
    add_p(
        doc,
        "用拟合曲线可把系数换成概率：在样本中位对数成交量约 17.922 处，预测违约概率约 4.40%；若成交量翻倍（ln 增加 0.693），预测概率约升至 15.27%。这是模型在观测范围内的映射，不是“成交量翻倍必然使违约概率增加10.9个百分点”的因果效应，也不代表所有高成交量日都会违约——预测概率最高的一日（2026-01-20，ln Volume=19.628）当日实际并未违约。",
    )
    add_figure(
        doc, FIG / "fig4_logit_probability_curve.png", 15.7,
        "图 5", "主 Logit 的预测概率曲线与违约标签",
        source="数据来源：outputs/logit_predictions_insample.csv、logit_curve_data.csv。点为 243 个目标日（纵向轻微抖动便于分开重叠点），曲线为极大似然拟合；红线为实际违约日。概率轴为线性，因此 logistic 曲线呈上凸后加速形态。",
    )
    heading(doc, "5.4　拟合质量：有区分力，但不是高精度预测器", 2)
    add_p(
        doc,
        f"主模型的样本内 AUC={num(M['AUC_apparent'],4)}，意味着随机抽一个违约日与一个非违约日，模型给前者的违约概率更高，约有 {pct(M['AUC_apparent'])} 的机会；AUC=0.5 是无区分力的随机排序。McFadden R²=1−ℓ_model/ℓ_null={num(M['mcfadden_r2'],4)}，属于中小幅提升；Brier 分数={num(M['Brier'],4)}，相对始终预测基准违约率 7.41% 的 Brier 分数有约 {pct(M['Brier_skill_vs_base'],2)} 的改善（Brier skill）。这些数值都只是同一 243 日样本内的拟合摘要，且模型的自变量选择、标准化与显著性都使用了这 243 日，因此 AUC 与 p 值带有选择偏差，不能作为未来一年的保证。",
    )
    add_p(
        doc,
        f"模型没有做概率校准的独立检验，也没有使用 class weighting、惩罚回归或集成树。AUC 是排序指标，对阈值不敏感；如果未来要把概率直接用于资本或警报阈值，还需要检查校准（例如按预测概率十等分的实际违约率）和代价敏感的阈值选择。本报告在附录工作簿中保留 logit_predictions_insample.csv 与 logit_calibration_deciles.csv，便于第 4 题 ROC/CAP 评估继续使用。",
        align=WD_ALIGN_PARAGRAPH.LEFT,
    )
    page_break(doc)


def build_section6(doc) -> None:
    heading(doc, "06　结论、局限与下一题接口", 1)
    add_lead(
        doc,
        "第 3 题的两个模型都已经可复算：一个输出逐日 VaR 与违约标记，另一个输出用前一日技术指标解释违约概率的 Logit。最值得提交的结论不是某个看起来很高的 AUC，而是把“总体覆盖—时段稳定—变量增量—样本外验证”分开看。",
    )
    heading(doc, "6.1　三条结论", 2)
    add_bullet(
        doc,
        f"**VaR 覆盖率总体不拒绝，但不能松口气。** 18/243=7.41% 较 5% 高约 48%，Kupiec p=0.107、Christoffersen 独立性与条件覆盖均不拒绝原假设；这是一个点估计偏高、统计功效有限、需要继续监测的模型。2026 年 1—7 月的 18 次违约与 8 月后的 0 次强烈提示条件波动变化的遗漏。",
    )
    add_bullet(
        doc,
        "**可预测性主要来自异常成交量，不是复杂指标堆叠。** 一元 Logit 的昨日 ln(成交量) 系数显著为正，OR 约 7.16/对数单位、3.08/标准差；单变量 AUC=0.802。KDJ 等经典震荡指标单变量 AUC 接近 0.5—0.57；多变量并未降低 AIC，AIC/BIC 逐步筛选只留成交量。",
    )
    add_bullet(
        doc,
        "**模型是解释与排序原型，不是已通过独立检验的交易信号。** 该 Logit 在同一目标年上筛选并估计，AUC=0.802、Brier skill≈9.9%都属表观拟合；只有 18 个正例，最多支持 1—3 个参数。若用 p 作为预警阈值，必须先在滚动或留出窗口上评估 ROC、CAP、校准与决策成本，不能直接拿本报告的表内数字外推。",
    )
    heading(doc, "6.2　局限", 2)
    add_bullet(
        doc,
        "**单标的、单年、单日频率。** 243 个预测日只覆盖国电南瑞 2025-12-01 至 2026-12-01，不能代表其他股票、市场压力期或更长年末；VaR 只做 1 日持有期，未做 √h 或重叠多日外推。",
    )
    add_bullet(
        doc,
        "**Weibull 是简化左尾。** 它只对负收益的幅度建模，忽略零点的离散质量之外的日内路径、隔夜跳空与极端事件的序列相关；252 日等权窗口对近期变化反应偏慢。中后期阈值升高可能部分是样本内波动滞后，不能只凭回测结果认定最优窗长。",
    )
    add_bullet(
        doc,
        "**样本内建模与选择偏差。** 15 个候选指标、标准化参数、最终 β 与 AUC 都看了全部 243 日；标准 Wald p 假设样本大、独立同分布，未做 Newey–West/HAC、聚类或惩罚。高成交量与后续违约是相关而非因果：可能是波动、信息事件或市场状态共同驱动。",
    )
    add_bullet(
        doc,
        "**价格与日历细节。** high/low 的复权是用 close_tr/close 近似统一缩放；未考虑停牌、涨跌停、流动性、交易成本、公司公告与宏观变量。若未来用于风险管理，需检查真实可实现的价格时点与数据质量。",
    )
    heading(doc, "6.3　第 4 题的接口与优先改进", 2)
    add_p(
        doc,
        "本报告已经产出第 4 题可直接读取的 prediction 表（日期、真实违约 y、前一交易日量能与最终预测概率）以及 15 个原始候选指标和系数。下一步评估时，最低要求是报告 ROC 曲线、AUC 的置信区间与 CAP 曲线及 CAP 比率，并说明分类阈值；更重要的改进是**先定评估协议再选模型**：用时间序列滚动/扩展窗口或留出期重新拟合标准化与 Logit，避免全样本选择后再报同一年的 AUC。",
    )
    add_p(
        doc,
        "模型改进方向按优先级排列：（1）对 VaR 用 EWMA/GARCH 更新波动，再对标准化残差拟合 Weibull/EVT，直接针对 1—7 月低估与 8 月后偏保守；（2）对 Logit 加入成交量的非线性或衰减变换、波动滞后，及类别不平衡下的阈值成本，但控制参数个数；（3）用嵌套时间外推比较 M1、M2、全变量与正则化 Logit 的 ROC、CAP、Brier 与校准；（4）对 VaR 多窗长（126/252/504 日）和置信水平做敏感性分析。这里列出的是下一步实验设计，不是已由本报告验证的改进收益。",
    )
    add_callout(
        doc,
        "最终判断",
        [
            "**VaR 可用作风险仪表盘，Logit 可用作成交量预警原型；两者都没有达到可直接真实资金使用的程度。** 最有价值的发现是前一交易日成交量的放大对违约有稳定且显著的正向关联，而经典震荡指标并没有提供同等区分力。下一页的任务是把这种表内区分力放到真正的样本外评估中去。",
        ],
    )
    page_break(doc)


def build_appendix(doc) -> None:
    heading(doc, "附录　复现、文件索引与 AI 工具声明", 1)
    add_p(
        doc,
        "本报告的全部数值、检验与图形由 **R 4.6.1** 的 task3/run_task3.R 生成。脚本读取课程原始 CSV，自动定位相对路径，运行依赖 data.table、ggplot2、scales；数值优化不依赖第三方统计包。报告排版与 Excel 格式化由 Python 读取 R 输出完成，不重新计算或改动 R 的估计值。",
    )
    heading(doc, "A.1　一键复现与主要输出", 2)
    add_p(
        doc,
        "在 final_task 目录执行：Rscript --vanilla task3/run_task3.R。生成 outputs/ 与 figures/ 后可运行 python task3/reporting/build_report.py 和 python task3/reporting/build_excel.py 重建本报告与明细工作簿。原始数据保持不变；所有派生文件均在 task3 目录。",
        align=WD_ALIGN_PARAGRAPH.LEFT,
    )
    items = [
        "**VaR 主表：** outputs/var_forecast.csv（243 行逐日预测：日期、收益、损失、窗口起止、252日窗口、负收益日数、π、k、λ、对数似然、收敛码、条件尾概率、VaR95、违约标签、超出损失）。",
        "**参数与回测：** outputs/var_parameter_summary.csv（参数分位与均值）、outputs/var_backtest_tests.csv（违约次数、Kupiec/Binomial/Christoffersen 统计量与转移计数）、outputs/monthly_defaults.csv（月度违约）。",
        "**特征与模型：** outputs/technical_features_daily.csv（1007行×全部指标）、outputs/feature_dictionary.csv、outputs/logit_model_data.csv（243行建模数据）、outputs/univariate_logit_screening.csv、outputs/logit_model_comparison.csv、outputs/logit_stepwise_selection.csv。",
        "**主模型与可选预测：** outputs/logit_final_coefficients.csv、outputs/logit_final_metrics.csv、outputs/logit_predictions_insample.csv（含 pred_prob 与标签，供第4题评价）、outputs/logit_calibration_deciles.csv、outputs/logit_curve_data.csv。",
        "**图形：** figures/fig1_var_forecast.png、fig2_rolling_parameters.png、fig3_monthly_defaults.png、fig4_logit_probability_curve.png、fig5_univariate_auc.png。均为 R 直接导出的 PNG，不是屏幕截图。",
        "**提交件：** task3/第3题_国电南瑞滚动VaR与违约Logit模型报告.docx（本报告）、同名 PDF、task3/第3题_国电南瑞滚动VaR与违约Logit结果.xlsx、task3/run_task3.R、task3/README.md。",
    ]
    for item in items:
        add_p(
            doc, "•  " + item, size=9.35, indent=False,
            align=WD_ALIGN_PARAGRAPH.LEFT, line_spacing=1.30, space_after=3,
        )
    heading(doc, "A.2　核心口径速查", 2)
    add_p(
        doc,
        "原始行情读取后先丢弃 2026-12-01 之后的记录；筛选 600406 后保留 1,007 行，时间从 2022-10-10 至 2026-12-01。日简单收益 rₜ=close_trₜ/close_trₜ₋₁−1，首个价格无前值故首行收益缺失；目标期 243 个预测日对应 243 个收益。VaR 窗口每日向前滚动 1 个交易日，窗口长度 252 个完整收益；负收益日才进入 Weibull 似然。违约严格用 Lₜ>VaR，不是≥。Logit 的 y 与 VaR 违约标签完全同一列，所有 lag 特征取自 t−1；标准化参数使用 243 个建模日。所有区间与检验为双边 5% 显著性（除单边上尾的二项概率注明外），年化并非第3题要求，未把日 VaR 乘 √252 当作多日监管数字。",
        align=WD_ALIGN_PARAGRAPH.LEFT,
    )
    page_break(doc)
    heading(doc, "A.3　AI 工具使用声明（可直接写入作业）", 2)
    add_callout(
        doc,
        "具体工具与边界",
        [
            "本次任务中，AI 工具具体为 **DeepSeek Harness 中的 deepseek-flash 模型**，用于辅助编写、调试 R 统计与绘图代码，以及协助整理报告结构、文字和排版。数据读取、参数估计、检验、预测与图表数值均由 R 4.6.1 脚本实际运行产生；Python 只进行排版与文件导出。作者已对脚本、结果表、图形和结论进行核对，并对最终报告内容负责。",
        ],
        fill_color="F1F4F8",
        accent=NAVY2,
    )
    add_small_note(
        doc,
        "免责声明：本报告为 R 语言课程作业与统计研究，仅供学习交流，不构成证券研究报告、投资建议、估值意见或任何收益承诺。模型没有做样本外校准，真实使用前必须完成独立验证。",
        size=8.3, before=5, after=0,
    )


def build_code_appendix(doc) -> None:
    page_break(doc)
    heading(doc, "附录B　R 语言完整源代码", 1)
    add_p(
        doc,
        "以下为 task3/run_task3.R 的源文件全文，由排版脚本按当前提交的脚本逐行读入；它也是生成第3题全部数值、检验与图形的实际代码。文件采用 UTF-8 编码，可在 RStudio 中直接打开，或在 final_task 目录用 Rscript 运行。",
        align=WD_ALIGN_PARAGRAPH.LEFT,
    )
    add_small_note(
        doc,
        "代码颜色与底纹仅为阅读辅助。核心过程：读取并截取 600406 → 计算收益/振幅 → 构造 15 个技术指标 → 252 日滚动 Weibull VaR → 违约与 Kupiec/Christoffersen 回测 → 时点对齐的 Logit 筛查与比较 → 五张图导出。",
        size=8.1, before=2, after=7,
    )
    code_text = (TASK_DIR / "run_task3.R").read_text(encoding="utf-8")
    for line in code_text.splitlines():
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(0); pf.space_after = Pt(0); pf.line_spacing = 0.96
        pf.left_indent = Cm(0.08); pf.right_indent = Cm(0.03)
        ppr = p._p.get_or_add_pPr()
        shd = OxmlElement("w:shd"); shd.set(qn("w:fill"), "F7F9FC"); ppr.append(shd)
        run = p.add_run(line if line else " ")
        set_run_font(run, size=7.2, color="1D2733", name="Consolas")
        run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")


def main() -> None:
    doc = Document()
    section = doc.sections[0]
    setup_document(doc, section)
    props = doc.core_properties
    props.title = "国电南瑞（600406）滚动Weibull VaR与违约Logit模型"
    props.subject = "R语言期末大作业 第3题"
    props.author = "R语言期末大作业"
    props.keywords = "国电南瑞,600406,Weibull,VaR,违约,Logit,成交量,滚动窗口"
    props.comments = "数值由 task3/run_task3.R 生成；Python仅排版。"
    setup_cover(doc)
    page_break(doc)
    build_executive_summary(doc)
    build_section1(doc)
    build_section2(doc)
    build_section3(doc)
    build_section4(doc)
    build_section5(doc)
    build_section6(doc)
    build_appendix(doc)
    build_code_appendix(doc)
    doc.save(OUT_DOCX)
    print(f"Saved: {OUT_DOCX}")


if __name__ == "__main__":
    main()
