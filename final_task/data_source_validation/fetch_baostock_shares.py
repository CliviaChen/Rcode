"""Fetch BaoStock quarterly total-share and float-share reports for CSI 300.

This module only fills the valuation/shares gap in BaoStock.  BaoStock's
profitability endpoint exposes `totalShare` and `liqaShare` in *shares*.
It does not expose order-flow/main-fund net inflow (as distinct from the
accounting cash-flow statement), so that column is intentionally not
fabricated here.

The raw quarterly responses are cached under cache/ so an interrupted run
can resume without repeating completed (stock, quarter) requests.
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).resolve().parent
CACHE_DIR = BASE / "cache"
CACHE_PATH = CACHE_DIR / "baostock_profit_shares_quarterly_raw.csv"
sys.path.insert(0, str(ROOT / ".deps_data"))

import baostock as bs
import pandas as pd


CACHE_FIELDS = [
    "code",
    "request_year",
    "request_quarter",
    "found",
    "pubDate",
    "statDate",
    "totalShare",
    "liqaShare",
]


def login_or_raise() -> None:
    lg = bs.login()
    if lg.error_code != "0":
        raise RuntimeError(f"BaoStock login failed: {lg.error_code} {lg.error_msg}")


def quarter_end(year: int, quarter: int) -> str:
    month_day = {1: "03-31", 2: "06-30", 3: "09-30", 4: "12-31"}[quarter]
    return f"{year}-{month_day}"


def iter_quarters(first: tuple[int, int], last: tuple[int, int]):
    year, quarter = first
    while (year, quarter) <= last:
        yield year, quarter
        quarter += 1
        if quarter == 5:
            year, quarter = year + 1, 1


def query_profit(code: str, year: int, quarter: int) -> list[dict[str, str]]:
    rs = bs.query_profit_data(code=code, year=year, quarter=quarter)
    if rs.error_code != "0":
        raise RuntimeError(f"{code} {year}Q{quarter}: {rs.error_code} {rs.error_msg}")
    rows = []
    while rs.next():
        rows.append(dict(zip(rs.fields, rs.get_row_data())))
    return rows


def fetch(args: argparse.Namespace) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    daily = pd.read_csv(
        args.daily,
        compression="gzip",
        usecols=["date", "code"],
        dtype={"code": str},
        encoding="utf-8-sig",
    )
    codes = sorted(daily["code"].dropna().unique())
    min_date = daily["date"].min()
    max_date = daily["date"].max()
    first = (int(args.start_year), int(args.start_quarter))
    last = (int(args.end_year), int(args.end_quarter))
    periods = list(iter_quarters(first, last))
    print(
        f"stocks={len(codes)} daily_range={min_date}..{max_date} "
        f"quarters={len(periods)} ({first}..{last}) requests={len(codes)*len(periods)}",
        flush=True,
    )

    seen: set[tuple[str, str, str]] = set()
    if CACHE_PATH.exists():
        old = pd.read_csv(CACHE_PATH, dtype=str, keep_default_na=False)
        for r in old.itertuples(index=False):
            seen.add((str(r.code), str(r.request_year), str(r.request_quarter)))
        print(f"cache={CACHE_PATH} cached_stock_quarters={len(seen)}", flush=True)
    else:
        with CACHE_PATH.open("w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=CACHE_FIELDS).writeheader()

    t0 = time.time()
    queried_now = 0
    login_or_raise()
    try:
        with CACHE_PATH.open("a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CACHE_FIELDS)
            for i, code in enumerate(codes, start=1):
                for year, quarter in periods:
                    key = (code, str(year), str(quarter))
                    if key in seen:
                        continue
                    last_exc: Exception | None = None
                    for attempt in range(1, 6):
                        try:
                            rows = query_profit(code, year, quarter)
                            last_exc = None
                            break
                        except Exception as exc:  # network/socket errors: reconnect and retry
                            last_exc = exc
                            print(f"retry {code} {year}Q{quarter} attempt={attempt}: {exc}", flush=True)
                            time.sleep(min(2.0 * attempt, 8.0))
                            try:
                                bs.logout()
                            except Exception:
                                pass
                            login_or_raise()
                    if last_exc is not None:
                        raise RuntimeError(f"{code} {year}Q{quarter} failed after retries: {last_exc}")

                    if rows:
                        for row in rows:
                            writer.writerow(
                                {
                                    "code": code,
                                    "request_year": year,
                                    "request_quarter": quarter,
                                    "found": 1,
                                    "pubDate": row.get("pubDate", ""),
                                    "statDate": row.get("statDate", ""),
                                    "totalShare": row.get("totalShare", ""),
                                    "liqaShare": row.get("liqaShare", ""),
                                }
                            )
                    else:
                        writer.writerow(
                            {
                                "code": code,
                                "request_year": year,
                                "request_quarter": quarter,
                                "found": 0,
                                "pubDate": "",
                                "statDate": "",
                                "totalShare": "",
                                "liqaShare": "",
                            }
                        )
                    f.flush()
                    seen.add(key)
                    queried_now += 1
                elapsed = time.time() - t0
                if i % 5 == 0 or i == len(codes):
                    rate = queried_now / elapsed if elapsed else 0.0
                    remaining = len(codes) * len(periods) - len(seen)
                    eta = remaining / rate if rate else 0.0
                    print(
                        f"progress stocks={i}/{len(codes)} queried_now={queried_now} "
                        f"total_cached={len(seen)} elapsed={elapsed:.1f}s rate={rate:.2f}/s eta={eta:.0f}s",
                        flush=True,
                    )
    finally:
        try:
            bs.logout()
        except Exception:
            pass
    print(f"DONE cache={CACHE_PATH} rows_total_stock_quarters={len(seen)} elapsed={time.time()-t0:.1f}s", flush=True)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--daily", default=str(BASE / "raw" / "baostock_csi300_daily.csv.gz"))
    p.add_argument("--start-year", type=int, default=2022)
    p.add_argument("--start-quarter", type=int, default=2)
    p.add_argument("--end-year", type=int, default=2026)
    p.add_argument("--end-quarter", type=int, default=3)
    fetch(p.parse_args())


if __name__ == "__main__":
    main()
