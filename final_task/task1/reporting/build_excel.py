"""Build the formatted Excel exhibit workbook from the R program's outputs."""
from __future__ import annotations

from pathlib import Path
import math

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from report_common import OUTPUT_DIR, TASK_DIR, compute_final_week, load_output


OUT_PATH = TASK_DIR / "第1题_回测结果明细.xlsx"
FONT_CN = "Microsoft YaHei"

NAVY = "14213D"
NAVY2 = "223A5A"
TEAL = "0F6E6E"
TEAL_LIGHT = "DCEDEA"
TEAL_PALE = "F0F7F6"
GOLD = "D9A15B"
BRICK = "A63D40"
TEXT = "1F2933"
MUTED = "5B6770"
WHITE = "FFFFFF"
GRID = "D6DEE5"
ALT = "F5F8FA"
POS_FILL = "D7EFE3"
NEG_FILL = "F6D9D7"

THIN = Side(style="thin", color=GRID)
MEDIUM_TEAL = Side(style="medium", color=TEAL)
NO_SIDE = Side(style=None)


def fill(color: str) -> PatternFill:
    return PatternFill("solid", fgColor=color)


def style_title(ws: Worksheet, title: str, subtitle: str, ncols: int) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    c = ws.cell(1, 1, title)
    c.font = Font(name=FONT_CN, size=18, bold=True, color=WHITE)
    c.fill = fill(NAVY)
    c.alignment = Alignment(vertical="center", horizontal="left", indent=1)
    ws.row_dimensions[1].height = 35
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
    c = ws.cell(2, 1, subtitle)
    c.font = Font(name=FONT_CN, size=9, color=MUTED)
    c.fill = fill(TEAL_PALE)
    c.alignment = Alignment(vertical="center", horizontal="left", indent=1, wrap_text=True)
    ws.row_dimensions[2].height = 27
    for col in range(1, ncols + 1):
        ws.cell(1, col).fill = fill(NAVY)
        ws.cell(2, col).fill = fill(TEAL_PALE)


def clean_value(value):
    if value is None:
        return None
    if isinstance(value, (pd.Timestamp,)):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        value = float(value)
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if value is pd.NA or value is pd.NaT:
        return None
    return value


def write_table(
    ws: Worksheet,
    start_row: int,
    headers: list[str],
    rows: list[list],
    number_formats: dict[int, str] | None = None,
    widths: list[float] | None = None,
    align_right: set[int] | None = None,
    wrap_cols: set[int] | None = None,
    header_height: float = 36,
) -> int:
    """Write a dark-header, zebra-striped table; return the next free row."""
    number_formats = number_formats or {}
    align_right = align_right or set()
    wrap_cols = wrap_cols or set()
    for j, h in enumerate(headers, start=1):
        c = ws.cell(start_row, j, h)
        c.font = Font(name=FONT_CN, size=9, bold=True, color=WHITE)
        c.fill = fill(TEAL)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = Border(bottom=Side(style="medium", color=TEAL))
    ws.row_dimensions[start_row].height = header_height
    for i, row in enumerate(rows, start=start_row + 1):
        for j, raw in enumerate(row, start=1):
            c = ws.cell(i, j, clean_value(raw))
            c.font = Font(name=FONT_CN, size=9, color=TEXT)
            c.fill = fill(ALT if (i - start_row) % 2 == 0 else WHITE)
            if j in align_right:
                c.alignment = Alignment(horizontal="right", vertical="center")
            elif j in wrap_cols:
                c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            else:
                c.alignment = Alignment(horizontal="left", vertical="center")
            c.border = Border(bottom=THIN)
            if j in number_formats:
                c.number_format = number_formats[j]
    if widths:
        for j, width in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(j)].width = width
    return start_row + len(rows) + 1


def add_note(ws: Worksheet, row: int, text: str, ncols: int, height: float = 28) -> int:
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncols)
    c = ws.cell(row, 1, text)
    c.font = Font(name=FONT_CN, size=8.5, color=MUTED, italic=True)
    c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    c.fill = fill(TEAL_PALE)
    for col in range(1, ncols + 1):
        ws.cell(row, col).fill = fill(TEAL_PALE)
    ws.row_dimensions[row].height = height
    return row + 1


def finish_sheet(
    ws: Worksheet,
    title: str,
    subtitle: str,
    ncols: int,
    tab_color: str = TEAL,
) -> None:
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.tabColor = tab_color
    style_title(ws, title, subtitle, ncols)
    ws.sheet_view.zoomScale = 90


def code6(x) -> str:
    return str(x).split(".")[0].zfill(6)


