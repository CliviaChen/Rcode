"""Build the formatted Excel companion for task 4 from R outputs.

All ROC/CAP/threshold/bootstrap/temporal values are read from task4/outputs.
The calibration deciles come from the task-3 baseline prediction output. The
workbook is a presentation layer and does not re-fit or alter any R estimate.
"""
from __future__ import annotations

from copy import copy
import math
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

TASK_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = TASK_DIR.parent
OUT = TASK_DIR / "outputs"
OUT_XLSX = TASK_DIR / "第4题_国电南瑞模型评估与稳健性结果.xlsx"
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
WARM = "FFF5EF"
THIN = Side(style="thin", color=GRID)


def rd(name: str, folder: Path = OUT) -> pd.DataFrame:
    return pd.read_csv(folder / name, encoding="utf-8-sig")


roc = rd("roc_curve_baseline.csv")
cap = rd("cap_curve_baseline.csv")
policies = rd("decision_policies.csv")
thresh = rd("threshold_curve.csv")
ci = rd("auc_bootstrap_ci.csv")
metrics = rd("evaluation_metrics.csv")
comp = rd("temporal_model_comparison.csv")
sens = rd("temporal_window_sensitivity.csv")
sub = rd("temporal_subperiod_auc.csv")
tpred = rd("temporal_predictions.csv")
rel = rd("relative_volume_candidates.csv")
gapcoef = rd("candidate_gap_coefficients.csv")
ridge = rd("ridge_validation.csv")
cal = rd("logit_calibration_deciles.csv", PROJECT_DIR / "task3" / "outputs")

MET = {str(r.metric): float(r.value) for r in metrics.itertuples(index=False)}
roc = roc.copy()
roc["threshold"] = roc["threshold"].replace([np.inf, -np.inf], "∞")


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
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    return value


def merged_bar(
    ws: Worksheet, row: int, ncols: int, text: str, bg: str, color: str = TEXT,
    size: float = 10.3, height: float = 31, bold: bool = False,
) -> int:
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncols)
    for j in range(1, ncols + 1):
        ws.cell(row, j).fill = fill(bg)
    c = ws.cell(row, 1, text)
    c.font = Font(name=FONT_CN, size=size, bold=bold, color=color)
    c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    ws.row_dimensions[row].height = height
    return row + 1


def section_bar(ws: Worksheet, row: int, ncols: int, text: str, bg: str = TEAL) -> int:
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncols)
    for j in range(1, ncols + 1):
        ws.cell(row, j).fill = fill(bg)
    c = ws.cell(row, 1, text)
    c.font = Font(name=FONT_CN, size=10.5, bold=True, color=WHITE)
    c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[row].height = 27
    return row + 1


def finish_sheet(ws: Worksheet, title: str, subtitle: str, ncols: int, color: str = TEAL, zoom: int = 88) -> None:
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = color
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
    ws.row_dimensions[2].height = 27
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def add_note(ws: Worksheet, row: int, text: str, ncols: int, height: float = 31, bg: str = CREAM) -> int:
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncols)
    for j in range(1, ncols + 1):
        ws.cell(row, j).fill = fill(bg)
    c = ws.cell(row, 1, text)
    c.font = Font(name=FONT_CN, size=8.2, color=MUTED, italic=True)
    c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    ws.row_dimensions[row].height = height
    return row + 1


