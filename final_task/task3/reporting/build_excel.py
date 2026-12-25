"""Build the formatted Excel companion for task 3 from R outputs only.

The workbook is a presentation layer: all estimates, tests, probabilities and
features are read from task3/outputs; nothing is re-estimated here.
"""
from __future__ import annotations

from copy import copy
import math
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet


TASK_DIR = Path(__file__).resolve().parents[1]
OUT = TASK_DIR / "outputs"
OUT_XLSX = TASK_DIR / "第3题_国电南瑞滚动VaR与违约Logit结果.xlsx"
FONT_CN = "Microsoft YaHei"

NAVY = "14213D"
TEAL = "0F6E6E"
TEAL_PALE = "F0F7F6"
CREAM = "FFF7E8"
BRICK = "A63D40"
TEXT = "1F2933"
MUTED = "5B6770"
WHITE = "FFFFFF"
GRID = "D6DEE5"
ALT = "F5F8FA"
BLUSH = "FFF1EE"

THIN = Side(style="thin", color=GRID)


def rd(name: str) -> pd.DataFrame:
    return pd.read_csv(OUT / name, encoding="utf-8-sig")


var = rd("var_forecast.csv")
bt = rd("var_backtest_tests.csv")
psum = rd("var_parameter_summary.csv")
month = rd("monthly_defaults.csv")
features = rd("technical_features_daily.csv")
fdict = rd("feature_dictionary.csv")
uni = rd("univariate_logit_screening.csv")
comp = rd("logit_model_comparison.csv")
step = rd("logit_stepwise_selection.csv")
coef = rd("logit_final_coefficients.csv")
metric = rd("logit_final_metrics.csv")
pred = rd("logit_predictions_insample.csv")
cal = rd("logit_calibration_deciles.csv")
cmat = rd("feature_correlation_matrix.csv")
curve = rd("logit_curve_data.csv")

BT = {str(r.metric): float(r.value) for r in bt.itertuples(index=False)}
MT = {str(r.metric): float(r.value) for r in metric.itertuples(index=False)}


def fill(color: str) -> PatternFill:
    return PatternFill("solid", fgColor=color)


def clean(value):
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        value = float(value)
        return None if (math.isnan(value) or math.isinf(value)) else value
    if isinstance(value, (pd.Timestamp,)):
        return value.strftime("%Y-%m-%d")
    return value


def merged_bar(
    ws: Worksheet,
    row: int,
    ncols: int,
    text: str,
    bg: str,
    color: str,
    size: float = 11,
    height: float = 26,
    bold: bool = True,
    indent: int = 1,
) -> None:
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncols)
    for j in range(1, ncols + 1):
        ws.cell(row, j).fill = fill(bg)
    c = ws.cell(row, 1, text)
    c.font = Font(name=FONT_CN, size=size, bold=bold, color=color)
    c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=indent)
    ws.row_dimensions[row].height = height


def finish_sheet(
    ws: Worksheet,
    title: str,
    subtitle: str,
    ncols: int,
    tab_color: str = TEAL,
    zoom: int = 90,
) -> None:
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = tab_color
    ws.sheet_view.zoomScale = zoom
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
    for j in range(1, ncols + 1):
        ws.cell(1, j).fill = fill(NAVY)
        ws.cell(2, j).fill = fill(TEAL_PALE)
    c = ws.cell(1, 1, title)
    c.font = Font(name=FONT_CN, size=17, bold=True, color=WHITE)
    c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 35
    c = ws.cell(2, 1, subtitle)
    c.font = Font(name=FONT_CN, size=9, color=MUTED)
    c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    ws.row_dimensions[2].height = 25
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def add_note(
    ws: Worksheet, row: int, text: str, ncols: int, height: float = 27, bg: str = TEAL_PALE
) -> int:
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncols)
    for j in range(1, ncols + 1):
        ws.cell(row, j).fill = fill(bg)
    c = ws.cell(row, 1, text)
    c.font = Font(name=FONT_CN, size=8.2, color=MUTED, italic=True)
    c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    ws.row_dimensions[row].height = height
    return row + 1


def write_spec(
    ws: Worksheet,
    start_row: int,
    df: pd.DataFrame,
    specs: list[tuple[str, str, float, str | None, str]],
    row_height: float | None = None,
    header_bg: str = TEAL,
    header_height: float = 32,
) -> int:
    """Write a DataFrame. Each spec is (header, source column, width, format, alignment)."""
    for j, (head, key, width, fmt, _align) in enumerate(specs, start=1):
        c = ws.cell(start_row, j, head)
        c.font = Font(name=FONT_CN, size=9.2, bold=True, color=WHITE)
        c.fill = fill(header_bg)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = Border(bottom=Side(style="medium", color=header_bg))
        ws.column_dimensions[get_column_letter(j)].width = width
    ws.row_dimensions[start_row].height = header_height
    for i, (_, r) in enumerate(df.iterrows(), start=start_row + 1):
        alt = ((i - start_row) % 2 == 0)
        for j, (_head, key, _width, fmt, align) in enumerate(specs, start=1):
            c = ws.cell(i, j, clean(r[key]))
            c.font = Font(name=FONT_CN, size=9, color=TEXT)
            c.fill = fill(ALT if alt else WHITE)
            c.alignment = Alignment(horizontal=align, vertical="center", wrap_text=False)
            c.border = Border(bottom=THIN)
            if fmt:
                c.number_format = fmt
        if row_height:
            ws.row_dimensions[i].height = row_height
    return start_row + len(df) + 1