def build_overview(wb: Workbook, week: dict) -> None:
    ws = wb.active
    ws.title = "概览"
    ws.sheet_properties.tabColor = BRICK
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 90
    widths = [33, 25, 13, 13, 13, 13, 13, 13, 16, 15]
    for j, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.merge_cells("A1:J1")
    ws["A1"] = "第1题 · 横截面八因子量化选股策略｜回测结果总览"
    ws["A1"].font = Font(name=FONT_CN, size=18, bold=True, color=WHITE)
    ws["A1"].fill = fill(NAVY)
    ws["A1"].alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[1].height = 38
    ws.merge_cells("A2:J2")
    ws["A2"] = "评估基准日：2026-12-01　｜　最新信号日：2026-11-30　｜　持有期：2026-12-02 至 2026-12-11　｜　R 4.6.1"
    ws["A2"].font = Font(name=FONT_CN, size=9.5, color=MUTED)
    ws["A2"].fill = fill(TEAL_PALE)
    ws["A2"].alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[2].height = 27
    for j in range(1, 11):
        ws.cell(1, j).fill = fill(NAVY)
        ws.cell(2, j).fill = fill(TEAL_PALE)

    # section 1 -----------------------------------------------------------------
    ws.merge_cells("A4:J4")
    ws["A4"] = "01　全样本回测：净收益、风险与对照组合"
    ws["A4"].font = Font(name=FONT_CN, size=11.5, bold=True, color=WHITE)
    ws["A4"].fill = fill(TEAL)
    ws["A4"].alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[4].height = 25
    perf = load_output("performance_summary.csv")
    headers = ["组合", "样本区间", "累计净收益", "年化收益", "年化波动", "夏普比率", "最大回撤", "Calmar", "正收益日占比", "期末净值"]
    rows = []
    for _, r in perf.iterrows():
        rows.append([
            r["portfolio"], f'{r["start_date"]} 至 {r["end_date"]}', r["total_return"],
            r["annualized_return"], r["annualized_vol"], r["sharpe"], r["max_drawdown"],
            r["calmar"], r["positive_day_share"], r["final_nav"],
        ])
    fmt = {3: "0.00%", 4: "0.00%", 5: "0.00%", 6: "0.000", 7: "0.00%", 8: "0.000", 9: "0.0%", 10: "0.0000"}
    write_table(ws, 5, headers, rows, fmt, align_right=set(range(3, 11)))
    for j in (3, 4, 6, 7, 8):
        ws.cell(6, j).font = Font(name=FONT_CN, size=9.5, bold=True, color=BRICK)
    add_note(
        ws, 11,
        "口径：R 程序的日度资产净值；回测评估区间 2024-01-12 至 2026-12-11，共 704 个日收益（其中最后一周为指定的 12-02 至 12-11 实测期）。无风险利率取 0；年化按 252 个交易日；最大回撤按全样本首日净值 1.000 起算。策略、前20%等权及两个全员对照均计入相同双边成本与停牌约束。",
        10, 38,
    )

    # section 2 -----------------------------------------------------------------
    ws.merge_cells("A13:J13")
    ws["A13"] = "02　最终一周实测：2026-12-02 收盘买入 → 2026-12-11 收盘卖出"
    ws["A13"].font = Font(name=FONT_CN, size=11.5, bold=True, color=WHITE)
    ws["A13"].fill = fill(TEAL)
    ws["A13"].alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[13].height = 25
    for j in range(1, 11):
        ws.cell(13, j).fill = fill(TEAL)
    kpi = [
        ("毛持有期收益", week["gross_return"], "0.000%", "按买入权重 × 个股毛回报加权；不含交易费"),
        ("净持有期收益", week["net_return"], "0.000%", "按 12-02 买后至 12-11 收盘的日度净值；含双边费用"),
        ("成本拖累", week["cost_drag"], "0.000%", "净收益 − 毛收益；双边各 0.10%"),
        ("年化波动（8个日样本）", week["annualized_vol"], "0.000%", "8 个日收益的样本标准差 × √252；仅作描述"),
        ("年化夏普（8个日样本）", week["annualized_sharpe"], "0.000", "均值 / 标准差 × √252；仅作描述，不可外推"),
        ("周内最大回撤", week["week_max_drawdown"], "0.000%", f'峰值 {week["week_peak_date"]} → 谷底 {week["week_trough_date"]}'),
        ("正收益日", f'{week["positive_days"]} / {week["n_return_days"]}', "0", "2026-12-02 至 2026-12-11 的 8 个日变化"),
        ("2026-12-11 期末净值", week["final_nav"], "0.000000", "起点 2024-01-12 = 1.000000（全样本口径）"),
    ]
    for i, (label, value, numfmt, desc) in enumerate(kpi, start=14):
        a = ws.cell(i, 1, label)
        b = ws.cell(i, 2, value)
        ws.merge_cells(start_row=i, start_column=3, end_row=i, end_column=10)
        d = ws.cell(i, 3, desc)
        a.font = Font(name=FONT_CN, size=9, bold=True, color=TEXT)
        b.font = Font(
            name=FONT_CN, size=10, bold=True,
            color=BRICK if isinstance(value, (int, float)) and "收益" in label and value < 0 else TEXT,
        )
        d.font = Font(name=FONT_CN, size=9, color=MUTED)
        for c in (a, b, d):
            c.fill = fill(WHITE)
            c.border = Border(bottom=THIN)
            c.alignment = Alignment(vertical="center", horizontal="left" if c is not b else "right")
        b.number_format = numfmt
        ws.row_dimensions[i].height = 22

    # section 3 -----------------------------------------------------------------
    ws.merge_cells("A23:J23")
    ws["A23"] = "03　阅读结论（先看这三条）"
    ws["A23"].font = Font(name=FONT_CN, size=11.5, bold=True, color=WHITE)
    ws["A23"].fill = fill(TEAL)
    ws["A23"].alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[23].height = 25
    for j in range(1, 11):
        ws.cell(23, j).fill = fill(TEAL)
    conclusions = [
        "① 全样本有效，但不是稳定无风险的 alpha。策略累计净收益 +55.94%、年化 +17.24%、Sharpe 0.802、最大回撤 −17.61%，领先三个对照；但年化波动 23.20%，2024 年跑输全员市值加权，对全员市值加权的年化 alpha 12.17%（t=1.14，p=0.254）不显著。",
        "② 最终一周亏钱。毛收益 −0.401%，扣双边各 0.10% 后净收益 −0.600%；8 日年化夏普 −2.14、周内最大回撤 −1.34%，正收益日 3/8。前五大拖累为中国石油、农业银行、工商银行、中国银行、中国人寿，合计权重 44.90%、收益贡献 −1.17 个百分点。",
        "③ 盈利依赖风格与集中度暴露。最终 IC 权重偏向低振幅、低换手特征，并给 60 日均线趋势和 10 日资金流入正权重；85 个建仓期最好 5 期净收益均超过 6.7%、其中 3 期在 2025 年 8–10 月，机械剔除后其余 80 期累计仅约 +0.60%；组合又有 43.15% 权重压在 13 家银行。",
    ]
    for i, text in enumerate(conclusions, start=24):
        ws.merge_cells(start_row=i, start_column=1, end_row=i, end_column=10)
        c = ws.cell(i, 1, text)
        c.font = Font(name=FONT_CN, size=9.5, color=TEXT)
        c.alignment = Alignment(vertical="center", wrap_text=True, indent=1)
        c.fill = fill(TEAL_PALE if i % 2 == 0 else WHITE)
        for j in range(1, 11):
            ws.cell(i, j).fill = fill(TEAL_PALE if i % 2 == 0 else WHITE)
        ws.row_dimensions[i].height = 43
    ws.merge_cells("A29:J29")
    ws["A29"] = "明细：最终组合、回测净值、分期收益、因子IC、因子权重、Alpha/Beta、年度收益、五分位、交易流水、方法与说明。图中数据源均为 R 程序输出。"
    ws["A29"].font = Font(name=FONT_CN, size=8.5, color=MUTED, italic=True)
    ws["A29"].alignment = Alignment(vertical="center", wrap_text=True, indent=1)
    ws.row_dimensions[29].height = 30