def write_table(
    ws: Worksheet, df: pd.DataFrame, start_row: int, specs: list[tuple],
    row_height: float = 23, header_height: float = 34, filter_on: bool = True,
) -> int:
    """specs: (header, source key, width, number format or '', horizontal alignment)."""
    ncols = len(specs)
    for j, (head, _key, width, _fmt, _align) in enumerate(specs, start=1):
        c = ws.cell(start_row, j, head)
        c.font = Font(name=FONT_CN, size=9.2, bold=True, color=WHITE)
        c.fill = fill(TEAL)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = Border(bottom=Side(style="medium", color=TEAL))
        ws.column_dimensions[get_column_letter(j)].width = width
    ws.row_dimensions[start_row].height = header_height
    for i, (_, r) in enumerate(df.iterrows(), start=start_row + 1):
        alt = (i - start_row) % 2 == 0
        for j, (_head, key, _width, fmt, align) in enumerate(specs, start=1):
            c = ws.cell(i, j, clean(r[key]))
            c.font = Font(name=FONT_CN, size=9, color=TEXT)
            c.fill = fill(ALT if alt else WHITE)
            c.alignment = Alignment(horizontal=align, vertical="center", wrap_text=False)
            c.border = Border(bottom=THIN)
            if fmt:
                c.number_format = fmt
        ws.row_dimensions[i].height = row_height
    end = start_row + len(df) + 1
    if filter_on and len(df) > 1:
        ws.auto_filter.ref = f"A{start_row}:{get_column_letter(ncols)}{end - 1}"
    return end


def paint_row(ws: Worksheet, row: int, ncols: int, bg: str) -> None:
    for j in range(1, ncols + 1):
        ws.cell(row, j).fill = fill(bg)


wb = Workbook()
ws0 = wb.active
ws0.title = "概览"
wb.properties.title = "国电南瑞（600406）ROC/CAP模型评估与稳健性结果"
wb.properties.creator = "课程研究整理"
wb.properties.description = "Presentation companion generated from task4 R outputs; estimates are not re-computed."

# ---------------------------------------------------------------- overview
W0 = [26, 22, 27, 21, 27, 22]
finish_sheet(ws0, "第4题 · 国电南瑞（600406）模型评估与稳健性 ｜ 结果总览",
             "被评价模型：第3题 M1 绝对成交量 Logit　｜　样本内 243 日 / 时间外 183 日　｜　R 4.6.1", 6, zoom=90)
section_bar(ws0, 4, 6, "01  四条核心判断")
conclusions = [
    "① 区分力真实但有限。样本内 ROC AUC=0.8017（95%CI 0.7032—0.8926），Gini=0.6035；CAP面积0.7794，归一化AR=0.6035，与Gini一致。",
    "② 排序不等于分类正确。默认阈值p≥0.50仅预警3日、命中1/18次；Top10%名单25日捕获7/18（召回38.9%、精确28.0%、提升3.78倍）；Top20%名单49日捕获10/18（召回55.6%、精确20.4%）。",
    "③ 概率数值仍有校准缺口。Brier=0.0618，较常数基准改善9.93%；最高风险十分位平均预测28.49%、实际违约28.0%，但全样本只有18个正例。",
    "④ 时间外与复杂度压力测试更保守。初窗60日→外推183日/14次违约，AUC=0.7587（95%CI 0.6310—0.8758），Brier升至0.0653；M5六因子外推AUC仅0.5507，岭回归事后最优仅0.6124。",
]
r = 5
for i, text in enumerate(conclusions):
    merged_bar(ws0, r, 6, text, TEAL_PALE if i % 2 == 0 else WARM, TEXT, size=10.2, height=44)
    r += 1
r += 1
section_bar(ws0, r, 6, "02  关键指标快照")
r += 2
snap = pd.DataFrame([
    ("预测日 / 违约日", "243 / 18", "基准违约率", "7.407%", "CAP面积", "0.7794"),
    ("样本内 AUC", "0.8017", "Gini", "0.6035", "CAP 归一化 AR", "0.6035"),
    ("Brier", "0.06178", "Brier 改善", "9.93%", "对数损失", "0.2222"),
    ("KS", "0.5200", "KS 阈值", "0.07894", "Top 10% 召回", "38.89%"),
    ("Top 10% 精确", "28.00%", "Top 20% 召回", "55.56%", "Top 20% 精确", "20.40%"),
    ("时间外 AUC", "0.7587", "时间外 Brier", "0.06530", "时间外事件", "14 / 183"),
], columns=["指标", "数值", "指标", "数值", "指标", "数值"])
for j, w in enumerate(W0, 1):
    ws0.column_dimensions[get_column_letter(j)].width = w
