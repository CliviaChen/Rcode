"""Build the task-4 Word report from completed task-3/task-4 outputs (layout only)."""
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
    add_lead, add_p, add_small_note, add_spacer, add_table, heading, page_break,
    set_cell_border, set_cell_margins, set_col_widths,
    set_paragraph_bottom_border, set_run_font, set_table_fixed, setup_document,
    shade_cell,
)

TASK_DIR = Path(__file__).resolve().parents[1]
PROJ = TASK_DIR.parent
OUT = TASK_DIR / "outputs"
FIG = TASK_DIR / "figures"
TASK3 = PROJ / "task3" / "outputs"
OUT_DOCX = TASK_DIR / "第4题_国电南瑞模型评估与稳健性改进报告.docx"
MINUS = "−"

metrics = pd.read_csv(OUT / "evaluation_metrics.csv")
M = {str(r.metric): float(r.value) for r in metrics.itertuples(index=False)}
boot = pd.read_csv(OUT / "auc_bootstrap_ci.csv")
roc = pd.read_csv(OUT / "roc_curve_baseline.csv")
cap = pd.read_csv(OUT / "cap_curve_baseline.csv")
policies = pd.read_csv(OUT / "decision_policies.csv")
thr = pd.read_csv(OUT / "threshold_curve.csv")
temporal = pd.read_csv(OUT / "temporal_model_comparison.csv")
pred = pd.read_csv(OUT / "temporal_predictions.csv", parse_dates=["date"])
windows = pd.read_csv(OUT / "temporal_window_sensitivity.csv")
subperiod = pd.read_csv(OUT / "temporal_subperiod_auc.csv")
relvol = pd.read_csv(OUT / "relative_volume_candidates.csv")
gapcoef = pd.read_csv(OUT / "candidate_gap_coefficients.csv")
ridge = pd.read_csv(OUT / "ridge_validation.csv")
cal = pd.read_csv(TASK3 / "logit_calibration_deciles.csv")
base = temporal[temporal["model_id"] == "M1"].iloc[0]
mgap = temporal[temporal["model_id"] == "M_gap"].iloc[0]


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