def build_portfolio(wb: Workbook) -> None:
    df = load_output("final_portfolio_top20pct.csv", dtype={"stock_code": str})
    df["stock_code"] = df["stock_code"].map(code6)
    df = df.sort_values("signal_rank")
    ws = wb.create_sheet("最终组合")
    ncols = 19
    finish_sheet(
        ws, "最终组合：评分最高的 20%（60 只）",
        "信号日 2026-11-30 收盘｜2026-12-02 收盘建仓｜2026-12-11 收盘计划退出｜权重 = 入场日总市值（VWAP×总股本）/ 全部可投资标的的市值之和",
        ncols, BRICK,
    )
    headers = [
        "排名", "股票代码", "股票简称", "权重", "综合得分", "总市值(亿元)",
        "入场VWAP", "入场价(复权)", "退出价(复权)", "毛收益", "收益贡献",
        "z:昨日收益", "z:昨日换手", "z:均线距离", "z:昨日振幅", "z:10日收益", "z:10日振幅", "z:10日换手", "z:10日资金",
    ]
    rows = []
    for _, r in df.iterrows():
        rows.append([
            int(r["signal_rank"]), r["stock_code"], r["display_name"], r["w"], r["score"], r["cap_yi"],
            r["entry_vwap"], r["entry_price"], r["exit_price"], r["gross_return"], r["contribution"],
            r["z_ret1"], r["z_turn1"], r["z_ma60dist"], r["z_amp1"], r["z_ret10"], r["z_amp10"], r["z_turn10"], r["z_inflow10"],
        ])
    fmt = {4: "0.00%", 5: "0.0000", 6: "#,##0.0", 7: "0.0000", 8: "0.0000", 9: "0.0000", 10: "0.000%", 11: "+0.000%;[Red]-0.000%"}
    for c in range(12, 20):
        fmt[c] = "0.000"
    widths = [7, 11, 12, 11, 11, 13, 12, 13, 13, 11, 11] + [11] * 8
    end_data = 3 + len(rows)
    nextrow = write_table(ws, 3, headers, rows, fmt, widths, align_right=set(range(1, ncols + 1)))
    total_row = end_data + 1
    ws.cell(total_row, 1, "合计")
    ws.cell(total_row, 3, f"{len(rows)} 只")
    ws.cell(total_row, 4, f"=SUM(D4:D{end_data})")
    ws.cell(total_row, 10, f"=SUMPRODUCT(D4:D{end_data},J4:J{end_data})")
    ws.cell(total_row, 11, f"=SUM(K4:K{end_data})")
    for j in range(1, ncols + 1):
        c = ws.cell(total_row, j)
        c.fill = fill(TEAL_LIGHT)
        c.font = Font(name=FONT_CN, size=9, bold=True, color=TEXT)
        c.border = Border(top=Side(style="medium", color=TEAL))
        c.alignment = Alignment(horizontal="right" if j != 1 and j != 3 else "left", vertical="center")
    ws.cell(total_row, 4).number_format = "0.00%"
    ws.cell(total_row, 10).number_format = "0.000%"
    ws.cell(total_row, 11).number_format = "+0.000%;[Red]-0.000%"
    ws.row_dimensions[total_row].height = 22
    ws.freeze_panes = "D4"
    ws.auto_filter.ref = f"A3:S{end_data}"
    # Emphasise weight and return columns with palette-aware formats.
    ws.conditional_formatting.add(
        f"D4:D{end_data}", DataBarRule(start_type="num", start_value=0, end_type="max", color=GOLD, showValue=True)
    )
    for col in ("J", "K"):
        ws.conditional_formatting.add(
            f"{col}4:{col}{end_data}",
            ColorScaleRule(start_type="min", start_color=NEG_FILL, mid_type="num", mid_value=0,
                           mid_color=WHITE, end_type="max", end_color=POS_FILL),
        )
    add_note(
        ws, total_row + 2,
        "说明：股票代码按六位文本显示；总市值为 amount/volume（成交均价）× total_share（总股本）的当日近似。入场价/退出价为后复权收盘价，毛收益不含费用；收益贡献 = 目标权重 × 毛收益，正负贡献之和为最终一期毛收益。总市值单位为亿元。综合得分由八个截面对数排名经标准正态逆 CDF 变换后加权得到。",
        ncols, 45,
    )


