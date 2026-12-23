"""Build and audit the partial BaoStock daily export with share data.

The original ``baostock_csi300_daily.csv.gz`` is read-only.  A new gzip CSV is
written by appending three fields to every original data row:

    total_share             BaoStock quarterly ``totalShare``
    float_share             BaoStock daily volume/turnover implied shares
    main_net_inflow_yuan    intentionally blank (not available from BaoStock)

The first 18 fields are copied as untouched CSV strings, so stock-code leading
zeros, dates, flags and numeric formatting in the source are preserved.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).resolve().parent
RAW = BASE / "raw"
SOURCE = RAW / "baostock_csi300_daily.csv.gz"
CACHE = BASE / "cache" / "baostock_profit_shares_quarterly_raw.csv"
OUT = RAW / "baostock_csi300_daily_with_shares_partial.csv.gz"
AUDIT = RAW / "baostock_profit_shares_quarterly.csv"
STATUS = RAW / "baostock_shares_export_status.json"
sys.path.insert(0, str(ROOT / ".deps_data"))

import numpy as np
import pandas as pd


ORIGINAL_COLUMNS = [
    "date", "stock_code", "stock_name", "code", "open", "high", "low",
    "close", "preclose", "volume", "amount", "adjustflag", "turn",
    "tradestatus", "pctChg", "isST", "close_tr", "ret1_from_pct",
]
APPENDED_COLUMNS = ["total_share", "float_share", "main_net_inflow_yuan"]
EXPECTED_STOCKS = 300
EXPECTED_QUARTERS = 18


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_source() -> pd.DataFrame:
    daily = pd.read_csv(
        SOURCE,
        compression="gzip",
        encoding="utf-8-sig",
        dtype=str,
        keep_default_na=False,
    )
    assert daily.columns.tolist() == ORIGINAL_COLUMNS
    if daily["code"].nunique() != EXPECTED_STOCKS:
        raise ValueError(f"unexpected stock count: {daily['code'].nunique()}")
    dates = pd.to_datetime(daily["date"])
    if not dates.is_monotonic_increasing:
        raise ValueError("source daily rows are not sorted by date")
    if daily.duplicated(["date", "code"]).any():
        raise ValueError("duplicate (date, code) in source daily")
    return daily


def compute_float_share(daily: pd.DataFrame) -> tuple[np.ndarray, dict]:
    """Infer float shares from daily volume (shares) and turnover (%).

    BaoStock defines turn = volume / float_shares * 100.  On a non-trading
    day volume and turn are blank/zero; forward-fill those same-stock rows from
    the preceding trading day.  Backward fill would only be needed for a stock
    suspended on the first day of the panel; record how often either is used.
    """
    volume = pd.to_numeric(daily["volume"], errors="coerce")
    turn = pd.to_numeric(daily["turn"], errors="coerce")
    valid = (volume > 0) & (turn > 0)
    raw = (volume * 100.0 / turn).where(valid).round()
    # Keep NaN for missing and do fill strictly inside each stock.
    inferred = raw.groupby(daily["code"], sort=False)
    ffilled = inferred.ffill()
    bfilled = ffilled.groupby(daily["code"], sort=False).bfill()
    still_missing = bfilled.isna()
    if still_missing.any():
        examples = daily.loc[still_missing, ["date", "code"]].head(10).to_dict("records")
        raise ValueError(f"float_share has {int(still_missing.sum())} missing: {examples}")
    before_ffill_missing = raw.isna()
    after_ffill_missing = ffilled.isna()
    filled_from_prior = (before_ffill_missing & ~after_ffill_missing).sum()
    filled_from_next = (after_ffill_missing & ~still_missing).sum()
    non_trading_blank = ((volume.isna() | (volume == 0)) & raw.isna()).sum()
    info = {
        "formula": "round(volume_shares * 100 / turn_percent)",
        "input_rows_with_positive_volume_and_turn": int(valid.sum()),
        "rows_without_positive_volume_or_turn": int((~valid).sum()),
        "rows_without_positive_volume_or_turn_that_are_suspended_volume_zero_or_blank": int(non_trading_blank),
        "suspended_or_missing_rows_forward_filled_from_prior_trading_day": int(filled_from_prior),
        "leading_missing_rows_backward_filled_from_next_trading_day": int(filled_from_next),
        "missing_after_within_stock_fill": int(still_missing.sum()),
    }
    return bfilled.astype("int64").to_numpy(), info


def load_quarterly_reports() -> tuple[pd.DataFrame, pd.DataFrame]:
    if not CACHE.exists():
        raise FileNotFoundError(CACHE)
    raw = pd.read_csv(CACHE, dtype=str, keep_default_na=False)
    # Expected stock-quarter keys for the requested 2022Q2..2026Q3 range.
    expected_keys = {(str(y), str(q)) for y in range(2022, 2027) for q in range(1, 5)
                     if (y, q) >= (2022, 2) and (y, q) <= (2026, 3)}
    # The file is expected to have one row for every stock-quarter request.
    # Check by pair counts only after confirming the codes.
    n_keys = raw.groupby(["code", "request_year", "request_quarter"]).ngroups
    if n_keys != EXPECTED_STOCKS * len(expected_keys):
        raise ValueError(f"quarter cache incomplete or duplicated: pairs={n_keys}, expected={EXPECTED_STOCKS * len(expected_keys)}")
    # The two identifier columns were stored as strings; numeric values below
    # are parsed separately, leaving the cached text untouched.
    found = raw["found"].eq("1")
    reports = raw.loc[found].copy()
    reports["totalShare_num"] = pd.to_numeric(reports["totalShare"], errors="coerce")
    reports["liqaShare_num"] = pd.to_numeric(reports["liqaShare"], errors="coerce")
    reports["stat_dt"] = pd.to_datetime(reports["statDate"], errors="coerce")
    reports["req_order"] = (
        pd.to_numeric(reports["request_year"]) * 10 + pd.to_numeric(reports["request_quarter"])
    )
    # If the API ever returned the same fiscal period twice, retain the latest
    # requested year/quarter, consistently.
    reports = reports.sort_values(["code", "stat_dt", "req_order"])
    reports = reports.drop_duplicates(["code", "stat_dt"], keep="last")
    reports = reports.loc[reports["stat_dt"].notna() & reports["totalShare_num"].gt(0)].copy()
    if not reports["stat_dt"].dt.is_month_end.all():
        bad = reports.loc[~reports["stat_dt"].dt.is_month_end, ["code", "statDate"]].head(10)
        raise ValueError(f"unexpected non-period-end statDate: {bad.to_dict('records')}")
    return raw, reports


def map_total_share(
    daily: pd.DataFrame, reports: pd.DataFrame, float_estimate: np.ndarray
) -> tuple[np.ndarray, dict]:
    """Map quarterly total shares to daily rows using a reported-share proxy.

    For stocks already listed before this panel starts, begin with the latest
    report period-end on or before each daily date.  For stocks whose panel
    history starts later (IPOs in this CSI 300 panel), discard pre-listing
    reports and backfill their earliest post-listing report only until that
    report period ends.  This avoids assigning pre-IPO share counts to newly
    listed stocks.

    A quarter-end totalShare can lag a mid-quarter share change.  The daily
    volume/turnover implied float is available every day, so when it matches
    the NEXT quarter's reported ``liqaShare`` more closely than the current
    report's, use the next report's totalShare from that day.  This improves
    timing for share issues/unlocks visible in float; a change in restricted
    shares that never affects float is only observed at quarter-end.  The
    result is therefore an approximate period-end attribution, not a strict
    publication-date point-in-time or every-corporate-action daily timeline.
    """
    daily_dates = pd.to_datetime(daily["date"])
    turn_all = pd.to_numeric(daily["turn"], errors="coerce").to_numpy(dtype="float64")
    global_first = daily_dates.min()
    out = np.empty(len(daily), dtype=np.int64)
    modes: dict[str, int] = {}
    late_stocks: list[dict] = []
    missing_mapping: list[str] = []
    overridden_rows = 0
    proxy_overridden_rows = 0
    overridden_stocks: set[str] = set()
    override_examples: list[dict] = []
    floor_fallback_rows = 0
    floor_fallback_stocks: set[str] = set()
    floor_examples: list[dict] = []
    clipped_before_first_report_rows = 0
    for code, pos in daily.groupby("code", sort=False).indices.items():
        idx = np.asarray(pos, dtype=np.int64)
        dates = daily_dates.iloc[idx].to_numpy(dtype="datetime64[ns]")
        if not np.all(dates[1:] >= dates[:-1]):
            order = np.argsort(dates)
            idx, dates = idx[order], dates[order]
        rep = reports.loc[reports["code"].eq(code)].sort_values("stat_dt")
        if rep.empty:
            missing_mapping.append(code)
            continue
        first_obs = dates[0]
        eligible = rep
        mode = "latest_period_end_le_daily_date"
        if first_obs > np.datetime64(global_first):
            post_listing = rep.loc[rep["stat_dt"].ge(pd.Timestamp(first_obs))]
            if not post_listing.empty:
                eligible = post_listing
                mode = "post_listing_earliest_backfilled_to_first_obs"
            else:
                mode = "no_post_listing_report_prelisting_fallback"
        stat = eligible["stat_dt"].to_numpy(dtype="datetime64[ns]")
        vals = np.rint(eligible["totalShare_num"].to_numpy(dtype="float64")).astype(np.int64)
        liqa = eligible["liqaShare_num"].to_numpy(dtype="float64")
        liqa = np.where(np.isfinite(liqa) & (liqa > 0), np.rint(liqa), np.nan)
        implied = float_estimate[idx].astype("float64")
        turn_local = turn_all[idx]
        # turn is reported to four decimal percentage points.  For a low-turn
        # blue chip, half a unit in the last printed turn digit can inflate the
        # inferred share count by >0.1%.  Scale the materiality threshold with
        # that known rounding uncertainty instead of treating it as stale data.
        rounding_allowance = np.where(
            np.isfinite(turn_local) & (turn_local > 0),
            np.minimum(0.05, 0.00006 / turn_local + 0.00001),
            0.005,
        )
        where_raw = np.searchsorted(stat, dates, side="right") - 1
        clipped_before_first_report_rows += int((where_raw < 0).sum())
        base = np.clip(where_raw, 0, len(vals) - 1)
        chosen = base.copy()
        # Detect an intraquarter share change visible in daily float: choose
        # the adjacent report whose period-end float count is closer.
        for j in range(len(vals) - 1):
            mask = (where_raw == j) & np.isfinite(liqa[j]) & np.isfinite(liqa[j + 1])
            if not mask.any():
                continue
            current_liqa = liqa[j]
            next_liqa = liqa[j + 1]
            # Ignore immaterial report-to-report changes and cases where the
            # reported total is unchanged: rounding noise alone must not
            # trigger a switch between two nearly identical denominators.
            if vals[j + 1] == vals[j]:
                continue
            if abs(next_liqa - current_liqa) / max(current_liqa, next_liqa) < 0.0005:
                continue
            rel_current = np.abs(implied[mask] - current_liqa) / current_liqa
            rel_next = np.abs(implied[mask] - next_liqa) / next_liqa
            local_positions = np.flatnonzero(mask)
            # The next report is used only when it is a clear better match for
            # the daily float proxy (much closer than the current report and
            # within that row's rounding allowance).
            switch = (rel_next < rel_current * 0.5) & (rel_next <= np.maximum(0.005, rounding_allowance[mask]))
            chosen[local_positions[switch]] = j + 1
        proxy_changed = chosen > base
        proxy_overridden_rows += int(proxy_changed.sum())
        mapped = vals[chosen].copy()
        # A reported total materially below independently inferred float is
        # stale for that date.  A later quarter-end total can be far above the
        # shares existing that day (e.g. gradual convertible-bond conversion),
        # so do NOT pull an arbitrary future report into the past.  Instead,
        # use ceil(inferred float) as a transparent lower-bound estimate of
        # total shares.  This guarantees total >= float while flagging that
        # those dates are estimates rather than reported snapshots.
        bad = implied > mapped * (1.0 + rounding_allowance)
        bad_positions = np.flatnonzero(bad)
        if bad_positions.size:
            floor_fallback_rows += int(bad_positions.size)
            floor_fallback_stocks.add(code)
            for p_local in bad_positions[:2]:
                if len(floor_examples) < 40:
                    floor_examples.append(
                        {
                            "code": code,
                            "date": str(pd.Timestamp(dates[p_local]).date()),
                            "turn": float(turn_local[p_local]),
                            "reported_total_share_before_floor": int(mapped[p_local]),
                            "implied_float_share": int(round(implied[p_local])),
                            "total_share_lower_bound_used": int(np.ceil(implied[p_local])),
                            "turnover_rounding_allowance": float(rounding_allowance[p_local]),
                        }
                    )
            mapped[bad] = np.ceil(implied[bad]).astype(np.int64)
        changed = chosen > base
        if changed.any():
            overridden_rows += int(changed.sum())
            overridden_stocks.add(code)
            for p_local in np.flatnonzero(changed)[:2]:
                if len(override_examples) < 12:
                    override_examples.append(
                        {
                            "code": code,
                            "date": str(pd.Timestamp(dates[p_local]).date()),
                            "baseline_report_period_end": str(pd.Timestamp(stat[base[p_local]]).date()),
                            "selected_report_period_end": str(pd.Timestamp(stat[chosen[p_local]]).date()),
                            "rule": "daily float closer to next report liqaShare",
                            "implied_float_share": int(round(implied[p_local])),
                            "selected_reported_total_share": int(vals[chosen[p_local]]),
                        }
                    )
        out[idx] = mapped
        modes[mode] = modes.get(mode, 0) + 1
        if first_obs > np.datetime64(global_first):
            late_stocks.append(
                {
                    "code": code,
                    "first_observed_trading_date": str(pd.Timestamp(first_obs).date()),
                    "mode": mode,
                    "first_eligible_report_period_end": str(pd.Timestamp(stat[0]).date()),
                    "first_eligible_reported_total_share": int(vals[0]),
                }
            )
    if missing_mapping:
        raise ValueError(f"stocks without a usable quarterly totalShare: {missing_mapping}")
    info = {
        "stocks_by_mapping_mode": modes,
        "late_first_observed_stocks": late_stocks,
        "rows_using_a_later_report_total_early_via_daily_float_proxy": overridden_rows,
        "stocks_using_a_later_report_total_early_via_daily_float_proxy": len(overridden_stocks),
        "rows_selected_via_closer_liqaShare_of_next_report": proxy_overridden_rows,
        "override_examples": override_examples,
        "rows_clipped_to_earliest_report_before_its_period_end": clipped_before_first_report_rows,
        "rows_total_share_replaced_by_inferred_float_lower_bound": floor_fallback_rows,
        "stocks_total_share_replaced_by_inferred_float_lower_bound": sorted(floor_fallback_stocks),
        "reported_total_replaced_examples": floor_examples,
        "lower_bound_rule": (
            "When latest/proxy-selected reported totalShare is below inferred float by more than "
            "max(0.00001, 0.00006/turn) (capped at 0.05; 0.005 if turn missing), total_share is "
            "set to ceil(inferred float_share). These rows are estimates, not quarterly reported values."
        ),
    }
    return out, info


def float_quarter_validation(
    daily: pd.DataFrame, raw_float: pd.DataFrame, reports: pd.DataFrame
) -> dict:
    """Compare same-quarter derived float shares with reported liqaShare."""
    dated = daily[["date", "code"]].copy()
    dated["date_dt"] = pd.to_datetime(dated["date"])
    dated["implied_float"] = raw_float.to_numpy()
    dated = dated.loc[dated["implied_float"].notna()].sort_values(["code", "date_dt"])
    diffs: list[float] = []
    seen: list[dict] = []
    for row in reports.itertuples(index=False):
        if pd.isna(row.liqaShare_num) or row.liqaShare_num <= 0:
            continue
        one = dated.loc[dated["code"].eq(row.code)]
        before = one.loc[one["date_dt"].le(row.stat_dt)]
        if before.empty:
            continue
        # The last traded row on or before quarter-end.  Only compare if that
        # trading day is reasonably close to the report period-end.
        last = before.iloc[-1]
        gap_days = int((row.stat_dt - last["date_dt"]).days)
        if gap_days > 10:
            continue
        ref = float(row.liqaShare_num)
        got = float(last["implied_float"])
        rel = abs(got - ref) / ref
        diffs.append(rel)
        if len(seen) < 12:
            seen.append(
                {
                    "code": row.code,
                    "statDate": str(row.stat_dt.date()),
                    "nearest_trading_day": str(last["date_dt"].date()),
                    "reported_liqaShare": int(round(ref)),
                    "implied_float_share": int(round(got)),
                    "abs_relative_difference": round(rel, 12),
                }
            )
    a = np.asarray(diffs, dtype=float)
    if a.size == 0:
        raise ValueError("no comparable float-share quarter records")
    return {
        "comparable_quarter_observations": int(a.size),
        "median_abs_relative_difference": float(np.median(a)),
        "p95_abs_relative_difference": float(np.quantile(a, 0.95)),
        "max_abs_relative_difference": float(a.max()),
        "within_0.1_percent": int((a <= 0.001).sum()),
        "within_0.5_percent": int((a <= 0.005).sum()),
        "within_1_percent": int((a <= 0.01).sum()),
        "sample_comparisons": seen,
    }


def append_without_rewriting_source(
    total_share: np.ndarray, float_share: np.ndarray
) -> dict:
    assert len(total_share) == len(float_share)
    n = len(total_share)
    tmp = OUT.with_name(OUT.name + ".tmp")
    if tmp.exists():
        tmp.unlink()
    row_count = 0
    with gzip.open(SOURCE, "rt", encoding="utf-8-sig", newline="") as fin, gzip.open(
        tmp, "wt", encoding="utf-8-sig", newline=""
    ) as fout:
        reader = csv.reader(fin)
        writer = csv.writer(fout, lineterminator="\n")
        header = next(reader)
        if header != ORIGINAL_COLUMNS:
            raise ValueError(f"unexpected source header: {header}")
        writer.writerow(header + APPENDED_COLUMNS)
        for row in reader:
            if len(row) != len(ORIGINAL_COLUMNS):
                raise ValueError(f"source row {row_count} has {len(row)} fields")
            if row_count >= n:
                raise ValueError("source has more rows than parsed daily table")
            writer.writerow(row + [str(int(total_share[row_count])), str(int(float_share[row_count])), ""])
            row_count += 1
    if row_count != n:
        raise ValueError(f"row count mismatch: source={row_count}, parsed={n}")
    tmp.replace(OUT)
    return {"rows_written": row_count}


def verify_output(total_share: np.ndarray, float_share: np.ndarray) -> dict:
    """Stream-compare every original CSV token and check appended fields."""
    rows = 0
    appended_share_pattern_ok = True
    with gzip.open(SOURCE, "rt", encoding="utf-8-sig", newline="") as fsrc, gzip.open(
        OUT, "rt", encoding="utf-8-sig", newline=""
    ) as fout:
        rs, ro = csv.reader(fsrc), csv.reader(fout)
        hs = next(rs)
        ho = next(ro)
        if ho != hs + APPENDED_COLUMNS:
            raise ValueError("output header mismatch")
        for srow in rs:
            orow = next(ro)
            if len(orow) != len(ORIGINAL_COLUMNS) + len(APPENDED_COLUMNS):
                raise ValueError(f"output row {rows} wrong field count")
            if orow[: len(ORIGINAL_COLUMNS)] != srow:
                raise ValueError(f"output row {rows} changed original fields")
            if orow[-1] != "":
                raise ValueError(f"output row {rows} main_net_inflow_yuan is not blank")
            if not orow[-3].isdigit() or not orow[-2].isdigit() or int(orow[-2]) <= 0:
                appended_share_pattern_ok = False
                raise ValueError(f"output row {rows} bad share values: {orow[-3:]}")
            rows += 1
        try:
            extra = next(ro)
            raise ValueError(f"output has extra row: {extra[:3]}")
        except StopIteration:
            pass
    if rows != len(total_share) or rows != len(float_share):
        raise ValueError("verified row count mismatch")
    if not appended_share_pattern_ok:
        raise ValueError("appended share pattern check failed")
    return {
        "verified_original_18_fields_identical_for_all_rows": True,
        "verified_row_count": rows,
        "verified_blank_main_net_inflow_rows": rows,
        "verified_positive_integer_share_values": rows,
    }


def main() -> None:
    source_sha_before = sha256_file(SOURCE)
    daily = read_source()
    float_values, float_info = compute_float_share(daily)
    raw_cache, reports = load_quarterly_reports()
    total_values, total_info = map_total_share(daily, reports, float_values)
    # Basic cross-field sanity and coverage.
    both_positive = (total_values > 0) & (float_values > 0)
    # Inferred float is rounded from two rounded daily inputs.  It may exceed a
    # reported total by a tiny rounding amount when total == float; a material
    # gap is not accepted.  The mapper already replaces stale totals that are
    # below inferred float by more than the turnover-rounding allowance.
    raw_turn = pd.to_numeric(daily["turn"], errors="coerce")
    tolerance = np.where(
        np.isfinite(raw_turn) & (raw_turn > 0),
        np.minimum(0.05, 0.00006 / raw_turn + 0.00001),
        0.005,
    )
    relative_excess = np.where(
        both_positive, (float_values.astype(float) - total_values.astype(float)) / total_values, 0.0
    )
    share_order_violations = int((relative_excess > tolerance).sum())
    if share_order_violations:
        ex = daily.loc[relative_excess > tolerance, ["date", "code"]].head(10).to_dict("records")
        raise ValueError(
            f"float_share > total_share beyond the turnover-rounding allowance in "
            f"{share_order_violations} rows: {ex}"
        )
    raw_volume = pd.to_numeric(daily["volume"], errors="coerce")
    raw_float = (raw_volume * 100.0 / raw_turn).where((raw_volume > 0) & (raw_turn > 0)).round()
    float_validation = float_quarter_validation(daily, raw_float, reports)
    # Preserve the untouched raw quarterly cache as an audit CSV.
    raw_cache.to_csv(AUDIT, index=False, encoding="utf-8-sig")
    write_info = append_without_rewriting_source(total_values, float_values)
    verify_info = verify_output(total_values, float_values)
    if sha256_file(SOURCE) != source_sha_before:
        raise RuntimeError("source daily gzip changed during build")
    status = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "export_kind": "partial — BaoStock shares added; order-flow funds still unavailable",
        "source_daily_file": str(SOURCE),
        "source_daily_sha256": source_sha_before,
        "source_daily_unchanged": True,
        "quarterly_raw_cache_file": str(CACHE),
        "quarterly_raw_cache_sha256": sha256_file(CACHE),
        "quarterly_audit_file": str(AUDIT),
        "quarterly_audit_sha256": sha256_file(AUDIT),
        "output_file": str(OUT),
        "output_sha256": sha256_file(OUT),
        "output_size_bytes": OUT.stat().st_size,
        "rows": len(daily),
        "stocks": int(daily["code"].nunique()),
        "trading_dates": int(daily["date"].nunique()),
        "date_min": str(daily["date"].min()),
        "date_max": str(daily["date"].max()),
        "original_column_count": len(ORIGINAL_COLUMNS),
        "appended_columns": APPENDED_COLUMNS,
        "original_column_names": ORIGINAL_COLUMNS,
        "verification": verify_info | write_info,
        "total_share": {
            "available": True,
            "units": "shares (股)",
            "source": "BaoStock query_profit_data → totalShare",
            "coverage_rows": int((total_values > 0).sum()),
            "coverage_stocks": int(daily.loc[total_values > 0, "code"].nunique()),
            "mapping": (
                "Quarterly report-period-end totalShare mapped to daily dates. Where daily volume/turnover "
                "implied float is closer to the next quarter's reported liqaShare, the next report's "
                "totalShare is used early from the date detected by that daily float proxy. For stocks first "
                "observed after the panel start, pre-listing reports are excluded and the earliest "
                "post-listing report is backfilled to listing through that report period-end."
            ),
            "caveat": (
                "Approximate total-share series: quarterly reported snapshot plus an inferred effective-date "
                "proxy from daily float. A restricted-share change that never affects float is only observed "
                "at quarter-end; this is not strict publication-date point-in-time and not an exact daily "
                "corporate-action timeline. Where a reported snapshot lags inferred float beyond the "
                "rounding allowance, total_share is instead set to ceil(inferred float_share) as a "
                "flagged lower-bound estimate (see rows_total_share_replaced_by_inferred_float_lower_bound). "
                "Values in 股 are nominal total shares, not market cap; do not "
                "multiply the adjusted close by shares to obtain actual historical market capitalization."
            ),
            **total_info,
        },
        "float_share": {
            "available": True,
            "units": "shares (股)",
            "source": "BaoStock standard daily volume and turn; inferred daily",
            "coverage_rows": int((float_values > 0).sum()),
            "coverage_stocks": int(daily.loc[float_values > 0, "code"].nunique()),
            "validation_against_quarterly_liqaShare": float_validation,
            **float_info,
            "caveat": (
                "Derived from rounded volume/turnover, so rounding to whole shares can produce tiny differences "
                "versus the reported quarter-end liqaShare. Suspended days inherit the preceding trading day's "
                "same-stock estimate; see fill counts. This is an estimate of daily float shares."
            ),
        },
        "share_order_check": {
            "tolerance_for_rounding_excess": "max(0.00001, 0.00006 / turn_percent), capped at 0.05; 0.005 if turn missing",
            "rows_where_float_share_exceeds_total_share_above_tolerance": share_order_violations,
            "rows_where_rounded_float_estimate_exceeds_total_share_at_any_amount": int((relative_excess > 0).sum()),
            "max_relative_float_estimate_excess_over_total_share": float(max(0.0, relative_excess.max())),
            "inferred_float_not_materially_above_total_share_all_rows": share_order_violations == 0,
        },
        "main_net_inflow_yuan": {
            "available": False,
            "coverage_rows": 0,
            "column_values": "all blank (empty CSV field, not zero)",
            "units": "yuan (元) if a real source is later merged",
            "reason": (
                "BaoStock 0.9.4 does not provide per-stock main-force order-flow net inflow. Its daily-history "
                "endpoint rejects moneyFlow/netMFAmount, and query_cash_flow_data is an accounting cash-flow "
                "statement, not a main-funds order-flow measure. No values were fabricated and this is not complete "
                "satisfaction of the net-inflow request."
            ),
        },
    }
    STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(status, ensure_ascii=False, indent=2))
    print(f"WROTE {OUT}")
    print(f"WROTE {STATUS}")
    print(f"WROTE {AUDIT}")


if __name__ == "__main__":
    main()