def cap_at(fraction: float):
    k = int(math.ceil(fraction * int(M["n"])))
    return cap[cap["k"] == k].iloc[0]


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
    r = p.add_run("R 语言期末大作业　·　第 4 题　　/　　MODEL EVALUATION & STRESS TEST")
    set_run_font(r, size=8.8, bold=True, color=TEAL_LIGHT)
    band.rows[0].height = Cm(0.95)
    band.rows[0].height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
    add_spacer(doc, 8)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    r = p.add_run("ROC / CAP 模型评估")
    set_run_font(r, size=28, bold=True, color=NAVY)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.05
    r = p.add_run("与稳健性改进")
    set_run_font(r, size=28, bold=True, color=NAVY)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.16
    r = p.add_run("国电南瑞（600406）　·　区分力　·　捕捉率　·　决策阈值　·　时间外检验")
    set_run_font(r, size=11.4, bold=True, color=TEAL)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run("AUC 回答排序，CAP 回答捕捉，阈值回答代价；三者不能互相替代。")
    set_run_font(r, size=9.5, italic=True, color=MUTED)

    deco = doc.add_paragraph()
    deco.paragraph_format.space_before = Pt(2)
    deco.paragraph_format.space_after = Pt(10)
    deco.paragraph_format.line_spacing = 1
    set_paragraph_bottom_border(deco, color=GOLD, size=18, space=2)

    cards = [
        ("基线 AUC_ROC", num(M["AUC_ROC"], 3),
         f"n={int(M['n'])} · 违约{int(M['events'])}日 · 95%CI {num(boot.iloc[0].ci_low,3)}–{num(boot.iloc[0].ci_high,3)}", BRICK, "FFF5EF"),
        ("CAP 归一化准确率 AR", num(M["CAP_AR"], 3),
         f"CAP面积 {num(M['CAP_area'],3)} · 随机 0.500 · 完美 {num(M['CAP_perfect_area'],3)}", TEAL, TEAL_PALE),
        ("时间外 AUC", num(pred_tmp := boot.iloc[1].auc, 3),
         f"初窗60日 → 外推183日 · 14次违约 · 较表内 {num(boot.iloc[1].auc-boot.iloc[0].auc,3,signed=True)}", NAVY2, "F1F4F8"),
        ("Top 10% 风险名单捕获率", pct(cap_at(.10)["recall"], 1),
         "25个预警日捕获7/18次违约 · 精确率28.00% · 提升3.78倍", BRICK, "FFF5EF"),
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
        set_run_font(r, size=22 if idx in (0, 1) else 21.5, bold=True, color=vcolor)
        p = cell.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.08
        r = p.add_run(sub)
        set_run_font(r, size=7.55, color=MUTED)
        set_cell_border(cell, top={"val": "single", "sz": 6, "color": vcolor, "space": 0})
    for row in t.rows:
        row.height = Cm(2.49)
        row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
    set_col_widths(t, [8.4, 8.4])

    add_spacer(doc, 8)
    meta = [
        ("研究标的", "国电南瑞（600406.SH）", "被评价模型", "第3题 M1 成交量 Logit"),
        ("评价样本", "243日；违约18日、非违约225日", "基线违约率", "7.407%（常数概率基准）"),
        ("时间口径", "目标期 2025-12-01 至 2026-12-01", "压力测试", "扩张窗口初窗60日；183日、14事件"),
        ("实现工具", "R 4.6.1（data.table、ggplot2）", "报告完成", "2026-12-24"),
    ]
    mt = doc.add_table(rows=len(meta), cols=4)
    mt.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_fixed(mt)
    for i, (l1, v1, l2, v2) in enumerate(meta):
        for j, (txt, is_label) in enumerate([(l1, True), (v1, False), (l2, True), (v2, False)]):
            c = mt.cell(i, j)
            set_cell_margins(c, top=58, bottom=58, left=65, right=65)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.08
            r = p.add_run(txt)
            set_run_font(r, size=7.85 if is_label else 8.45, bold=is_label,
                         color=MUTED if is_label else NAVY2)
            shade_cell(c, TEAL_PALE if j in (0, 2) else WHITE)
            set_cell_border(c, bottom={"val": "single", "sz": 4, "color": GRID})
    set_col_widths(mt, [2.05, 5.35, 2.05, 7.25])
    add_spacer(doc, 7)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run("核心判断　")
    set_run_font(r, size=8.5, bold=True, color=GOLD)
    r = p.add_run("基线有中等排序力，AUC 却不是判决阈值；固定 0.50 几乎失效，按产能选择高风险名单比追求更高表内 AUC 更有用。")
    set_run_font(r, size=9.0, bold=True, color=NAVY2)


def build_executive_summary(doc) -> None:
    heading(doc, "执行摘要", 1)
    add_lead(
        doc,
        "第 4 题评价第 3 题已经拟合好的国电南瑞违约 Logit：样本 243 个目标日、18 次违约（7.41%），唯一解释变量是前一交易日成交量的对数。本报告依次报告 ROC、CAP、阈值决策、概率校准与错误结构，并用严格按时间顺序的扩张窗口检验表内优势能否保留。",
    )
    heading(doc, "四条核心发现", 2)
    add_p(
        doc,
        f"**① 区分力中等偏上，且不是随机排序。** ROC 的 AUC=**{num(M['AUC_ROC'],4)}**，按结局分层 bootstrap 的 95% CI 为 **[{num(boot.iloc[0].ci_low,3)}, {num(boot.iloc[0].ci_high,3)}]**；Gini=**{num(M['Gini'],3)}**。CAP 的原始面积为 {num(M['CAP_area'],3)}，随机基准 0.5，完美模型 {num(M['CAP_perfect_area'],3)}；归一化 CAP 比率（AR）为 **{num(M['CAP_AR'],3)}**，与 Gini 数值相同是连续分数无并列时的恒等关系，也是一致性校验。",
    )
    add_p(
        doc,
        f"**② 排序有用，但固定 0.50 阈值几乎失效。** 最高风险的前10%（25日）捕获7/18次违约，召回率 **{pct(cap_at(.10)['recall'])}**、精确率 {pct(cap_at(.10)['precision'])}、较随机提升 {num(cap_at(.10)['lift'],2)} 倍；前20%（49日）捕获10/18次，召回率 {pct(cap_at(.20)['recall'])}、精确率 {pct(cap_at(.20)['precision'])}。相反，直接判 p≥0.50 只预警3日，仅命中1次违约（漏17次），说明概率尺度、业务容量和分类阈值必须分开讨论。",
    )
    add_p(
        doc,
        f"**③ 时间外排序力下降，但未归零。** 以最初60日训练、之后逐日扩张窗口重估，后183日的 AUC=**{num(boot.iloc[1].auc,3)}**（95%CI {num(boot.iloc[1].ci_low,3)}–{num(boot.iloc[1].ci_high,3)}），比表内低 {num((boot.iloc[0].auc-boot.iloc[1].auc)*100,1)} 个百分点；Brier 从 {num(base.in_Brier,4)} 升至 {num(base.oos_Brier,4)}。初窗40—100日的 AUC 在 {num(windows.auc_baseline.min(),3)}–{num(windows.auc_baseline.max(),3)}。这仍是同一公司和年份内的时序压力测试，不是独立外部验证。",
    )
    add_p(
        doc,
        "**④ 加复杂度没有带来更好的时间外表现。** 四因子/六因子模型表内 AUC 升至 0.816，但时间外分别只有 0.736/0.551；15指标岭回归即使事后取最优 λ 也只有 0.612。相对成交量差 vol_gap60 的探索性模型表内 AUC=0.830，时间外 0.775，但 BIC 更差、概率 Brier 更差、换初窗后不稳定。当前应保留 M1，把改进重点放在阈值决策、校准和更严格的验证设计，而不是继续堆指标。",
    )
    add_callout(
        doc,
        "一句话结论",
        [
            "**AUC 0.802 是“谁更可能越界”的排序证据，不是“明天一定越界”的概率承诺。** 已能立即采用的改进是放弃机械的 0.50 阈值、改用与预警产能或误漏代价匹配的高风险名单；模型层面的新特征仍只是待复核假说。",
        ],
    )
    page_break(doc)


def build_section1(doc) -> None:
    heading(doc, "01　评价对象与口径：先固定问题，再谈指标", 1)
    add_lead(
        doc,
        "第 4 题不是重新挑选一个表内最好看的模型，而是审计第 3 题 M1 的排序是否可靠、名单是否好用、优势能否离开拟合同一年。先把被评价对象和每个指标的含义钉住。",
    )
    heading(doc, "1.1　被评价的基线与样本", 2)
    add_p(doc, "第 3 题的最终模型 M1 是原始尺度的一元 Logistic 回归，只有一个解释变量：")
    add_p(doc, "**logit(pₜ)=−38.3696+1.9691·ln(Volumeₜ₋₁)**", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False)
    add_p(
        doc,
        "预测概率 p̂ₜ=1/[1+exp(−ηₜ)]。目标标签 Dₜ=1{Lₜ>VaR₀.₉₅(t)}，其中 Lₜ 为该日损失幅度；目标期共243日，命中18次、未命中225次，基准违约率 π=18/243=7.4074%。",
    )
    table1 = [
        ["评价对象", "第3题 M1：y ~ lag_log_volume（仅前一日成交量的对数）"],
        ["排序分数", "p̂ₜ，来自第3题全样本拟合；本报告不重新拟合、不改系数，保持评价对象唯一"],
        ["标签与样本", "Dₜ=1(损失严格超过当日95% Weibull VaR)；2025-12-01至2026-12-01，共243日"],
        ["类别分布", "18次违约（正类7.4074%）与225次非违约；样本明显不平衡"],
        ["用途边界", "课程统计与回溯性模型诊断；不做自动交易，不将表内概率外推为未来校准概率"],
    ]
    add_table(doc, ["要素", "设定"], table1, [3.0, 13.8], "表1", "被评价的基线、标签与样本",
              "注：模型拟合细节、Weibull VaR定义、数据清洗与原始预测见第3题报告及 task3/outputs/logit_predictions_insample.csv。",
              font_size=8.3, align=["left", "left"])
    heading(doc, "1.2　四个工具回答四个不同问题", 2)
    add_p(
        doc,
        "**ROC/AUC 看排序，不看阈值。** 对每个阈值 τ 把 p̂≥τ 判为预警，绘制真阳性率 TPR(τ)=TP/(TP+FN) 与假阳性率 FPR(τ)=FP/(FP+TN)。ROC 是以 τ 从高到低扫过全部观测得到的阶梯曲线，AUC 是曲线下面积；无并列时也等于随机抽一个违约日和一个非违约日、前者得分更高的概率。AUC 越低越接近随机，0.5为无区分，1为完美排序。Gini=2×AUC−1，把随机基准搬到0。",
    )
    add_p(
        doc,
        "**CAP 看高风险名单能抓到多少违约。** 把样本按 p̂ 降序排列，取前 k 日（名单占全样本 x=k/N），纵轴为捕获的违约数占全部违约的比例 y=Eₖ/n₁。CAP 曲线从(0,0)到(1,1)，随机模型是对角线，完美 CAP 是先竖直冲到(0,1)再水平到(1,1)。曲线下面积 AUC_CAP 的随机基准是0.5，完美基准是1−π/2（π为违约率）。本报告采用归一化比率 AR=(AUC_CAP−0.5)/(1−π/2−0.5)，0表示无增益、1表示完美。",
    )
    add_p(
        doc,
        "**阈值指标看具体决策。** 给定τ就有混淆矩阵和召回率、精确率、F1、约登指数 J=TPR−FPR。精确率=TP/(TP+FP) 表示预警中真正违约的占比，提升倍数=精确率/违约率。它们依赖阈值，因此与 AUC 的差别正体现了“会排序”不等于“会下决定”。",
    )
    add_p(
        doc,
        "**Brier 分数看概率误差。** Brier=N⁻¹Σ(p̂ᵢ−yᵢ)²，越小越好；以常数基准概率 π 的 Brier 基准为π(1−π)，Brier skill=1−Brier/Brier₀。AUC 对单调变换不敏感，Brier 会惩罚过度自信，二者合看才能区分排序力与概率质量。置信区间采用按结局分层、保留每类样本数的成对 bootstrap（B=2000），只描述抽样不确定性，不纠正选择偏差。",
    )
def build_section2(doc) -> None:
    heading(doc, "02　ROC 与 CAP：同样的排序，两种可读视角", 1)
    add_lead(
        doc,
        "ROC 从所有阈值看真阳性与假阳性的交换，CAP 从业务名单看高风险日捕获了多少违约。两种曲线来自同一列预测概率，因此结论必须互相印证，而不是各取一个漂亮数字。",
    )
    heading(doc, "2.1　ROC：AUC=0.802，区间远离随机线", 2)
    add_p(
        doc,
        "图1的阶梯曲线在几乎所有FPR位置都位于45°随机线之上。曲线下面积 AUC=0.8017；95%分层bootstrap区间0.7032—0.8926，下界仍明显高于0.5，但宽度约0.19表明18个正例能提供的信息有限。Gini=0.6035表示相对随机排序消除了约六成判别差距；这属于中等偏上的样本内区分力，不能据此把0.802当成“准确率”或未来绩效。",
    )
    add_figure(doc, FIG / "fig1_roc_baseline.png", 14.6, "图1", "基线Logit的ROC曲线：AUC=0.802，Gini=0.603",
               "数据来源：task3/outputs/logit_predictions_insample.csv；由task4/run_task4.R绘制。金色点为约登指数最优点，坐标与判定阈值的关系见第3节。")
    heading(doc, "2.2　CAP：前10%名单捕获近四成违约", 2)
    add_p(
        doc,
        "CAP 将阈值问题换成名单问题：按当前分数从高到低看前 k 日。表2显示名单只纳入全样本的5%（13日）就可捕获4/18次违约，精确率30.77%，是基准违约率的4.15倍；前10%（25日）捕获7次，前20%（49日）捕获10次。名单从10%扩至20%，捕获只增加3次而预警增加24日，精确率由28.0%降到20.4%，清楚表现了召回上升与误报增加的取舍。",
    )
    b_rows = []
    for frac in (.05, .10, .15, .20):
        r = cap_at(frac)
        b_rows.append([f"前 {int(round(frac*100))}%", str(int(r["k"])), f"{int(r['events'])} / 18",
                       pct(r["recall"], 1), pct(r["precision"], 1), f"{num(r['lift'],2)}×"])
    add_table(doc, ["风险名单", "纳入日数", "捕获违约", "召回率", "精确率", "提升倍数"], b_rows,
              [2.3, 2.2, 2.5, 2.4, 2.4, 2.4], "表2", "按预测概率降序的固定比例风险名单（样本内）",
              "注：前x%的日数=ceil(x×243)；召回率=捕获事件/18，精确率=捕获事件/名单日数，提升倍数=精确率/7.4074%。",
              font_size=8.4, align=["left", "center", "center", "center", "center", "center"])
    add_p(
        doc,
        f"CAP原面积为 **{num(M['CAP_area'],4)}**，完美面积1−π/2={num(M['CAP_perfect_area'],4)}，随机面积0.500；归一化比率 AR=**{num(M['CAP_AR'],4)}**。在无并列预测概率时 AR 与 Gini=2×(AUC_ROC−0.5) 恒等，本样本两位小数内完全一致。它说明前20%名单的捕捉力确实优于随机，但40.0%的违约仍未被前20%名单覆盖，不能把“高风险名单”当作“违约名单”。",
    )
    add_figure(doc, FIG / "fig2_cap_baseline.png", 14.5, "图2", "基线Logit的CAP曲线：高风险名单的违约捕获率",
               "数据来源：task3/outputs/logit_predictions_insample.csv。蓝点为前10%/20%名单；虚线随机、金色点线完美、青色实线基线。")
    heading(doc, "2.3　两项指标共同说明什么", 2)
    add_callout(
        doc,
        "区分力的边界",
        [
            "**排序有效 ≠ 识别精准。** AUC 与 CAP 都支持“成交量越异常，次日越可能越过 VaR”的方向；但前20%名单里只有约五分之一是真的违约，前10%也只约三成。若作为预警，它是筛查工具，不是结论。",
            "CAP 的曲线只使用预测分数排序，不依赖某个主观阈值；选定前10%或20%后就隐含了阈值与成本。因此下一节把名单比例、阈值和混淆矩阵放在一张表里。",
        ],
    )


def build_section3(doc) -> None:
    heading(doc, "03　从分数到决策：0.50 不是合适的阈值", 1)
    add_lead(
        doc,
        "AUC 对任何严格递增变换不变，但业务预警必须回答“哪些日子进名单”。违约率只有7.41%，若仍用常规0.5概率线，等于要求次日违约概率超过五成；本模型最高也只有0.5697，结果必然是极低召回。",
    )
    heading(doc, "3.1　六种阈值规则的样本内混淆矩阵", 2)
    rows = []
    for _, r in policies.iterrows():
        rows.append([r["policy"], f"{r['threshold']:.4f}", str(int(r["alerts"])), pct(r["recall"], 1),
                     pct(r["precision"], 1), f"{r['lift']:.2f}×", f"{r['f1']:.3f}", f"{r['youden']:.3f}"])
    add_table(doc, ["决策规则", "阈值", "预警日数", "召回率", "精确率", "提升", "F1", "约登J"], rows,
              [4.25, 1.45, 1.35, 1.65, 1.65, 1.35, 1.15, 1.2], "表3", "六种阈值规则的样本内效果（N=243，正类18）",
              "注：约登最优=max(TPR−FPR)；F1最优=max F1；Top10%/20%为得分最高的25/49日；成本比10:1的阈值按 C_FP/(C_FP+C_FN)=1/11≈0.0909。全部为同一样本内回溯计算，未经时间外验证，也不代表可实现收益。",
              font_size=7.95, header_size=7.55, align=["left", "center", "center", "center", "center", "center", "center", "center"],
              bold_rows={1, 3, 4}, row_fills={1: TEAL_PALE, 3: "FFF9F1", 4: "FFF9F1"})
    add_p(
        doc,
        "表3把“排序好”换算成具体结果。固定 p≥0.50 只预警3日：TP=1、FP=2、FN=17，召回率仅 **5.6%**，虽然精确率33.3%，但几乎漏掉所有真正的尾部事件；高风险并不等于高概率。约登最优 p≥0.0789 把召回提高到 **77.8%**（TP14、FN4），代价是预警72日、58个误报，精确率只有19.4%，超过四成预警日其实是安全日。F1最优 p≥0.1855 预警21日，命中7次、漏11次，精确率与召回率均为F1意义下的折中。",
    )
    add_p(
        doc,
        "风险预算规则更贴近实际产能。若风险团队每243个预测日只能复核25条，则取Top10%，捕获率38.9%、精确率28.0%、较基准提升3.78倍；若容量翻倍至49条，捕获率升至55.6%，但精确率降至20.4%。按误漏代价比10:1的贝叶斯阈值 p≥0.0909 则预警59日，捕获10/18（55.6%），精确率16.95%，它说明当漏报代价高时应该主动多报；代价比换成1:1时阈值会接近0.5，继续漏报是有经济理由的。关键不是寻找脱离情境的通用最优阈值，而是先说明一次漏报与一次误报的相对代价，再有意识地选阈值。",
    )
    add_figure(doc, FIG / "fig3_precision_recall_budget.png", 15.8, "图3", "名单扩大时召回上升而精确率回落：Top 10%/20%预算位置",
               "数据来源：task4/outputs/threshold_curve.csv（由task3预测与标签生成）。精确率在召回刚出现时波动较大，是正类仅18日的直接结果。")
    add_callout(
        doc,
        "立即可用的决策改进",
        [
            "**用固定产能的排名名单替代固定0.5概率线。** 若每天最多预警全样本前10%，样本内代价是25个预警日、7个真命中、18个误报、漏11个；这是一个可解释、可复算的操作规则。",
            "**阈值按误漏成本定，不按惯例定。** 已知成本比时用 p*>C_FP/(C_FP+C_FN)；未知成本时用Top10%/20%做敏感性分析并展示召回—精确率曲线。top10%阈值0.1749与20%阈值0.1105仅为本样本分位数，不可跨股票或跨年照搬。",
        ],
    )


def build_section4(doc) -> None:
    heading(doc, "04　概率校准与错误结构：为什么还会漏、会误报", 1)
    add_lead(
        doc,
        "AUC和CAP只评价排序，不保证预测概率的数值准确。把这18个正例放回预测概率与时间中，才能看到错误来自哪里、下一次该补什么数据。",
    )
    heading(doc, "4.1　十分位校准：最高组尚可，低风险组样本稀疏", 2)
    calrows = []
    for _, r in cal.iterrows():
        calrows.append([str(int(r["risk_decile"])), str(int(r["n"])), pct(r["mean_pred"], 2), pct(r["observed_rate"], 2), str(int(r["events"]))])
    add_table(doc, ["风险十分位", "样本日数", "平均预测概率", "实际违约率", "违约数"], calrows,
              [2.1, 2.1, 2.5, 2.5, 1.8], "表4", "按预测概率从小到大十等分的样本内校准",
              "注：来自 task3/outputs/logit_calibration_deciles.csv。预测均值来自同一目标年拟合，属于表内描述；各组24—25日、正类极少。",
              font_size=8.1, align=["center", "center", "center", "center", "center"])
    add_p(
        doc,
        f"最高风险十分位25日的平均预测概率28.49%、实际违约7日（28.0%），方向与量级尚可；但第8、9组各24日只有4/3次事件，大多数低风险组只有0或1次。整体 Brier={num(M['Brier'],4)}，常数基准 π(1−π)={num(M['Brier']/(1-M['Brier_skill']),4)}，Brier skill={pct(M['Brier_skill'],2)}，只算温和改善；对数损失={num(M['log_loss'],3)}。不能把0.285理解成精确的“28.5%会发生”，更不能将它当作监管资本中的校准概率。",
    )
    heading(doc, "4.2　代表性误报与漏报", 2)
    picks = [
        ("最高风险误报", "2026-01-20", "最高p：0.5697；当日收益+0.1908%，实际未违约"),
        ("高风险误报", "2026-01-19", "p=0.5195；前一日大涨+7.377%伴随放量，次日实际未违约"),
        ("命中", "2026-01-21", "p=0.5351；当日收益−2.3238%，实际违约"),
        ("严重漏报", "2026-07-09", "p=0.0160（最低档）；当日收益−3.6873%，实际违约"),
        ("漏报", "2026-03-31", "p=0.0472；当日收益−2.4033%，实际违约"),
        ("漏报", "2026-06-08", "p=0.0541；当日收益−2.5160%，实际违约"),
    ]
    erows = [[a, b, c] for a, b, c in picks]
    add_table(doc, ["类型", "目标日", "模型输出与当日事实"], erows,
              [2.1, 2.25, 12.25], "表5", "高分组误报与漏报的代表性日期（样本内）",
              "注：收益与违约标签来自task3目标期；p为样本内全样本拟合的预测概率。选例用于说明错误机制，不构成事后挑选阈值。",
              font_size=8.05, align=["center", "center", "left"])
    add_p(
        doc,
        "**最高风险日也会误报。** 2026-01-20 的预测概率0.5697是全样本最高，但当天实际是正收益+0.19%；紧邻的2026-01-19预测概率0.5195，前一交易日国电南瑞大涨7.38%并放量，次日却未继续下跌。这说明异常成交量并非下跌的同义词：它可能对应利好重估、分歧换手或获利兑现，方向并不由成交量单独决定。",
    )
    add_p(
        doc,
        "**模型漏掉的反而是“安静的大跌”。** 样本内单日最大跌幅2026-07-09（−3.6873%）的前一日成交量并未进入高分位，p仅0.0160；2026-03-31、2026-06-08等日p也只有0.047—0.054。模型更敏感于放量后的尾部风险，对没有明显放量的价格冲击识别弱。可能的机制是外部信息、流动性骤变或波动率跳升不被昨日绝对量捕获；但18个事件不足以把这些猜测升级成因果结论。",
    )
    add_p(
        doc,
        "**错误还高度集中在时间上。** 18次违约全部发生在2026-01-14至2026-07-24；2025-12及2026-08至12-01共104个目标日0违约。后半段模型保持输出低分（最高0.2377），由于没有正例，这既可能是正确预警也可能是阈值变化后标签定义放松；仅凭本年无法区分。总体AUC0.802掩盖了这种“前半段活跃、后半段沉寂”的条件变化，使用时应配合同步更新的VaR和独立异常监测。",
    )


def build_section5(doc) -> None:
    heading(doc, "05　稳健性与改进实验：时间外会淘汰“看起来更好”的模型", 1)
    add_lead(
        doc,
        "缓解表内乐观偏差最直接的办法是改变“训练用什么日期、预测什么日期”。本报告不随机打乱日序，而是让模型只用目标日之前已经实现的样本逐日重估，再看它在新一天的真实表现。",
    )
    heading(doc, "5.1　扩张窗口：AUC从0.802降至0.759", 2)
    add_p(
        doc,
        "以目标期前60日作为最小训练集；从第61个目标日起，对每个t只用1至t−1日的(特征,标签)拟合Logit，再预测第t日。共得到183个严格时序预测，其中14次违约。M1只用前一日对数成交量，无调参；候选模型保持相同起点、同一预测集。这个设计避免用未来标签训练过去预测，但它仍在看过整段历史后选择M1并设计候选，所以属于时序压力测试，而非独立外部盲测。",
    )
    trows = []
    for _, r in temporal.iterrows():
        trows.append([r["model_label"], str(int(r["k"])), f"{r['in_AIC']:.3f}", f"{r['in_AUC']:.4f}", f"{r['oos_AUC']:.4f}", f"{r['oos_Brier']:.5f}"])
    add_table(doc, ["模型规格", "变量数k", "表内AIC", "表内AUC", "时间外AUC", "时间外Brier"], trows,
              [5.35, 1.25, 2.15, 2.15, 2.4, 2.6], "表6", "扩张窗口时间外验证：183日、14次违约（基线M1与候选扩展）",
              "注：M1为第3题预先选定的基线；其余为本文对比的扩展或探索性变换。所有183个滚动拟合均收敛。时间外AUC与Brier使用各目标日当时可得的训练历史；分类标签来自第3题VaR。",
              font_size=8.1, header_size=7.8, align=["left", "center", "center", "center", "center", "center"],
              bold_rows={0}, row_fills={0: TEAL_PALE})
    add_p(
        doc,
        f"基线的表内AUC **{num(base.in_AUC,4)}** 到时间外 **{num(base.oos_AUC,4)}**，下降 {num((base.in_AUC-base.oos_AUC)*100,1)} 个百分点；时间外95%bootstrap区间 [{num(boot.iloc[1].ci_low,3)}, {num(boot.iloc[1].ci_high,3)}] 仍高于0.5，但下界只0.631。Brier由{num(base.in_Brier,5)}升到{num(base.oos_Brier,5)}（约+5.7%），排序与概率精度都退化。时间序列上的分期AUC也波动：前60日为0.857，第61—120日为0.646，第121—180日为0.661，最后63日没有违约无法估计。可见一个总体AUC混合了不同事件密度的时段，稳定性远不如其数值显得好。",
    )
    add_figure(doc, FIG / "fig4_temporal_roc.png", 14.2, "图4", "样本内 vs 扩张窗口时间外的ROC：AUC由0.802降至0.759",
               "数据来源：task4/outputs/temporal_predictions.csv与roc_curve_baseline.csv。时间外曲线使用183日、14个正类；阶梯的局部跳变仍受少数事件影响。")
    heading(doc, "5.2　复杂度并没有换来稳健性", 2)
    add_p(
        doc,
        "表6显示表内与时间外几乎“反向”：M4量价四因子表内AUC最高之一（0.8158），时间外只有0.7358，低于M1的0.7587；M5六因子表内0.8163，时间外0.5507几乎等于抛硬币，Brier也恶化到0.07796。加入二次项的时间外AUC0.7544，亦未超过线性基线；M2加振幅表内AUC0.8005不升反略降，时间外0.7342。AIC在表内偏好简单模型，而时间外更直接说明：18个正例撑不起十几个相关系数高的技术指标。",
    )
    add_figure(doc, FIG / "fig5_model_comparison_auc.png", 14.5, "图5", "模型复杂度与AUC：样本内变好，时间外未必",
               "数据来源：task4/outputs/temporal_model_comparison.csv。M1为基线；Gap与二次项为探索性规格，其余为第3题候选扩展的子集。")
    add_p(
        doc,
        "岭Logistic进一步验证这一点。对15个标准化技术指标，在λ网格{0.01,0.1,0.5,1,2,5,10,20,50,100}上先做全样本拟合：λ≤0.1时表内AUC约0.839，但这是把每个小概率都往事件方向微调后的内插，不能当外推。对可稳定滚动拟合的λ∈[0.5,100]做同样的183日扩张窗口，时间外AUC最高也只有0.6124（λ=20），Brier0.06860，仍差于单变量基线的0.7587/0.06530。λ<0.5时早期滚动拟合数值不稳定，未获得完整时间外路径，也不应因其较大的表内AUC而入选。",
        align=WD_ALIGN_PARAGRAPH.LEFT,
    )
    heading(doc, "5.3　可解释的改进候选：相对成交量差仍不够稳", 2)
    add_p(
        doc,
        "一个比继续加指标更有经济含义的假设是“成交量相对自身近期水平异常放大”，而不是绝对成交量高。构造 vol_gap60ₜ₋₁=ln(Volumeₜ₋₁)−过去60日ln(Volume)均值，只用t−1及以前的数据；单变量AUC0.6953，与ln(Volume)相关0.841。把它加到基线后，表内AUC升至0.8301、AIC由112.002降至109.1287；但系数为−2.1787（Wald p=0.0427），即在绝对量相同下，近期均值越高反而风险越低，符号不符合“越超常越危险”的简单叙事，提示它可能在拟合局部样本。BIC为119.6079，反而比M1的118.9882差。",
    )
    add_p(
        doc,
        "时间外结果同样不够稳：初窗60日的AUC由0.7587升至0.7747，但Brier由0.06530恶化至0.06735。表7改变训练起点后，Gap模型的AUC只在初窗60/80/100高于基线，在40/50反而更低；Brier则在所有五个窗口都更差。AUC与Brier指向不同结论、方向与效应随起点翻转，按预设标准不应把vol_gap60替换M1；它最多是一个值得在更长样本和更多股票上预注册复核的特征假说。",
    )
    wrows = []
    for _, r in windows.iterrows():
        wrows.append([str(int(r["initial_window"])), str(int(r["oos_n"])), str(int(r["oos_events"])),
                      f"{r['auc_baseline']:.3f}", f"{r['brier_baseline']:.5f}", f"{r['auc_gap']:.3f}", f"{r['brier_gap']:.5f}"])
    add_table(doc, ["初始训练日", "测试日数", "测试事件", "基线AUC", "基线Brier", "Gap AUC", "Gap Brier"], wrows,
              [1.75, 1.55, 1.55, 2.15, 2.25, 2.15, 2.25], "表7", "初窗敏感性：基线与“绝对量+相对量差”Gap模型的时序预测",
              "注：每个初窗均从次一目标日起扩张重估，全部模型在所有测试日收敛；测试集随初窗变短而变长且事件构成不同，故不能把行间差异解释为纯样本量效应。",
              font_size=8.05, align=["center"] * 7)
    add_callout(
        doc,
        "优化实验的结论",
        [
            "**已验证可立即采用的是第3节的决策层改进，而不是更复杂的预测模型。** 保留M1作为排序分数，以固定产能Top10%/Top20%或成本敏感阈值生成名单，比p≥0.5有用。",
            "**模型层改进尚未成立。** 加指标、二次项、岭回归均未优于基线的时间外AUC；相对量差仅在一个初窗上AUC略升，Brier全窗口更差。把这些探索性结果写成“新模型更优”会重复表内过拟合的错误。",
        ],
    )


def build_section6(doc) -> None:
    heading(doc, "06　可行改进方案与最终结论", 1)
    add_lead(
        doc,
        "改进方案分两层：一层是把已有排序分数转成可操作的预警规则，样本内已经显示明确收益；另一层需要新数据、新标签和前瞻验证，目前只能列为按优先级排列的实验，而不是承诺的绩效。",
    )
    heading(doc, "6.1　按优先级排列的可行改进", 2)
    add_bullet(
        doc,
        "**P0｜把阈值决策落地（已验证于回测口径）。** 先确定每期复核容量或误报/漏报成本，再固定Top10%/20%名单或代价敏感阈值。输出不仅是p̂，还要显示阈值、预警日数、预期捕获、误报与漏报；p≥0.5仅在成本比接近1:1时合理。上表所有阈值都是2025-12-01至2026-12-01样本内回溯，前瞻使用应按月重估阈值分布。",
    )
    add_bullet(
        doc,
        "**P1｜把概率校准与风险排序分开。** Brier=0.0618、skill=9.93%只是温和改善；若要直接用p̂的大小，应在滚动时间外预测上做Platt scaling或isotonic校准，并报告校准曲线与Brier；校准器也只能用已实现的过去标签拟合。在完成之前，只用排名，不把0.285等数字当作真实发生概率。",
    )
    add_bullet(
        doc,
        "**P1｜预注册一个简单增量特征并做嵌套时间外。** 相对量差vol_gap60是有动机的候选，但本次同时看了全样本单变量、系数和初窗，属于探索。下一步应在更长历史里预先规定公式、符号、训练窗和更新频率，用嵌套滚动验证AUC、CAP_AR、Brier、校准与子期稳定性；若Drittel以上指标不改善或方向翻转就淘汰。一次只看1—2个候选并做多重比较记录，避免“15个指标×若干阈值”的数据挖掘。",
    )
    add_bullet(
        doc,
        "**P2｜围绕漏报机制增补信息，而非堆同类量价指标。** 错误分析显示无放量的大跌会被漏；可按事先假设加入下跌半方差或下行波动、隔夜跳空幅度、换手率/资金流、市场与行业同日冲击等少量变量。尤其应把“成交量方向”与“价格方向”分开，检验放量上涨、放量下跌、缩量下跌的违约率差异，并使用交互项或分层表；在正类不足时优先描述与预先注册，不要自由拟合复杂模型。",
    )
    add_bullet(
        doc,
        "**P2｜联动重估VaR与标签，防止目标漂移。** 违约定义依赖第3题Weibull VaR；若改用EWMA/GARCH或EVT使阈值随风险状态变化，标签也会变。应联合比较覆盖率、AUC/CAP和误漏成本，而不是固定旧标签只换预测器。并把总体覆盖与月度、事件簇等条件风险一起监控；后期0违约时保留人工阈值审查，避免将“没有报警”误读成“没有风险”。",
    )
    heading(doc, "6.2　五条最终结论", 2)
    add_bullet(
        doc,
        f"**区分力真实但有限，区间不窄。** AUC=0.8017（95%CI 0.703—0.893），Gini=0.6035；CAP_AR=0.6035、CAP面积0.7794。基线远胜随机排序，却只能覆盖Top20%名单中55.6%的违约。",
    )
    add_bullet(
        doc,
        "**AUC好不等于能直接用于预警。** 默认0.5阈值只命中1/18次违约；Top10%名单才有38.9%捕获率、28%精确率。阈值应由预警产能和成本比决定，且必须同时报告召回、精确率与漏报数。",
    )
    add_bullet(
        doc,
        "**表内概率是描述，不是已验证校准。** Brier略优常数基准，最高十分位的预测/实际接近，但样本只有18个事件；不能把单日0.57当确定结论，也不能拿0.802作为未来净收益预测。",
    )
    add_bullet(
        doc,
        "**时间外衰减明显，复杂模型未过压力测试。** 初窗60日的时间外AUC0.759（CI0.631–0.876）、Brier0.06530；M4/M5/岭回归均低于基线。简单、可复算的M1仍是最合理的基准。",
    )
    add_bullet(
        doc,
        "**改进按证据分级。** 现在就能采纳的是名额制/成本敏感阈值；相对量差等其他想法仍需更长、更广样本与嵌套验证才能替代M1。拒绝没有通过时间外检验的复杂度，本身就是避免过拟合的改进。",
    )
    add_callout(
        doc,
        "最终判断",
        [
            "**M1是一个可用的排序基线，不是已证实的预警系统。** 它把高成交量日前后的尾部风险排到前面；正确使用需把p̂当排名而非真相，把阈值当成本选择而非默认0.5，并以时间外表现为主要证据。",
        ],
        fill_color="F1F4F8",
        accent=NAVY2,
    )
    page_break(doc)


def build_appendix(doc) -> None:
    heading(doc, "附录A　复现、文件索引与AI工具声明", 1)
    add_p(
        doc,
        "本报告的全部数值、表格和图形由 R 4.6.1 的 task4/run_task4.R 读取 task3 已生成的预测与标签后重新计算、绘制；Python 排版脚本只读取这些输出并排版，不重新拟合模型或改写概率。所有输入与输出均在 final_task 内，原始数据未改动；时间口径沿用全局约定，目标期止于2026-12-01。",
    )
    heading(doc, "A.1　一键复现与主要输出", 2)
    add_p(doc, "在 final_task 目录依次执行：Rscript --vanilla task4/run_task4.R；随后可执行 python task4/reporting/build_report.py 与 python task4/reporting/build_excel.py 重建本报告及明细工作簿。R 依赖 data.table、ggplot2、scales，不依赖额外统计包。",
          align=WD_ALIGN_PARAGRAPH.LEFT)
    items = [
        "**核心脚本：** task4/run_task4.R（评价、AUC bootstrap、扩张窗口时外、相对量差探索、岭回归与5张图）；依赖输入 task3/outputs/logit_predictions_insample.csv、task3/outputs/logit_model_data.csv、task3/outputs/technical_features_daily.csv、task3/outputs/logit_calibration_deciles.csv。",
        "**评价与决策：** task4/outputs/evaluation_metrics.csv、roc_curve_baseline.csv（244个ROC阈值点）、cap_curve_baseline.csv（244个k点）、threshold_curve.csv（243个候选阈值）、decision_policies.csv（六种规则）、auc_bootstrap_ci.csv（分层bootstrap，B=2000，seed=406）。",
        "**时间外与改进：** task4/outputs/temporal_model_comparison.csv、temporal_predictions.csv（含样本内与时间外预测）、temporal_window_sensitivity.csv、temporal_subperiod_auc.csv、relative_volume_candidates.csv、candidate_gap_coefficients.csv、ridge_validation.csv。",
        "**图形：** task4/figures/fig1_roc_baseline.png、fig2_cap_baseline.png、fig3_precision_recall_budget.png、fig4_temporal_roc.png、fig5_model_comparison_auc.png。均为R直接导出的PNG，不是屏幕截图。",
        "**提交件：** task4/第4题_国电南瑞模型评估与稳健性改进报告.docx（本报告）、同名PDF、task4/第4题_国电南瑞模型评估与稳健性结果.xlsx、task4/run_task4.R、task4/README.md。",
    ]
    for item in items:
        add_p(doc, "•  " + item, size=9.2, indent=False, align=WD_ALIGN_PARAGRAPH.LEFT, line_spacing=1.30, space_after=3)
    heading(doc, "A.2　核心口径速查", 2)
    add_p(doc,
          "AUC：以TPR为纵轴、FPR为横轴，所有阈值点按降序概率生成的阶梯曲线下面积。Gini=2×AUC−1。CAP：按预测概率降序取前k日，x=k/N、y=捕获事件数/n₁，面积为原始AUC_CAP；AR=(AUC_CAP−0.5)/(1−π/2−0.5)。无并列连续分数时AR=Gini。精确率=TP/(TP+FP)，召回率=TP/(TP+FN)，提升=精确率/π；约登J=TPR−FPR。Brier=N⁻¹Σ(p̂−y)²，Brier skill=1−Brier/[π(1−π)]。时间外初窗敏感性使用训练日40/50/60/80/100，各自从下一个目标日起扩张；默认压力测试初窗60日。",
          align=WD_ALIGN_PARAGRAPH.LEFT)
    add_p(doc,
          "所有模型比较和阈值表都基于同一目标期18个正类，区间、p值与差距都可能随新样本变化。M1是第3题在完全相同样本上选出的模型，因此本报告的样本内AUC/CAP仍带选择偏差；时间外检验只消除未来信息进入训练的问题，没有消除特征与模型在同一数据上被选择的偏差，不能替代真正的未来盲测或跨股票验证。",
          align=WD_ALIGN_PARAGRAPH.LEFT)
    heading(doc, "A.3　AI工具使用声明（可直接写入作业）", 2)
    add_callout(doc, "具体工具与边界", [
        "本次任务中，AI工具具体为 **DeepSeek Harness 中的 deepseek-flash 模型**，用于辅助编写、调试R统计与绘图代码，以及协助整理报告结构、文字和排版。数据读取、模型评价、bootstrap、时间外重拟合、岭回归与图形数值均由R4.6.1脚本实际运行产生；Python只进行排版与文件导出。作者已对脚本、结果表、图形和结论进行核对，并对最终报告内容负责。"
    ], fill_color="F1F4F8", accent=NAVY2)
    add_small_note(doc, "免责声明：本报告为R语言课程作业与统计研究，仅供学习交流，不构成证券研究报告、投资建议、估值意见或任何收益承诺。模型未经过独立未来样本或实盘验证。真实使用前应完成外部验证、校准与成本评估。", size=8.2, before=5, after=0)
    page_break(doc)


def build_code_appendix(doc) -> None:
    heading(doc, "附录B　R语言完整源代码", 1)
    add_p(doc, "以下为 task4/run_task4.R 的源文件全文，由排版脚本按当前提交脚本逐行读入；它是生成第4题全部评价、压力测试与图形的实际代码。文件采用UTF-8编码，可在RStudio中打开，或在final_task目录用Rscript运行。", align=WD_ALIGN_PARAGRAPH.LEFT)
    add_small_note(doc, "代码颜色与底纹只为阅读辅助。核心过程：读取task3概率与标签 → 计算ROC/CAP/KS/Brier与阈值决策 → 分层bootstrap → 扩张窗口时间外与相对量差/岭回归探索 → 导出五张图。", size=8.0, before=2, after=7)
    code_text = (TASK_DIR / "run_task4.R").read_text(encoding="utf-8")
    for line in code_text.splitlines():
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(0); pf.space_after = Pt(0); pf.line_spacing = 0.94
        pf.left_indent = Cm(0.08); pf.right_indent = Cm(0.03)
        ppr = p._p.get_or_add_pPr()
        shd = OxmlElement("w:shd"); shd.set(qn("w:fill"), "F7F9FC"); ppr.append(shd)
        run = p.add_run(line if line else " ")
        set_run_font(run, size=7.05, color="1D2733", name="Consolas")
        run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")


def main() -> None:
    doc = Document()
    section = doc.sections[0]
    setup_document(doc, section)
    props = doc.core_properties
    props.title = "国电南瑞（600406）ROC/CAP模型评估与稳健性改进"
    props.subject = "R语言期末大作业 第4题"
    props.author = "R语言期末大作业"
    props.keywords = "国电南瑞,600406,ROC,CAP,AUC,Logit,阈值,时间外验证"
    props.comments = "数值由 task4/run_task4.R 生成；Python仅排版。"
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
