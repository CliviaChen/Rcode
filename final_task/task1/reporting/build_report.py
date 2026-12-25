"""Build the final Word report for task 1 from the completed R outputs."""
from __future__ import annotations

from pathlib import Path
import math

import numpy as np
import pandas as pd
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.shared import Cm, Pt

from docx_helpers import (
    ALT, BRICK, CREAM, FONT, GOLD, GRID, MUTED, NAVY, NAVY2, NEG, POS, TEAL,
    TEAL_LIGHT, TEAL_PALE, TEXT, WHITE, add_bullet, add_callout, add_figure,
    add_lead, add_math, add_p, add_small_note, add_table, add_table_caption,
    heading, page_break, rgb, set_cant_split, set_cell_border, set_cell_margins,
    set_col_widths, set_repeat_header, set_run_font, set_table_borders,
    set_table_fixed, setup_document, shade_cell, add_spacer,
)
from report_common import FIGURE_DIR, OUTPUT_DIR, TASK_DIR, compute_final_week, load_output


OUT_DOCX = TASK_DIR / "第1题_量化选股策略分析报告.docx"
MINUS = "−"


# ---------- formatting helpers ----------
def pct(x: float, digits: int = 2, signed: bool = False) -> str:
    v = float(x) * 100.0
    if not math.isfinite(v):
        return "—"
    sign = "+" if v > 0 and signed else (MINUS if v < 0 else "")
    return f"{sign}{abs(v):.{digits}f}%"


def pp(x: float, digits: int = 2) -> str:
    """A decimal return contribution -> percentage points, with sign."""
    v = float(x) * 100.0
    sign = "+" if v > 0 else (MINUS if v < 0 else "")
    return f"{sign}{abs(v):.{digits}f} pp"


def num(x: float, digits: int = 3, signed: bool = False) -> str:
    value = float(x)
    sign = "+" if value > 0 and signed else (MINUS if value < 0 else "")
    return f"{sign}{abs(value):.{digits}f}"


def code6(x) -> str:
    return str(x).split(".")[0].zfill(6)


def compact_code(x) -> str:
    return str(x).replace(".0", "")


