"""实测/下载当前沪深300成分的 BaoStock 前复权日线。

运行环境：C:\\Program Files\\Python313\\python.exe -X utf8 本文件
项目内已把依赖安装到 .deps_data；脚本会把该目录加入 sys.path。
输出：
  raw/csi300_weights_csindex.csv
  raw/baostock_csi300_daily.csv.gz
  raw/baostock_fetch_status.json

说明：虽然请求的是 adjustflag="2"（前复权），实测 BaoStock 对 sz.302132
（中航成飞）在 2025-02-14 及之前的行返回 adjustflag=3（不复权），形成复权断点。
因此另用数据源自带 pctChg 构造连续的 close_tr（复权总收益价），用于 MA 与跨期收益。
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "raw"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / ".deps_data"))

import akshare as ak
import baostock as bs
import pandas as pd


DAILY_FIELDS = (
    "date,code,open,high,low,close,preclose,volume,amount,"
    "adjustflag,turn,tradestatus,pctChg,isST"
)


def to_bs_code(code: str) -> str:
    if code.startswith("6"):
        return "sh." + code
    if code.startswith(("4", "8", "92")):
        return "bj." + code
    return "sz." + code


def get_weights() -> pd.DataFrame:
    path = OUT / "csi300_weights_csindex.csv"
    if path.exists():
        return pd.read_csv(path, dtype={"成分券代码": str})
    weights = ak.index_stock_cons_weight_csindex(symbol="000300")
    weights["成分券代码"] = weights["成分券代码"].astype(str).str.zfill(6)
    weights.to_csv(path, index=False, encoding="utf-8-sig")
    return weights


def login_or_raise() -> None:
    lg = bs.login()
    if lg.error_code != "0":
        raise RuntimeError(f"BaoStock login failed: {lg.error_code} {lg.error_msg}")


def query_one(code: str, start: str, end: str) -> pd.DataFrame:
    rs = bs.query_history_k_data_plus(
        to_bs_code(code),
        DAILY_FIELDS,
        start_date=start,
        end_date=end,
        frequency="d",
        adjustflag="2",  # 2 = 前复权
    )
    rows = []
    while rs.error_code == "0" and rs.next():
        rows.append(rs.get_row_data())
    if rs.error_code != "0":
        raise RuntimeError(f"{code}: {rs.error_code} {rs.error_msg}")
    return pd.DataFrame(rows, columns=rs.fields)


def add_consistent_close(df: pd.DataFrame) -> pd.DataFrame:
    """按每只股票 pctChg 重建后向复位的连续价格，以最后一日实际收盘为基准。

    停牌行 pctChg 为空按 0 处理；ret1 仍保留为空以标识当日不可交易。
    close_tr 的日收益与数据源 pctChg 严格一致，避免 sz.302132 的复权断点。
    """
    pieces = []
    for code, g in df.groupby("code", sort=False):
        g = g.sort_values("date").copy()
        growth = 1.0 + g["pctChg"].fillna(0.0).to_numpy() / 100.0
        reverse_cum = pd.Series(growth[::-1]).cumprod().to_numpy()[::-1]
        future_product = pd.Series(reverse_cum).shift(-1).fillna(1.0).to_numpy()
        g["close_tr"] = float(g["close"].iloc[-1]) / future_product
        g["ret1_from_pct"] = g["pctChg"] / 100.0
        pieces.append(g)
    return pd.concat(pieces, ignore_index=True).sort_values(["date", "stock_code"]).reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="2022-10-01")
    parser.add_argument("--end", default=date.today().isoformat())
    parser.add_argument("--sleep", type=float, default=0.06)
    parser.add_argument("--limit", type=int, default=0, help="仅测试前N只；0=全部")
    args = parser.parse_args()

    weights = get_weights()
    codes = weights[["成分券代码", "成分券名称"]].drop_duplicates("成分券代码")
    if args.limit:
        codes = codes.head(args.limit)
    print(f"constituents={len(codes)} weight_date={weights['日期'].iloc[0]}", flush=True)

    login_or_raise()
    frames = []
    succeeded, failed = [], {}
    t0 = time.time()
    try:
        for i, row in enumerate(codes.itertuples(index=False), start=1):
            code = getattr(row, "成分券代码")
            name = getattr(row, "成分券名称")
            for attempt in range(1, 4):
                try:
                    one = query_one(code, args.start, args.end)
                    if one.empty:
                        raise RuntimeError("empty result")
                    one.insert(1, "stock_code", code)
                    one.insert(2, "stock_name", name)
                    frames.append(one)
                    succeeded.append(code)
                    if attempt > 1:
                        print(f"retry_ok {code} attempt={attempt}", flush=True)
                    break
                except Exception as exc:
                    if attempt == 3:
                        failed[code] = str(exc)
                        print(f"FAILED {code} {exc}", flush=True)
                    else:
                        time.sleep(1.0 * attempt)
                        try:
                            bs.logout()
                        except Exception:
                            pass
                        login_or_raise()
            if i % 25 == 0 or i == len(codes):
                print(f"progress {i}/{len(codes)} rows={sum(map(len, frames))} seconds={time.time()-t0:.1f}", flush=True)
                # 频繁而直观的进度输出便于诊断网络中断
            if args.sleep:
                time.sleep(args.sleep)
    finally:
        try:
            bs.logout()
        except Exception:
            pass

    if not frames:
        raise SystemExit("No data returned")
    data = pd.concat(frames, ignore_index=True)
    numeric = [
        "open", "high", "low", "close", "preclose", "volume", "amount",
        "turn", "pctChg", "isST",
    ]
    for col in numeric:
        data[col] = pd.to_numeric(data[col], errors="coerce")
    data["date"] = pd.to_datetime(data["date"])
    data = data.sort_values(["date", "stock_code"]).reset_index(drop=True)
    data = add_consistent_close(data)
    target = OUT / "baostock_csi300_daily.csv.gz"
    data.to_csv(target, index=False, compression="gzip", encoding="utf-8-sig")
    status = {
        "requested": len(codes),
        "succeeded": len(succeeded),
        "failed": failed,
        "rows": int(len(data)),
        "start": args.start,
        "end": args.end,
        "actual_min_date": data["date"].min().strftime("%Y-%m-%d"),
        "actual_max_date": data["date"].max().strftime("%Y-%m-%d"),
        "stocks": int(data["stock_code"].nunique()),
        "trading_dates": int(data["date"].nunique()),
        "seconds": round(time.time() - t0, 1),
        "file_size_bytes": target.stat().st_size,
        "fields": list(data.columns),
        "requested_adjustflag": "2=前复权",
        "adjustflag_observed_counts": {str(k): int(v) for k, v in data["adjustflag"].value_counts().items()},
        "quality_notes": {
            "close_tr": "按pctChg后向复位到最后实际收盘价的连续复权总收益价；用于MA和跨期收益",
            "ret1_from_pct": "pctChg/100，停牌日为空",
            "adjustflag_anomaly": "sz.302132 中航成飞：2025-02-14及之前返回3(不复权)，之后返回2；直接close比值会产生断点，故用close_tr",
            "suspended_rows": int((data["tradestatus"] == 0).sum()),
        },
    }
    (OUT / "baostock_fetch_status.json").write_text(
        json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(status, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
