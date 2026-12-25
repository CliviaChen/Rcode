suppressPackageStartupMessages(library(data.table))
O <- "E:/R/Rcode/final_task/task1/outputs"
e <- fread(file.path(O, "trades_entry.csv"))
x <- fread(file.path(O, "trades_exit.csv"))
e[, entry_date := as.IDate(entry_date)]
x[, exit_date := as.IDate(exit_date)]
z <- merge(e[, .(lot_id, stock_code, entry_date, entry_price, w, shares)],
           x[, .(lot_id, stock_code, exit_date, gross_proceeds, net_proceeds)],
           by = c("lot_id", "stock_code"))
d <- as.IDate("2026-07-09")
h <- z[entry_date < d & exit_date >= d]
cat("day", as.character(d), "n=", nrow(h), "\n")
str(h)
h[, ret := gross_proceeds / (shares * entry_price) - 1]
setorder(h, -w)
print(h[, .(lot_id, stock_code, entry_date, exit_date, w = round(100 * w, 2),
            ret = round(100 * ret, 2), contrib = round(100 * w * ret, 2))][1:20])
cat("sumw=", sum(h$w), " weighted gross=", sum(h$w * h$ret), "\n")
raw <- fread("E:/R/Rcode/final_task/data_source_validation/use_raw_final/baostock_csi300_daily_with_shares_and_main_inflow.csv")
raw[, date := as.IDate(date)]
print(raw[date == as.IDate("2026-07-08") & stock_code %in% h$stock_code,
          .(stock_code, pctChg)][order(-abs(pctChg))][1:15])
nav <- fread(file.path(O, "daily_nav.csv"))
nav[, date := as.IDate(date)]
print(nav[date >= as.IDate("2026-06-26") & date <= as.IDate("2026-07-16"),
          .(date, strategy_nav, ret = strategy_nav / shift(strategy_nav) - 1)])