def build_daily_nav(wb: Workbook) -> None:
    df = load_output("daily_nav.csv")
    ws = wb.create_sheet("回测净值")
    cols = [
        ("date", "日期"), ("strategy_nav", "策略净值"), ("strategy_dd", "策略回撤"),
        ("top_equal_nav", "前20%等权净值"), ("universe_equal_nav", "全员等权净值"),
        ("universe_cap_nav", "全员市值加权净值"), ("strategy_ret", "策略日收益"),
        ("top_equal_ret", "前20%等权日收益"), ("universe_equal_ret", "全员等权日收益"),
        ("universe_cap_ret", "全员市值加权日收益"),
    ]
    finish_sheet(ws, "回测每日资产净值与日收益（2024-01-12 至 2026-12-11）",
                 "全部序列已按相同的收盘成交、停牌延迟和双边各 0.10% 成本口径计算；首日 2024-01-12 = 1.000，首日无收益。", len(cols), TEAL)
    rows = [[r[c] for c, _ in cols] for _, r in df.iterrows()]
    fmt = {j: "0.0000" if j in (2, 4, 5, 6) else "0.000%" for j in range(2, 11)}
    widths = [12, 11, 11, 15, 14, 16, 13, 15, 15, 17]
    nextrow = write_table(ws, 3, [lab for _, lab in cols], rows, fmt, widths, set(range(2, 11)))
    ws.freeze_panes = "B4"
    ws.auto_filter.ref = f"A3:J{3 + len(rows)}"
    ws.conditional_formatting.add(f"C4:C{3 + len(rows)}", ColorScaleRule(start_type="min", start_color=NEG_FILL, mid_type="num", mid_value=0, mid_color=WHITE, end_type="max", end_color=POS_FILL))
    add_note(ws, nextrow + 1, "主指标取 R 的 performance_summary.csv（704 个日收益，起点 2024-01-12，末日 2026-12-11）。2026-12-01 收盘尚未买券，最终一期自 2026-12-02 收盘买入开始，至 2026-12-11 收盘结束。", len(cols), 34)
    # Native chart on the right; keeps the table unobstructed.
    chart = LineChart()
    chart.title = "累计净值（含双边交易成本）"
    chart.style = 13
    chart.y_axis.title = "净值（起点=1）"
    chart.x_axis.title = "日期"
    chart.height = 9.0
    chart.width = 22.0
    data = Reference(ws, min_col=2, max_col=6, min_row=3, max_row=3 + len(rows))
    cats = Reference(ws, min_col=1, min_row=4, max_row=3 + len(rows))
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.series[0].graphicalProperties.line.width = 26000
    chart.series[0].graphicalProperties.line.solidFill = BRICK
    chart.series[1].graphicalProperties.line.solidFill = GOLD
    chart.series[2].graphicalProperties.line.solidFill = "3C8D8D"
    chart.series[3].graphicalProperties.line.solidFill = "5D6D7E"
    chart.series[4].graphicalProperties.line.solidFill = "2F6B4F"
    ws.add_chart(chart, "L3")