hdr = r
for j in range(1, 7):
    c = ws0.cell(hdr, j); c.value = str(snap.columns[j - 1]); c.font = Font(name=FONT_CN, size=9.2, bold=True, color=WHITE)
    c.fill = fill(TEAL); c.alignment = Alignment(horizontal="center", vertical="center"); c.border = Border(bottom=Side(style="medium", color=TEAL))
ws0.row_dimensions[hdr].height = 25
for i, row in enumerate(snap.itertuples(index=False, name=None), start=hdr + 1):
    for j, val in enumerate(row, start=1):
        c = ws0.cell(i, j, str(val)); c.font = Font(name=FONT_CN, size=9.2, bold=(j % 2 == 0), color=TEXT)
        c.fill = fill(TEAL_PALE if j % 2 == 1 else WHITE)
        c.alignment = Alignment(horizontal="center" if j % 2 == 0 else "left", vertical="center", indent=0 if j % 2 == 0 else 1)
        c.border = Border(bottom=THIN)
    ws0.row_dimensions[i].height = 22
r = hdr + len(snap) + 1
r = add_note(ws0, r, "口径：样本内指同一243日目标期的表内评估；时间外指以最初60日为训练集、逐日扩张窗口的一步预测（183日、14次违约）；均不是独立外部盲测。", 6, 30)
r += 1
section_bar(ws0, r, 6, "03  三条使用结论")
r += 1
for i, text in enumerate([
    "• AUC 0.802 是“谁更可能越界”的排序证据，不是明日的违约概率，更不是稳定收益。",
    "• 若只需控制人工复核量，优先固定 Top10% 或 Top20% 的名单制；阈值和成本必须事前约定，不能事后挑最优点。",
    "• 当前不应把 M1 当成已校准预警系统；若要直接使用概率，先做独立时间外校准并明确漏报/误报成本。",
]):
    r = merged_bar(ws0, r, 6, text, BG := ("FFF5EF" if i % 2 == 0 else TEAL_PALE), TEXT, size=10.0, height=28)
r += 1
section_bar(ws0, r, 6, "04  工作簿导航")
r += 1
for j in (1, 2):
    c = ws0.cell(r, j, "工作表" if j == 1 else "主要内容")
    c.font = Font(name=FONT_CN, size=9.2, bold=True, color=WHITE); c.fill = fill(TEAL); c.alignment = Alignment(horizontal="center", vertical="center")
ws0.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
for j in range(2, 7): ws0.cell(r, j).fill = fill(TEAL)
ws0.cell(r, 2).alignment = Alignment(horizontal="left", vertical="center", indent=1)
r += 1
nav = [
    ("ROC", "244个阈值/观测点的 TP、FP、TPR、FPR 与阈值"),
    ("CAP", "按概率降序的 k、累计捕获事件、召回率、精确率、提升"),
    ("阈值规则", "固定0.50、约登最优、F1最优、Top10/20%预算、10:1代价比"),
    ("阈值曲线", "全体243个预测日对应的预警数、混淆矩阵、召回、精确与F1"),
    ("校准十分位", "按预测概率十等分的样本量、平均预测、实际违约率、违约数"),
    ("时间外预测", "243日的真实标签、收益、样本内预测、扩张AUC与Gap候选预测"),
    ("模型比较", "M1/M2/M4/M5/Gap/二次项：表内与初窗60日时间外指标"),
    ("初窗敏感性", "初窗40—100日的基线/Gap AUC与Brier，以及时间分段AUC"),
    ("相对量差", "六个相对量候选的单变量AUC、与ln(Volume)相关及Gap模型系数"),
    ("岭回归", "15指标岭Logistic的λ网格、表内与扩张时间外AUC/Brier"),
]
for i, (name, desc) in enumerate(nav):
    bg = ALT if i % 2 == 0 else WHITE
    c = ws0.cell(r, 1, name); c.font = Font(name=FONT_CN, size=9.2, bold=True, color=TEAL); c.fill = fill(bg); c.alignment = Alignment(vertical="center", indent=1); c.border = Border(bottom=THIN)
    ws0.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
    for j in range(2, 7): ws0.cell(r, j).fill = fill(bg); ws0.cell(r, j).border = Border(bottom=THIN)
    c = ws0.cell(r, 2, desc); c.font = Font(name=FONT_CN, size=9.2, color=TEXT); c.alignment = Alignment(vertical="center", indent=1)
    ws0.row_dimensions[r].height = 21
    r += 1