def paint_row(ws: Worksheet, row: int, ncols: int, bg: str, color: str = TEXT, bold: bool = False) -> None:
    for j in range(1, ncols + 1):
        c = ws.cell(row, j)
        c.fill = fill(bg)
        c.font = Font(name=FONT_CN, size=9, color=color, bold=bold)


def simple_table(
    ws: Worksheet, start_row: int, headers: list[str], rows: list[list], widths: list[float] | None = None,
    aligns: list[str] | None = None, header_bg: str = TEAL, row_height: float | None = None,
    highlight: set[int] | None = None,
) -> int:
    for j, h in enumerate(headers, start=1):
        c = ws.cell(start_row, j, h)
        c.font = Font(name=FONT_CN, size=9.2, bold=True, color=WHITE)
        c.fill = fill(header_bg)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = Border(bottom=Side(style="medium", color=header_bg))
    ws.row_dimensions[start_row].height = 32
    if widths:
        for j, width in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(j)].width = width
    for i, row in enumerate(rows, start=start_row + 1):
        for j, raw in enumerate(row, start=1):
            c = ws.cell(i, j, clean(raw))
            c.font = Font(name=FONT_CN, size=9, color=TEXT)
            c.fill = fill(ALT if (i - start_row) % 2 == 0 else WHITE)
            c.alignment = Alignment(horizontal=(aligns[j - 1] if aligns else "left"), vertical="center")
            c.border = Border(bottom=THIN)
        if highlight and (i - start_row) in highlight:
            for j in range(1, len(headers) + 1):
                ws.cell(i, j).fill = fill(TEAL_PALE)
                ws.cell(i, j).font = Font(name=FONT_CN, size=9, bold=True, color=TEAL)
        if row_height:
            ws.row_dimensions[i].height = row_height
    return start_row + len(rows) + 1