def build_periods(wb: Workbook) -> None:
    df = load_output("backtest_periods.csv")
    ws = wb.create_sheet("分期收益")
    finish_sheet(ws, "88 个调仓槽位：状态、可投资股票数与逐期净收益",
                 "信号日相隔 8 个交易日；信号日 t 后第 2 个交易日收盘买入，第 9 个交易日收盘卖出。3 个槽位因八因子完整截面为空而空仓。", 10, TEAL)
    use = [
        ("slot_id", "槽位"), ("signal_date", "信号日"), ("entry_date", "计划入场"),
        ("exit_date_sched", "计划退出"), ("last_exit_date", "实际最后退出"),
        ("status", "状态"), ("n_eligible", "可投资只数"), ("net_return", "净收益"),
        ("buy_fee", "买入费(初始本金口径)"), ("exit_fee", "卖出费(初始本金口径)"),
    ]
    rows = [[r[c] for c, _ in use] for _, r in df.iterrows()]
    fmt = {8: "0.000%", 9: "0.000000", 10: "0.000000"}
    nextrow = write_table(ws, 3, [lab for _, lab in use], rows, fmt, [7, 12, 12, 12, 13, 11, 12, 11, 18, 18], {1, 7, 8, 9, 10})
    ws.freeze_panes = "C4"
    ws.auto_filter.ref = f"A3:J{3 + len(rows)}"
    ws.conditional_formatting.add(f"H4:H{3 + len(rows)}", ColorScaleRule(start_type="min", start_color=NEG_FILL, mid_type="num", mid_value=0, mid_color=WHITE, end_type="max", end_color=POS_FILL))
    add_note(ws, nextrow + 1,
             "状态为“空仓”的槽位不计入 85 个已建仓期。表中的费用是按各期期初现金计的金额（初始本金=1的计价尺度），不是每只股票的费用；日度净值另按真实资金流逐日计费。净收益为阶段现金流入产出比，直接复利与日度净值略有尾部/现金停留差异，官方绩效以日度 NAV 为准。",
             10, 45)


def build_trades(wb: Workbook) -> None:
    entry = load_output("trades_entry.csv", dtype={"stock_code": str})
    exit_ = load_output("trades_exit.csv", dtype={"stock_code": str})
    entry["stock_code"] = entry["stock_code"].map(code6)
    exit_["stock_code"] = exit_["stock_code"].map(code6)
    df = entry.merge(exit_, on=["lot_id", "stock_code"], how="left", suffixes=("", "_exit"), validate="one_to_one")
    df["exit_price"] = df["gross_proceeds"] / df["shares"]
    df = df.sort_values(["lot_id", "entry_date", "stock_code"])
    ws = wb.create_sheet("交易流水")
    finish_sheet(ws, "逐笔交易流水：4,988 个入场持仓及对应退出",
                 "价格为后复权价；shares 为按初始本金 1 元计价的份额（允许小数份额）。实际退出日可能晚于计划日，系停牌冻结后复牌首日收盘卖出。", 15, TEAL)
    cols = [
        ("lot_id", "槽位"), ("stock_code", "股票代码"), ("entry_date", "入场日"), ("entry_price", "入场价"),
        ("exit_date_actual", "实际退出日"), ("exit_price", "退出价"), ("shares", "份额(初始本金口径)"),
        ("w", "目标权重"), ("buy_notional", "买入金额(扣费后)"), ("gross_proceeds", "毛卖出所得"),
        ("exit_fee", "卖出费"), ("net_proceeds", "净收回金额"), ("exit_date", "计划退出日"), ("exit_di_actual", "实际退出索引"),
        ("entry_di", "入场索引"),
    ]
    rows = [[r[c] for c, _ in cols] for _, r in df.iterrows()]
    fmt = {4: "0.0000", 6: "0.0000", 7: "0.000000", 8: "0.000%", 9: "0.000000", 10: "0.000000", 11: "0.00000000", 12: "0.000000"}
    nextrow = write_table(ws, 3, [lab for _, lab in cols], rows, fmt, [7, 10, 12, 10, 12, 10, 15, 11, 16, 14, 12, 14, 12, 12, 10], {1, 4, 6, 7, 8, 9, 10, 11, 12, 14, 15})
    ws.freeze_panes = "D4"
    ws.auto_filter.ref = f"A3:O{3 + len(rows)}"
    add_note(ws, nextrow + 1, "入场笔数=退出笔数=4,988，覆盖 85 个实际建仓期；槽位 88 的 60 笔为最终一期。费用按初始本金=1的尺度计，实际每期随净值复利。", 15, 26)


def build_factor_ic(wb: Workbook) -> None:
    df = load_output("ic_summary.csv")
    ws = wb.create_sheet("因子IC")
    finish_sheet(ws, "八个题设因子的日度 Rank-IC 检验",
                 "Rank-IC = 因子值横截面排名与未来 t+2→t+9 持有期收益排名的 Spearman 相关。第 1 列为评估期（2024-01-05 至 2026-11-30）均值；全期含模型预热样本，仅作参考。", 11, TEAL)
    # Friendly order requested in the task.
    order = ["ret1", "turn1", "ma60dist", "amp1", "ret10", "amp10", "turn10", "inflow10"]
    df["ord"] = df["short"].map({k: i for i, k in enumerate(order)})
    df = df.sort_values("ord")
    cols = [
        ("label", "因子"), ("mean_rank_ic", "平均Rank-IC"), ("sd_rank_ic", "日IC标准差"),
        ("positive_ic_share", "IC>0占比"), ("ic_t", "t值"), ("n_ic_days", "评估天数"),
        ("mean_abs_ic", "平均绝对IC"), ("mean_rank_ic_full", "全期均值(含预热)"),
        ("positive_share_full", "全期IC>0占比"), ("n_days_full", "全期天数"),
    ]
    rows = [[r[c] for c, _ in cols] for _, r in df.iterrows()]
    fmt = {2: "+0.0000;[Red]-0.0000", 3: "0.0000", 4: "0.0%", 5: "+0.00;[Red]-0.00", 7: "0.0000", 8: "+0.0000;[Red]-0.0000", 9: "0.0%"}
    widths = [22, 13, 12, 12, 10, 11, 12, 15, 14, 11]
    nextrow = write_table(ws, 3, [lab for _, lab in cols], rows, fmt, widths, {2,3,4,5,6,7,8,9,10})
    ws.freeze_panes = "B4"
    ws.auto_filter.ref = f"A3:J{3 + len(rows)}"
    ws.conditional_formatting.add(f"B4:B{3 + len(rows)}", ColorScaleRule(start_type="min", start_color=NEG_FILL, mid_type="num", mid_value=0, mid_color=WHITE, end_type="max", end_color=POS_FILL))
    add_note(ws, nextrow + 1,
             "t 值为日度 IC 序列均值 / (标准差/√n)，是时间序列描述的显著性，不是横截面独立样本推断；不同期标签因使用重叠的前瞻窗口而可能相关，不能把它当作严格的独立显著性检验。R 中 t 值公式为 mean / sd * sqrt(n)。", 10, 45)