r = add_note(ws0, r + 1, "数据与计算：task4/run_task4.R 读取 task3/outputs/logit_predictions_insample.csv 与 task3/outputs/technical_features_daily.csv；本工作簿 Python 只排版展示，不重估模型。", 6, 31)
ws0.freeze_panes = "A4"

# ---------------------------------------------------------------- ROC detail
ws = wb.create_sheet("ROC")
finish_sheet(ws, "基线M1的 ROC 曲线明细 ｜ AUC=0.802", "n=243，违约=18；按预测概率阈值逐点扫描，正类=实际损失超过当日 VaR", 5)
merged_bar(ws, 3, 5, f"分层 bootstrap 95%CI [0.7032, 0.8926]；B={int(ci.iloc[0].B)}；阈值越低，TPR上升而FPR也上升。", TEAL_PALE, MUTED, 9.3, 24)
end = write_table(ws, roc, 4, [
    ("阈值 τ", "threshold", 15, "0.000000", "center"), ("TP", "tp", 12, "0", "center"),
    ("FP", "fp", 12, "0", "center"), ("真阳性率 TPR", "tpr", 18, "0.00%", "center"),
    ("假阳性率 FPR", "fpr", 18, "0.00%", "center"),
])
ws.freeze_panes = "A5"
add_note(ws, end + 1, "来源：outputs/roc_curve_baseline.csv。AUC为ROC曲线下面积；Gini=2×AUC−1。阈值只是排序的切点，不参与重新拟合。", 5, 26)

# ---------------------------------------------------------------- CAP detail
ws = wb.create_sheet("CAP")
finish_sheet(ws, "CAP曲线明细 ｜ 前10%名单捕获38.9%的违约", "按预测概率从高到低排序；k=纳入人数，share=k/243，events=累计捕获违约，perfect area=1−π/2", 6)
merged_bar(ws, 3, 6, "CAP面积0.7794；随机0.5000；完美0.9630；归一化AR=(0.7794−0.5)/(0.9630−0.5)=0.6035。", TEAL_PALE, MUTED, 9.3, 24)
end = write_table(ws, cap, 4, [
    ("名单人数 k", "k", 11, "0", "center"), ("占全样本比例", "share", 15, "0.00%", "center"),
    ("累计捕获违约", "events", 14, "0", "center"), ("召回率", "recall", 13, "0.00%", "center"),
    ("精确率", "precision", 13, "0.00%", "center"), ("提升倍数", "lift", 13, "0.000", "center"),
])
for kval, colr in [(25, CREAM), (49, CREAM)]:
    idx = cap.index[cap["k"] == kval]
    if len(idx):
        paint_row(ws, 5 + int(idx[0]), 6, colr)
ws.freeze_panes = "A5"
add_note(ws, end + 1, "来源：outputs/cap_curve_baseline.csv。淡金行对应Top10%（25日）与Top20%（49日）。精确率=捕获违约/名单日数；提升=精确率/基准违约率。", 6, 28)