def build_overview(wb: Workbook) -> None:
    ws = wb.active
    ws.title = "概览"
    ws.sheet_properties.tabColor = BRICK
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 92
    ncols = 6
    widths = [25, 20, 22, 20, 22, 20]
    for j, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.merge_cells("A1:F1")
    ws.merge_cells("A2:F2")
    for j in range(1, ncols + 1):
        ws.cell(1, j).fill = fill(NAVY)
        ws.cell(2, j).fill = fill(TEAL_PALE)
    ws["A1"] = "第3题 · 国电南瑞（600406）滚动 Weibull VaR 与违约 Logit｜结果总览"
    ws["A1"].font = Font(name=FONT_CN, size=18, bold=True, color=WHITE)
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 38
    ws["A2"] = "VaR预测期 2025-12-01 至 2026-12-01　｜　243 个目标日 / 18 日违约　｜　滚动窗口252日　｜　R 4.6.1"
    ws["A2"].font = Font(name=FONT_CN, size=9.4, color=MUTED)
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 27

    merged_bar(ws, 4, 6, "01　四条核心结论", TEAL, WHITE, size=11.5, height=25)
    conclusions = [
        "① 总体覆盖未拒绝原假设，但点估计偏高：18/243＝7.41%，比5%高2.41个百分点；Kupiec LR＝2.599、p＝0.107，二项上尾概率p＝0.064；只能说样本证据不足以判失真，不能宣称模型完美。",
        "② 违约明显早期集中、后期消失：18次全部发生于2026-01-14至2026-07-24；1—7月139个交易日内18次（12.95%），其余104日0次。Christoffersen独立性p＝0.742，但全期覆盖掩盖了阶段差异。",
        "③ 15个候选技术指标中，前一交易日对数成交量最突出：一元Logit标准化β＝+1.126（Wald p＝3.26×10⁻⁵），表观AUC＝0.802；振幅AUC＝0.741、20日波动率AUC＝0.685紧随。AIC/BIC逐步筛选最终均只保留log_volume。",
        "④ 主模型为原始尺度logit(p)＝−38.370＋1.969×ln(Volumeₜ₋₁)：每增加1个对数单位，违约优势比OR＝7.164；标准化后每+1SD的OR＝3.083；AIC＝112.002、BIC＝118.988、McFadden R²＝0.158、样本内AUC＝0.8017。仅属同一目标年的表内建模诊断。",
    ]
    for i, txt in enumerate(conclusions, start=5):
        bg = TEAL_PALE if i % 2 == 1 else "FFF5EF"
        merged_bar(ws, i, 6, txt, bg, TEXT, size=9.2, height=46 if i in (6, 7) else 37, bold=False)

    merged_bar(ws, 10, 6, "02　关键统计快照（详细数值见本工作簿各工作表）", TEAL, WHITE, size=11.5, height=25)
    headers = ["指标", "数值", "指标", "数值", "指标", "数值"]
    rows = [
        ["预测日数 / 违约数", f"{int(BT['n_forecast'])} / {int(BT['n_default'])}", "实际违约率", f"{100*BT['default_rate']:.2f}%", "名义违约率", "5.00%"],
        ["Kupiec p值", f"{BT['kupiec_p']:.3f}", "Christoffersen独立性p", f"{BT['christoffersen_p_ind']:.3f}", "条件覆盖p", f"{BT['christoffersen_p_cc']:.3f}"],
        ["VaR均值（正数）", f"{100*psum.loc[psum.variable=='VaR95','mean'].iloc[0]:.2f}%", "VaR范围", "1.92%—2.61%", "Weibull形状k范围", "1.066—1.355"],
        ["Logit事件 / 非事件", "18 / 225", "样本内AUC", f"{MT['AUC_apparent']:.3f}", "Brier skill", f"{100*MT['Brier_skill_vs_base']:.2f}%"],
        ["对数似然（模型）", f"{MT['loglik_model']:.2f}", "AIC / BIC", f"{MT['AIC']:.2f} / {MT['BIC']:.3f}", "McFadden R²", f"{MT['mcfadden_r2']:.3f}"],
    ]
    simple_table(ws, 11, headers, rows, widths, aligns=["left", "center"] * 3)
    for i in range(12, 17):
        for j in (2, 4, 6):
            ws.cell(i, j).font = Font(name=FONT_CN, size=9.3, bold=True, color=NAVY)
    add_note(ws, 17, "口径：VaR为正的损失额度，违约定义 Dₜ=1{Lₜ>VaR₀.₉₅(t)}（严格大于）；Logit的目标日与VaR同一行，全部特征取t−1日。AUC、p值与Brier均为243日表内描述，不是独立样本外评估。", 6, 32)

    merged_bar(ws, 19, 6, "03　怎样读这份结果", TEAL, WHITE, size=11.5, height=25)
    tips = [
        "• 总体覆盖“未拒绝”不等于每天都合理：负收益占比π与形状k只在240个左右负收益上滚动估计，7月后λ上升，阈值从约2.0%升至约2.6%，早期低估、后期零违约提示条件风险仍存在。",
        "• 成交量是预警线索，不宜直接解读为原因：高成交量可能来自波动、信息或市场状态；高成交量日不一定违约，预测概率最高的2026-01-20当日实际未违约。",
        "• 建模筛选、标准化与显著性都使用同一目标年；本工作簿用于复现和衔接第4题ROC/CAP评估，不构成样本外验证或投资建议。",
    ]
    for i, txt in enumerate(tips, start=20):
        merged_bar(ws, i, 6, txt, CREAM if i == 20 else WHITE, TEXT, size=9.1, height=32, bold=False)
        for j in range(1, 7):
            ws.cell(i, j).border = Border(bottom=THIN)

    merged_bar(ws, 24, 6, "04　工作簿导航", TEAL, WHITE, size=11.5, height=25)
    nav = [
        ("VaR逐日", "243日实际收益/损失、252日窗口、π/k/λ、条件尾概率、VaR与违约标记"),
        ("VaR回测", "Kupiec、二项上尾、Christoffersen独立性与条件覆盖、转移计数"),
        ("滚动参数", "π、k、λ、VaR95的min/q25/median/mean/q75/max"),
        ("月度违约", "13个月预测天数、期望违约数、实际违约数与当月违约率"),
        ("技术指标", "1007行复权价、成交量及15个原始技术指标；预热期空值保留"),
        ("特征字典", "15个指标的family、中文名称和R变量名"),
        ("单变量Logit", "15个指标各自一元标准Logit的β、SE、Wald检验与表观AUC"),
        ("模型比较", "零模型与M1—M6的变量数、logLik、AIC、BIC、AUC与McFadden R²"),
        ("主模型结果", "M1原始/标准化系数、95%CI、OR及拟合汇总；AIC/BIC逐步筛选"),
        ("违约预测", "243日实际违约标签、收益率、前日ln成交量、z值、预测概率"),
        ("校准十分位", "按预测概率十等分的样本数、平均预测概率、实际违约率与事件数"),
        ("特征相关", "15个无量纲技术指标的Pearson相关矩阵（热力色阶）"),
        ("拟合曲线", "主模型预测概率曲线网格：250个ln成交量点与对应概率"),
    ]
    nav_rows = [[a, b] for a, b in nav]
    simple_table(ws, 25, ["工作表", "主要内容"], nav_rows, widths, aligns=["left", "left"], header_bg=TEAL)
    for r in range(25, 26 + len(nav_rows)):
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
        for j in range(2, 7):
            ws.cell(r, j).fill = copy(ws.cell(r, 2).fill)
            ws.cell(r, j).border = Border(bottom=THIN)
        ws.row_dimensions[r].height = 24
    ws.row_dimensions[25].height = 27
    ws.print_area = f"A1:F{25 + len(nav_rows)}"


