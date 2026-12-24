# -*- coding: utf-8 -*-
"""把全部 A 股的个股买卖不平衡数据对接到 BaoStock 当前沪深300日线样本。

输入（只读）：
  data_source_validation/个股买卖不平衡/HF_BSImbalance*.csv  （6 个分块文件）
  data_source_validation/raw/baostock_csi300_daily_with_shares_partial.csv.gz

步骤：
  1. 以 BaoStock 文件中的 300 个 stock_code 作为股票池；不按历史成分变化调整。
     其中 300114（中航电测）于 2025-02-17 起代码变更为 302132（中航成飞），
     两者是同一只股票的连续历史，将 300114 的记录对齐到 302132（保留 501 行）。
  2. 计算 日资金净流入 main_net_inflow_yuan = B_Amount - S_Amount（元）。
  3. 写出新文件，不覆盖任何输入文件。

输出：
  个股买卖不平衡/沪深300_个股买卖不平衡_含日资金净流入.csv
      （筛选并补齐代码后的买卖不平衡表，含新增的 main_net_inflow_yuan 列）
  raw/baostock_csi300_daily_with_shares_and_main_inflow.csv
      （303,806 行 × 21 列：原 with_shares 表，只把原来全空的
        main_net_inflow_yuan 列填上；其余 20 列文字原样保留）
  raw/main_inflow_alignment_audit.json
  raw/main_inflow_coverage_by_date.csv
  raw/main_inflow_coverage_gaps.csv
"""
from __future__ import annotations

import gzip
import hashlib
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
FLOW_DIR = BASE / "个股买卖不平衡"
RAW_DIR = BASE / "raw"
BS_GZ = RAW_DIR / "baostock_csi300_daily_with_shares_partial.csv.gz"
OUT_FILTERED = FLOW_DIR / "沪深300_个股买卖不平衡_含日资金净流入.csv"
OUT_FULL = RAW_DIR / "baostock_csi300_daily_with_shares_and_main_inflow.csv"
OUT_AUDIT = RAW_DIR / "main_inflow_alignment_audit.json"
OUT_COVERAGE_BY_DATE = RAW_DIR / "main_inflow_coverage_by_date.csv"
OUT_GAPS = RAW_DIR / "main_inflow_coverage_gaps.csv"
OUT_ZERO_SIDE = RAW_DIR / "main_inflow_zero_side_anomalies.csv"

