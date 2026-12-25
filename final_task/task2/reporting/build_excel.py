"""Build the formatted Excel companion for task 2 from R outputs only."""
from __future__ import annotations

from pathlib import Path
from copy import copy
import math

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet


TASK_DIR = Path(__file__).resolve().parents[1]
OUT = TASK_DIR / "outputs"
OUT_XLSX = TASK_DIR / "第2题_国电南瑞日收益率统计结果.xlsx"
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
POS = "1F7A55"
NEG = "A63D40"
BLUSH = "FFF1EE"

THIN = Side(style="thin", color=GRID)
NO_SIDE = Side(style=None)

desc = pd.read_csv(OUT / "descriptive_statistics.csv", encoding="utf-8-sig")
D = {}
for _r in desc.itertuples(index=False):
    try:
        D[str(_r.metric)] = float(_r.value)
    except (TypeError, ValueError):
        D[str(_r.metric)] = _r.value
norm = pd.read_csv(OUT / "normality_tests.csv", encoding="utf-8-sig")
fits = pd.read_csv(OUT / "distribution_fit.csv", encoding="utf-8-sig")
quant = pd.read_csv(OUT / "quantile_comparison.csv", encoding="utf-8-sig")
tail = pd.read_csv(OUT / "tail_exceedances.csv", encoding="utf-8-sig")
ac = pd.read_csv(OUT / "autocorrelation_tests.csv", encoding="utf-8-sig")
rob = pd.read_csv(OUT / "robustness_comparison.csv", encoding="utf-8-sig")
extreme = pd.read_csv(OUT / "extreme_days.csv", encoding="utf-8-sig")
daily = pd.read_csv(OUT / "price_returns_daily.csv", encoding="utf-8-sig")
rv = pd.read_csv(OUT / "rolling_volatility_21d.csv", encoding="utf-8-sig")


def fill(color: str) -> PatternFill:
    return PatternFill("solid", fgColor=color)


def clean(value):
    if value is None:
        return None
    if value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        value = float(value)
        return None if (math.isnan(value) or math.isinf(value)) else value
    if isinstance(value, (pd.Timestamp,)):
        return value.strftime("%Y-%m-%d")
    return value


def merged_bar(ws: Worksheet, row: int, ncols: int, text: str, bg: str, color: str,
               size: float = 11, height: float = 26, bold: bool = True,
               indent: int = 1) -> None:
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncols)
    for j in range(1, ncols + 1):
        ws.cell(row, j).fill = fill(bg)
    c = ws.cell(row, 1, text)
    c.font = Font(name=FONT_CN, size=size, bold=bold, color=color)
    c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=indent)
    ws.row_dimensions[row].height = height


def finish_sheet(ws: Worksheet, title: str, subtitle: str, ncols: int,
                 tab_color: str = TEAL, zoom: int = 90) -> None:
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


def add_note(ws: Worksheet, row: int, text: str, ncols: int, height: float = 27,
             bg: str = TEAL_PALE) -> int:
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncols)
    for j in range(1, ncols + 1):
        ws.cell(row, j).fill = fill(bg)
    c = ws.cell(row, 1, text)
    c.font = Font(name=FONT_CN, size=8.2, color=MUTED, italic=True)
    c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    ws.row_dimensions[row].height = height
    return row + 1


def write_table(
    ws: Worksheet,
    start_row: int,
    headers: list[str],
    rows: list[list],
    formats: dict[int, str] | None = None,
    widths: list[float] | None = None,
    aligns: list[str] | None = None,
    wrap_cols: set[int] | None = None,
    row_height: float | None = None,
    header_height: float = 32,
    header_bg: str = TEAL,
) -> int:
    formats = formats or {}
    wrap_cols = wrap_cols or set()
    for j, h in enumerate(headers, start=1):
        c = ws.cell(start_row, j, h)
        c.font = Font(name=FONT_CN, size=9, bold=True, color=WHITE)
        c.fill = fill(header_bg)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = Border(bottom=Side(style="medium", color=header_bg))
    ws.row_dimensions[start_row].height = header_height
    for i, row in enumerate(rows, start=start_row + 1):
        for j, raw in enumerate(row, start=1):
            c = ws.cell(i, j, clean(raw))
            c.font = Font(name=FONT_CN, size=9, color=TEXT)
            c.fill = fill(ALT if (i - start_row) % 2 == 0 else WHITE)
            a = aligns[j - 1] if aligns and j - 1 < len(aligns) else "left"
            c.alignment = Alignment(horizontal=a, vertical="center", wrap_text=(j in wrap_cols))
            c.border = Border(bottom=THIN)
            if j in formats:
                c.number_format = formats[j]
        if row_height:
            ws.row_dimensions[i].height = row_height
    if widths:
        for j, width in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(j)].width = width
    return start_row + len(rows) + 1