def build_var_daily(wb: Workbook) -> None:
    ws = wb.create_sheet("VaR逐日")
    specs = [
        ("目标日 t", "date", 12, None, "center"), ("实际收益 rₜ", "ret", 12, "0.00%", "right"),
        ("损失幅度 Lₜ", "loss", 12, "0.00%", "right"), ("窗口起始", "window_start", 12, None, "center"),
        ("窗口结束", "window_end", 12, None, "center"), ("窗口天数", "n_window", 10, "0", "center"),
        ("负收益数", "n_loss_obs", 10, "0", "center"), ("下跌占比 π", "pi_neg", 11, "0.00%", "right"),
        ("形状 k", "shape_k", 10, "0.000", "right"), ("尺度 λ", "scale_lambda", 11, "0.000%", "right"),
        ("负对数似然", "neg_loglik", 12, "0.00", "right"), ("收敛码", "convergence", 9, "0", "center"),
        ("条件尾概率", "cond_tail_prob", 12, "0.000%", "right"), ("VaR95(正)", "VaR95", 12, "0.000%", "right"),
        ("违约 Dₜ", "default", 9, "0", "center"), ("超出VaR损失", "excess_loss", 13, "0.00%", "right"),
    ]
    finish_sheet(ws, "VaR逐日明细｜实际收益、滚动窗口、Weibull参数、阈值与违约标签",
                 "243个预测日 · 每个t用t−1及之前252个收盘到收盘简单收益日估计 · 红底=实际损失严格超过当日VaR95", len(specs), tab_color=TEAL)
    end = write_spec(ws, 4, var, specs)
    ws.freeze_panes = "B5"
    ws.auto_filter.ref = f"A4:P{end-1}"
    breach_rows = [i for i in range(5, end) if ws.cell(i, 15).value == 1]
    for r in breach_rows:
        paint_row(ws, r, len(specs), BLUSH, BRICK, True)
    add_note(ws, end + 1, "读法：收益/损失为同一收盘到收盘收益的两面，Lₜ=−rₜ；π为窗口内r<0的频率；条件于负收益的损失−r|r<0服从Weibull(k,λ)。本表区间以交易日期标识，252指完整收益观测数。", len(specs), 32)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1