def build_factor_weights(wb: Workbook) -> None:
    weights = load_output("factor_weights_summary.csv")
    tilts = load_output("factor_tilts.csv")
    order = ["ret1", "turn1", "ma60dist", "amp1", "ret10", "amp10", "turn10", "inflow10"]
    w = weights.set_index("short").loc[order].reset_index()
    t = tilts.set_index("short").loc[order].reset_index()
    df = w.merge(t[["short", "mean_top_z_final", "mean_top_z_all"]], on="short", how="left")
    ws = wb.create_sheet("因子权重")
    finish_sheet(ws, "滚动 21 日 Rank-IC 权重与因子暴露",
                 "权重 = 过去 21 个已实现日度 IC 的等权均值；最终权重对应 2026-10-20 至 2026-11-17 的 IC 窗口（其最后一日标签于 2026-11-30 收盘实现）。", 8, TEAL)
    cols = [
        ("label", "因子"), ("formula", "题目口径 / 构造"), ("final_weight", "2026-11-30权重"),
        ("mean_weight", "85期平均权重"), ("pct_negative_weight", "负权重频率"),
        ("mean_top_z_final", "最终Top组平均z"), ("mean_top_z_all", "全期Top组平均z"),
    ]
    rows = [[r[c] for c, _ in cols] for _, r in df.iterrows()]
    fmt = {3: "+0.0%;[Red]-0.0%", 4: "+0.0%;[Red]-0.0%", 5: "0.0%", 6: "+0.000;[Red]-0.000", 7: "+0.000;[Red]-0.000"}
    nextrow = write_table(ws, 3, [lab for _, lab in cols], rows, fmt, [24, 45, 15, 14, 13, 17, 17], {3,4,5,6,7}, {2})
    for i in range(4, 4 + len(rows)):
        ws.row_dimensions[i].height = 27
    ws.freeze_panes = "B4"
    ws.auto_filter.ref = f"A3:G{3 + len(rows)}"
    ws.conditional_formatting.add(f"C4:D{3 + len(rows)}", ColorScaleRule(start_type="min", start_color=NEG_FILL, mid_type="num", mid_value=0, mid_color=WHITE, end_type="max", end_color=POS_FILL))
    add_note(ws, nextrow + 2,
             "读法：负权重表示该因子在近期 IC 为负，模型会反向使用（例如低换手、低振幅得分高）。最终一期相对历史平均更偏向低换手、低振幅、反转与银行/石油等大盘价值股；最终权重总和为 1。", 8, 42)


def build_alpha(wb: Workbook) -> None:
    df = load_output("alpha_beta.csv")
    ws = wb.create_sheet("Alpha_Beta")
    finish_sheet(ws, "策略日收益对两个全员基准的 CAPM 回归",
                 "回归：R_strategy,t − Rf = α + β × (R_benchmark,t − Rf) + ε_t；Rf=0，n=704。年化 α = 日 α × 252；常规 OLS 标准误，未做 Newey-West 调整。", 10, TEAL)
    mp = {"universe_equal": "全员等权", "universe_cap": "全员市值加权"}
    cols = [
        ("benchmark", "基准"), ("alpha_annualized", "年化α"), ("alpha_t", "α的t值"), ("alpha_p", "α的p值"),
        ("beta", "β"), ("beta_t", "β的t值"), ("r_squared", "R²"), ("corr", "相关系数"),
        ("n", "观测数"), ("alpha_daily", "日α"),
    ]
    rows = []
    for _, r in df.iterrows():
        rows.append([mp.get(r["benchmark"], r["benchmark"])] + [r[c] for c, _ in cols[1:]])
    fmt = {2: "0.00%", 3: "0.000", 4: "0.000", 5: "0.000", 6: "0.000", 7: "0.0%", 8: "0.000", 9: "0", 10: "0.0000%"}
    nextrow = write_table(ws, 3, [lab for _, lab in cols], rows, fmt, [20, 12, 11, 11, 9, 11, 10, 11, 10, 11], set(range(2, 11)))
    add_note(ws, nextrow + 1,
             "解释：对全员等权基准 β=0.706、年化 α=13.50%（t=1.17，p=0.244），R²=30.5%；对全员市值加权基准 β=1.064、年化 α=12.17%（t=1.14，p=0.254），R²=41.1%。两个 α 均不显著，不能拒绝“无超额 alpha”。", 10, 38)