# ---------------------------------------------------------------- policies
ws = wb.create_sheet("阈值规则")
finish_sheet(ws, "六种阈值规则的样本内混淆矩阵 ｜ N=243，正类=18", "阈值与Top10/Top20预算均来自同一预测序列；这是回溯性描述，不是样本外最优规则", 14, zoom=80)
merged_bar(ws, 3, 14, "关键对照：固定p≥0.50只预警3日、命中1/18；Top10%名单25日命中7/18；Top20%名单49日命中10/18。", TEAL_PALE, TEXT, 9.4, 24)
ps = policies.copy()
end = write_table(ws, ps, 4, [
    ("决策规则", "policy", 23, "", "left"), ("判定方式", "rule", 16, "", "center"),
    ("阈值", "threshold", 10, "0.0000", "center"), ("预警日", "alerts", 8, "0", "center"),
    ("TP", "tp", 6, "0", "center"), ("FP", "fp", 6, "0", "center"),
    ("FN", "fn", 6, "0", "center"), ("TN", "tn", 7, "0", "center"),
    ("召回率", "recall", 9, "0.0%", "center"), ("FPR", "fpr", 8, "0.0%", "center"),
    ("精确率", "precision", 9, "0.0%", "center"), ("提升", "lift", 8, "0.00×", "center"),
    ("F1", "f1", 8, "0.000", "center"), ("约登J", "youden", 8, "0.000", "center"),
], row_height=25, header_height=36)
paint_row(ws, 5, 14, BLUSH)
paint_row(ws, 8, 14, CREAM); paint_row(ws, 9, 14, CREAM)
ws.freeze_panes = "A5"
add_note(ws, end + 1, "来源：outputs/decision_policies.csv。Top10%阈值=0.1749、Top20%=0.1105是样本内预测分数分位点，会随新样本/新模型改变。代价比10:1时阈值为1/(10+1)=0.0909；成本比接近1:1时约0.50。", 14, 34)

# ---------------------------------------------------------------- threshold curve
ws = wb.create_sheet("阈值曲线")
finish_sheet(ws, "阈值—决策曲线 ｜ 召回率、精确率、F1与预警规模", "243个可能阈值（每个观测预测值对应一次名单变化）；预警数=TP+FP；精确率=TP/预警数", 10, zoom=85)
merged_bar(ws, 3, 10, "Top10%：预警25日/TP7/FP18 → 召回38.9%、精确28.0%、F1=0.326；Top20%：预警49日/TP10/FP39 → 召回55.6%、精确20.4%、F1=0.299。", TEAL_PALE, TEXT, 9.3, 24)
end = write_table(ws, thresh, 4, [
    ("阈值 τ", "threshold", 12, "0.000000", "center"), ("预警日", "alerts", 9, "0", "center"),
    ("TP", "tp", 7, "0", "center"), ("FP", "fp", 7, "0", "center"),
    ("FN", "fn", 7, "0", "center"), ("召回率", "recall", 10, "0.0%", "center"),
    ("FPR", "fpr", 10, "0.0%", "center"), ("精确率", "precision", 10, "0.0%", "center"),
    ("F1", "f1", 9, "0.000", "center"), ("约登J", "youden", 9, "0.000", "center"),
], row_height=19)
ws.freeze_panes = "A5"
ws.conditional_formatting.add(f"F5:I{end - 1}", ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="9FD7CC"))
add_note(ws, end + 1, "来源：outputs/threshold_curve.csv。精确率在召回初期波动较大，因正类仅18个；把阈值应用于未来样本前必须重估，不可把0.1749/0.1105当作固定自然常数。", 10, 28)