# BaoStock 用 302132 贯穿全样本；同花顺买卖不平衡数据在 2025-02-17 前用旧代码 300114。
FLOW_CODE_ALIAS = {"300114": "302132"}
EXPECTED_FLOW_COLS = ["Stkcd", "Trddt", "B_Amount", "S_Amount"]
EXPECTED_BS_COLS = [
    "date", "stock_code", "stock_name", "code", "open", "high", "low", "close",
    "preclose", "volume", "amount", "adjustflag", "turn", "tradestatus", "pctChg",
    "isST", "close_tr", "ret1_from_pct", "total_share", "float_share",
    "main_net_inflow_yuan",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fmt_milli(milli: int) -> str:
    """整数千分之一元 -> 带 3 位小数的字符串，避免浮点格式漂移。"""
    sign = "-" if milli < 0 else ""
    m = abs(int(milli))
    return f"{sign}{m // 1000}.{m % 1000:03d}"


def main() -> None:
    generated_at = datetime.now().astimezone().isoformat(timespec="seconds")
    flow_files = sorted(FLOW_DIR.glob("HF_BSImbalance*.csv"))
    assert len(flow_files) == 6, [p.name for p in flow_files]

    print("[1/6] 计算输入文件 SHA-256 ...")
    input_hashes = {p.name: sha256_file(p) for p in flow_files}
    input_hashes[BS_GZ.name] = sha256_file(BS_GZ)

    print("[2/6] 读入 6 个买卖不平衡分块 ...")
    frames = []
    flow_file_receipts = []
    for f in flow_files:
        part = pd.read_csv(f, dtype={"Stkcd": str}, encoding="utf-8-sig")
        assert list(part.columns) == EXPECTED_FLOW_COLS, (f.name, list(part.columns))
        assert part["Stkcd"].str.fullmatch(r"\d{6}").all(), f.name
        assert part["Trddt"].str.fullmatch(r"\d{4}-\d{2}-\d{2}").all(), f.name
        assert part[["Stkcd", "Trddt"]].notna().all().all(), f.name
        assert part["B_Amount"].notna().all() and part["S_Amount"].notna().all(), f.name
        assert (part["B_Amount"] >= 0).all() and (part["S_Amount"] >= 0).all(), f.name
        frames.append(part)
        flow_file_receipts.append({
            "file": f.name, "rows": int(len(part)),
            "stocks": int(part["Stkcd"].nunique()),
            "date_min": str(part["Trddt"].min()), "date_max": str(part["Trddt"].max()),
            "bytes": f.stat().st_size, "sha256": input_hashes[f.name],
        })
    flow = pd.concat(frames, ignore_index=True)
    assert not flow.duplicated(["Stkcd", "Trddt"]).any()
    flow_source_rows = int(len(flow))
    flow_source_stocks = int(flow["Stkcd"].nunique())
    flow_source_dates = int(flow["Trddt"].nunique())
    flow_start = str(flow["Trddt"].min())
    flow_end = str(flow["Trddt"].max())
    print(f"      全部A股买卖不平衡: {flow_source_rows:,} 行, {flow_source_stocks} 只, "
          f"{flow_source_dates} 个交易日, {flow_start} ~ {flow_end}")
    del frames

    print("[3/6] 读入 BaoStock 日线目录并对齐股票池 ...")
    bs = pd.read_csv(
        BS_GZ,
        usecols=["date", "stock_code", "stock_name", "amount", "volume", "turn",
                 "tradestatus", "pctChg", "main_net_inflow_yuan"],
        dtype={"stock_code": str},
    )
    assert bs["main_net_inflow_yuan"].isna().all(), "原表 main_net_inflow_yuan 应为全空"
    assert not bs.duplicated(["date", "stock_code"]).any()
    universe = sorted(bs["stock_code"].unique())
    assert len(universe) == 300
    assert bs["stock_code"].str.fullmatch(r"\d{6}").all()

    date_set = set(flow["Trddt"].unique())
    hs_dates = set(bs["date"].unique())
    late_bs_dates_missing = sorted(hs_dates - date_set)          # 数据源完全没有的交易日
    whole_market_missing = sorted(d for d in late_bs_dates_missing if d >= flow_start)
    print("      BaoStock 有而买卖不平衡源没有的日期(源开始之后):", whole_market_missing)

    # 只保留股票池代码 + 旧代码别名。
    targets = set(universe) | set(FLOW_CODE_ALIAS)
    sub = flow[flow["Stkcd"].isin(targets)].copy()
    # 记录代码映射，便于审计。
    alias_mask = sub["Stkcd"].isin(FLOW_CODE_ALIAS)
    alias_receipt = {
        src: {"to": dst, "rows": int((sub["Stkcd"] == src).sum()),
              "date_min": str(sub.loc[sub["Stkcd"] == src, "Trddt"].min()),
              "date_max": str(sub.loc[sub["Stkcd"] == src, "Trddt"].max())}
        for src, dst in FLOW_CODE_ALIAS.items()
    }
    sub["Stkcd"] = sub["Stkcd"].replace(FLOW_CODE_ALIAS)
    assert not sub.duplicated(["Stkcd", "Trddt"]).any(), "别名映射后出现重复键"
    assert sub["Stkcd"].nunique() == 300

    # 用整数千分之一元做减法，保证 3 位小数精确。
    b_milli = np.rint(sub["B_Amount"].to_numpy(dtype="float64") * 1000.0).astype("int64")
    s_milli = np.rint(sub["S_Amount"].to_numpy(dtype="float64") * 1000.0).astype("int64")
    # 金额最大到百亿级，float64 * 1000 的 ULP 约为 0.008，留 0.01 容差即可确认
    # 每个金额都精确到千分之一元（如仍有更大的舍入残差会在下面断言失败）。
    assert np.max(np.abs(sub["B_Amount"].to_numpy() * 1000.0 - b_milli)) < 0.01
    assert np.max(np.abs(sub["S_Amount"].to_numpy() * 1000.0 - s_milli)) < 0.01
    net_milli = b_milli - s_milli
    sub["main_net_inflow_yuan"] = net_milli.astype("float64") / 1000.0

    # 按日期、股票排序，方便按日截面使用；源文件是股票-日期顺序。
    sub = sub.sort_values(["Trddt", "Stkcd"], kind="mergesort").reset_index(drop=True)
    # 排序后 net_milli 必须跟着 sub 重排，后面的 flow_map 要用它（否则键和值错位）。
    net_milli = np.rint(sub["main_net_inflow_yuan"].to_numpy() * 1000.0).astype("int64")
    assert len(net_milli) == len(sub)
    sub_out = sub[["Stkcd", "Trddt", "B_Amount", "S_Amount", "main_net_inflow_yuan"]].copy()

    print("[4/6] 写筛选后的买卖不平衡表 ...")
    sub_out.to_csv(OUT_FILTERED, index=False, encoding="utf-8-sig", float_format="%.3f")
    print("      ->", OUT_FILTERED, f"({OUT_FILTERED.stat().st_size:,} bytes)")

    # ---------- 质量核对：B+S 与 BaoStock amount（只提示，不修改任何数值） ----------
    bs_qa = bs[["date", "stock_code", "stock_name", "amount", "volume", "turn",
                "tradestatus", "pctChg"]].copy()
    qa = sub_out.merge(bs_qa, left_on=["Stkcd", "Trddt"], right_on=["stock_code", "date"],
                       how="left", validate="one_to_one")
    assert len(qa) == len(sub_out) and qa["amount"].notna().all()
    qa["B_plus_S"] = qa["B_Amount"] + qa["S_Amount"]
    qa["B_plus_S_div_amount"] = qa["B_plus_S"] / qa["amount"]
    qa_ratio = qa["B_plus_S_div_amount"]
    zero_side = qa[(qa["B_Amount"] == 0) | (qa["S_Amount"] == 0)].copy()
    zero_side_cols = ["Trddt", "Stkcd", "stock_name", "amount", "volume", "turn", "tradestatus",
                      "pctChg", "B_Amount", "S_Amount", "main_net_inflow_yuan",
                      "B_plus_S_div_amount"]
    (zero_side[zero_side_cols]
     .rename(columns={"Trddt": "date", "Stkcd": "stock_code"})
     .sort_values(["date", "stock_code"])
     .to_csv(OUT_ZERO_SIDE, index=False, encoding="utf-8-sig"))

    # 校验每个筛选后的键在 BaoStock 网格中，且统计覆盖率。
    bs_keys = bs.set_index(["date", "stock_code"]).index
    flow_keys = pd.MultiIndex.from_arrays([sub["Trddt"], sub["Stkcd"]])
    assert flow_keys.isin(bs_keys).all(), "筛选后的买卖不平衡记录有不在 BaoStock 网格中的键"

    filled_mask = pd.MultiIndex.from_frame(bs[["date", "stock_code"]]).isin(flow_keys)
    n_filled = int(filled_mask.sum())
    n_blank = int(len(bs) - n_filled)
    assert n_filled == len(sub), (n_filled, len(sub))

    filled_keys_df = sub[["Trddt", "Stkcd"]].copy()
    filled_by_date = filled_keys_df.groupby("Trddt").size()

    cov = bs.groupby("date").size().rename("baostock_rows").to_frame()
    cov["filled_rows"] = filled_by_date.reindex(cov.index).fillna(0).astype(int)
    cov["missing_rows"] = cov["baostock_rows"] - cov["filled_rows"]
    cov["complete"] = (cov["missing_rows"] == 0).astype(int)
    cov.index.name = "date"
    cov.reset_index().to_csv(OUT_COVERAGE_BY_DATE, index=False, encoding="utf-8-sig")
    print(f"      对齐: BaoStock {len(bs):,} 行, 填入 {n_filled:,} 行, 空白 {n_blank:,} 行")

    # 缺口原因逐行表。
    merged = bs[["date", "stock_code", "stock_name", "tradestatus"]].copy()
    merged["filled"] = filled_mask
    miss = merged.loc[~merged["filled"]].copy()
    reason = np.where(
        miss["date"] < flow_start, "before_flow_start",
        np.where(miss["date"].isin(whole_market_missing), "flow_missing_whole_date",
                 np.where(miss["tradestatus"] == 0, "suspended", "flow_record_missing")),
    )
    miss["reason"] = reason
    miss.drop(columns="filled").to_csv(OUT_GAPS, index=False, encoding="utf-8-sig")
    blank_by_reason = miss["reason"].value_counts().to_dict()

    print("[5/6] 将对齐的日资金净流入填回 BaoStock 宽表 -> 新 CSV（流式，保留原 20 列文本） ...")
    # 用精确的 3 位小数字符串映射。
    flow_map = {
        (d, c): fmt_milli(int(m))
        for d, c, m in zip(sub["Trddt"].to_numpy(), sub["Stkcd"].to_numpy(), net_milli)
    }
    assert len(flow_map) == len(sub)

    n_rows_out = 0
    n_filled_out = 0
    n_blank_out = 0
    with gzip.open(BS_GZ, "rt", encoding="utf-8-sig", newline="") as fin, \
            open(OUT_FULL, "wt", encoding="utf-8-sig", newline="") as fout:
        header_line = fin.readline().rstrip("\r\n")
        header = header_line.split(",")
        assert header == EXPECTED_BS_COLS, header
        assert header[-1] == "main_net_inflow_yuan"
        fout.write(",".join(header) + "\n")
        for line in fin:
            raw = line.rstrip("\r\n")
            fields = raw.split(",")
            assert len(fields) == len(EXPECTED_BS_COLS), (n_rows_out, len(fields))
            assert fields[-1] == "", "原表 main_net_inflow_yuan 应全空"
            date, stock_code = fields[0], fields[1]
            val = flow_map.get((date, stock_code), "")
            if val == "":
                n_blank_out += 1
            else:
                n_filled_out += 1
            fout.write(raw[:-1] + "," + val + "\n")   # raw 的最后一项是空串
            n_rows_out += 1
    assert n_rows_out == len(bs) == 303806
    assert n_filled_out == n_filled and n_blank_out == n_blank
    print("      ->", OUT_FULL, f"({OUT_FULL.stat().st_size:,} bytes)")

    print("[6/6] 输出审计 JSON 并复核 ...")
    # 对输出再做一次独立回读断言。
    chk = pd.read_csv(OUT_FULL, usecols=["date", "stock_code", "main_net_inflow_yuan"],
                      dtype={"stock_code": str})
    assert len(chk) == len(bs)
    assert int(chk["main_net_inflow_yuan"].notna().sum()) == n_filled
    assert np.isfinite(chk["main_net_inflow_yuan"].dropna()).all()
    # 按 (date, stock_code) 对齐后再比较，不依赖两边行顺序。
    chk2 = chk.merge(
        sub[["Trddt", "Stkcd", "main_net_inflow_yuan"]],
        left_on=["date", "stock_code"], right_on=["Trddt", "Stkcd"],
        how="left", suffixes=("_written", "_expected"),
    )
    both = chk2["main_net_inflow_yuan_written"].notna()
    assert np.array_equal(both.to_numpy(), chk2["main_net_inflow_yuan_expected"].notna().to_numpy())
    # 金额越大，float64 的绝对误差越大；按千分之一元取整后逐项比较才精确。
    assert np.array_equal(
        np.rint(chk2.loc[both, "main_net_inflow_yuan_written"].to_numpy() * 1000).astype("int64"),
        np.rint(chk2.loc[both, "main_net_inflow_yuan_expected"].to_numpy() * 1000).astype("int64"),
    )
    # 原输入文件未被改动。
    assert all(sha256_file(p) == input_hashes[p.name] for p in flow_files)
    assert sha256_file(BS_GZ) == input_hashes[BS_GZ.name]

    nm = sub["main_net_inflow_yuan"].to_numpy()
    audit = {
        "generated_at": generated_at,
        "purpose": "以 BaoStock 300 只当前沪深300样本为股票池，把全部A股买卖不平衡数据筛选、对齐并计算日资金净流入",
        "unit": "元",
        "formula": "main_net_inflow_yuan = B_Amount - S_Amount = 主动性买入成交金额 - 主动性卖出成交金额",
        "inputs": {
            "flow_files": flow_file_receipts,
            "baostock_daily": {"file": BS_GZ.name, "rows": int(len(bs)),
                                "sha256": input_hashes[BS_GZ.name],
                                "bytes": BS_GZ.stat().st_size},
        },
        "flow_source": {"rows": flow_source_rows, "stocks": flow_source_stocks,
                        "dates": flow_source_dates, "date_min": flow_start, "date_max": flow_end},
        "universe": {
            "n": len(universe),
            "basis": "baostock_csi300_daily_with_shares_partial.csv.gz 的 stock_code 唯一值（当前沪深300三百只）",
            "code_alias": alias_receipt,
            "alias_reason": "中航电测300114于2025-02-17起变更为中航成飞302132；BaoStock以302132贯穿全期，故将300114的501条历史映射到302132",
        },
        "filtered_table": {
            "file": str(OUT_FILTERED.relative_to(BASE)),
            "rows": int(len(sub_out)), "stocks": int(sub_out["Stkcd"].nunique()),
            "dates": int(sub_out["Trddt"].nunique()),
            "date_min": str(sub_out["Trddt"].min()), "date_max": str(sub_out["Trddt"].max()),
            "duplicate_stock_date": int(sub_out.duplicated(["Stkcd", "Trddt"]).sum()),
            "rows_from_old_code_300114": int(alias_mask.sum()),
            "columns": list(sub_out.columns),
            "size_bytes": OUT_FILTERED.stat().st_size,
            "sha256": sha256_file(OUT_FILTERED),
        },
        "net_inflow_summary_yuan": {
            "min": float(nm.min()), "max": float(nm.max()), "mean": float(nm.mean()),
            "positive_rows": int((nm > 0).sum()), "negative_rows": int((nm < 0).sum()),
            "zero_rows": int((nm == 0).sum()),
            "sum": float(nm.sum()),
        },
        "net_inflow_quality_checks": {
            "note": "B_Amount+S_Amount 与 BaoStock amount 只作数量级核对，两者并非同一口径，未用 amount 改动任何数值",
            "b_plus_s_div_amount": {
                "p01": float(qa_ratio.quantile(0.01)), "median": float(qa_ratio.median()),
                "p99": float(qa_ratio.quantile(0.99)), "max": float(qa_ratio.max()),
                "overall_sum_ratio": float(qa["B_plus_S"].sum() / qa["amount"].sum()),
            },
            "zero_side_rows": int(len(zero_side)),
            "B_Amount_zero_rows": int((qa["B_Amount"] == 0).sum()),
            "S_Amount_zero_rows": int((qa["S_Amount"] == 0).sum()),
            "zero_side_file": str(OUT_ZERO_SIDE.relative_to(BASE)),
            "zero_side_warning": "B_Amount 或 S_Amount 为 0 而 BaoStock 成交额很大的行；按题面公式照算保留，建模前建议作为异常值处理",
        },
        "alignment_with_baostock_daily": {
            "baostock_rows": int(len(bs)), "filled_rows": n_filled, "blank_rows": n_blank,
            "fill_rate": round(n_filled / len(bs), 6),
            "blank_by_reason": {k: int(v) for k, v in blank_by_reason.items()},
            "baostock_dates": int(bs["date"].nunique()),
            "flow_covered_dates": int(sub["Trddt"].nunique()),
            "dates_fully_covered": int(cov["complete"].sum()),
            "dates_with_any_missing": int((cov["missing_rows"] > 0).sum()),
            "dates_fully_covered_after_flow_start": int(((cov["complete"] == 1) & (cov.index >= flow_start)).sum()),
            "dates_with_any_missing_after_flow_start": int(((cov["missing_rows"] > 0) & (cov.index >= flow_start)).sum()),
            "flow_missing_whole_market_dates": whole_market_missing,
            "blank_reason_definition": {
                "before_flow_start": "买卖不平衡数据始于2022-12-22；BaoStock从2022-10-10开始，早于该日的记录留空",
                "flow_missing_whole_date": "该交易日整个A股买卖不平衡源均无记录（全市场整日缺口），留空不补0",
                "suspended": "BaoStock tradestatus=0 的停牌日，源无买卖不平衡记录，留空",
                "flow_record_missing": "BaoStock 显示正常交易但源没有该股该日记录，留空不补0",
            },
            "missing_top_dates_after_flow_start": (
                cov.reset_index().loc[lambda x: x["date"] >= flow_start]
                .sort_values(["missing_rows", "date"], ascending=[False, True]).head(10).to_dict("records")
            ),
        },
        "outputs": {
            "filtered_table": {"file": str(OUT_FILTERED.relative_to(BASE)), "size_bytes": OUT_FILTERED.stat().st_size},
            "baostock_daily_filled": {"file": str(OUT_FULL.relative_to(BASE)), "rows": len(bs), "cols": len(EXPECTED_BS_COLS),
                                       "size_bytes": OUT_FULL.stat().st_size, "sha256": sha256_file(OUT_FULL)},
            "coverage_by_date": str(OUT_COVERAGE_BY_DATE.relative_to(BASE)),
            "coverage_gaps": str(OUT_GAPS.relative_to(BASE)),
            "zero_side_anomalies": str(OUT_ZERO_SIDE.relative_to(BASE)),
        },
        "checks": {
            "original_inputs_unchanged": True,
            "filled_equals_filtered_rows": True,
            "no_duplicate_stock_date": True,
        },
    }
    OUT_AUDIT.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")

    print("      审计 ->", OUT_AUDIT)
    print("完成：", json.dumps({
        "filtered_rows": len(sub_out), "filled": n_filled, "blank": n_blank,
        "blank_by_reason": {k: int(v) for k, v in blank_by_reason.items()},
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