def build_years(wb: Workbook) -> None:
    df = load_output("calendar_year_returns_wide.csv")
    ws = wb.create_sheet("年度收益")
    finish_sheet(ws, "日历年度净收益对比", "按日度净值在自然年内的首尾变化计算（2024 从回测起点 01-12 起，2026 截至 12-11）。", len(df.columns), TEAL)
    cols = list(df.columns)
    rows = df.values.tolist()
    widths = [11] + [20] * (len(cols) - 1)
    fmt = {j: "0.00%" for j in range(2, len(cols) + 1)}
    nextrow = write_table(ws, 3, cols, rows, fmt, widths, set(range(1, len(cols) + 1)))
    for i in range(4, 4 + len(rows)):
        for j in range(2, len(cols) + 1):
            v = ws.cell(i, j).value
            if isinstance(v, (int, float)):
                ws.cell(i, j).font = Font(name=FONT_CN, size=9, color=BRICK if v < 0 else "1B6E53", bold=(j == len(cols)))
    add_note(ws, nextrow + 1,
             "策略 2024 年 +16.57%，低于全员市值加权 +18.06%；2025 年 +20.48%、2026 年截至 12-11 +11.03%，后两年明显领先。收益并非每年稳定跑赢，且 2026 年基准为负而策略为正。", len(cols), 32)


def build_quintile(wb: Workbook) -> None:
    df = load_output("quintile_returns.csv")
    df["ord"] = df["quintile"].str.extract(r"Q([1-5])").astype(int)
    df = df.sort_values("ord")
    ws = wb.create_sheet("五分位")
    finish_sheet(ws, "综合得分五分位组合的平均毛持有期收益",
                 "每个有效信号日按评分等分五组，组内等权，计算 t+2→t+9 毛收益后跨 85 个已建仓期取均值；未扣交易成本，仅作单调性/排序方向检验。", 6, TEAL)
    cols = [("quintile", "组别"), ("n_periods", "期数"), ("mean_return", "平均毛收益"), ("sd_period_return", "跨期标准差"), ("positive_period_share", "正收益期占比")]
    rows = [[r[c] for c, _ in cols] for _, r in df.iterrows()]
    fmt = {3: "0.000%", 4: "0.000%", 5: "0.0%"}
    nextrow = write_table(ws, 3, [lab for _, lab in cols], rows, fmt, [20, 10, 14, 14, 16], {2,3,4,5})
    add_note(ws, nextrow + 1,
             "Q1=最低分，Q5=最高分。均值从 Q1 的 0.149% 上升到 Q5 的 0.732%，方向为正，但 Q2=0.267%、Q3=0.450%、Q4=0.536%，并非严格单调；Q1 标准差较高（5.354%），小样本且未计成本，不能视为可交易的稳定分层。", 6, 42)