# ---------------------------------------------------------------- calibration
ws = wb.create_sheet("校准十分位")
finish_sheet(ws, "概率校准十分位 ｜ 最高组方向正确、样本少", "按预测概率从小到大十等分；平均预测 vs 实际违约率；来自第3题基线预测的243日表内样本", 6)
cal = cal.copy()
cal["gap_pp"] = (cal["observed_rate"] - cal["mean_pred"]) * 100
merged_bar(ws, 3, 6, "最高十分位：平均预测28.49%、实际28.00%（25日中7日违约）；最低五档合计只1次违约。Brier 0.0618，常数基准0.0686。", TEAL_PALE, TEXT, 9.3, 28)
end = write_table(ws, cal, 4, [
    ("风险十分位", "risk_decile", 12, "0", "center"), ("样本日数", "n", 11, "0", "center"),
    ("平均预测概率", "mean_pred", 15, "0.00%", "center"), ("实际违约率", "observed_rate", 14, "0.00%", "center"),
    ("违约数", "events", 10, "0", "center"), ("实际−预测（百分点）", "gap_pp", 18, "0.00", "center"),
], row_height=23)
paint_row(ws, end - 1, 6, CREAM)
add_note(ws, end + 1, "来源：task3/outputs/logit_calibration_deciles.csv。十分位1=预测风险最低，10=最高。每档24—25日、0—7个事件，校准曲线呈阶梯状；不能将28.49%解读为精确概率。", 6, 30)

# ---------------------------------------------------------------- temporal predictions
ws = wb.create_sheet("时间外预测")
tp2 = tpred.copy()
tp2["阶段"] = np.where(tp2["pred_oos_baseline"].notna(), "扩张预测（第61日起）", "初窗60日（用于起步训练）")
finish_sheet(ws, "扩张窗口时间外预测 ｜ 初窗60日 → 183个严格时序单步预测", "每个目标日t只用t−1及以前的特征/标签拟合；前60日不产生可评价的外推预测；标签来自第3题VaR", 7, zoom=88)
merged_bar(ws, 3, 7, "初窗60日时间外：n=183、违约14、AUC=0.7587、Brier=0.06530、全部183个滚动拟合收敛；样本内同口径AUC=0.8017。", TEAL_PALE, TEXT, 9.3, 24)
end = write_table(ws, tp2, 4, [
    ("目标日 t", "date", 13, "", "center"), ("实际违约 y", "y", 11, "0", "center"),
    ("当日收益率", "ret", 13, "0.00%", "center"), ("样本内预测p", "pred_insample", 14, "0.0000", "center"),
    ("时间外M1 p", "pred_oos_baseline", 14, "0.0000", "center"), ("时间外Gap p", "pred_oos_gap", 14, "0.0000", "center"),
    ("阶段", "阶段", 25, "", "left"),
], row_height=19)
ws.freeze_panes = "A5"
add_note(ws, end + 1, "来源：outputs/temporal_predictions.csv。时间外两列前60行为空是设计使然；AUC与Brier只对183个非空外推样本评估。预测概率仅用于排序与压力测试，不代表已校准的真实概率。", 7, 30)

# ---------------------------------------------------------------- model comparison
ws = wb.create_sheet("模型比较")
finish_sheet(ws, "模型复杂度 vs 稳健性 ｜ 同为初窗60日、同一183日预测集", "M1为第3题预先选定的基线；其余为本文复核的扩展/探索变换。全部模型183个滚动拟合收敛", 13, zoom=78)
merged_bar(ws, 3, 13, "结论：表内AUC升高不代表时间外更好。M4表内0.8158→外推0.7358；M5六因子表内0.8163→外推0.5507；Gap表内0.8301→外推0.7747，但Brier 0.06735比M1的0.06530差。", TEAL_PALE, TEXT, 9.2, 30)
end = write_table(ws, comp, 4, [
    ("模型", "model_id", 10, "", "center"), ("规格", "model_label", 27, "", "left"),
    ("参数k", "k", 7, "0", "center"), ("表内 logLik", "in_logLik", 12, "0.000", "center"),
    ("表内 AIC", "in_AIC", 10, "0.000", "center"), ("表内 BIC", "in_BIC", 11, "0.000", "center"),
    ("表内 AUC", "in_AUC", 10, "0.0000", "center"), ("表内 Brier", "in_Brier", 11, "0.0000", "center"),
    ("外推 n", "oos_n", 8, "0", "center"), ("外推违约", "oos_events", 9, "0", "center"),
    ("外推 AUC", "oos_AUC", 10, "0.0000", "center"), ("外推 Brier", "oos_Brier", 11, "0.0000", "center"),
    ("收敛窗口", "oos_converged", 10, "0", "center"),
], row_height=27)
paint_row(ws, 5, 13, TEAL_PALE)
paint_row(ws, 8, 13, BLUSH)
paint_row(ws, 9, 13, CREAM)
add_note(ws, end + 1, "来源：outputs/temporal_model_comparison.csv。M4=logvol+amp+vol20+volratio；M5=六因子扩展；Gap=绝对成交量+相对量差vol_gap60；二次项=logvol+I(logvol²)。表内指标用于对照，选择应主要看预先规定的时间外指标。", 13, 32)