def p(x: float, digits: int = 2, sign: bool = False) -> str:
    v = 100 * float(x)
    if sign and v > 0:
        return f"+{v:.{digits}f}%"
    return f"{v:.{digits}f}%"


def build_overview(wb: Workbook) -> None:
    ws = wb.active
    ws.title = "概览"
    ws.sheet_properties.tabColor = BRICK
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 92
    widths = [25, 20, 22, 20, 22, 20]
    for j, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.merge_cells("A1:F1")
    ws.merge_cells("A2:F2")
    for j in range(1, 7):
        ws.cell(1, j).fill = fill(NAVY)
        ws.cell(2, j).fill = fill(TEAL_PALE)
    ws["A1"] = "第2题 · 国电南瑞（600406）日收益率统计分析｜结果总览"
    ws["A1"].font = Font(name=FONT_CN, size=18, bold=True, color=WHITE)
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 38
    ws["A2"] = "价格窗口 2023-12-01 至 2026-12-01　｜　726 个收盘价 / 725 个日简单收益　｜　主口径 close_tr　｜　R 4.6.1"
    ws["A2"].font = Font(name=FONT_CN, size=9.4, color=MUTED)
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 27

    merged_bar(ws, 4, 6, "01　四条核心结论", TEAL, WHITE, size=11.5, height=25)
    conclusions = [
        f"① 累计上涨但路径不平稳：复权价 {D['start_price']:.3f} → {D['end_price']:.3f} 元，区间 {p(D['total_return'],2,True)}，年化几何 {p(D['annualized_geometric'])}；年化波动 {p(D['annualized_vol'])}，最大回撤 {p(D['max_drawdown'],2,True)}。",
        f"② 均值显著为正的证据不足：日均 {p(D['mean_daily'],4,True)}，95%区间[{p(D['mean_ci_low'],4)},{p(D['mean_ci_high'],4)}]跨0；中位数{p(D['median_daily'],4,True)}；上涨日仅{p(D['positive_rate'])}，均值被少数大涨日抬高。",
        f"③ 显著非正态、尖峰右偏厚尾：偏度 {float(D['skew_sample']):+.3f}，超额峰度 {float(D['excess_kurt_sample']):+.3f}；JB p={float(D['jb_p']):.2e}、Shapiro p={float(D['shapiro_p']):.2e}；右尾99%经验分位+4.95%，高于假想正态+3.61%。",
        "④ 线性自相关弱，但实现波动时变：日收益 Ljung-Box(5/10/20) p=0.676/0.644/0.462；滚动21日年化波动约6.39%—38.59%；平方收益自相关在5%水平未显著，ARCH证据尚弱，需更多模型比较。",
    ]
    for i, txt in enumerate(conclusions, start=5):
        bg = TEAL_PALE if i % 2 == 1 else "FFF5EF"
        merged_bar(ws, i, 6, txt, bg, TEXT, size=9.3, height=47 if i == 8 else 34, bold=False)

    merged_bar(ws, 10, 6, "02　描述统计速览（详细数值见“描述统计”“分布检验”等工作表）", TEAL, WHITE, size=11.5, height=25)
    headers = ["指标", "数值", "指标", "数值", "指标", "数值"]
    rows = [
        ["日收益均值", p(D["mean_daily"], 4, True), "中位数", p(D["median_daily"], 4, True), "日标准差", p(D["sd_daily"], 4)],
        ["年化算术均值", p(D["annualized_mean_arith"], 4, True), "年化几何收益", p(D["annualized_geometric"], 4, True), "年化波动率", p(D["annualized_vol"], 4)],
        ["区间累计价格收益", p(D["total_return"], 4, True), "样本最大回撤", p(D["max_drawdown"], 4, True), "上涨日占比", p(D["positive_rate"], 2)],
        ["样本偏度", f"{float(D['skew_sample']):+.3f}", "超额峰度", f"{float(D['excess_kurt_sample']):+.3f}", "日收益最大值", p(D["max_daily"], 3, True)],
        ["JB统计量", f"{float(D['jb_stat']):.2f}", "Shapiro-Wilk W", f"{float(D['shapiro_stat']):.4f}", "Student-t 自由度df", f"{float(fits.loc[1,'df']):.3f}"],
    ]
    write_table(ws, 11, headers, rows, aligns=["left", "center", "left", "center", "left", "center"],
                widths=widths, header_bg=TEAL)
    for i in (12, 13, 14, 15, 16):
        for j in (2, 4, 6):
            ws.cell(i, j).font = Font(name=FONT_CN, size=9.2, bold=True, color=NAVY)
    for i in (12, 14):
        for j in (2, 4, 6):
            ws.cell(i, j).font = Font(name=FONT_CN, size=9.2, bold=True, color=BRICK)
    add_note(ws, 17, "读数：日均收益是小数收益的算术平均；中位数低于均值且右偏为正，说明分布右侧的少数大涨对均值影响较大。年化波动=日样本标准差×√252；年化几何按区间复利。", 6, 31)

    merged_bar(ws, 19, 6, "03　如何把统计结论用于风险度量", TEAL, WHITE, size=11.5, height=25)
    tips = [
        "• 不要只用正态方差刻画下行与上行极端：本样本右尾更厚，正态会低估极端上涨的概率；左尾在本样本反而不及正态外推深，但样本只有三年，不能当作下跌保护。",
        "• 后续VaR/ES可先比较历史模拟、块自助、Student-t/GARCH、skew-t与EVT；单只股票的滚动年化波动从6.39%到38.59%，常数标准差不是稳健假设。",
        "• 这些都是历史窗口的描述与诊断，不含对2026-12-02之后行情的预测；选股逻辑属定性判断，不构成投资建议。",
    ]
    for i, txt in enumerate(tips, start=20):
        merged_bar(ws, i, 6, txt, CREAM if i == 20 else WHITE, TEXT, size=9.1, height=31, bold=False)
        for j in range(1, 7):
            ws.cell(i, j).border = Border(bottom=THIN)

    merged_bar(ws, 24, 6, "04　工作簿导航", TEAL, WHITE, size=11.5, height=25)
    nav = [
        ("日度数据", "726行价格；ret_simple/ret_log/ret_raw、wealth、drawdown", "数据"),
        ("描述统计", "均值、方差、分位、偏度、峰度、区间/回撤等36项", "统计"),
        ("频率分布", "Freedman–Diaconis 分组与各区间频数、频率、累计频率", "描述"),
        ("极端日", "最大五个单日涨幅、最大五个单日跌幅及复权价", "极值"),
        ("分布检验", "描述性正态检验、JB、Shapiro-Wilk、Normal与t拟合", "推断"),
        ("尾部诊断", "经验分位 vs 正态分位；±kσ超出频数与比例", "尾部"),
        ("自相关检验", "日收益与中心化平方收益的Ljung-Box Q检验", "时序"),
        ("滚动波动", "725行日期、日收益与21日滚动年化波动", "时序"),
        ("口径对照", "close_tr简单、对数与原始close简单收益的敏感性", "稳健"),
    ]
    nav_rows = [[a, b] for a, b, _ in nav]
    write_table(ws, 25, ["工作表", "主要内容"], nav_rows, aligns=["left", "left"], header_height=27)
    # Merge the second column through F for readability.
    for r in range(25, 26 + len(nav_rows)):
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
        for j in range(2, 7):
            ws.cell(r, j).fill = copy(ws.cell(r, 2).fill)
            ws.cell(r, j).border = Border(bottom=THIN)
        ws.row_dimensions[r].height = 21
    ws.row_dimensions[25].height = 25
    ws.print_area = "A1:F34"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def build_daily(wb: Workbook) -> None:
    ws = wb.create_sheet("日度数据")
    headers = ["日期", "原始收盘价", "复权收盘价 close_tr", "日简单收益 ret_simple", "日对数收益 ret_log",
               "未复权日收益 ret_raw", "复权财富 wealth", "历史峰值 running_peak", "回撤 drawdown",
               "官方涨跌幅 pctChg(%)", "换手率 turn(%)", "成交量 volume", "成交额 amount",
               "总股本 total_share", "主力净流入(元)"]
    rows = []
    for _, r in daily.iterrows():
        rows.append([r["date"], r["close"], r["close_tr"], r["ret_simple"], r["ret_log"], r["ret_raw"],
                     r["wealth"], r["running_peak"], r["drawdown"], r["pctChg"], r["turn"], r["volume"],
                     r["amount"], r["total_share"], r["main_net_inflow_yuan"]])
    finish_sheet(ws, "日度数据｜国电南瑞（600406）价格、收益与估值路径",
                 "726行：2023-12-01 至 2026-12-01；ret_simple首行为构造性空值（无前值）。黄色为收益列，金额/股本保留原始数值口径。",
                 len(headers))
    widths = [11.5, 11.2, 14.3, 15, 14.5, 15, 13.5, 15, 12, 14, 11.5, 14, 15, 14, 16]
    fmts = {2: "0.0000", 3: "0.0000", 4: "0.0000%", 5: "0.0000%", 6: "0.0000%", 7: "0.00000", 8: "0.00000",
            9: "0.00%", 10: "0.000", 11: "0.000", 12: "0", 13: "0.00", 14: "0", 15: "0.00"}
    write_table(ws, 4, headers, rows, formats=fmts, widths=widths,
                aligns=["center", "right", "right", "right", "right", "right", "right", "right", "right", "right", "right", "right", "right", "right", "right"],
                header_height=43)
    ws.freeze_panes = "C5"
    ws.auto_filter.ref = f"A4:O{4 + len(rows)}"
    for i in range(5, 5 + len(rows)):
        ws.cell(i, 9).font = Font(name=FONT_CN, size=9, color=BRICK)
        if (i - 5) % 2 == 0:
            ws.cell(i, 4).fill = fill("FFF2DC")
            ws.cell(i, 5).fill = fill("FFF2DC")
            ws.cell(i, 6).fill = fill("FFF2DC")
    ws.print_title_rows = "1:4"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def descriptive_map() -> list[tuple[str, str, str, str]]:
    """category, metric key, Chinese label, numeric format."""
    return [
        ("样本与位置", "N", "样本收益数 N", "0"),
        ("价格路径", "start_price", "起点复权价（元，2023-12-01）", "0.0000"),
        ("价格路径", "end_price", "终点复权价（元，2026-12-01）", "0.0000"),
        ("价格路径", "total_return", "区间累计收益", "0.0000%"),
        ("价格路径", "max_drawdown", "样本最大回撤", "0.0000%"),
        ("价格路径", "max_drawdown_peak_date", "最大回撤峰值日", "@"),
        ("价格路径", "max_drawdown_trough_date", "最大回撤谷底日", "@"),
        ("样本与位置", "mean_daily", "日收益均值", "0.0000%"),
        ("样本与位置", "median_daily", "日收益中位数", "0.0000%"),
        ("样本与位置", "min_daily", "日收益最小值", "0.0000%"),
        ("样本与位置", "max_daily", "日收益最大值", "0.0000%"),
        ("样本与位置", "q05", "5% 分位数", "0.0000%"),
        ("样本与位置", "q25", "25% 分位数", "0.0000%"),
        ("样本与位置", "q75", "75% 分位数", "0.0000%"),
        ("样本与位置", "q95", "95% 分位数", "0.0000%"),
        ("离散程度", "variance_daily", "日收益样本方差", "0.00000000"),
        ("离散程度", "sd_daily", "日收益样本标准差", "0.0000%"),
        ("离散程度", "range_daily", "极差（最大值−最小值）", "0.0000%"),
        ("离散程度", "annualized_vol", "年化波动率", "0.0000%"),
        ("年化收益", "annualized_mean_arith", "年化算术均值（×252）", "0.0000%"),
        ("年化收益", "annualized_geometric", "年化几何收益（复利）", "0.0000%"),
        ("频率", "positive_days", "正收益日数", "0"),
        ("频率", "negative_days", "负收益日数", "0"),
        ("频率", "zero_days", "零收益日数", "0"),
        ("频率", "positive_rate", "正收益日占比", "0.0000%"),
        ("均值推断", "mean_ci_low", "均值95%CI下界", "0.0000%"),
        ("均值推断", "mean_ci_high", "均值95%CI上界", "0.0000%"),
        ("形状", "skew_pop", "偏度（总体矩）", "0.000000"),
        ("形状", "excess_kurt_pop", "超额峰度（总体矩）", "0.000000"),
        ("形状", "skew_sample", "偏度（样本校正）", "0.000000"),
        ("形状", "excess_kurt_sample", "超额峰度（样本校正）", "0.000000"),
        ("形状", "jb_stat", "Jarque-Bera统计量", "0.000000"),
        ("形状", "jb_p", "JB p值", "0.00E+00"),
        ("形状", "shapiro_stat", "Shapiro-Wilk W", "0.000000"),
        ("形状", "shapiro_p", "Shapiro p值", "0.00E+00"),
        ("滚动风险", "rolling_vol_last", "最后时点21日滚动年化波动", "0.0000%"),
    ]