def build_method(wb: Workbook) -> None:
    ws = wb.create_sheet("方法与说明")
    finish_sheet(ws, "方法与说明｜第1题",
                 "所有指标均由 run_task1.R 一次可复现运行生成；本工作簿是展示层，不替代 R 计算。", 2, TEAL)
    entries = [
        ("时间口径", "评估基准日：2026-12-01。昨日：2026-11-30。最近10个交易日：2026-11-17 至 2026-11-30（含首尾）。持有期“一星期”：2026-12-02 至 2026-12-11，共8个交易日。"),
        ("数据", "题目给定 baostock_csi300_daily_with_shares_and_main_inflow.csv：原始303,806行、300只成分股、1,021个交易日（2022-10-10至2026-12-21）；截断到2026-12-11后分析样本302,006行、1,015日。数据不重采样；日线价格后复权口径以 close_tr 连续交易价表示。"),
        ("因子1 昨日收益率", "ret1[t] = pctChg[t] / 100（原始百分比换算为小数）。"),
        ("因子2 昨日换手率", "turn1[t] = turn[t]（原始换手率，单位为百分比数值）。"),
        ("因子3 股价与60日均线距离", "ma60dist[t] = close_tr[t] / mean(close_tr[t-59:t]) − 1。"),
        ("因子4 昨日振幅", "amp1[t] = (high[t] − low[t]) / preclose[t]；同一天内价格比例不受复权影响。"),
        ("因子5 最近10日收益率", "ret10[t] = close_tr[t] / close_tr[t-10] − 1。"),
        ("因子6 最近10日振幅", "high_tr = high × close_tr / close；low_tr = low × close_tr / close；amp10[t] = max(high_tr[t-9:t]) / min(low_tr[t-9:t]) − 1。用复权高低价避免除权日造成的虚假极值。"),
        ("因子7 最近10日累计换手率", "turn10[t] = sum(turn_eff[t-9:t])。交易日根据主日线给出；停牌日 turn_eff=0，凑满10个主日线交易日。"),
        ("因子8 最近10日资金净流入", "inflow10[t] = sum(main_net_inflow_yuan[t-9:t])，主日线交易日求和。原始缺失不填补，任何因子非有限值的股票仅在当日剔除，不参与评分。"),
        ("标准化", "对每个有效信号日的每个因子在可投资股票池内取横截面排名，转成 mid-rank；标准正态得分 z = Φ⁻¹((rank−0.5)/N)。这样极端值、量纲与行业规模不影响评分。"),
        ("综合得分", "score_i,t = Σ_j w_j,t × z_i,j,t；当日 score 从高到低排序，选前 floor(0.2×N) 只（N 为当日可投资只数）。同分按股票代码顺序打破。"),
        ("Rank-IC权重", "对每个因子j，在每个信号日t，取最近21个已实现的日度IC：IC_j,d = Spearman(因子j在d的排名, label_d排名)，label_d = close_tr[d+9]/close_tr[d+2]−1。只使用 d+9 ≤ t 的IC，即 d≤t−9；w_j,t = 这21个IC的等权均值。可正可负，不设人为符号约束。"),
        ("信号与持有安排", "从最终信号日2026-11-30沿交易日历每8个交易日向前取一个信号。信号日t后第2个交易日t+2收盘买入（避开次日信息/可执行延迟），t+9收盘计划卖出；历史训练标签与实盘/回测持有区间完全相同。共88个槽位，2024-01-11至2026-11-30；3个槽位因完整因子截面为空而空仓。"),
        ("权重", "每期入选股票按入场日总市值近似值 cap=VWAP×total_share 加权，其中VWAP=amount/volume；非自由流通市值。入场日停牌或缺失的不买，其余权重按市值占比重新归一。各期空闲现金按0计息。"),
        ("成交与停牌", "按收盘价成交。入场日停牌的股票不买入；退出日若停牌，则冻结仓位，复牌后首日收盘按 close_tr 卖出，所得现金可进入后续新期。无融资、无做空；允许小数股便于单位净值核算；未模拟涨跌停/整手/冲击与容量。"),
        ("成本", "买入：每期仅用期初现金 C 的 (1−0.001) 买券，买入费=0.001C；卖出：费用=0.001×毛卖出所得；净所得=毛所得×(1−0.001)。策略与三个对照均同口径；毛收益仅用于成本拆解。"),
        ("绩效指标", "净值按日度收盘盯市；总收益=末值/初值−1；年化收益=(1+总收益)^(252/n)−1；年化波动=日收益样本sd×√252；Sharpe=日收益均值/sd×√252（Rf=0）；最大回撤=min_t(NAV_t/cummax(NAV)_t−1)；Calmar=年化收益/|最大回撤|。主绩效n=704。"),
        ("最终一周", "毛收益=Σ_i w_i × gross_return_i = −0.401296%；净收益=2026-12-11日度NAV / 2026-12-01末NAV −1 = −0.600394%；含双边费用0.199098个百分点。8日年化波动8.7187%、年化Sharpe−2.1367，仅8个观测不可外推；周内最大回撤−1.3359%（12-07→12-10）。"),
        ("数据质量与限制", "inflow：2025-01-27有112只缺失；2025-05-15约298只缺失；2026-04-30约300只缺失。按不填补规则，滚动10日窗口使部分信号日可投资池缩小，槽位41（信号日2025-05-15）、42（2025-05-27）、71（2026-05-13）因完整八因子截面为空而空仓。复权口径、VWAP总市值近似、未计冲击成本与容量、样本内模型选择偏差均是解释边界。"),
        ("软件与复现", "R 4.6.1；主要包 data.table、ggplot2、scales。运行 Rscript run_task1.R 可复现全部CSV、图和日志。Python只用于报告排版与本工作簿展示；不改变R的统计结果。"),
    ]
    for i, (k, v) in enumerate(entries, start=3):
        ws.cell(i, 1, k)
        ws.cell(i, 2, v)
        ws.cell(i, 1).font = Font(name=FONT_CN, size=10, bold=True, color=TEAL)
        ws.cell(i, 2).font = Font(name=FONT_CN, size=9.5, color=TEXT)
        ws.cell(i, 1).fill = fill(TEAL_PALE)
        ws.cell(i, 2).fill = fill(WHITE if i % 2 == 0 else ALT)
        for j in (1, 2):
            ws.cell(i, j).alignment = Alignment(vertical="top", wrap_text=True, indent=1)
            ws.cell(i, j).border = Border(bottom=THIN)
        ws.row_dimensions[i].height = 42 if len(v) < 105 else 60
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 142
    ws.freeze_panes = "A3"


def main() -> None:
    week_path, week_metrics = compute_final_week()
    wb = Workbook()
    wb.properties.title = "第1题 横截面八因子量化选股策略｜回测结果明细"
    wb.properties.subject = "R语言期末大作业：滚动Rank-IC加权、前20%市值加权组合与交易成本后回测"
    wb.properties.creator = "R语言期末大作业"
    wb.properties.keywords = "CSI300; 八因子; Rank-IC; 市值加权; 回测; 2026-12-02 至 2026-12-11"
    wb.properties.description = "由 run_task1.R 的 CSV 输出排版生成；数值为R计算结果的静态展示。"
    build_overview(wb, week_metrics)
    build_portfolio(wb)
    build_daily_nav(wb)
    build_periods(wb)
    build_factor_ic(wb)
    build_factor_weights(wb)
    build_alpha(wb)
    build_years(wb)
    build_quintile(wb)
    build_trades(wb)
    build_method(wb)
    # Put the reading overview first; keep detailed sheets in logical order.
    wb.save(OUT_PATH)
    print(f"Saved {OUT_PATH}")


if __name__ == "__main__":
    main()