# ---------------------------------------------------------------- sensitivity and subperiod
ws = wb.create_sheet("初窗敏感性")
finish_sheet(ws, "初窗起点敏感性 ｜ Gap候选并未在AUC与Brier上同时胜过M1", "不同初窗下均逐日扩张重估；窗口越短事件越多但训练越少；不同初窗的预测集不完全相同，不宜只挑最大AUC", 8)
end = write_table(ws, sens, 4, [
    ("初窗交易日", "initial_window", 11, "0", "center"), ("外推日数", "oos_n", 10, "0", "center"),
    ("外推违约", "oos_events", 10, "0", "center"), ("基线 AUC", "auc_baseline", 11, "0.0000", "center"),
    ("基线 Brier", "brier_baseline", 11, "0.00000", "center"), ("Gap AUC", "auc_gap", 11, "0.0000", "center"),
    ("Gap Brier", "brier_gap", 11, "0.00000", "center"),
], row_height=23, filter_on=False)
add_note(ws, end + 1, "来源：outputs/temporal_window_sensitivity.csv。初窗40/50日时基线AUC更差；初窗60/80/100日Gap的AUC略高，但Brier在所有五窗口都高于基线。", 8, 28)
r = end + 3
section_bar(ws, r, 8, "同一全样本内 基线M1 的时间分段AUC")
r += 1
sub2 = sub.copy()
sub2["区间"] = sub2["from"].astype(str) + "—" + sub2["to"].astype(str)
end2 = write_table(ws, sub2[["区间", "events", "auc_baseline_insample"]], r, [
    ("预测日序号", "区间", 15, "", "center"), ("违约数", "events", 12, "0", "center"),
    ("样本内AUC", "auc_baseline_insample", 15, "0.0000", "center"),
], row_height=23, filter_on=False)
add_note(ws, end2 + 1, "来源：outputs/temporal_subperiod_auc.csv。最后63日没有违约，AUC无定义（留空）；总体AUC混合了不同事件密度时段。", 8, 27)