def setup_cover(doc, perf, week):
    # Top navy band.
    band = doc.add_table(rows=1, cols=1)
    band.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_fixed(band)
    bc = band.cell(0, 0)
    bc.width = Cm(16.8)
    shade_cell(bc, NAVY)
    set_cell_margins(bc, top=105, bottom=105, left=150, right=150)
    p = bc.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run("R 语言期末大作业　·　第 1 题　　/　　QUANTITATIVE EQUITY RESEARCH")
    set_run_font(r, size=9, bold=True, color=TEAL_LIGHT)
    band.rows[0].height = Cm(0.95)
    band.rows[0].height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST

    add_spacer(doc, 8)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    r = p.add_run("横截面八因子")
    set_run_font(r, size=31, bold=True, color=NAVY)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.0
    r = p.add_run("量化选股策略")
    set_run_font(r, size=31, bold=True, color=NAVY)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.16
    r = p.add_run("滚动 Rank-IC 加权　·　前 20% 市值加权　·　双边各 0.10% 交易成本")
    set_run_font(r, size=12.2, bold=True, color=TEAL)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run("全样本取得正收益，最终一周亏钱。本报告把收益来源、交易成本与代价同时摊开。")
    set_run_font(r, size=9.8, italic=True, color=MUTED)

    deco = doc.add_paragraph()
    deco.paragraph_format.space_before = Pt(2)
    deco.paragraph_format.space_after = Pt(10)
    deco.paragraph_format.line_spacing = 1
    from docx_helpers import set_paragraph_bottom_border
    set_paragraph_bottom_border(deco, color=GOLD, size=18, space=2)

    # 2 x 2 result cards.
    cards = [
        ("全样本累计净收益", pct(perf.loc["strategy", "total_return"]), "2024-01-12 → 2026-12-11　·　年化 " + pct(perf.loc["strategy", "annualized_return"]), BRICK, "FFF5EF"),
        ("全样本夏普比率", num(perf.loc["strategy", "sharpe"], 3), "无风险利率 0　·　年化波动 " + pct(perf.loc["strategy", "annualized_vol"]), TEAL, TEAL_PALE),
        ("全样本最大回撤", pct(perf.loc["strategy", "max_drawdown"]), "2024-10-08 → 2025-04-07　·　Calmar " + num(perf.loc["strategy", "calmar"], 3), NAVY2, "F1F4F8"),
        ("最终一周净收益", pct(week["net_return"]), "2026-12-02 → 12-11　·　毛收益 " + pct(week["gross_return"]), BRICK, "FFF5EF"),
    ]
    t = doc.add_table(rows=2, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_fixed(t)
    for idx, (lab, val, sub, vcolor, bg) in enumerate(cards):
        cell = t.cell(idx // 2, idx % 2)
        shade_cell(cell, bg)
        set_cell_margins(cell, top=115, bottom=105, left=150, right=110)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.line_spacing = 1.05
        r = p.add_run(lab)
        set_run_font(r, size=8.6, bold=True, color=MUTED)
        p = cell.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(val)
        set_run_font(r, size=23, bold=True, color=vcolor)
        p = cell.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.05
        r = p.add_run(sub)
        set_run_font(r, size=8.0, color=MUTED)
        set_cell_border(cell, top={"val": "single", "sz": 6, "color": vcolor, "space": 0})
    for row in t.rows:
        row.height = Cm(2.75)
        row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
    set_col_widths(t, [8.4, 8.4])

    add_spacer(doc, 8)
    # Absolute dates and metadata.
    meta = [
        ("评估基准日", "2026-12-01", "最新可用信号日", "2026-11-30"),
        ("最终持有期", "2026-12-02 至 2026-12-11", "时间跨度", "8 个交易日（含首尾）"),
        ("样本区间", "2024-01-12 至 2026-12-11", "日收益观测", "704 个交易日"),
        ("数据与实现", "沪深300样本股（给定300只）· R 4.6.1", "报告完成", "2026-12-24"),
    ]
    mt = doc.add_table(rows=len(meta), cols=4)
    mt.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_fixed(mt)
    for i, (l1, v1, l2, v2) in enumerate(meta):
        for j, (txt, is_label) in enumerate([(l1, True), (v1, False), (l2, True), (v2, False)]):
            c = mt.cell(i, j)
            set_cell_margins(c, top=65, bottom=65, left=70, right=70)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(txt)
            set_run_font(r, size=8.2 if is_label else 9.1, bold=is_label, color=MUTED if is_label else NAVY2)
            if j in (0, 2):
                shade_cell(c, TEAL_PALE)
            else:
                shade_cell(c, WHITE)
            set_cell_border(c, bottom={"val": "single", "sz": 4, "color": GRID})
    set_col_widths(mt, [2.3, 5.75, 2.45, 6.3])
    add_spacer(doc, 7)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run("核心判断　")
    set_run_font(r, size=8.5, bold=True, color=GOLD)
    r = p.add_run("策略更像“随近期 IC 切换风格的量化配置”，而不是一台稳定的选股印钞机。")
    set_run_font(r, size=9.1, bold=True, color=NAVY2)


def build_executive_summary(doc, perf, week):
    heading(doc, "执行摘要", 1)
    add_lead(
        doc,
        "本报告严格使用题目给定的八个因子与原始日线、换手、股本及资金流字段，采用用户确认的“滚动 Rank-IC 加权的横截面评分模型”。在每个调仓日，只用信号日收盘及以前已经实现的 21 个日度 Rank-IC 为八因子赋予可正可负的权重，买入综合得分最高的 20% 股票，按入场日总市值加权，持有至信号日后第 9 个交易日收盘。",
    )
    add_p(
        doc,
        "本报告同时回答三个问题：**谁入选了最终前20%？这份策略在历史、尤其是最终一周表现如何？它为什么赚钱，又怎样才能做得更好？** 所有收益指标均计入买入与卖出各 0.10% 的交易成本。",
    )

    heading(doc, "三条主结论", 2)
    add_p(
        doc,
        f"**① 全样本是正的，但不是稳定的统计 alpha。** 2024-01-12 至 2026-12-11，策略累计净收益 **{pct(perf.loc['strategy','total_return'])}**、年化 **{pct(perf.loc['strategy','annualized_return'])}**、夏普 **{num(perf.loc['strategy','sharpe'],3)}**、最大回撤 **{pct(perf.loc['strategy','max_drawdown'])}**。它领先三个对照，但年化波动达 **{pct(perf.loc['strategy','annualized_vol'])}**；对全员市值加权的年化 alpha 为 12.17%（t=1.14，p=0.254），在常规标准误下不显著。",
    )
    add_p(
        doc,
        f"**② 最终一周亏钱。** 2026-12-02 收盘买入、2026-12-11 收盘卖出，**毛收益 {pct(week['gross_return'],3,signed=True)}，扣双边各 0.10% 费用后的净收益 {pct(week['net_return'],3,signed=True)}**，成本拖累 {abs(week['cost_drag'])*100:.3f} 个百分点。8 个日变化的年化波动 {pct(week['annualized_vol'],3)}、年化夏普 {num(week['annualized_sharpe'],3)}、周内最大回撤 {pct(week['week_max_drawdown'],3)}，正收益日 3/8。由于仅 8 个观测，这些年化数字只能描述当期，不能外推。",
    )
    add_p(
        doc,
        "**③ 盈利更像承担风格与集中度风险所得，而不是八因子持续、均衡地选牛股。** 全样本中，昨日振幅、十日振幅、昨日换手与十日累计换手的平均 Rank-IC 为负，模型多数时候反向利用这些因子；但八个因子的预测关系会换方向，策略靠滚动加权追逐近期有效的方向。85 个已建仓期的胜率为 55.3%，最强 5 期的净收益均超过 6.7%，其中三期集中在 2025 年 8 至 10 月；仅在机械连乘的诊断意义下把最强 5 期剔除，其余 80 期累计只剩约 **+0.60%**。最终周则相反：同一批 60 只股票等权毛收益为正，但市值加权把近半资金压在五只下跌的大盘股上，最终亏损。",
    )

    add_callout(
        doc,
        "一句话结论",
        [
            "**历史全样本：正收益、较高波动、集中度高。最终一周：亏损。** 策略的可取之处在于把因子方向交给滚动已实现 IC 决定，并用真实成本逐日核算；最大风险在于它追逐近期有效的风格，集中押注少数大市值股，且超额收益的统计显著性不足。"
        ],
    )
    page_break(doc)


# ---------- 01 研究设计 ----------
def build_section1(doc, perf):
    heading(doc, "01　研究设计与时间口径", 1)
    add_lead(
        doc,
        "在开始算因子之前，先固定“今天”“昨日”“最近十天”和“持有一星期”的绝对含义。量化研究中最容易发生的错误，是让不同的人在不同日子对同一句话作出不同的时间解释；本报告把所有相对时间都锚定在 2026-12-01。",
    )
    heading(doc, "1.1　把相对时间锚定到绝对日期", 2)
    add_p(
        doc,
        "题目中的持有期不是自然周，也不是“从今天买、下周今天卖”。按本作业的全局时间规则，**“今天”为 2026-12-01，“昨日”为 2026-11-30，“最近 10 天”为截至昨日的 10 个交易日 2026-11-17 至 2026-11-30（含首尾）。** 最终持有期为 2026-12-02 至 2026-12-11，中间共有 8 个交易日。",
    )
    add_p(
        doc,
        "由于题目把成交价指定为收盘价，最终信号必须在最后一个可用信号日——2026-11-30 收盘——生成，在下一交易日之后、即 **2026-12-02 收盘执行买入**，并于 **2026-12-11 收盘执行卖出**。回测的成交价与日终估值统一采用 close_tr（连续复权总收益价），它保留当日官方涨跌幅并把分红送转留在组合内，不是另行构造的盘中价。这样做同时满足两个条件：因子只使用 11-30 及以前的数据；成交不使用信号日当天尚未形成的未来价格。历史上每一个调仓日都沿用同一套相对时点，而不是仅在最终一期特殊处理。",
    )
    add_table(
        doc,
        ["阶段", "绝对日期 / 规则", "对本题的含义"],
        [
            ["评估基准日", "2026-12-01（周二）", "报告所称的“今天”；不参与任何选股计算。"],
            ["最新可用信号日", "2026-11-30（周一）收盘", "“昨日”；最终因子、IC 权重和评分只能用到此日。"],
            ["最近 10 天", "2026-11-17 至 11-30，10 个交易日", "不是 10 个自然日；窗口按交易日回溯。"],
            ["最终买入", "2026-12-02（周三）收盘", "信号日 t 后第 2 个交易日 t+2，按当日收盘价成交。"],
            ["最终卖出", "2026-12-11（周五）收盘", "信号日 t 后第 9 个交易日 t+9，按当日收盘价成交。"],
            ["持有一星期", "2026-12-02 至 12-11，8 个交易日", "含首尾 8 个交易日，约 7 个收盘到收盘的收益间隔。"],
        ],
        [3.15, 5.05, 8.4],
        caption="表 1",
        title="第 1 题的时间口径与最终一期执行安排",
        source="注：日期均为数据中的实际交易日。因子日 t、持有标签和实际成交共用同一交易日历。",
        font_size=8.35,
        bold_rows={1, 4, 5},
        row_fills={1: "F6F9F8"},
        align=["left", "center", "left"],
    )

    heading(doc, "1.2　样本、字段与数据质量", 2)
    add_p(
        doc,
        "原始数据是老师提供的沪深 300 成分股日线、股本及主力资金净流入面板，文件共 **303,806 行 × 21 列、300 只股票、1,021 个交易日（2022-10-10 至 2026-12-21）**，股票代码与交易日没有重复键。原文件把样本延伸到 2026-12-21，但报告只允许测试到 12-11；R 程序读入后立即丢弃 12-11 之后的记录，分析实际使用 **302,006 行、1,015 个交易日（2022-10-10 至 2026-12-11）**。其中 292 只股票覆盖全部 1,015 行，另外 8 只的起始日期较晚，历史长度 249 至 985 行；每只股票在自身样本内的交易日连续。晚上市或后段不足 60 日均线历史的股票自动不进入当日有效因子横截面，不为凑足 300 只而向上填充。",
    )
    add_p(
        doc,
        "核心输入包括开盘、最高、最低、收盘、前收盘、成交量、成交额、换手率、总股本、主力净流入和官方涨跌幅等原始字段。**总市值没有直接给出，本报告用“成交额 ÷ 成交量 × 总股本”计算**。因此它是日度成交均价口径的市值代理，不是使用精确发行股本或自由流通市值的指数供应商口径；题目若没有提供另一个市值字段，这一点必须透明披露。成交额与成交量可能因单位口径产生缩放，但市值加权只依赖横截面相对大小，统一缩放不影响权重。",
    )
    add_p(
        doc,
        "交易日缺口会影响所有滚动窗口，因此先确认每只股票在自身样本内的交易日连续，再按股票计算；停牌等异常通过行情、成交量和信号有效性共同判断。缺失的因子值不填零、不用行业均值插补，因为填零会把“没有数据”误判为“低换手”或“低波动”。对于 8 只晚上市的样本，缺失来自尚未进入样本，属于结构性缺失。",
    )

    heading(doc, "1.3　严格的样本外与信息隔离", 2)
    add_p(
        doc,
        "最终规则在每个调仓日的因子方向、归一化参数和 IC 权重只依赖当时已经实现的信息。对任意信号日 t，模型仅使用 **IC 标签已在 t 前一日收盘实现**的观测，即因子日 d 满足 d+9 ≤ t−1。最后一个权重窗口截止日因此是 2026-11-17（对应标签 2026-11-30 收盘实现），而不是 2026-11-30 当天的新标签。本文把这一条件称为“模型知识的 9 日冷却带”。",
    )
    add_p(
        doc,
        "**2026-12-01 及之后的任何行情都没有进入最终因子或 IC 权重估计。** 12-01 的日收益只作为进入最终持有期前的上一日组合估值；最终测试从 12-02 收盘买入开始，到 12-11 收盘卖出结束。每个历史调仓日同样只用当日之前已经实现的 IC，不使用全样本均值或未来信息。需要区分的是：这些逐期权重是样本外生成，但“选择哪一种模型来展示”是研究者在本数据集上反复比较后的决定，因此仍可能有模型选择偏差，后文把它列为局限。",
    )


# ---------- 02 八因子 ----------
def build_section2(doc):
    heading(doc, "02　八个因子：从原始字段到可比较的信号", 1)
    add_lead(
        doc,
        "八个因子全部按题意构造，不引入额外的财务、情绪、行业或另类数据。它们分别描述价格动能/反转、波动、交易活跃度、均线位置和资金流。",
    )
    heading(doc, "2.1　原始字段如何进入八个公式", 2)
    add_p(
        doc,
        "设第 i 只股票在交易日 d 的原始最高价、最低价、前收盘价分别为 Hᵢ,d、Lᵢ,d、PreCloseᵢ,d，换手率为 Turnᵢ,d（原始字段 turn，单位为百分数），主力净流入为 MFᵢ,d（原字段 main_net_inflow_yuan，单位元），官方日涨跌幅为 pctChgᵢ,d（百分数）。close_tr 是数据说明中“按官方 pctChg 构造、用于稳定计算日收益和跨期收益的连续复权总收益价”；复权后的日内最高、最低价由 high×close_tr/close 与 low×close_tr/close 得到。以下公式中的“最近 10 天”均指包括因子日在内的最近 10 个交易日：在最终信号日即 2026-11-17 至 2026-11-30。昨日收益与昨日换手取最近一个已交易日前值，不把评估基准日 12-01 当成信号日。",
    )
    add_p(
        doc,
        "**股票收益必须考虑除权除息。** 本数据同时提供原始收盘价 close 与连续复权总收益价 close_tr。计算跨期收益、均线位置与调整后的十日高低点区间时使用 close_tr，使送转、分红不会制造虚假的暴跌或收益。证券账户的买入、卖出与日终估值也统一使用 close_tr 作为收盘总收益价口径，相当于把现金分红和送转再投资的收益留在组合内；它保留官方日涨跌幅，不改变成交日必须是收盘时点的要求。费用按买入前现金与卖出毛收入各 0.10% 计提。这样做的代价是 close_tr 不是券商委托界面上的原始报价，报告不把它冒充为实际下单价格；若只按不复权 close 交易且不处理分红，会在除权日低估总收益。",
    )
    add_table(
        doc,
        ["因子", "构造式（日度、股票 i、交易日 d）", "直观经济含义"],
        [
            ["昨日收益率", "pctChgᵢ,d / 100", "最近一个交易日的官方涨跌幅；在 A 股常带短期反转。"],
            ["最近 10 日收益率", "close_trᵢ,d / close_trᵢ,d−10 − 1", "多日价格趋势或超买超卖；比昨日收益更平滑。"],
            ["昨日振幅", "(Hᵢ,d − Lᵢ,d) / PreCloseᵢ,d", "最近一个交易日的日内价格区间相对前收盘的幅度。"],
            ["最近 10 日振幅", "maxₖ₌₀…₉(H_trᵢ,d−k) / minₖ₌₀…₉(L_trᵢ,d−k) − 1", "过去十个交易日复权最高点与最低点之间的区间幅度。"],
            ["昨日换手率", "Turnᵢ,d（原始 turn）", "最新交易活跃度与筹码交换速度。"],
            ["最近 10 日累计换手率", "Σₖ₌₀…₉ Turn_effᵢ,d−k；停牌日 Turn_eff=0", "过去十日的总交易活跃度；停牌按零贡献处理。"],
            ["股价与 60 日均线距离", "close_trᵢ,d / MA60ᵢ,d − 1；MA60ᵢ,d = (1/60) × Σₖ₌₀…₅₉ close_trᵢ,d−k", "相对中期趋势的偏离，正值表示在均线上方。"],
            ["最近 10 日资金净流入", "Σₖ₌₀…₉ MFᵢ,d−k", "过去十日主力资金净流入总额，方向可正可负。"],
        ],
        [3.15, 7.35, 6.1],
        caption="表 2",
        title="题目八个因子的操作化定义",
        source="注：所有窗口均包含因子日当天，按交易日历回溯而非自然日；EPS 为可选扩展，未进入本题的八因子评分。",
        font_size=8.15,
        align=["left", "left", "left"],
        bold_rows=set(),
    )
    add_p(
        doc,
        "这张表也明确了几个容易被误解的细节。第一，**昨日振幅不是波动率**，它是日内最高与最低之差相对前收盘的比例；**十日振幅也不是十个日振幅的平均**，而是十个交易日内复权最高价与最低价之间的区间幅度，信息更长、对单日跳空更敏感。第二，**十日累计换手率就是十项换手率相加**，其中停牌日明确按 0 计入，避免把暂停交易误读为高换手；除以 10 不改变横截面排名，本报告保留原始累计口径。第三，**60 日均线距离**使用截至 d 的 60 个 close_tr，包含 d 日、不预先扣掉，也不使用未来价格。第四，**昨日收益率**直接用数据中的官方 pctChg，和用 close_tr 计算的日收益是同一总收益口径；**资金净流入**是原始字段的 10 日滚动求和，不再做主力占比或流通盘调整。",
    )

    heading(doc, "2.2　缺失、标准化与极端值", 2)
    add_p(
        doc,
        "原始字段有少量缺失。对于长窗口因子，窗口内任一必要输入缺失，当日因子值就设为缺失；对短窗口因子则是最近若干项缺失即失效。缺失样本不参与当日 IC、排名和选股。每个调仓日只对当日有效股票计算因子排名，再转换为标准正态分位数：",
    )
    add_math(doc, "z(i,j,t) = Φ⁻¹( ( rank(i,j,t) − 0.5 ) / N(t) )", "（1）")
    add_p(
        doc,
        "其中 rank 为该股票第 j 个因子的截面升序秩，N(t) 为当日该因子有效股票数，Φ⁻¹ 是标准正态分位数函数。升序意味着“振幅更大、换手更高、昨日收益更高、资金净流入更多”获得更高的 z 分，而最终是正向还是负向贡献由下一节的 IC 权重决定。**标准化是逐日横截面进行的**，因此避免了跨时间的量纲差异，也减少极端值和缺失对可加总评分的干扰；没有用任何收益率标签去决定缩放参数。",
    )
    add_p(
        doc,
        "对极端值持保守态度：不永久删除极值记录，而是依靠日度排名和分位数变换限制单个观测对评分的支配。若从更学术的角度，振幅、换手率有时应做对数变换再看，但单调 log 变换不改变秩，故不会改变本模型的 IC 或选股结果。"
    )


# ---------- 03 模型与回测方法 ----------
def build_section3(doc, perf):
    heading(doc, "03　模型与回测：让权重从已实现的预测关系中来", 1)
    add_lead(
        doc,
        "用户确认的模型不是预先指定“低换手好”或“高动量好”的固定因子打分，而是让近期 IC 告诉我们哪个因子更会对、方向是什么。这样做的优点是承认风格会变化；代价是权重也会追涨杀跌，且小窗口 IC 噪声较大。",
    )
    heading(doc, "3.1　横截面标签与 Rank-IC", 2)
    add_p(
        doc,
        "对每一个交易日 d 和股票 i，持有标签为从 d+2 收盘买入到 d+9 收盘卖出的收益（信号在两个交易日后执行，绝不使用 t+1 开盘或 t+1 收盘的捷径）：",
    )
    add_math(doc, "R(i,d) = close_tr(i,d+9) / close_tr(i,d+2) − 1", "（2）")
    add_p(
        doc,
        "这里 d 是用于评估预测能力的因子日，不是实际调仓信号日。一个因子在某日的预测力用因子值与未来收益的 Spearman 秩相关系数衡量，即 IC：",
    )
    add_math(doc, "IC(j,d) = Spearman( f(j,d) , R(·,d) )", "（3）")
    add_p(
        doc,
        "由于标准化不改变秩，IC 实际上比较的是“某日谁的因子排得更高”是否对应“未来谁赚得更多”。正 IC 说明高因子值平均对应更高未来收益，负 IC 说明是反向指标。计算 IC 要求当日与未来均有有效观测且横截面非退化；整个面板中大多数日期通过，极少数缺失或不变样本自动不参与。",
    )

    heading(doc, "3.2　21 个已实现 IC 与冷却窗口", 2)
    add_p(
        doc,
        "对实际调仓信号日 t，只取因子日 d ≤ t−9 的最近 21 个有效 IC 观测。这个“−9”来自 d+9 是标签实现日：若 d+9 = t，则标签用了 t 日收盘的未来信息，不能拿来训练 t 日的股票评分，所以必须等到 d ≤ t−9。用公式表示，第 j 个因子在 t 日的权重是：",
    )
    add_math(doc, "w(j,t) = (1/21) × Σ q∈L₂₁(t) IC(j,q)", "（4）")
    add_p(
        doc,
        "其中 L₂₁(t) 表示截至 t−9 的最近 21 个有效 IC 因子日；因为个别日期 IC 无定义，它未必是 21 个连续交易日。权重可以是正数、负数或非常接近零，八个权重之和并不归一为 1；每个权重后面乘的是同尺度的标准正态 z 分数。经济解释是：**近期 IC 为正的因子给高分股票加分，近期 IC 为负的因子反过来给低因子值加分，IC 越接近零则越不重要。**", 
    )
    add_p(
        doc,
        "为什么不使用全样本平均 IC？因为那会把未来才知道的“好因子”泄漏到过去，回测看起来更好却不可交易。为什么不把权重强制归一化到和为 1？因为归一化不改变同一天各股票的排序，反而会掩盖信号强度；我们的评分只需要可加总、可比较，不需要解释为概率。",
    )

    heading(doc, "3.3　综合得分、选股与市值加权", 2)
    add_p(
        doc,
        "股票 i 在信号日 t 的最终得分是八个已标准化因子与滚动 IC 权重的点积：",
    )
    add_math(doc, "Score(i,t) = Σⱼ₌₁⁸ w(j,t) × z(i,j,t)", "（5）")
    add_p(
        doc,
        "**打分高的股票优先入选。** 对当日满足全部因子与价格有效条件的可投资股票池，按 Score 从高到低排序，取前 20%；遇到并列分数用股票代码作确定性排序，避免随机种子影响可复现性。入选只数按 floor(0.20×N) 向下取整；最终信号日 300 只有效，因此前 20% 是 **60 只**。这一排序是“预测收益率排序”在本模型下的具体实现：预测的是得分，不是保证未来收益；若一个因子近期 IC 为负，则低因子值可能得到更高预测分。",
    )
    add_p(
        doc,
        "入选股票按**入场日（t+2）的市值代理**加权。日线没有直接的总市值字段，因此用当日成交额 / 成交量 × total_share（总股本估计值）构造，再除以 1 亿元得到输出表中的 cap_yi；将同一天所有入选股票代理市值汇总后求权重。若停牌、买价缺失或不可成交，该股票从可投资组合中排除，权重在剩余可交易股票之间重新归一化。与等权对照相比，这一设计会使持仓集中在大盘股——这是结果的重要成因，也可能是风险来源。",
    )
    add_p(
        doc,
        "在具体成交日，如果入选股票 t+2 停牌、缺失有效市值或不可成交，我们不能假装能买入；它不纳入仓位，剩余权重重新归一化。如果按日历应在 t+9 卖出的股票恰逢停牌，则保留仓位，按最后可得价格估值，并推迟到复牌后的第一个正常交易日收盘卖出。R 的可交易性审计共记录 8 条事件：其中 2 次为买入日停牌（该股当期剔除），6 次为到期退出被顺延，停牌期间没有把持仓按停牌日价格卖出。组合不做空、不加杠杆、不借入现金，也不考虑证券出借、融券、做市冲击等额外收益。",
    )

    heading(doc, "3.4　执行日程、现金与买卖双边成本", 2)
    add_p(
        doc,
        "本回测按固定 8 个交易日的节奏生成调仓日历。第 k 期用信号日 t 的收盘数据打分，t+2 日收盘买入，t+9 日收盘卖出；下一个调仓信号落在下一块日历。正常情况下各期持仓不重叠，前一期 t+9 卖出后距下一期 t+10 买入留有一个交易日现金间隔。**停牌会打破这一简化**：6 笔到期退出被顺延，冻结的旧仓可能跨入后一期。实值引擎在该情形下只把当日已解冻的现金投入新组合，同时继续保留冻结旧仓并逐日估值，既不虚拟卖出，也不借入现金；因此这些稀少时段会有两个不同批次的持仓同时存在，而 backtest_periods.csv 的 net_return 只是该批可用现金的期间收益，不能机械相乘来代替日度净值。若某期没有可买股票或因子整列缺失，则保持空仓，下一块仍按日历继续，不把空仓期从路径中删除。",
    )
    add_p(
        doc,
        "初始资金标准化为 1.00。每次买入时，把可用现金的 **0.10%** 作为买入费用，剩余资金按权重买股；卖出所得为股票市值扣除卖出金额的 **0.10%**。组合日终按各股票当日有效 close_tr 估值。两种成本都进入现金流和份额计算，而不是只从年化收益表末尾减去一个数字：",
    )
    add_math(doc, "V_after_buy = C₀ × (1 − 0.001);　　C_after_sell = V_sell × (1 − 0.001)", "（6）")
    add_p(
        doc,
        "其他简化包括：允许在计算中持有小数份额，未模拟 A 股整数手和券商最低佣金；题目指定的双边各 0.10% 已完整进入现金流，未在此基础上额外加入冲击、滑点和流动性折价；无杠杆，因此没有融资利息。初始资金只是记账单位，不代表真实可复制的最小账户规模。这些简化使回测结果仍是“给定成本模型下的理想化执行”，实际摩擦更可能拖低而不是提高净收益。",
    )

    heading(doc, "3.5　基准、统计口径与归因框架", 2)
    add_p(
        doc,
        "为了让策略表现有参照，本报告并行计算四个组合。主策略是“前 20% × 市值加权”；对照一是“前 20% × 等权”，帮助区分选股得分与大盘股暴露的贡献；对照二是“全体有效样本 × 等权”，近似股票池平均；对照三是“全体有效样本 × 市值加权”，近似沪深 300 的市值结构。四者共用同样的入场/退出交易日程与费用，因此比较不受调仓频率或手续费处理差异干扰。",
    )
    add_p(
        doc,
        "日收益率 rₜ = Vₜ / Vₜ₋₁ − 1，年度化收益按 252 个交易日复利：年化收益 = (1 + 累计收益)^(252/T) − 1；年化波动为日收益样本标准差 × √252；**夏普比率 = 平均日收益 / 日收益标准差 × √252，无风险利率取 0**；最大回撤是任意历史高点到其后低点的最大净值跌幅（以正百分比绝对值表示）；Calmar = 年化收益 / 最大回撤。最终一周的夏普另按 8 个日变化计算，不能与全样本年化夏普混淆。",
    )
    add_p(
        doc,
        "盈利归因分三层。第一层看八个因子的平均 IC 与最终权重，识别模型在赚什么风格的钱；第二层看 85 期的分期收益及集中度，识别利润是不是靠少数阶段；第三层看最终一周 60 只股票的贡献分解，把组合亏损归结到仓位、个股毛收益和成本。归因只解释已实现结果，不把“某只股票赚了钱”误写成因果机制。",
    )


# ---------- 04 回测结果 ----------
def build_section4(doc, perf, alpha, years, week):
    heading(doc, "04　回测结果与最终一周实测", 1)
    add_lead(
        doc,
        "先看全样本，再看最终一周。全样本用 704 个日收益观察，回答“这套方法在三年里是否值得继续研究”；最终一周只用 8 个日变化，回答“按用户指定的 12-02 收盘买入、12-11 收盘卖出到底发生了什么”。两者不能互相替代。",
    )
    heading(doc, "4.1　全样本：正收益，但不是低风险套利", 2)
    label_map = {
        "strategy": "策略 · 前20%市值加权",
        "top_equal": "对照 · 前20%等权",
        "universe_equal": "对照 · 全员等权",
        "universe_cap": "对照 · 全员市值加权",
    }
    rows = []
    for key in ["strategy", "top_equal", "universe_equal", "universe_cap"]:
        r = perf.loc[key]
        rows.append([
            label_map[key], pct(r.total_return), pct(r.annualized_return),
            pct(r.annualized_vol), num(r.sharpe, 3), pct(r.max_drawdown),
            num(r.calmar, 3),
        ])
    add_table(
        doc,
        ["组合", "累计净收益", "年化收益", "年化波动", "夏普", "最大回撤", "Calmar"],
        rows,
        [4.25, 2.05, 1.95, 1.95, 1.45, 1.95, 1.55],
        caption="表 4",
        title="全样本风险收益（2024-01-12 至 2026-12-11，含双边各 0.10% 成本）",
        source="注：夏普无风险利率为 0；Calmar = 年化收益 / |最大回撤|；四个组合共用日历与成本假设。粗体为首行主策略。",
        font_size=8.15,
        align=["left", "right", "right", "right", "right", "right", "right"],
        bold_rows={0},
        row_fills={0: "FFF5EF"},
        cell_colors={(0, 1): BRICK, (0, 2): BRICK, (0, 4): TEAL, (0, 5): BRICK},
        row_height_cm=0.55,
    )
    add_p(
        doc,
        f"主策略从 1.00 变成 **{num(perf.loc['strategy','final_nav'],4)}**，三年约 2.93 年，累计收益 **{pct(perf.loc['strategy','total_return'])}**，折合年化 **{pct(perf.loc['strategy','annualized_return'])}**。它不是靠低波动取胜：年化波动 **{pct(perf.loc['strategy','annualized_vol'])}**，比全员等权的 {pct(perf.loc['universe_equal','annualized_vol'])} 高 5.06 个百分点，也高于前20%等权的 {pct(perf.loc['top_equal','annualized_vol'])}。夏普 {num(perf.loc['strategy','sharpe'],3)}，在四个组合中最高，但绝对水平只算中等；Calmar {num(perf.loc['strategy','calmar'],3)}，意味着每承受 1 单位最大回撤，对应约 0.98 单位年化收益。",
    )
    add_p(
        doc,
        f"主策略相对前20%等权多赚 {pct(perf.loc['strategy','total_return']-perf.loc['top_equal','total_return'])}，说明在这个样本里“按市值加权”并非拖累，反而比同分位等权更好；但它也承担更高的个股集中和大盘价值风格暴露。相对全员等权、全员市值加权，累计分别多 {pct(perf.loc['strategy','total_return']-perf.loc['universe_equal','total_return'])} 和 {pct(perf.loc['strategy','total_return']-perf.loc['universe_cap','total_return'])}，**超额主要发生在 2025 年以后，且路径不均匀**。单看最终净值会掩盖中途接近 18% 的回撤以及一段长时间不合格的风险控制。",
    )

    heading(doc, "4.2　逐年、净值与回撤：好年份很亮眼，坏阶段很真实", 2)
    year_map = {2024: "2024", 2025: "2025", 2026: "2026（至12-11）"}
    ykeys = ["strategy", "top_equal", "universe_equal", "universe_cap"]
    ycols = {"strategy": "策略：前20%市值加权", "top_equal": "前20%等权",
             "universe_equal": "全员等权", "universe_cap": "全员市值加权"}
    yrows = []
    for y in [2024, 2025, 2026]:
        vals = [year_map[y]]
        vals += [pct(float(years.loc[(years.calendar_year == y) & (years.portfolio == ycols[k]), "return"].iloc[0]), 2, True) for k in ykeys]
        yrows.append(vals)
    add_table(
        doc,
        ["年度", "策略", "前20%等权", "全员等权", "全员市值加权"],
        yrows,
        [2.7, 3.45, 3.45, 3.45, 3.45],
        caption="表 5",
        title="分年度净收益：强弱随年份切换",
        source="注：2024、2025 为各自完整自然年；2026 仅截至 12-11，不是全年。数值为区间内日收益复利。",
        font_size=8.6,
        align=["left", "right", "right", "right", "right"],
        cell_colors={(i, 1): POS if float(years.loc[(years.calendar_year==y)&(years.portfolio==ycols["strategy"]),"return"].iloc[0])>0 else NEG for i,y in enumerate([2024,2025,2026])},
    )
    add_p(
        doc,
        "**策略三年均为正：2024 年 +16.57%，2025 年 +20.48%，2026 年至12-11 +11.03%。** 但跑赢的参照对象在切换。2024 年它跑输前20%等权 1.91 个百分点、也略跑输全员市值加权；2025 年策略明显领先，2026 年在股票池下跌约 7% 的环境中仍取得两位数正收益。这说明它不是全天候 alpha，而更像一个能在一部分风格环境中放大收益、在另一些环境中落后于同类组合的择时打分器。",
    )
    add_figure(
        doc, FIGURE_DIR / "fig1_cumulative_wealth.png", 15.9,
        "图 1", "四个组合的累计净值路径（起点 1.00）",
        "数据来源：outputs/daily_nav.csv；已含双边费用。主策略在 2024 年较长一段时间落后于全员市值加权，2025 年下半年拉开差距。",
    )
    add_p(
        doc,
        f"累计净值曲线显示，主策略并非一路上行。最大回撤发生在 **{perf.loc['strategy','peak_date']} 至 {perf.loc['strategy','trough_date']}**：从阶段峰值回撤 **{pct(perf.loc['strategy','max_drawdown'])}**，幅度小于全员等权的 {pct(perf.loc['universe_equal','max_drawdown'])} 和前20%等权的 {pct(perf.loc['top_equal','max_drawdown'])}，但略大于全员市值加权（{pct(perf.loc['universe_cap','max_drawdown'])}）。回撤不是长期回本无望，而是需要耐心与风险预算；2025 年后半段才重新明显拉开差距。",
    )
    add_figure(
        doc, FIGURE_DIR / "fig2_drawdown.png", 15.7,
        "图 2", "日度净值回撤：峰谷比看下行的持续时间和深度",
        "数据来源：outputs/daily_nav.csv；回撤=当日净值/历史最高日收盘净值−1。图中每个连续下行段都按同一日度估值口径计算。",
    )

    heading(doc, "4.3　最终一周实测：从 12-01 收盘基础到 12-11 收盘", 2)
    add_p(
        doc,
        "最终持有期从 **2026-12-02 收盘买入**开始。为了显示第一天的买入费用如何进入净值，下面把 2026-12-01 收盘（买入前）的 1.568826 作为基础值，列出到最终卖出日的 8 个净值变化；这与 12-01 当天属于上一期的 +0.1063% 收益严格分开，后者不纳入最终一周统计。",
    )
    path = week["path"]
    event = {
        "2026-12-01": "基础：12-01 收盘，买入前",
        "2026-12-02": "t+2 收盘买入，扣买入费",
        "2026-12-03": "持仓",
        "2026-12-04": "持仓",
        "2026-12-07": "持仓；周内阶段高点",
        "2026-12-08": "持仓，回撤扩大",
        "2026-12-09": "持仓",
        "2026-12-10": "持仓；周内低点",
        "2026-12-11": "t+9 收盘卖出，扣卖出费",
    }
    wrows = []
    for _, rr in path.iterrows():
        dt = str(rr.date)
        if dt == "2026-12-01":
            wrows.append([dt, event[dt], "—", f"{rr.strategy_nav:.6f}", "—"])
        else:
            wrows.append([dt, event[dt], pct(rr.nav_change, 3, True), f"{rr.strategy_nav:.6f}", pct(rr.week_drawdown, 3)])
    add_table(
        doc,
        ["交易日", "事件 / 状态", "日变化", "日终净值", "周内回撤"],
        wrows,
        [2.1, 6.0, 2.1, 2.2, 2.2],
        caption="表 6",
        title="最终一周逐日净值路径（策略，含费用；基准为 12-01 收盘）",
        source="注：周内回撤以 12-01 基础净值为起始峰值，之后随净值更新；年化波动、夏普以 12-02 至 12-11 的 8 个日变化计算。",
        font_size=8.0,
        align=["center", "left", "right", "right", "right"],
        row_fills={0: "F1F4F8"},
        cell_colors={(1, 2): NEG, (2, 2): NEG, (3, 2): POS, (4, 2): POS, (5, 2): NEG, (6, 2): NEG, (7, 2): NEG, (8, 2): POS, (7, 4): NEG},
        row_height_cm=0.48,
    )
    add_p(
        doc,
        f"**最终一期的经济结果是亏钱。** 以 12-01 买入前净值为分母，期末净值 {week['end_nav']:.6f}；就持有期本身而言，60 只股票的市值加权毛收益为 **{pct(week['gross_return'],3,True)}**，加计买入、卖出各 0.10% 的净收益为 **{pct(week['net_return'],3,True)}**。因此即使把交易费用全部拿掉，这一期也不是正收益；双边费用额外拖累 **{abs(week['cost_drag'])*100:.3f} 个百分点**，使原本约为 -0.40% 的毛亏扩大到 -0.60%。",
    )
    add_table(
        doc,
        ["最终一周指标", "数值", "口径 / 读法"],
        [
            ["毛收益（未扣成本）", pct(week["gross_return"], 3, True), "60 只股票 wᵢ × Rᵢ 的加权和，按入场日市值权重。"],
            ["净收益（含双边费用）", pct(week["net_return"], 3, True), "12-01 买入前净值 → 12-11 收盘净值；含 12-02 买入费和 12-11 卖出费。"],
            ["交易成本拖累", f"{abs(week['cost_drag'])*100:.3f} 个百分点", "买入前现金的 0.10% + 卖出毛收入的 0.10%，已进入现金流。"],
            ["年化波动", pct(week["annualized_vol"], 3), "8 个日变化样本标准差 × √252；样本期极短，仅供描述。"],
            ["年化夏普", num(week["annualized_sharpe"], 3), "8 个日变化的均值 / 标准差 × √252，无风险利率 0。"],
            ["周内最大回撤", pct(week["week_max_drawdown"], 3), "12-07 阶段高点 1.580284 → 12-10 低点 1.559174。"],
            ["正收益日数", f"{week['positive_days']} / {week['n_return_days']} 天", "12-02、12-11 等日；含买入费用后的日变化为正的天数。"],
            ["期末相对历史峰值", pct(week["final_nav_below_peak"], 3), "这是全样本历史高点的总回撤，不等于本周的 1.336%。"],
        ],
        [3.9, 3.0, 9.7],
        caption="表 7",
        title="最终一周收益、风险与成本汇总",
        source="注：年化数值把仅 8 个日变化机械按 252 日放大，只为了和年化指标同尺度；夏普已是无量纲比率（约 −2.14），不能把它当作未来一年的预期。",
        font_size=8.15,
        align=["left", "right", "left"],
        bold_rows={1, 4},
        row_fills={1: "FFF5EF"},
        cell_colors={(1, 1): BRICK, (2, 1): NEG, (4, 1): BRICK, (5, 1): NEG, (6, 1): NEG},
    )
    add_callout(
        doc,
        "最终一周的正确表述",
        [
            f"**2026-12-02 收盘买入，2026-12-11 收盘卖出：毛收益 {pct(week['gross_return'],3,True)}、净收益 {pct(week['net_return'],3,True)}；周内年化夏普 {num(week['annualized_sharpe'],3)}，周内最大回撤 {pct(week['week_max_drawdown'],3)}。** 这是一次亏损的实盘规则回测，不能用全样本正收益冲淡它，也不能用 8 天样本否定前三年的全部结果。",
        ],
        fill_color="FFF5EF", accent=BRICK, title_color=BRICK,
    )

    heading(doc, "4.4　超额是否显著：对股票池的回归", 2)
    aeq = alpha.loc[alpha.benchmark == "universe_equal"].iloc[0]
    acap = alpha.loc[alpha.benchmark == "universe_cap"].iloc[0]
    add_p(
        doc,
        "把策略每日净收益对两个全员基准的每日收益分别做一元线性回归：r_strategy,t = α + β·r_benchmark,t + ε_t。这里 β 衡量股票池市场暴露，α 是扣掉该基准后的日均超额；把日 α 乘以 252 得到便于比较的年化 α（不是复利），标准误沿用普通最小二乘的经典假设。",
    )
    add_table(
        doc,
        ["基准", "β", "年化 α", "α 的 t 值", "p 值", "R²", "日收益观测"],
        [
            ["全员等权", num(aeq.beta,3), pct(aeq.alpha_annualized), num(aeq.alpha_t,2), num(aeq.alpha_p,3), num(aeq.r_squared,3), f"{int(aeq.n)}"],
            ["全员市值加权", num(acap.beta,3), pct(acap.alpha_annualized), num(acap.alpha_t,2), num(acap.alpha_p,3), num(acap.r_squared,3), f"{int(acap.n)}"],
        ],
        [3.25, 1.8, 2.05, 2.1, 1.7, 1.65, 2.0],
        caption="表 8",
        title="策略日净收益对全员基准的 α / β 回归",
        source="注：p 值未做 Newey–West 等异方差/自相关修正，且仅描述本样本；不显著不等于策略无效，显著为正才是统计 alpha 的更强证据。",
        font_size=8.4,
        align=["left", "right", "right", "right", "right", "right", "right"],
        row_height_cm=0.5,
    )
    add_p(
        doc,
        f"**对全员等权，β={num(aeq.beta,3)}，年化 α={pct(aeq.alpha_annualized)}（t={num(aeq.alpha_t,2)}，p={num(aeq.alpha_p,3)}），R²={num(aeq.r_squared,3)}；对全员市值加权，β={num(acap.beta,3)}，年化 α={pct(acap.alpha_annualized)}（t={num(acap.alpha_t,2)}，p={num(acap.alpha_p,3)}），R²={num(acap.r_squared,3)}。** 两个 α 都为正，但在常规显著性标准下都达不到 5% 或 10% 水平。回归 R² 只有约三成到四成，说明策略与宽基的波动并不同步，α 的估计有较大的噪音。最稳妥的结论是：**样本内取得超额，但现有长度不足以证明存在稳定、可外推的统计 alpha。**",
    )


# ---------- 05 最终组合 ----------
def build_section5(doc):
    page_break(doc)
    portfolio = load_output("final_portfolio_top20pct.csv", dtype={"stock_code": str})
    portfolio["display_name"] = portfolio["display_name"].astype(str).str.strip()
    portfolio["stock_code"] = portfolio["stock_code"].astype(str).str.zfill(6)
    portfolio = portfolio.sort_values("signal_rank").reset_index(drop=True)
    profile = load_output("final_portfolio_profile.csv").set_index("metric")["value"]
    n = len(portfolio)
    top3_w = portfolio.nlargest(3, "w")["w"].sum()
    top10_score_w = portfolio.nlargest(10, "score")["w"].sum()
    top10_weight = portfolio.nlargest(10, "w")["w"].sum()
    max_row = portfolio.loc[portfolio["w"].idxmax()]
    weighted_cap = float(np.average(portfolio["cap_yi"], weights=portfolio["w"]))
    bank = portfolio[portfolio["display_name"].str.contains("银行", regex=False)]
    same_equal = float(portfolio["gross_return"].mean())
    actual_gross = float(portfolio["contribution"].sum())

    heading(doc, "05　最终信号：前 20% 的 60 只股票", 1)
    add_lead(
        doc,
        "直接回答“最后该买哪些股票”：以 2026-11-30 收盘为信号日，300 只股票均满足该日横截面的因子与价格有效条件。按滚动 IC 权重得到综合得分后，取最高分的前 20%，即下表 60 只。它们按 2026-12-02 收盘的可成交价格入场，按该日市值代理加权，权重合计 100%。",
    )
    add_callout(
        doc,
        "先看结论",
        [
            f"**最终名单共 {n} 只；最大权重是 {max_row['display_name']}（{pct(max_row['w'])}）。** 得分前三为中国石油、工商银行、农业银行；按市值权重，前三则是工商银行、农业银行、中国银行，合计 **{pct(top3_w)}**。最终一期不存在买入日停牌。名单是 2026-11-30 信号的历史回测组合，不是对未来的投资推荐。",
        ],
    )

    heading(doc, "5.1　名单长什么样：大盘、金融、能源权重突出", 2)
    add_p(
        doc,
        f"得分最高不等于权重最大。按综合得分排序的前 10 只合计权重 **{pct(top10_score_w)}**；而把实际权重从大到小重排，前 10 只集中了 **{pct(top10_weight)}**，前 3 只占 **{pct(top3_w)}**，最大单只 **{pct(max_row['w'])}**。组合的赫芬达尔指数为 **{num(profile['hhi'],4)}**，对应有效持股数仅 **{num(profile['effective_n'],2)} 只**；若等权持有 60 只，有效持股数应为 60。可见“持有 60 只”并没有带来 60 份分散。",
    )
    add_p(
        doc,
        f"按 12-02 成交均价 × 总股本构造的市值代理，60 只的权重平均市值约 **{weighted_cap:,.0f} 亿元**（约 {weighted_cap/10000:.2f} 万亿元）。名称含“银行”的股票有 {len(bank)} 只，合计权重 **{pct(bank['w'].sum())}**；另有沪农商行 1 只，银行类合计 14 只、权重 43.51%。再加上保险、煤炭、石油、电力、通信、白酒等行业的大市值公司，组合明显偏向大市值、低换手的金融能源与传统蓝筹。它并不等于沪深 300 等权，也不等于中证银行指数：这是八因子评分先选出 60 只、再让大市值决定仓位后的结果。",
    )
    add_callout(
        doc,
        "最终一周的“表面矛盾”",
        [
            f"这 60 只在买入前没有停牌、没有用替代成交价。若把同一批 60 只简单等权，毛收益平均为 **{pct(same_equal,3,True)}**（未扣费）；按规则用市值加权，实际毛收益却是 **{pct(actual_gross,3,True)}**。差别来自权重，不来自选到多数下跌股票：60 只中有 36 只毛收益为正、24 只为负。",
        ],
        fill_color="FFF5EF", accent=BRICK, title_color=BRICK,
    )
    add_figure(
        doc, FIGURE_DIR / "fig3_final_weights.png", 14.3,
        "图 3", "最终组合中权重最大的 20 只股票（2026-12-02 收盘建仓）",
        "数据来源：outputs/final_portfolio_top20pct.csv。金色为权重第 11–20 名，砖红为权重前 10 名；条形长度是组合权重，不是模型得分。",
    )

    heading(doc, "5.2　最终前 20% 的完整 60 只名单", 2)
    add_p(
        doc,
        "下表按**综合得分从高到低**排列，因此“排名”与权重并不一一对应。得分是八个标准化因子的加权点积，可正可负但仅在当日横截面上比较；权重是入场日市值占前 60 只代理市值合计的比例；“毛收益”是 12-02 收盘到 12-11 收盘的复权价格收益，“贡献”是该股权重乘毛收益，为对组合毛收益的百分点贡献。贡献列合计等于毛收益 −0.4013 个百分点。",
    )
    rows = []
    colors = {}
    for i, rr in portfolio.iterrows():
        rows.append([
            str(int(rr["signal_rank"])),
            str(rr["stock_code"]),
            str(rr["display_name"]),
            pct(rr["w"], 2),
            num(rr["score"], 3),
            pct(rr["gross_return"], 2, True),
            pp(rr["contribution"], 2),
        ])
        colors[(i, 5)] = POS if rr["gross_return"] > 0 else NEG
        colors[(i, 6)] = POS if rr["contribution"] > 0 else NEG
    add_table(
        doc,
        ["得分排名", "股票代码", "股票简称", "组合权重", "得分", "持有毛收益", "收益贡献"],
        rows,
        [1.35, 1.55, 2.35, 2.05, 1.55, 2.35, 2.15],
        caption="表 9",
        title="最终前 20%：60 只股票、市值权重、得分与最终一周贡献",
        source="注：股票代码以文本格式保留前导零。绿色为正值、砖红为负值。权重按 12-02 成交均价×总股本归一；回报基于 close_tr，未扣费用；完整 22 列版本见附录文件说明。",
        font_size=7.35,
        header_size=7.6,
        align=["center", "center", "left", "right", "right", "right", "right"],
        bold_rows=set(range(10)),
        cell_colors=colors,
        row_height_cm=0.385,
    )


# ---------- 06 盈利原因 ----------
def build_section6(doc):
    page_break(doc)
    perf = load_output("performance_summary.csv").set_index("portfolio_key")
    ic = load_output("ic_summary.csv")
    fw = load_output("factor_weights_summary.csv")
    ic = ic.set_index("short")
    fw = fw.set_index("short")
    quint = load_output("quintile_returns.csv")
    periods = load_output("backtest_periods.csv")
    portfolio = load_output("final_portfolio_top20pct.csv", dtype={"stock_code": str})
    portfolio["display_name"] = portfolio["display_name"].astype(str).str.strip()
    actual_gross = float(portfolio["contribution"].sum())

    heading(doc, "06　策略为什么赚钱，为什么最终一周没赚到钱", 1)
    add_lead(
        doc,
        "全样本的收益并不是“八因子每天都灵”的稳定提款机。证据同时指向三件事：因子收益关系会变，模型实际长期押注低换手、低振幅等风格；利润高度集中在少数强势期；而最终一周，选股本身并不差，是大市值权重把金融、能源的下跌放大了。",
    )

    heading(doc, "6.1　赚的是什么钱：对低换手、低振幅的动态押注", 2)
    order = ["ret1", "turn1", "ma60dist", "amp1", "ret10", "amp10", "turn10", "inflow10"]
    rows = []
    for short in order:
        a = ic.loc[short]
        b = fw.loc[short]
        rows.append([
            str(a["label"]),
            num(a["mean_rank_ic"], 3, True),
            pct(a["positive_ic_share"], 1),
            pct(b["final_weight"], 2, True),
            pct(b["mean_weight"], 2, True),
            pct(b["pct_negative_weight"], 1),
        ])
    add_p(
        doc,
        "每个交易日先看八个原始因子与未来持有收益的秩相关，再把最近 21 个已实现 IC 当作信号强弱的方向与幅度。下表左半说明历史预测关系，右半说明这种规则平均而言如何下注。Rank-IC 是相关系数，不是一个能直接装入口袋的收益率；IC 的绝对值常小于 0.05，经济上属于很弱的横截面信号。",
    )
    add_table(
        doc,
        ["因子", "平均 Rank-IC", "IC>0 占比", "最终权重", "历史平均权重", "负权重期占比"],
        rows,
        [3.55, 2.35, 2.15, 2.15, 2.65, 2.4],
        caption="表 10",
        title="八个因子的历史 Rank-IC 与滚动 IC 权重",
        source="注：平均 Rank-IC 与 IC>0 占比按 684 个有效评价日统计；权重统计覆盖 88 个调仓信号日（其中 85 期实际建仓、3 期空仓），最终权重取最后 21 个有效 IC 的等权均值。完整公式与定义见 §2。",
        font_size=8.0,
        header_size=7.65,
        align=["left", "right", "right", "right", "right", "right"],
        bold_rows={2, 3, 5, 6},
        row_height_cm=0.52,
    )
    add_figure(
        doc, FIGURE_DIR / "fig4_factor_ic.png", 14.2,
        "图 4", "八个因子的日度 Rank-IC 均值：昨日振幅、换手等反向更常见",
        "数据来源：outputs/ic_summary.csv 与 figures/fig4_factor_ic.png。柱为评价期内平均 Spearman 相关系数；仅作描述，不代表因果或可交易收益。",
    )
    add_p(
        doc,
        f"**第一层原因：模型赚的是风险溢价与行为偏差的混合。** 昨日振幅、10 日振幅、昨日换手、10 日累计换手的平均 IC 均为负，说明历史上“高波动、高换手”的股票接下来往往跑输，反过来低振幅、低换手更占优。最终权重对这四个因子都给负号，等于奖励低振幅、低换手。最终组合的标准化暴露也显示：入选项在昨日振幅、昨日换手、10 日振幅、10 日换手上显著偏低，在股价高于 60 日均线、10 日资金净流入上有正暴露。",
    )
    add_p(
        doc,
        "可能的机制包括：高换手与高波动常伴随过度关注、情绪交易和流动性溢价要求，长期收益反而被压低；趋势与资金流入在中短期可能有自我强化。但这里只证明**历史样本中这些因子一起给出了正收益**，不能单凭相关性断言“因为散户追高所以赚钱”。更关键的是：各因子平均 IC 的绝对值都不到 0.04，日度 IC 的波动却远大于均值，且最终权重有时和全期平均符号相反。滚动 21 日等权 IC 本质上是在追逐近期领涨的风格，方向并不稳定。",
    )
    add_p(
        doc,
        "**第二层原因：大盘蓝筹是收益的放大器，也是最后一周的回撤源。** 前 20% 等权组合全样本年化 15.22%、夏普 0.736；按市值加权后年化提高到 17.24%、夏普提高到 0.802。2026 年的差距更直观：截至 12-11，前 20% 等权组合与主策略的累计净收益分别为 6.53% 和 11.03%。评分让股票入围，市值权重决定谁真正贡献损益，所以“赚钱”里既有选股得分，也有大市值、金融能源等集中暴露的回报，不能全部算作选股 alpha。",
    )
    qorder = ["Q1 最低分", "Q2", "Q3", "Q4", "Q5 最高分"]
    quint = quint.set_index("quintile").loc[qorder].reset_index()
    qrows = []
    for _, qq in quint.iterrows():
        qrows.append([
            str(qq["quintile"]),
            pct(qq["mean_return"], 3, True),
            pct(qq["sd_period_return"], 2),
            pct(qq["positive_period_share"], 1),
        ])
    add_p(
        doc,
        "为检查“高分是否真的对应高收益”，在每个信号日把可投资股票按综合得分等分成五组，分别计算 60 只等权持有到期的毛收益，再对 85 个有效建仓期取平均。这检验的是得分横截面排序，不是实际市值加权组合；收益未扣费用、各期不作再投资复利。",
    )
    add_table(
        doc,
        ["得分分组", "平均毛持有期收益", "收益标准差", "正收益期占比"],
        qrows,
        [3.4, 3.35, 2.8, 2.95],
        caption="表 11",
        title="综合得分的五分位组合：最高分组平均最高，但并非严格单调",
        source="注：每个信号日按得分从低到高等权分五组，n=85 个有效建仓期；Q1 到 Q5 的平均毛收益单调递增，Q5−Q1 的平均差约 +0.58 个百分点/期。Q5 的跨期标准差为 3.78%，低于 Q1 的 5.35%。该表是诊断性证据，不是可交易的五分位多空组合。",
        font_size=8.2,
        align=["left", "right", "right", "right"],
        bold_rows={4},
        row_fills={4: "F0F8F3"},
        row_height_cm=0.5,
    )
    add_figure(
        doc, FIGURE_DIR / "fig5_quintile_returns.png", 14.0,
        "图 5", "综合得分五分位组合的平均毛持有期收益",
        "数据来源：outputs/quintile_returns.csv；按 60 只等权、t+2→t+9 毛收益、85 个有效信号期平均；未扣成本，不是主策略净值。",
    )

    inv = periods.loc[periods["invested"].astype(bool) & periods["net_return"].notna()].copy()
    n_inv = len(inv)
    n_pos = int((inv["net_return"] > 0).sum())
    mean_ret = float(inv["net_return"].mean())
    median_ret = float(inv["net_return"].median())
    best5 = inv.nlargest(5, "net_return")
    rest = inv.loc[~inv["slot_id"].isin(best5["slot_id"])]
    rest_cum = float((1.0 + rest["net_return"]).prod() - 1.0)
    mech_cum = float((1.0 + inv["net_return"]).prod() - 1.0)
    worst5 = inv.nsmallest(5, "net_return")
    heading(doc, "6.2　全样本为什么为正：均值不差，但利润靠少数强势期", 2)
    add_p(
        doc,
        f"88 个调仓日历块中实际建仓 {n_inv} 期、空仓 {88-n_inv} 期。以 R 的逐批指令收益率计，{n_inv} 期的平均净收益为 **{pct(mean_ret,3,True)}**、中位数为 **{pct(median_ret,3,True)}**，{n_pos} 期为正，胜率 **{pct(n_pos/n_inv,1)}**；这看似是“小赢多、偶尔大赢”。但收益分布高度偏斜：最好 5 期的净收益全部高于 **{pct(best5['net_return'].iloc[-1],2)}**，其中 3 期集中在 2025 年 8–10 月。",
    )
    add_p(
        doc,
        f"做一个人为的事后压力测试：只在机械连乘的诊断意义下，剔除这 5 个最强期，剩余 {len(rest)} 期累计只有 **{pct(rest_cum,2,True)}**。这不是“可以运行时删掉最好周”的策略，更不是可执行的收益预测；它只说明全样本的靓丽累计值很脆弱——把少数极端胜利拿走，利润几乎消失。85 期指令收益机械连乘为 {pct(mech_cum,2,True)}，与实际按每日净值计算的累计 {pct(float(perf.loc['strategy','total_return']),2,True)} 略有差异，差额来自 6 笔停牌延迟导致的跨批冻结仓位以及现金滚动；正式总收益、波动、夏普和最大回撤始终以日度净值引擎为准。",
    )
    add_callout(
        doc,
        "赚钱原因的证据链",
        [
            "① 评估样本内，昨日/十日振幅、昨日/十日换手的平均 Rank-IC 为负，低振幅、低换手股票平均而言更占优；② 滚动 IC 让模型在趋势、资金流和动量转强时动态调整权重，2025 年下半年至 2026 年的较多阶段因此占优；③ 前 20% 入选本身贡献一部分选股收益，但市值加权进一步把收益集中到大盘蓝筹，并让 2025 年收益高于前 20% 等权。三条都成立，但没有一条等于“存在稳定的、无风险的八因子印钞机”。",
        ],
    )

    heading(doc, "6.3　最终一周的盈亏解剖：不是 24 只下跌，而是大仓位跌得多", 2)
    add_p(
        doc,
        f"最终一期毛收益 {pct(actual_gross,3,True)} 可以完全分解为 60 只的 wᵢ·Rᵢ：正贡献合计 **{pp(portfolio.loc[portfolio['contribution']>0,'contribution'].sum(),2)}**，负贡献合计 **{pp(portfolio.loc[portfolio['contribution']<0,'contribution'].sum(),2)}**。60 只中 36 只毛收益为正、24 只为负；同批 60 只等权平均毛收益甚至达到 **{pct(portfolio['gross_return'].mean(),3,True)}**。问题在于，涨幅较高的海尔智家、山西汾酒、片仔癀等权重都很小，而权重最大的几家银行和石油股大多下跌。",
    )
    win = portfolio.nlargest(5, "contribution").sort_values("contribution", ascending=False)
    lose = portfolio.nsmallest(5, "contribution").sort_values("contribution")
    rows = []
    colors = {}
    for i, (_, rr) in enumerate(win.iterrows()):
        rows.append(["主要正贡献", rr["display_name"], pct(rr["w"], 2), pct(rr["gross_return"], 2, True), pp(rr["contribution"], 2)])
        colors[(i, 3)] = POS
        colors[(i, 4)] = POS
    for j, (_, rr) in enumerate(lose.iterrows()):
        i = j + len(win)
        rows.append(["主要负贡献", rr["display_name"], pct(rr["w"], 2), pct(rr["gross_return"], 2, True), pp(rr["contribution"], 2)])
        colors[(i, 3)] = NEG
        colors[(i, 4)] = NEG
    add_table(
        doc,
        ["类别", "股票", "权重", "毛收益", "对组合毛收益的贡献"],
        rows,
        [2.25, 2.65, 2.25, 2.5, 4.15],
        caption="表 12",
        title="最终一周贡献最大与拖累最大的前五只股票",
        source="注：贡献 = 组合权重 × 该股 12-02 至 12-11 的 close_tr 毛收益；未扣组合交易费。正贡献不等于已经实现收益，负贡献也不等于选股逻辑完全失效；重点是权重与收益方向的错配。",
        font_size=8.15,
        align=["left", "left", "right", "right", "right"],
        bold_rows={0, 5},
        row_fills={0: "F0F8F3", 5: "FFF4F0"},
        cell_colors=colors,
        row_height_cm=0.5,
    )
    bank = portfolio[portfolio["display_name"].str.contains("银行", regex=False)]
    add_p(
        doc,
        f"**五只主要拖累股合计权重 {pct(lose['w'].sum())}，贡献 {pp(lose['contribution'].sum(),2)}；五只主要正贡献股合计权重只有 {pct(win['w'].sum())}，贡献 {pp(win['contribution'].sum(),2)}。** 中国石油、农业银行、工商银行、中国银行、中国人寿的下跌，几乎完全抵消了其余股票的努力。更集中地看，名称含“银行”的 13 只股票占总仓位 {pct(bank['w'].sum())}，它们的总贡献为 {pp(bank['contribution'].sum(),2)}，是拉低整周的首要板块。买入费用使本来 −0.4013% 的毛收益变成 −0.6004% 的净收益，成本又额外吃掉 0.199 个百分点。",
    )
    add_p(
        doc,
        "**所以，最终一周不是模型没选出上涨的股票，而是选出上涨的股票没分到足够仓位。** 评分把多只大盘银行、石油股放入前 20% 的高分尾部，市值加权又把近一半仓位压到它们身上。这个亏损完全可以由规则事前解释，也暴露了“大市值=安全”的错觉：当大盘公司同向下跌时，组合的分散度远低于 60 只的直观印象。若把同一 60 只等权，这一周会赚钱，但那只是一个事后对照，不是我们应当据此把规则改成等权的理由。",
    )


# ---------- 07 局限与改进 ----------
def build_section7(doc):
    page_break(doc)
    heading(doc, "07　局限与可能的改进方向", 1)
    add_lead(
        doc,
        "把回测当真，先要承认它还不是一个可以投入真实资金的产品。下面先列出对结果杀伤力最大的偏差，再按“先控制风险、再提高信号质量、最后扩大验证”的顺序列出实验。改进方向是研究假设，不是本报告已经回测出的更优策略。",
    )

    heading(doc, "7.1　六个必须打折扣的地方", 2)
    bullets = [
        "**样本池与生存者偏差。** 只用给定的 300 只股票、且整段时间固定为同一池子，并不是每个历史时点的沪深 300 真实成分。若样本按今天“仍在指数里”的公司回溯构造，指数中表现差而被剔除的股票没有进来，长期收益与策略排名可能被高估；即使原始数据来自老师给定样本，也不能把本报告当成对真实沪深 300 的历史复现。",
        "**市值权重是代理，不是真实自由流通市值。** 用成交额÷成交量×总股本受成交价、股本口径、送转和复权影响，未剔除限售、未用自由流通市值。最终组合 13 只银行贡献 43.15% 的权重，集中度反映的是一套估算的大市值权重；更换真实市值、自由流通市值或等权基准，回测路径可能变化。",
        "**样本短、模型选择有研究偏差。** 日收益虽然有 704 个，但只有 88 个调仓块、约三年；因子 IC 的日间波动很大，参数（21 日、8 日、20%、冷却 −9）和模型类型是在看过本数据集后确定的。我们没有嵌套的样本外模型选择集，也没有多资产/多市场外部验证，因此全样本夏普 0.802、年化 17.24% 不能视作可外推的期望。",
        "**权重估计噪声大、因子共线。** 21 个等权 IC 的估计标准误约是单日 IC 标准差的 1/√21，很多因子的均值 IC 的绝对值只有 0.01–0.03；昨日换手与 10 日累计换手、昨日振幅与 10 日振幅相关性高，可能在同一方向重复下注。等权平均历史 IC 没有收缩（shrinkage），也没有惩罚换手或行业暴露，容易追逐近期偶然失效或有效的方向。",
        "**执行是理想化的。** 假设在 t+2 和 t+9 收盘无冲击地买卖，未模拟涨跌停、盘口深度、冲击、停牌当日估值、整数手和最低佣金。有 6 次应退出因停牌被顺延、2 次入场因停牌无法买入；停牌旧仓跨入下一调仓块时会同时存在两批持仓，组合净值与指令收益率会暂时不一致。相关影响在本数据里小，但真实资金规模放大后不可忽略。",
        "**没有把融资、费率变化、税与现金收益算全，也没有做独立样本的稳健性检验。** 策略不加杠杆，融资利息为 0；现金没有利息，不考虑融券/出借收益。题目规定的双边各 0.10% 已完整计入，但没有额外做 0.2%、0.3% 单边成本压力测试；也没有 block bootstrap、子区间外推或交易成本敏感性表。日度收益自相关会低估统计误差，表 8 的 OLS p 值只是描述性。",
    ]
    for b in bullets:
        add_bullet(doc, b)

    heading(doc, "7.2　改进方向：按优先级排序", 2)
    add_p(
        doc,
        "下面不是凭“因子故事”罗列热门因子，而是针对已经暴露的失败模式做最小、可检验的改动。每一项都应当在滚动窗口上**先定规则再评估**，不能看最终一周亏损后就反向拟合参数。",
    )
    rows = [
        ["P1", "先控制单票与行业集中度", "单票上限 5%–8%、行业/银行上限 20%–25%；市值权重与等权或风险平价混合；降低单笔仓位对总收益的支配。", "最终周 13 只银行占 43.15% 权重、单只最高 12.53%；分散上限能把同向下跌的尾部风险压下去，但也可能牺牲一部分大盘价值溢价。"],
        ["P2", "让因子权重更稳、更少重复下注", "对近期 IC 做收缩（Bayesian/Ridge 或 ICIR 加权、指数衰减、21/60/120 日多窗口集成）；将高相关换手、振幅同类因子做主成分/聚类；行业中性化。", "21 日等权 IC 噪音大、换手类因子共线，容易追涨杀跌。目标是减少权重在正负之间频繁翻转，而不是追求完美的历史拟合。"],
        ["P3", "把换手、成本与执行纳入目标", "评估加入组合换手惩罚、信号衰减与按分数缓冲区（只调出显著落后股票）；做 0.20%–0.50% 单边成本压力测试；用可成交 VWAP、成交量上限与涨跌停约束。", "当前每期近似全换仓，双边摩擦约 0.2%，最终一周成本额外吃掉 0.199 个百分点。若扣成本后的净 alpha 仍稳，才可能是真实可交易的。"],
        ["P4", "扩大并独立化验证", "使用真正时点制的沪深 300 成分与真实自由流通市值；向前滚动训练（rolling-origin）、嵌套选择超参数、block bootstrap 与多市场样本；同时报告不同持有窗口和参数平原。", "一次全样本回测的夏普 0.802、α 不显著、少数强周驱动全部利润，最需要的是防止过拟合的独立证据，而不是再多画一条漂亮净值。"],
        ["P5", "补数据与交易制度细节", "获取实际自由流通市值与公告口径股本；检查主力净流入的供应商定义与停牌缺失规则；加入整数手、最低佣金、冲击成本和现金利息；把停牌延迟按实际可成交日逐笔重放。", "这些是估计可信度的地基。尤其不能用未来才公布的成分或今日股本回溯过去，否则“统计显著”也可能只是数据泄漏或生存者偏差。"],
    ]
    add_table(
        doc,
        ["优先级", "改进主题", "具体做法", "针对的问题与预期代价"],
        rows,
        [1.0, 2.65, 7.15, 5.7],
        caption="表 13",
        title="从风险、模型、成本到验证的改进路线图",
        source="注：以上均为待验证假设，本报告没有实施或回测这些改动，因此不能声称改进后夏普会更高；优先级 P1 是风险预算约束，不是对最终一周亏损的事后择时。",
        font_size=7.85,
        header_size=7.8,
        align=["center", "left", "left", "left"],
        row_height_cm=None,
    )
    add_callout(
        doc,
        "如果只能先做一件事",
        [
            "先做 **P1 的集中度约束并独立滚动验证**：把单票上限 5%、单一行业上限 20% 写进组合构建，再与当前权重规则在相同成交日程和成本下比较。它直击最终一周暴露的“权重过度集中”问题，也最不依赖复杂模型；但必须同时报告预期 alpha 损失、换手和最大回撤，不能只因最终一周亏钱就把它当成事后解药。",
        ],
        fill_color=CREAM, accent=GOLD, title_color=NAVY,
    )


# ---------- 08 结论与附录 ----------
def build_section8(doc, perf, week):
    page_break(doc)
    heading(doc, "08　结论：把期末作业的三个问题一次答清", 1)
    add_p(
        doc,
        f"**第一，最终前 20% 是谁？** 2026-11-30 收盘信号、2026-12-02 收盘建仓的前 20% 共 60 只，完整名单、代码、权重、得分与个股损益见表 9 和图 3。最大权重为工商银行 12.53%、农业银行 10.39%、中国银行 9.02%、中国石油 8.96%；13 只银行合计 43.15%。它们是模型按 21 个已实现 IC 滚动评分选出的组合，不代表未来必涨。",
    )
    add_p(
        doc,
        f"**第二，策略测试效果如何？** 2024-01-12 至 2026-12-11，含双边各 0.10% 费用，策略累计净收益 **{pct(perf.loc['strategy','total_return'])}**、年化收益 **{pct(perf.loc['strategy','annualized_return'])}**、年化波动 **{pct(perf.loc['strategy','annualized_vol'])}**、**夏普比率 {num(perf.loc['strategy','sharpe'],3)}**、**最大回撤 {pct(perf.loc['strategy','max_drawdown'])}**（2024-10-08 至 2025-04-07）、Calmar {num(perf.loc['strategy','calmar'],3)}；期末净值 {perf.loc['strategy','final_nav']:.4f}。它高于三个对照，但对全员市值加权的年化 α 为 12.17%、t 值 1.14，不显著。最终一周（2026-12-02 至 12-11，8 个交易日）毛收益 **{pct(week['gross_return'],3,True)}**、净收益 **{pct(week['net_return'],3,True)}**，成本拖累 0.199 个百分点；周内年化夏普 **{num(week['annualized_sharpe'],3)}**、周内最大回撤 **{pct(week['week_max_drawdown'],3)}**，3/8 个正收益日。",
    )
    add_p(
        doc,
        "**第三，为什么赚钱、为什么这一周亏？** 在评估样本内，策略赚的是低换手、低振幅、相对均线位置等因子方向上的动态暴露，加上大市值、金融能源的集中暴露；滚动 IC 在 2025 年下半年至 2026 年多次押中强势风格，使收益不错，但 85 个建仓期里最好 5 期贡献高度集中，剔除后其余 80 期机械累计仅约 +0.60%。最终一周，同批 60 只等权平均毛收益为 +1.33%，但市值规则给简称含“银行”的 13 只股票分配了 43.15% 的权重，并把近半资金给了五只主要拖累股，最终毛亏 0.40%；这是权重集中而非“选股全错”。",
    )
    add_p(
        doc,
        "**下一步：** 优先加入单票与行业集中度上限、将市值权重向等权/风险预算混合；再对 21 日 IC 做收缩、多窗口与去相关处理，降低换手成本；最后用真正时点制的成分股、自由流通市值和嵌套滚动验证确认收益不是在样本内挑出来的。报告已经暴露的不足比一个漂亮夏普更重要：**在真实资金投入前，先让策略在成本、集中度和独立样本上都站得住。**",
    )
    add_callout(
        doc,
        "最终判断",
        [
            "这是一套逻辑透明、可复现、已把双边成本与停牌约束写进现金流的课程级多因子回测；它有经济上说得通的收益来源，也有明显相称的风险。**历史赚钱不等于稳定 alpha，最终一周亏损也不等于模型一无是处。正确的态度是把它当作一个需要降集中度、强验证的研究原型。**",
        ],
    )

    heading(doc, "附录　复现、文件与口径索引", 1)
    add_p(
        doc,
        "主分析全部由 R 完成：final_task/task1/run_task1.R（R 4.6.1，依赖 data.table、ggplot2、scales）读取老师提供的 baostock_csi300_daily_with_shares_and_main_inflow.csv，构造八个因子、逐日滚动 Rank-IC、执行带费用的现金—持仓引擎，并输出 final_task/task1/outputs/ 的 CSV 与 final_task/task1/figures/ 的图。报告排版脚本 reporting/build_report.py 只读取这些结果生成 Word，未重算或改动 R 的回测数字。",
    )
    add_bullet(doc, "**复现命令（在仓库的 final_task 目录运行）：** Rscript --vanilla task1/run_task1.R。R 脚本只保留到 2026-12-11 的数据，2026-11-30 之后不进入最终因子与权重估计；2026-12-01 收盘只用于估值衔接。")
    add_bullet(doc, "**报告核心输出：** outputs/performance_summary.csv（全样本指标）、daily_nav.csv（四组合逐日净值）、backtest_periods.csv（88 个调仓块）、trades_entry.csv / trades_exit.csv（逐笔现金流）、final_portfolio_top20pct.csv（最终 60 只完整 22 列）。")
    add_bullet(doc, "**方法与审计输出：** outputs/factor_weights_history.csv（每期八因子权重）、outputs/ic_summary.csv / quintile_returns.csv（预测力与单调性）、tradability_events.csv（8 条停牌/延迟退出事件）、final_week_path_derived.csv（周度净值路径）、final_week_metrics_derived.csv（周内年化指标）。")
    add_bullet(doc, "**口径提醒：** 全样本正式风险指标以 daily_nav.csv 的日收盘净值计算，年化按 252 个交易日、无风险利率为 0；最终一周的夏普是用 8 个日变化机械年化，只能作为描述。分调仓块的 net_return 是实值引擎每批可用现金的期间收益率，不是组合总净值增长率的可加和替代品。")


def main():
    perf = load_output("performance_summary.csv").set_index("portfolio_key")
    alpha = load_output("alpha_beta.csv")
    years = load_output("calendar_year_returns.csv")
    path, week_metrics = compute_final_week()
    week = dict(week_metrics)
    week["path"] = path

    doc = Document()
    setup_document(doc, doc.sections[0])
    setup_cover(doc, perf, week)
    page_break(doc)
    build_executive_summary(doc, perf, week)
    build_section1(doc, perf)
    build_section2(doc)
    build_section3(doc, perf)
    build_section4(doc, perf, alpha, years, week)
    build_section5(doc)
    build_section6(doc)
    build_section7(doc)
    build_section8(doc, perf, week)
    OUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT_DOCX)
    print(f"Saved {OUT_DOCX}")


if __name__ == "__main__":
    main()
