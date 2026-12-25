"""Shared loaders and derived audit metrics for the task-1 report deliverables.

The official statistics come from the R program run_task1.R.  This module only
formats those outputs and derives a small set of clearly labelled supplementary
statistics (the final-week path and its risk ratios).
"""
from __future__ import annotations

from pathlib import Path
import math

import numpy as np
import pandas as pd


TASK_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = TASK_DIR / "outputs"
FIGURE_DIR = TASK_DIR / "figures"


def load_output(name: str, **kwargs) -> pd.DataFrame:
    """Read one official R output, stripping the UTF-8 BOM when present."""
    return pd.read_csv(OUTPUT_DIR / name, encoding="utf-8-sig", **kwargs)


def compute_final_week() -> tuple[pd.DataFrame, dict[str, float | str]]:
    """Derive the final holding-week path from the R daily NAV output.

    The base is the 2026-12-01 close, immediately before the 2026-12-02 close
    purchase.  The eight daily changes therefore include both transaction-cost
    legs and end at the 2026-12-11 close.
    """
    nav = load_output("daily_nav.csv")
    nav["date"] = nav["date"].astype(str)
    path = nav.loc[
        (nav["date"] >= "2026-12-01") & (nav["date"] <= "2026-12-11"),
        ["date", "strategy_nav", "strategy_dd", "strategy_ret"],
    ].copy()
    path = path.reset_index(drop=True)
    if path.empty or path.loc[0, "date"] != "2026-12-01":
        raise ValueError("Final-week path must start at the 2026-12-01 close")
    path["running_peak"] = path["strategy_nav"].cummax()
    path["week_drawdown"] = path["strategy_nav"] / path["running_peak"] - 1.0
    path["nav_change"] = path["strategy_nav"].pct_change()

    # strategy_ret on the 2026-12-01 base row belongs to the previous holding
    # period.  The final-week sample is the eight NAV changes after that base.
    rets = path["nav_change"].iloc[1:].dropna()
    base_nav = float(path.loc[0, "strategy_nav"])
    end_nav = float(path.loc[len(path) - 1, "strategy_nav"])
    net_return = end_nav / base_nav - 1.0
    ann_vol = float(rets.std(ddof=1) * math.sqrt(252.0))
    ann_sharpe = float(rets.mean() / rets.std(ddof=1) * math.sqrt(252.0))

    trough_pos = int(path["week_drawdown"].idxmin())
    trough_date = str(path.loc[trough_pos, "date"])
    peak_pos = int(path.loc[:trough_pos, "strategy_nav"].idxmax())
    peak_date = str(path.loc[peak_pos, "date"])

    final_portfolio = load_output("final_portfolio_top20pct.csv")
    gross_return = float((final_portfolio["w"] * final_portfolio["gross_return"]).sum())

    metrics: dict[str, float | str | int] = {
        "base_date": "2026-12-01",
        "base_nav": base_nav,
        "end_date": str(path.loc[len(path) - 1, "date"]),
        "end_nav": end_nav,
        "gross_return": gross_return,
        "net_return": net_return,
        "cost_drag": net_return - gross_return,
        "annualized_vol": ann_vol,
        "annualized_sharpe": ann_sharpe,
        "n_return_days": int(len(rets)),
        "positive_days": int((rets > 0).sum()),
        "positive_day_share": float((rets > 0).mean()),
        "week_max_drawdown": float(path["week_drawdown"].min()),
        "week_peak_date": peak_date,
        "week_trough_date": trough_date,
        "final_nav": float(load_output("performance_summary.csv").loc[0, "final_nav"]),
        "final_nav_below_peak": float(path["strategy_dd"].iloc[-1]),
    }
    return path, metrics


def write_derived_week_outputs() -> None:
    """Persist the report-side derived week audit tables next to R outputs."""
    path, metrics = compute_final_week()
    cols = [
        "date",
        "strategy_nav",
        "strategy_ret",
        "strategy_dd",
        "running_peak",
        "week_drawdown",
        "nav_change",
    ]
    path.loc[:, cols].to_csv(
        OUTPUT_DIR / "final_week_path_derived.csv", index=False, encoding="utf-8-sig"
    )
    pd.DataFrame([{"metric": k, "value": v} for k, v in metrics.items()]).to_csv(
        OUTPUT_DIR / "final_week_metrics_derived.csv", index=False, encoding="utf-8-sig"
    )


if __name__ == "__main__":
    write_derived_week_outputs()
    _, m = compute_final_week()
    for k, v in m.items():
        print(f"{k}: {v}")