# ---------------------------------------------------------------- relative volume candidates
ws = wb.create_sheet("相对量差")
finish_sheet(ws, "探索性改进候选 ｜ 成交量相对自身近60日水平是否异常", "vol_gap60=ln(Volumeₜ₋₁)−过去60日ln(Volume)均值；仅用t−1及以前；单变量AUC及与绝对量的Pearson相关", 6)
end = write_table(ws, rel, 4, [
    ("指标", "feature", 17, "", "center"), ("单变量 AUC", "univariate_AUC", 13, "0.0000", "center"),
    ("与 ln(Volume) 相关", "cor_with_log_volume", 18, "0.000", "center"), ("最小值", "range_min", 11, "0.000", "center"),
    ("最大值", "range_max", 11, "0.000", "center"),
], row_height=23, filter_on=False)
r = end + 1
r = section_bar(ws, r, 6, "Gap候选模型：y ~ z(log_volume) + vol_gap60（243日表内Logit）")
r += 1
gc = gapcoef.copy()
gc["term_zh"] = gc["term"].map({" (Intercept)": "", "(Intercept)": "截距", "z_log_volume": "z(log_volume) 绝对量", "vol_gap60": "vol_gap60 相对量差"}).fillna(gc["term"])
end2 = write_table(ws, gc, r, [
    ("项", "term_zh", 25, "", "left"), ("估计", "estimate", 13, "0.0000", "center"),
    ("标准误", "std_error", 12, "0.0000", "center"), ("z 值", "z_value", 11, "0.000", "center"),
    ("Wald p", "p_value", 13, "0.00E+00", "center"),
], row_height=24, filter_on=False)
add_note(ws, end2 + 1, "来源：outputs/relative_volume_candidates.csv、candidate_gap_coefficients.csv。表内Gap模型：AIC=109.129、BIC=119.608、AUC=0.8301、Brier=0.06049；但vol_gap60系数为−2.1787（负号），BIC比M1更差，且初窗60/80/100日外推AUC升至0.7747/0.8196/0.8454但Brier均更差。故只列为待复核假设，不替代M1。", 6, 46)

# ---------------------------------------------------------------- ridge validation
ws = wb.create_sheet("岭回归")
finish_sheet(ws, "15指标岭Logistic ｜ 表内提高，时间外未胜M1", "特征是第3题全部15个技术指标，标准化后入模；λ越大惩罚越强；OOS列为初窗60日逐日扩张重估", 9, zoom=85)
merged_bar(ws, 3, 9, "表内最佳λ=0.5/0.1的AUC约0.839，但这是在同一243日上选的复杂度；λ<0.5的早期滚动拟合不稳定、无完整外推路径。可稳定外推的λ∈[0.5,100]中，时间外AUC最高0.6124（λ=20），仍低于M1的0.7587。", TEAL_PALE, TEXT, 9.2, 30)
ridge_show = ridge.copy()
ridge_show["in_converged"] = ["是" if float(v) == 1 else "否" for v in ridge["in_converged"]]
ridge_show["oos_converged"] = [
    None if pd.isna(v) else f"{int(v)}/{int(n)}"
    for v, n in zip(ridge["oos_converged"], ridge["oos_n"])
]
end = write_table(ws, ridge_show, 4, [
    ("λ", "lambda", 9, "0.00", "center"), ("表内AUC", "in_AUC", 11, "0.0000", "center"),
    ("表内Brier", "in_Brier", 11, "0.0000", "center"), ("表内收敛", "in_converged", 10, "", "center"),
    ("外推n", "oos_n", 9, "0", "center"), ("外推违约", "oos_events", 10, "0", "center"),
    ("外推AUC", "oos_AUC", 11, "0.0000", "center"), ("外推Brier", "oos_Brier", 11, "0.0000", "center"),
    ("外推收敛", "oos_converged", 13, "", "center"),
], row_height=23)
add_note(ws, end + 1, "来源：outputs/ridge_validation.csv。外推AUC/Brier为空表示该λ的早期滚动拟合失败，未取得完整183日预测路径；不能用其表内AUC作为外推证据。", 9, 30)

# ---------------------------------------------------------------- final touches
for sheet in wb.worksheets:
    sheet.sheet_view.tabSelected = sheet.title == "概览"
    sheet.page_margins.left = 0.25
    sheet.page_margins.right = 0.25
    sheet.page_margins.top = 0.35
    sheet.page_margins.bottom = 0.35
    sheet.oddFooter.center.text = "国电南瑞（600406）｜ R语言期末大作业 · 第4题"
    sheet.oddFooter.right.text = "第 &[Page] 页"

wb.active = 0
wb.save(OUT_XLSX)
print(f"Saved: {OUT_XLSX} | sheets={len(wb.sheetnames)}")
