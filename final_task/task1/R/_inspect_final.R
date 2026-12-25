suppressPackageStartupMessages(library(data.table))
O <- "E:/R/Rcode/final_task/task1/outputs"
nav <- fread(file.path(O, "daily_nav.csv"))
nav[, date := as.IDate(date)]
d <- nav[date >= as.IDate("2026-12-01"), .(date, strategy_nav)]
d[, ret := strategy_nav / shift(strategy_nav) - 1]
print(d)
rr <- as.numeric(d$ret[-1])
cat("n daily=", length(rr), "\n")
print(rr)
cat("week compounded=", prod(1 + rr) - 1, "\n")
cat("mean=", mean(rr), "sd=", sd(rr), "sharpe_ann=", mean(rr) / sd(rr) * sqrt(252), "\n")
wd <- d[, .(date, dd = strategy_nav / cummax(strategy_nav) - 1)]
print(wd)
cat("week standalone maxdd=", min(wd$dd), "\n")

fp <- fread(file.path(O, "final_portfolio_top20pct.csv"))
print(fp[, .(
  signal_rank, stock_id, display_name, score = round(score, 4),
  weight_pct = round(100 * w, 2), entry_price = round(entry_price, 3),
  exit_price = round(exit_price, 3), gross_pct = round(100 * gross_return, 2),
  contrib_pct = round(100 * contribution, 3), cap_yi = round(cap_yi, 1)
)], nrows = 80)
print(fread(file.path(O, "final_portfolio_profile.csv")))
print(fread(file.path(O, "final_period_contribution.csv"))[1:10])
cat("\nYear returns:\n")
print(fread(file.path(O, "calendar_year_returns_wide.csv")))
cat("\nAlpha beta:\n")
print(fread(file.path(O, "alpha_beta.csv")))
cat("\nTilts:\n")
print(fread(file.path(O, "factor_tilts.csv")))
cat("\nAudit:\n")
print(fread(file.path(O, "data_audit.csv")))

cat("\nTrade fees and periods:\n")
e <- fread(file.path(O, "trades_entry.csv"))
x <- fread(file.path(O, "trades_exit.csv"))
cat("entries rows", nrow(e), "exit rows", nrow(x), "\n")
cat("entry buy_notional", sum(e$buy_notional), "exit fees", sum(x$exit_fee), "\n")
cat("estimated buy fees (cash-before = notional/(1-C)):",
    sum(e$buy_notional / (1 - 0.001) - e$buy_notional), "\n")
bp <- fread(file.path(O, "backtest_periods.csv"))
cat("\nBest periods:\n")
print(bp[order(-net_return)][1:8, .(slot_id, signal_date, entry_date, exit_date_sched, n_lots = n_positions,
                                     net_return, net_proceeds, last_exit_date)])
cat("\nWorst periods:\n")
print(bp[order(net_return)][1:8, .(slot_id, signal_date, entry_date, exit_date_sched, n_lots = n_positions,
                                     net_return, net_proceeds, last_exit_date)])
cat("\nMissing inflow days:\n")
print(fread(file.path(O, "inflow_missing_days.csv")))
sc <- fread(file.path(O, "score_rank_ic_by_period.csv"))
cat("\nScore IC summary:\n")
print(sc[, .(mean = mean(score_ic), sd = sd(score_ic), positive = mean(score_ic > 0),
             t = mean(score_ic) / (sd(score_ic) / sqrt(.N)), n = .N)])
cat("\nScore IC by calendar year:\n")
sc[, yr := year(as.IDate(signal_date))]
print(sc[, .(mean = mean(score_ic), sd = sd(score_ic), positive = mean(score_ic > 0), n = .N), by = yr])
cat("\nIC summary:\n")
print(fread(file.path(O, "ic_summary.csv")))