def build_var_backtest(wb: Workbook) -> None:
    ws = wb.create_sheet("VaR回测")
    finish_sheet(ws, "VaR回测｜无条件覆盖、独立性、条件覆盖与转移计数",
                 "243个交易日构成242个相邻配对用于Christoffersen检验；所有p值未作多重检验校正", 4)
    rows = [
        ["预测日数 T", int(BT["n_forecast"]), "2025-12-01至2026-12-01", "d"],
        ["实际违约数", int(BT["n_default"]), "损失严格超过当日VaR", "d"],
        ["名义违约率 α", BT["alpha"], "95% VaR的目标概率", "p"],
        ["实际违约率", BT["default_rate"], "18/243", "p"],
        ["期望违约数", BT["expected_default"], "T×0.05", "f2"],
        ["平均VaR（正损失）", float(psum.loc[psum.variable == "VaR95", "mean"].iloc[0]), "243日阈值均值", "p"],
        ["Kupiec LR", BT["kupiec_lr"], "H₀: 实际违约率=5%；渐近χ²(1)", "f3"],
        ["Kupiec p值", BT["kupiec_p"], "5%水平不拒绝H₀", "f3"],
        ["二项上尾概率", BT["binomial_upper_p"], "P(X≥18 | X~Bin(243,0.05))；单边、边际不显著", "f3"],
        ["Christoffersen独立性LR", BT["christoffersen_lr_ind"], "H₀: 违约不具一阶时间依赖；渐近χ²(1)", "f3"],
        ["独立性p值", BT["christoffersen_p_ind"], "不拒绝一阶独立性", "f3"],
        ["Christoffersen条件覆盖LR", BT["christoffersen_lr_cc"], "联合覆盖与独立性；渐近χ²(2)", "f3"],
        ["条件覆盖p值", BT["christoffersen_p_cc"], "不拒绝联合原假设", "f3"],
        ["转移计数 n₀₀（前日正常→当日正常）", int(BT["n00"]), "Dₜ₋₁=0→Dₜ=0", "d"],
        ["转移计数 n₀₁（正常→违约）", int(BT["n01"]), "Dₜ₋₁=0→Dₜ=1", "d"],
        ["转移计数 n₁₀（违约→正常）", int(BT["n10"]), "Dₜ₋₁=1→Dₜ=0", "d"],
        ["转移计数 n₁₁（违约→违约）", int(BT["n11"]), "Dₜ₋₁=1→Dₜ=1；仅1次", "d"],
    ]
    fmts = {"p": "0.000%", "f2": "0.00", "f3": "0.000", "d": "0"}
    data = [[r[0], r[1], r[2]] for r in rows]
    for i, r in enumerate(rows, start=5):
        ws.cell(i, 1, r[0]); ws.cell(i, 2, clean(r[1])).number_format = fmts[r[3]]; ws.cell(i, 3, r[2])
    for j, h in enumerate(["统计量", "数值", "定义 / 解释"], start=1):
        c = ws.cell(4, j, h); c.font = Font(name=FONT_CN, size=9.2, bold=True, color=WHITE); c.fill = fill(TEAL)
        c.alignment = Alignment(horizontal="center", vertical="center"); c.border = Border(bottom=Side(style="medium", color=TEAL))
    for j, w in enumerate([38, 18, 91], start=1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.row_dimensions[4].height = 30
    for i in range(5, 5 + len(rows)):
        for j in range(1, 4):
            c = ws.cell(i, j); c.font = Font(name=FONT_CN, size=9, color=(TEAL if j == 2 else TEXT), bold=(j == 2))
            c.fill = fill(ALT if (i - 4) % 2 == 0 else WHITE); c.border = Border(bottom=THIN)
            c.alignment = Alignment(horizontal=("center" if j == 2 else "left"), vertical="center", wrap_text=(j == 3))
        ws.row_dimensions[i].height = 23
    # key rows highlighted
    for rr in (9, 12, 15):
        for j in range(1, 4):
            ws.cell(rr, j).fill = fill(TEAL_PALE)
    add_note(ws, 23, "结论：总体覆盖和Christoffersen检验均未在5%水平拒绝原假设；但18次全部落在2026-01-14至2026-07-24，8月后为0，提示无条件“平均覆盖”不能代替对条件风险的持续监控。条件覆盖联合检验固定按χ²(2)取值。", 3, 39)
    add_note(ws, 25, "数据来源：outputs/var_backtest_tests.csv。LR公式见报告§3；所有检验仅针对这一个标的、这一目标年，不作跨样本保证。", 3, 23, CREAM)
    ws.print_area = "A1:C26"


def build_params(wb: Workbook) -> None:
    ws = wb.create_sheet("滚动参数")
    finish_sheet(ws, "243个滚动窗口的Weibull参数与VaR分布",
                 "每行一个窗口；分位数用R type=7 · π为负收益占比 · λ和VaR为正的损失额度", 7)
    label = {"pi_neg": "下跌日占比 π", "shape_k": "形状参数 k", "scale_lambda": "条件尺度 λ", "VaR95": "95% VaR（正）"}
    fmt = {"pi_neg": "0.00%", "shape_k": "0.000", "scale_lambda": "0.000%", "VaR95": "0.00%"}
    specs = [("参数", "variable", 22, None, "left")] + [
        ("最小值", "min", 15, None, "right"), ("25%分位", "q25", 15, None, "right"),
        ("中位数", "median", 15, None, "right"), ("均值", "mean", 15, None, "right"),
        ("75%分位", "q75", 15, None, "right"), ("最大值", "max", 15, None, "right"),
    ]
    df = psum.copy()
    df["variable"] = df["variable"].map(label)
    end = write_spec(ws, 4, df, specs, row_height=24)
    for i, orig in enumerate(psum["variable"], start=5):
        for j in range(2, 8):
            ws.cell(i, j).number_format = fmt[orig]
    add_note(ws, end + 1, "解释：k>1使条件损失分布呈单峰；k在1.066—1.355之间，λ在0.886%—1.390%之间，VaR95在1.918%—2.610%之间。三者均为实现值，不是未来参数预测。", 7, 30)


def build_monthly(wb: Workbook) -> None:
    ws = wb.create_sheet("月度违约")
    finish_sheet(ws, "月度违约｜实际违约次数对比按5%计算的期望次数",
                 "月按目标日t自然月分组 · 2026-12仅包含12-01一个交易日 · 期望=交易日数×5%", 5)
    specs = [("月份", "month", 15, None, "center"), ("预测交易日数", "n_days", 15, "0", "center"),
             ("期望违约数（5%）", "expected_default", 18, "0.00", "right"),
             ("实际违约数", "breaches", 14, "0", "center"), ("当月违约率", "breach_rate", 15, "0.00%", "right")]
    end = write_spec(ws, 4, month, specs, row_height=23)
    for r in range(5, end):
        if ws.cell(r, 4).value and ws.cell(r, 4).value >= 4:
            paint_row(ws, r, 5, BLUSH, BRICK, True)
    add_note(ws, end + 1, "读数：2026年1—7月共18次违约；2026年8—12月及2025年12月均为0次。月度样本只有14—23个交易日，单月比较仅作描述，不用作显著性结论。", 5, 29)


def build_features(wb: Workbook) -> None:
    ws = wb.create_sheet("技术指标")
    specs = [("date", "date", 12, None, "center"), ("close_tr", "close_tr", 11, "0.0000", "right"),
             ("volume", "volume", 13, "#,##0", "right"), ("log_volume", "log_volume", 11, "0.0000", "right"),
             ("volume_ratio20", "volume_ratio20", 14, "0.000", "right"), ("amplitude", "amplitude", 10, "0.00%", "right"),
             ("ret1", "ret1", 10, "0.00%", "right"), ("ret5", "ret5", 10, "0.00%", "right"),
             ("ret20", "ret20", 10, "0.00%", "right"), ("vol20", "vol20", 10, "0.00%", "right"),
             ("macd_dif_pct", "macd_dif_pct", 13, "0.0000", "right"), ("macd_hist_pct", "macd_hist_pct", 14, "0.0000", "right"),
             ("kdj_k", "kdj_k", 9, "0.00", "right"), ("kdj_d", "kdj_d", 9, "0.00", "right"),
             ("kdj_j", "kdj_j", 9, "0.00", "right"), ("obv_z20", "obv_z20", 10, "0.00", "right"),
             ("obv_slope20", "obv_slope20", 12, "0.0000", "right"), ("cci14", "cci14", 10, "0.00", "right")]
    finish_sheet(ws, "技术指标逐日构造｜1007行原始指标（到2026-12-01为止）",
                 "所有指标只向后看；价格为连续复权总收益价close_tr，high/low以close_tr/close近似同比例复权；预热期NaN为设计使然", len(specs))
    end = write_spec(ws, 4, features, specs)
    ws.freeze_panes = "B5"
    ws.auto_filter.ref = f"A4:R{end-1}"
    add_note(ws, end + 1, "特征时点：预测目标日t的Logit使用t−1收盘后可知的lag_*列（logit_model_data.csv），本表为未经滞后的原始信号日指标。R源码与逐变量定义见附录及 outputs/feature_dictionary.csv。", len(specs), 29)


def build_dictionary(wb: Workbook) -> None:
    ws = wb.create_sheet("特征字典")
    finish_sheet(ws, "特征字典｜15个技术指标的中文名称、类别与R字段", "无外部数据、无未来行情的候选解释变量", 4)
    specs = [("序号", "_i", 8, "0", "center"), ("R变量名（原始）", "variable", 23, None, "left"),
             ("类别", "family", 14, None, "center"), ("中文名称", "label", 32, None, "left")]
    df = fdict.copy(); df.insert(0, "_i", np.arange(1, len(df) + 1))
    end = write_spec(ws, 4, df, specs, row_height=23)
    add_note(ws, end + 1, "滞后列命名：在Logit建模文件中，原始指标加前缀lag_；标准化列加前缀z_。vol20是20日滚动简单收益样本标准差；amplitude使用shift(close_tr)作分母。", 4, 29)


def build_univariate(wb: Workbook) -> None:
    ws = wb.create_sheet("单变量Logit")
    finish_sheet(ws, "15个候选技术指标的单变量标准Logit筛查（每个模型 n=243）",
                 "按表观AUC降序 · β为1个单位标准化指标的logit斜率 · Wald p未作多重比较校正 · 全部为表内描述", 10)
    specs = [("指标（中文）", "label", 24, None, "left"), ("family", "family", 11, None, "center"),
             ("R变量名", "variable", 18, None, "left"), ("违约日均值", "mean_default", 13, "0.0000", "right"),
             ("未违约均值", "mean_nodefault", 14, "0.0000", "right"), ("标准化 β", "beta_std", 12, "+0.000;-0.000", "right"),
             ("标准误", "se_std", 10, "0.000", "right"), ("Wald z", "z_wald", 10, "+0.00;-0.00", "right"),
             ("Wald p", "p_wald", 13, "0.00E+00", "right"), ("表观AUC", "auc_apparent", 12, "0.000", "right")]
    end = write_spec(ws, 4, uni, specs, row_height=23)
    # Emphasise the strongest candidates and add a color scale to AUC.
    for r in range(5, end):
        auc = ws.cell(r, 10).value
        if auc is not None and auc >= 0.70:
            for j in range(1, 11):
                ws.cell(r, j).fill = fill(TEAL_PALE)
            for j in (6, 8, 9, 10):
                ws.cell(r, j).font = Font(name=FONT_CN, size=9, bold=True, color=TEAL)
    ws.conditional_formatting.add(f"J5:J{end-1}", ColorScaleRule(start_type="num", start_value=0.5, start_color="FFFFFF", mid_type="num", mid_value=0.65, mid_color="D7ECE9", end_type="num", end_value=0.85, end_color="5EA6A6"))
    add_note(ws, end + 1, "读法：表6按Wald p升序，本表改按AUC降序便于识别区分力。t−1成交量对数与振幅、波动率、量比高度相关；同时放入多个指标并未改善信息准则。", 10, 30)
    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:J{end-1}"


def build_comparison(wb: Workbook) -> None:
    ws = wb.create_sheet("模型比较")
    finish_sheet(ws, "Logit模型比较｜不同事先设定的多变量规格，AIC/BIC与表观AUC",
                 "变量越多不一定越好；M1只含对数成交量 · 模型均为243日表内拟合与评价", 10)
    specs = [("模型", "model", 25, None, "left"), ("变量数", "n_predictors", 9, "0", "center"),
             ("解释变量", "predictors", 108, None, "left"), ("对数似然", "loglik", 12, "0.000", "right"),
             ("AIC", "aic", 11, "0.000", "right"), ("BIC", "bic", 11, "0.000", "right"),
             ("残差偏差", "residual_deviance", 12, "0.000", "right"), ("残差df", "df_residual", 10, "0", "center"),
             ("表观AUC", "auc_apparent", 11, "0.000", "right"), ("McFadden R²", "mcfadden", 12, "0.000", "right")]
    comp_disp = comp.copy()
    # Keep the exact 15-name list in the R CSV; use a concise display label in the wide table.
    for idx, r in comp_disp.iterrows():
        if int(r["n_predictors"]) == 15:
            comp_disp.at[idx, "predictors"] = "全部15个候选指标（见“单变量Logit”表）"
    end = write_spec(ws, 4, comp_disp, specs, row_height=25)
    for r in range(5, end):
        if str(ws.cell(r, 1).value).startswith("M1"):
            paint_row(ws, r, 10, TEAL_PALE, TEAL, True)
    add_note(ws, end + 1, "选择：M1的AIC=112.002/BIC=118.988在候选规格中最低；从全15变量出发的AIC与BIC双向逐步回归都最终保留z_log_volume。该结论是同一目标年内的模型诊断，不是样本外选择。", 10, 31)
    r = end + 3
    merged_bar(ws, r, 10, "逐步选择记录（outputs/logit_stepwise_selection.csv）", TEAL, WHITE, size=11, height=24)
    for j, h in enumerate(["准则", "最终保留变量"], start=1):
        c = ws.cell(r + 1, j, h); c.font = Font(name=FONT_CN, size=9, bold=True, color=WHITE); c.fill = fill(TEAL); c.alignment = Alignment(horizontal="center")
    for i, rr in enumerate(step.itertuples(index=False), start=r + 2):
        ws.cell(i, 1, str(rr.criterion)); ws.cell(i, 2, str(rr.selected))
        for j in (1, 2):
            ws.cell(i, j).font = Font(name=FONT_CN, size=9, color=TEXT); ws.cell(i, j).border = Border(bottom=THIN); ws.cell(i, j).alignment = Alignment(horizontal="left" if j == 2 else "center")


def build_final_model(wb: Workbook) -> None:
    ws = wb.create_sheet("主模型结果")
    finish_sheet(ws, "主模型M1：logit(pₜ)=β₀+β₁·ln(Volumeₜ₋₁)",
                 "原始尺度最大似然Logit · OR只对斜率定义 · 原始尺度标准误/z/p与标准化模型数值一致", 8)
    names = {"Intercept (raw)": "截距 β₀（原始尺度）", "lag_log_volume": "β₁：ln(Volumeₜ₋₁)（原始尺度）", "z_log_volume": "β₁：z(log_volume)（每+1 SD）"}
    df = coef.copy(); df["parameter"] = df["parameter"].map(names)
    specs = [("参数", "parameter", 30, None, "left"), ("估计", "estimate", 13, "0.000", "right"),
             ("标准误", "std_error", 11, "0.000", "right"), ("z值", "z_value", 10, "0.00", "right"),
             ("Wald p", "p_value", 12, "0.00E+00", "right"), ("优势比 OR", "odds_ratio", 12, "0.000", "right"),
             ("OR 95%CI下限", "or_ci_low", 13, "0.000", "right"), ("OR 95%CI上限", "or_ci_high", 13, "0.000", "right")]
    end = write_spec(ws, 4, df, specs, row_height=25)
    add_note(ws, end + 1, "主模型原始系数：β₁=+1.969（SE=0.474，z=4.15，p=3.26×10⁻⁵）；每增加1个对数单位，违约优势×7.164，95%CI 2.830—18.139。标准化系数β=1.126，每+1SD的OR=3.083，95%CI1.813—5.244。截距不作因果解读。", 8, 35)
    r = end + 3
    merged_bar(ws, r, 8, "样本内拟合与预测汇总（同一243日，不是独立样本外验证）", TEAL, WHITE, size=11, height=25)
    mrows = [
        ["观测数 T", "243"], ["违约 / 非违约", "18 / 225"], ["每参数事件数（M1）", "18.0"], ["基础违约率", "7.41%"],
        ["对数似然：零模型", f"{MT['loglik_null']:.3f}"], ["对数似然：主模型", f"{MT['loglik_model']:.3f}"],
        ["残差偏差", f"{MT['residual_deviance']:.3f}"], ["残差自由度", f"{int(MT['df_residual'])}"],
        ["AIC", f"{MT['AIC']:.3f}"], ["BIC", f"{MT['BIC']:.3f}"], ["McFadden R²", f"{MT['mcfadden_r2']:.4f}"],
        ["表观AUC（样本内）", f"{MT['AUC_apparent']:.4f}"], ["Brier分数", f"{MT['Brier']:.4f}"],
        ["Brier skill vs 基础概率", f"{100*MT['Brier_skill_vs_base']:.2f}%"],
        ["似然比统计量 −2Δℓ", f"{2*(MT['loglik_model']-MT['loglik_null']):.3f}"],
    ]
    simple_table(ws, r + 1, ["拟合指标", "结果"], mrows, widths=None, aligns=["left", "center"])
    for rr in range(r + 2, r + 2 + len(mrows)):
        ws.cell(rr, 2).font = Font(name=FONT_CN, size=9, bold=True, color=NAVY)
    add_note(ws, r + 2 + len(mrows), "AIC=−2ℓ+2k，BIC=−2ℓ+k·ln(n)，k含截距与斜率：M1共2个估计参数，故AIC=−2×(−54.001)+2×2=112.002；BIC=−2×(−54.001)+2×ln(243)=118.988。McFadden R²=1−ℓ_model/ℓ_null=0.1584；Brier skill=1−Brier/Brier_null=9.93%。以上全部为同一243日表内结果。", 8, 34, CREAM)


def build_predictions(wb: Workbook) -> None:
    ws = wb.create_sheet("违约预测")
    finish_sheet(ws, "主模型逐日预测｜实际违约标签、前一日成交量与预测概率",
                 "特征时点严格为t−1收盘后；目标标签Dₜ与VaR表同一行；按概率降序可在第4题计算ROC/CAP", 6)
    df = pred.sort_values(["pred_prob", "date"], ascending=[False, True]).reset_index(drop=True)
    specs = [("目标日 t", "date", 13, None, "center"), ("实际违约 Dₜ", "y", 12, "0", "center"),
             ("实际收益 rₜ", "ret", 13, "0.00%", "right"), ("ln(Volumeₜ₋₁)", "lag_log_volume", 16, "0.0000", "right"),
             ("z(log_volume)", "z_log_volume", 15, "+0.000;-0.000", "right"), ("预测违约概率", "pred_prob", 16, "0.0000%", "right")]
    end = write_spec(ws, 4, df, specs, row_height=21)
    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:F{end-1}"
    for i in range(5, end):
        if ws.cell(i, 2).value == 1:
            paint_row(ws, i, 6, BLUSH, BRICK, True)
    ws.conditional_formatting.add(f"F5:F{end-1}", ColorScaleRule(start_type="min", start_color="F0F7F6", mid_type="percentile", mid_value=70, mid_color="F7D9D0", end_type="max", end_color="A63D40"))
    add_note(ws, end + 1, f"本表按预测概率降序；共243行、18个违约事件。样本内AUC={MT['AUC_apparent']:.3f}、Brier={MT['Brier']:.4f}仅为拟合摘要；没有做时间外验证或概率校准检验。", 6, 29)


def build_calibration(wb: Workbook) -> None:
    ws = wb.create_sheet("校准十分位")
    finish_sheet(ws, "预测概率的十分位校准表｜同一样本的描述性拟合（非独立校准检验）",
                 "按预测概率等频分组，风险越高未必每组单调；样本小，每格仅约24—25日", 5)
    specs = [("风险十分位（1=最低）", "risk_decile", 21, "0", "center"), ("样本数", "n", 10, "0", "center"),
             ("平均预测概率", "mean_pred", 16, "0.00%", "right"), ("实际违约率", "observed_rate", 15, "0.00%", "right"),
             ("实际违约数", "events", 14, "0", "center")]
    end = write_spec(ws, 4, cal, specs, row_height=23)
    ws.conditional_formatting.add(f"D5:D{end-1}", ColorScaleRule(start_type="num", start_value=0, start_color="FFFFFF", end_type="num", end_value=0.3, end_color="E7A59A"))
    add_note(ws, end + 1, "读数：最高十分位平均预测概率约28.49%、实际违约率28.00%；最高两组贡献10个事件。未做calibration intercept/slope或Hosmer-Lemeshow类独立检验，不能声称已校准。", 5, 30)


def build_corr(wb: Workbook) -> None:
    ws = wb.create_sheet("特征相关")
    labs = dict(zip(fdict.variable, fdict.label))
    df = cmat.copy()
    df["variable"] = df["variable"].map(lambda x: labs.get(str(x).removeprefix("lag_"), x))
    cols = [c for c in df.columns if c != "variable"]
    df.columns = ["指标（中文）"] + [labs.get(str(c).removeprefix("lag_"), c) for c in cols]
    specs = [( "指标（中文）", df.columns[0], 24, None, "left")]
    for j, c in enumerate(df.columns[1:], start=2):
        specs.append((c, c, 12.5, "0.00", "right"))
    finish_sheet(ws, "15个技术指标的Pearson相关矩阵｜全样本243建模日原始特征",
                 "红=正相关、蓝=负相关；相关不是因果，指标间明显共线，全部放入会稀释系数可解释性", len(specs))
    end = write_spec(ws, 4, df, specs, row_height=24, header_height=58)
    n = len(df)
    ws.conditional_formatting.add(f"B5:{get_column_letter(len(specs))}{end-1}", ColorScaleRule(start_type="num", start_value=-1, start_color="3B6FB6", mid_type="num", mid_value=0, mid_color="FFFFFF", end_type="num", end_value=1, end_color="B5413D"))
    add_note(ws, end + 1, "最高共线：KDJ-K与KDJ-D 0.940；20日收益与MACD DIF占价格比0.905；对数成交量与振幅0.780、与20日已实现波动0.629。相关性只描述线性关联。", len(specs), 29)
    ws.freeze_panes = "B5"


def build_curve(wb: Workbook) -> None:
    ws = wb.create_sheet("拟合曲线")
    finish_sheet(ws, "主模型预测概率曲线网格｜250个ln(Volumeₜ₋₁)点与对应预测概率",
                 "其他项取预测函数默认值；仅画曲线用；不能用来解释截距或把斜率当因果效应", 2, tab_color="90A4AE")
    specs = [("ln(Volumeₜ₋₁)", "lag_log_volume", 20, "0.0000", "right"), ("预测违约概率", "pred_prob", 18, "0.0000%", "right")]
    end = write_spec(ws, 4, curve, specs, row_height=20)
    add_note(ws, end + 1, "拟合方程 p=exp(−38.370+1.969×lnVolume)/[1+exp(·)]。样本内lnVolume约17处预测概率在1%—3%；中位lnVolume17.922对应4.40%，成交量翻倍至lnVolume+0.693对应约15.27%（关联非因果）。", 2, 37)
    ws.freeze_panes = "A5"


def main() -> None:
    wb = Workbook()
    build_overview(wb)
    build_var_daily(wb)
    build_var_backtest(wb)
    build_params(wb)
    build_monthly(wb)
    build_features(wb)
    build_dictionary(wb)
    build_univariate(wb)
    build_comparison(wb)
    build_final_model(wb)
    build_predictions(wb)
    build_calibration(wb)
    build_corr(wb)
    build_curve(wb)
    wb.properties.title = "第3题：国电南瑞滚动Weibull VaR与违约Logit"
    wb.properties.subject = "R语言期末大作业"
    wb.properties.creator = "课程作业结果整理"
    wb.save(OUT_XLSX)
    print(f"Saved: {OUT_XLSX} | sheets={len(wb.sheetnames)}")


if __name__ == "__main__":
    main()