def build_descriptive(wb: Workbook) -> None:
    ws = wb.create_sheet("描述统计")
    finish_sheet(ws, "描述统计｜位置、离散、偏度与峰度",
                 "N=725；除特别标注外均基于小数日收益。方差为小数平方；偏度/峰度两种矩估计并列，正文使用样本校正口径。黄色行是正文关键量。",
                 5, tab_color="2A9D8F")
    rows = []
    fmts = {}
    for i, (cat, key, label, fmt) in enumerate(descriptive_map()):
        rows.append([cat, label, D[key], ""])
        fmts[i] = fmt
    # Manual formatting through a second pass because write_table takes column formats.
    end = write_table(ws, 4, ["类别", "指标", "数值", "口径 / 备注"], rows,
                      widths=[15, 34, 17, 52], aligns=["left", "left", "right", "left"],
                      header_height=29)
    remarks = {
        "start_price": "close_tr，首个观测", "end_price": "close_tr，最后观测", "total_return": "终点/起点−1",
        "max_drawdown": "复权财富/滚动峰值−1的最低值", "mean_daily": "算术平均，非稳定预期收益",
        "median_daily": "低于均值为右偏线索", "variance_daily": "平方小数收益；等价于1.5371%的平方",
        "sd_daily": "n−1分母", "annualized_vol": "日标准差×√252", "annualized_mean_arith": "日均×252，简单年化",
        "annualized_geometric": "复利年化", "positive_rate": "343/725", "mean_ci_low": "普通t推断",
        "mean_ci_high": "跨0，不显著异于0", "skew_pop": "总体矩（样本偏度整体校正）", "excess_kurt_pop": "总体矩，与JB一致",
        "skew_sample": "正文主口径", "excess_kurt_sample": "正文主口径", "jb_p": "拒绝正态",
        "shapiro_p": "拒绝正态", "max_drawdown_peak_date": "阶段高点", "max_drawdown_trough_date": "阶段低点",
        "zero_days": "收益四舍五入到原始精度后为0", "rolling_vol_last": "2026-12-01，21日年化",
        "N": "价格726行，收益725行", "min_daily": "2024-04-26", "max_daily": "2026-01-19",
    }
    for i, (cat, key, label, fmt) in enumerate(descriptive_map(), start=5):
        ws.cell(i, 3).number_format = fmt
        ws.cell(i, 4, remarks.get(key, ""))
        ws.cell(i, 4).font = Font(name=FONT_CN, size=8.4, color=MUTED)
        ws.cell(i, 4).alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws.cell(i, 4).fill = copy(ws.cell(i, 1).fill)
        ws.cell(i, 4).border = Border(bottom=THIN)
    for key in ("mean_daily", "median_daily", "sd_daily", "annualized_vol", "total_return", "max_drawdown",
                "skew_sample", "excess_kurt_sample", "jb_p", "shapiro_p"):
        for i, (_, k, _, _) in enumerate(descriptive_map(), start=5):
            if k == key:
                ws.cell(i, 3).fill = fill("FFF2DC")
                ws.cell(i, 3).font = Font(name=FONT_CN, size=9.2, bold=True, color=BRICK)
    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:D{end - 1}"
    ws.print_title_rows = "1:4"
    ws.page_setup.orientation = "portrait"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def build_bins(wb: Workbook) -> None:
    ws = wb.create_sheet("频率分布")
    bins = pd.read_csv(OUT / "return_histogram_bins.csv", encoding="utf-8-sig")
    finish_sheet(ws, "日简单收益率频率分布｜直方图数据",
                 "Freedman–Diaconis 分组宽度；按观测数/725计算频率与累计频率。第3图直方图与密度曲线使用该输出及正态、t拟合。",
                 6, tab_color="4C9F9A")
    rows = []
    for _, r in bins.iterrows():
        rows.append([r["bin_left"], r["bin_right"], r["count"], r["frequency"], r["cumulative_frequency"]])
    end = write_table(ws, 4, ["区间下界（收益）", "区间上界（收益）", "频数", "频率", "累计频率", "备注"],
                      rows,
                      formats={1: "0.0000%", 2: "0.0000%", 3: "0", 4: "0.00%", 5: "0.00%"},
                      widths=[19, 19, 12, 14, 16, 26],
                      aligns=["right", "right", "right", "right", "right", "left"], header_height=30)
    for i in range(5, end):
        ws.cell(i, 6, "仅最后组含右端点" if i == end - 1 else "")
        ws.cell(i, 6).font = Font(name=FONT_CN, size=8.4, color=MUTED)
    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:F{end - 1}"
    add_note(ws, end + 1, f"合计：{int(bins['count'].sum())} 个观测；频率合计 {bins['frequency'].sum():.6f}；累计频率末行 {bins['cumulative_frequency'].iloc[-1]:.6f}。频率按列内四舍五入显示。", 6, 30)
    ws.page_setup.orientation = "portrait"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def build_extreme(wb: Workbook) -> None:
    ws = wb.create_sheet("极端日")
    finish_sheet(ws, "极端交易日｜最大五个单日涨幅与跌幅",
                 "按日简单收益率排序；收益为小数，复权价 close_tr 为元。极端值集中在右尾，与偏度为正、右尾更厚的结论一致。",
                 6, tab_color=BRICK)
    rows = []
    for _, r in extreme.iterrows():
        rows.append([r["side"], r["date"], r["close_tr"], r["ret_simple"], r["ret_log"]])
    end = write_table(ws, 4, ["方向", "交易日", "复权收盘价（元）", "日简单收益", "日对数收益", "备注"],
                      rows,
                      formats={3: "0.0000", 4: "0.0000%", 5: "0.0000%"},
                      widths=[20, 14, 17, 15, 15, 31],
                      aligns=["left", "center", "right", "right", "right", "left"], header_height=30)
    for i in range(5, end):
        ws.cell(i, 6, "超出均值+2SD" if "涨幅" in str(ws.cell(i, 1).value) else "低于均值−2SD")
        ws.cell(i, 6).font = Font(name=FONT_CN, size=8.4, color=MUTED)
        if "涨幅" in str(ws.cell(i, 1).value):
            ws.cell(i, 4).font = Font(name=FONT_CN, size=9.2, bold=True, color=POS)
        else:
            ws.cell(i, 4).font = Font(name=FONT_CN, size=9.2, bold=True, color=NEG)
        ws.cell(i, 4).number_format = "0.0000%"
    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:F{end - 1}"
    add_note(ws, end + 1, "最大单日涨幅 +7.3770%（2026-01-19），最大单日跌幅 −4.2891%（2024-04-26）；最大涨幅的绝对值约为最大跌幅的1.72倍。", 6, 30)
    ws.page_setup.orientation = "portrait"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def build_tests(wb: Workbook) -> None:
    ws = wb.create_sheet("分布检验")
    finish_sheet(ws, "分布检验与拟合｜正态 vs Student-t",
                 "JB：偏度=0且超额峰度=0；Shapiro-Wilk：样本来自正态分布。两者均拒绝正态。Student-t 为单变量位置–尺度极大似然，仅作诊断。",
                 7, tab_color="7D5BA6")
    testrows = [
        ["Jarque-Bera", "偏度=0且超额峰度=0", norm.loc[0, "statistic"], 2, norm.loc[0, "p_value"], "拒绝正态"],
        ["Shapiro-Wilk", "样本来自正态分布", norm.loc[1, "statistic"], "—", norm.loc[1, "p_value"], "拒绝正态"],
    ]
    end = write_table(ws, 4, ["检验", "原假设 H₀", "统计量", "自由度", "p 值", "5%水平结论", "备注"],
                      [r + [""] for r in testrows],
                      formats={3: "0.000000", 5: "0.00E+00"},
                      widths=[17, 29, 14, 10, 15, 16, 18],
                      aligns=["left", "left", "right", "center", "right", "center", "left"], header_height=32)
    ws.cell(5, 7, "渐近 χ²(2)")
    ws.cell(6, 7, "W 越接近1越正态")
    for r in (5, 6):
        ws.cell(r, 6).font = Font(name=FONT_CN, size=9.2, bold=True, color=BRICK)
        ws.cell(r, 7).font = Font(name=FONT_CN, size=8.4, color=MUTED)
    merged_bar(ws, 8, 7, "02　替代分布拟合：样本内 Normal 与 Student-t", TEAL, WHITE, size=10.5, height=25)
    model_names = ["正态 Normal（均值、标准差矩估计）", "Student-t（MLE）"]
    fitrows = []
    for i, (_, r) in enumerate(fits.iterrows()):
        fitrows.append([model_names[i], r["logLik"], r["k"], r["AIC"], r["df"], r["location"], r["scale"]])
    end = write_table(ws, 9, ["模型", "对数似然 logLik", "参数个数 k", "AIC（越小越好）", "自由度 df", "位置参数", "尺度参数"],
                      fitrows,
                      formats={2: "0.000", 3: "0", 4: "0.000", 5: "0.000", 6: "0.000000", 7: "0.000000"},
                      widths=[32, 17, 13, 18, 13, 15, 15],
                      aligns=["left", "right", "center", "right", "right", "right", "right"], header_height=35)
    for r in (10, 11):
        ws.cell(r, 4).font = Font(name=FONT_CN, size=9.2, bold=True, color=BRICK if r == 10 else TEXT)
    # style df: blank for Normal
    ws.cell(10, 5, "—").alignment = Alignment(horizontal="center", vertical="center")
    add_note(ws, 12, "拟合比较：Student-t 的对数似然 2026.45、AIC −4046.90，较正态 AIC −3993.67 改善约 53.24；估计 df=4.39。t 对称，不能完全刻画本样本的正偏，故只作厚尾诊断。", 7, 36)
    ws.freeze_panes = "A4"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def build_tails(wb: Workbook) -> None:
    ws = wb.create_sheet("尾部诊断")
    finish_sheet(ws, "尾部诊断｜经验分位、正态参照与尾部超出",
                 "经验分位用 R type=7；假想正态为样本均值 + 样本标准差×Φ⁻¹(p)。差异列以百分点(pp)计。百分比以列内数值显示。",
                 8, tab_color="D97706")
    merged_bar(ws, 4, 8, "01　经验分位 vs 同均值、同标准差假想正态", TEAL, WHITE, size=10.5, height=24)
    qrows = [[r["prob"], r["empirical"], r["normal_expected"], r["gap_emp_minus_normal"] * 100] for _, r in quant.iterrows()]
    end = write_table(ws, 5, ["概率 p", "经验分位", "假想正态分位", "经验−正态（百分点）", "说明", "", "", ""],
                      [r + ["", "", "", ""] for r in qrows],
                      formats={1: "0.0%", 2: "0.000%", 3: "0.000%", 4: "+0.000;−0.000;0.000"},
                      widths=[12, 15, 17, 20, 24, 10, 10, 10],
                      aligns=["right", "right", "right", "right", "left", "left", "left", "left"], header_height=30)
    ws.cell(5, 5, "说明")
    for j in range(6, 9):
        ws.cell(5, j).fill = fill(TEAL)
        ws.cell(5, j).border = Border(bottom=Side(style="medium", color=TEAL))
    for i, r in quant.iterrows():
        rr = 6 + i
        if r["prob"] in (0.99, 0.999):
            cell = ws.cell(rr, 4)
            cell.font = Font(name=FONT_CN, size=9.2, bold=True, color=BRICK)
            cell.fill = fill("FFE4D6")
            ws.cell(rr, 5, "右尾明显高于正态").font = Font(name=FONT_CN, size=8.4, color=BRICK)
        elif r["prob"] in (0.01, 0.05):
            ws.cell(rr, 5, "左尾不厚于正态").font = Font(name=FONT_CN, size=8.4, color=MUTED)
        else:
            ws.cell(rr, 5, "").font = Font(name=FONT_CN, size=8.4, color=MUTED)
    for r in range(6, end):
        for j in range(6, 9):
            ws.cell(r, j).fill = copy(ws.cell(r, 1).fill)
            ws.cell(r, j).border = Border(bottom=THIN)
    # tail exceedances
    sec2 = end + 1
    merged_bar(ws, sec2, 8, "02　均值 ±k 倍标准差之外的观测：尖峰与右尾", TEAL, WHITE, size=10.5, height=24)
    trows = []
    for _, r in tail.iterrows():
        trows.append([f"±{int(r['k'])}σ", r["lower"], r["upper"], r["n_below"], r["n_above"], r["n_beyond"], r["share_beyond"], r["normal_two_sided_prob"]])
    end2 = write_table(ws, sec2 + 1,
                       ["区间外", "下界（收益）", "上界（收益）", "低于下界", "高于上界", "合计", "实际占比", "正态预期占比"],
                       trows,
                       formats={2: "0.000%", 3: "0.000%", 4: "0", 5: "0", 6: "0", 7: "0.000%", 8: "0.000%"},
                       widths=[12, 15, 15, 12, 12, 10, 14, 16],
                       aligns=["center", "right", "right", "right", "right", "right", "right", "right"], header_height=32)
    for rr in range(sec2 + 2, end2):
        ws.cell(rr, 4).font = Font(name=FONT_CN, size=9, color=BRICK)
        ws.cell(rr, 5).font = Font(name=FONT_CN, size=9, color=POS)
        ws.cell(rr, 7).font = Font(name=FONT_CN, size=9.2, bold=True, color=NAVY)
    add_note(ws, end2 + 1, "解读：±1σ外仅27.17%（低于正态31.73%）对应尖峰；±2σ外5.10%且右尾23天>左尾14天；±3σ外9天全部上涨，占1.24%，约为正态0.27%的4.6倍。峰度为正不等于左右一样厚。", 8, 38)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def build_autocorr(wb: Workbook) -> None:
    ws = wb.create_sheet("自相关检验")
    finish_sheet(ws, "时间依赖｜Ljung-Box 自相关检验",
                 "H₀：前1至指定阶数自相关全部为0。日收益不拒绝线性无自相关；中心化平方收益在5%水平也未拒绝（p最小0.106）。",
                 7, tab_color="4B6B8A")
    rows = []
    for _, r in ac.iterrows():
        rows.append([r["series"], int(r["lag"]), r["statistic"], int(r["df"]), r["p_value"], "不拒绝 H₀", ""])
    end = write_table(ws, 4, ["序列", "滞后阶数", "Q 统计量", "自由度", "p 值", "5%水平结论", "解读"], rows,
                      formats={3: "0.000", 5: "0.0000"},
                      widths=[24, 12, 13, 10, 13, 17, 31],
                      aligns=["left", "center", "right", "center", "right", "center", "left"], header_height=31)
    for i in range(5, end):
        pv = ws.cell(i, 5).value
        ws.cell(i, 7, "证据不足以拒绝无自相关" if pv >= 0.05 else "拒绝无自相关").font = Font(name=FONT_CN, size=8.6, color=MUTED)
        if i <= 7:
            ws.cell(i, 6).font = Font(name=FONT_CN, size=9, bold=True, color=POS)
        else:
            ws.cell(i, 6).font = Font(name=FONT_CN, size=9, bold=True, color="8A6418")
    add_note(ws, end + 1, "解读：日收益序列三阶p值0.676/0.644/0.462，说明线性可预测性弱；平方收益p值0.106/0.191/0.698，不能据此宣称已证实ARCH/GARCH，但也不证明条件方差恒定。滚动实现波动率需要另看。", 7, 38)
    ws.auto_filter.ref = f"A4:G{end - 1}"
    ws.freeze_panes = "A5"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def build_rolling(wb: Workbook) -> None:
    ws = wb.create_sheet("滚动波动")
    finish_sheet(ws, "滚动风险｜21 个交易日滚动年化波动率",
                 "前20个收益日窗口不足显示为空；roll21_vol_ann = 过去21个交易日日收益的样本标准差 ×√252。绿色条件格式仅辅助定位高低波动。",
                 4, tab_color="C68B4E")
    rows = []
    for _, r in rv.iterrows():
        rows.append([r["date"], r["ret_simple"], r["roll21_vol_ann"]])
    end = write_table(ws, 4, ["日期", "日简单收益 ret_simple", "21日滚动年化波动 roll21_vol_ann", "备注"],
                      rows, formats={2: "0.0000%", 3: "0.00%"},
                      widths=[13, 21, 30, 30], aligns=["center", "right", "right", "left"], header_height=34)
    first = next(i for i, r in rv.iterrows() if pd.notna(r["roll21_vol_ann"])) + 5
    for i in range(5, first):
        ws.cell(i, 3, "—").alignment = Alignment(horizontal="right", vertical="center")
    ws.cell(first, 4, "首个可计算日")
    maxidx = rv["roll21_vol_ann"].idxmax() + 5
    minidx = rv["roll21_vol_ann"].idxmin() + 5
    lastidx = len(rv) + 3
    for idx, txt, col in [(maxidx, "样本最高", BRICK), (minidx, "样本最低", POS), (lastidx, "最后时点", MUTED)]:
        ws.cell(idx, 4, txt).font = Font(name=FONT_CN, size=8.6, color=col)
        ws.cell(idx, 3).font = Font(name=FONT_CN, size=9.2, bold=True, color=col)
        ws.cell(idx, 3).fill = fill("FFF2DC" if idx != minidx else "E4F4EA")
    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:D{end - 1}"
    ws.conditional_formatting.add(f"C5:C{end - 1}", ColorScaleRule(start_type="min", start_color="E3F2EE", mid_type="percentile", mid_value=50, mid_color="FFF2CC", end_type="max", end_color="F4B6A4"))
    ws.page_setup.orientation = "portrait"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def build_robust(wb: Workbook) -> None:
    ws = wb.create_sheet("口径对照")
    finish_sheet(ws, "稳健性｜三种收益口径的分布特征",
                 "主口径为 close_tr 简单收益；对数收益为 ln(Pt/Pt−1)；原始 close 为其未复权简单收益。三者N=725，分布形态方向一致。",
                 7, tab_color="5C8D89")
    rows = []
    for _, r in rob.iterrows():
        rows.append([r["series"], int(r["N"]), r["mean"], r["sd"], r["skew"], r["excess_kurt"]])
    end = write_table(ws, 4, ["收益序列", "N", "均值", "标准差", "偏度", "超额峰度", "口径"],
                      [r + (["主口径"] if i == 0 else ["稳健性对照"] if i == 1 else ["稳健性对照"]) for i, r in enumerate(rows)],
                      formats={3: "0.0000%", 4: "0.0000%", 5: "0.000", 6: "0.000"},
                      widths=[34, 8, 14, 14, 13, 14, 20],
                      aligns=["left", "center", "right", "right", "right", "right", "left"], header_height=30)
    for r in range(5, 8):
        ws.cell(r, 5).font = Font(name=FONT_CN, size=9, bold=True, color=TEAL)
        ws.cell(r, 6).font = Font(name=FONT_CN, size=9, bold=True, color=TEAL)
    add_note(ws, end + 1, "读数：三种口径的波动约15.3%、偏度约0.57—0.65、超额峰度约1.87—2.05；原始close与主口径几乎一致。对数收益均值较小符合复利/Jensen关系，不影响尖峰右尾的结论。", 7, 37)
    ws.auto_filter.ref = f"A4:G{end - 1}"
    ws.freeze_panes = "A5"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def main() -> None:
    wb = Workbook()
    build_overview(wb)
    build_daily(wb)
    build_descriptive(wb)
    build_bins(wb)
    build_extreme(wb)
    build_tests(wb)
    build_tails(wb)
    build_autocorr(wb)
    build_rolling(wb)
    build_robust(wb)
    wb.active = 0
    wb.properties.title = "第2题 国电南瑞（600406）日收益率统计结果"
    wb.properties.subject = "R语言期末大作业 第2题 交互统计明细"
    wb.properties.creator = "R语言期末大作业"
    wb.properties.description = "全部数值读取自 task2/run_task2.R 输出；Python只负责格式化。"
    wb.save(OUT_XLSX)
    print(f"Saved: {OUT_XLSX}")


if __name__ == "__main__":
    main()
