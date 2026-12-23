# 用 R 读入 BaoStock 批量文件并复算日频因子，验证它能直接进入 R 分析。
# 运行：& 'C:\Program Files\R\R-4.6.1\bin\Rscript.exe' --vanilla 本文件

suppressPackageStartupMessages(library(data.table))

root <- "E:/R/Rcode/final_task/data_source_validation"
raw_path <- file.path(root, "raw", "baostock_csi300_daily.csv.gz")
# Windows 上 data.table::fread 直接读 .gz 需要额外的 R.utils；用 R 自带 gzfile 解压更省依赖。
con <- gzfile(raw_path, open = "rt", encoding = "UTF-8")
tbl_lines <- readLines(con, warn = FALSE)
close(con)
d <- fread(text = tbl_lines, encoding = "UTF-8")
rm(tbl_lines)
d[, date := as.Date(date)]

cat("R:", R.version.string, "| data.table:", as.character(packageVersion("data.table")), "\n")
cat("rows:", nrow(d), "| stocks:", uniqueN(d$code), "| dates:", uniqueN(d$date),
    "| range:", format(min(d$date)), "to", format(max(d$date)), "\n")
cat("duplicate(code,date):", anyDuplicated(d, by = c("code", "date")), "\n")
cat("adjustflag counts:", paste(names(table(d$adjustflag)), table(d$adjustflag), collapse = " / "), "\n")
cat("suspended tradestatus=0 rows:", sum(d$tradestatus == 0), "\n")

setorder(d, code, date)
# BaoStock 对 sz.302132 的早期记录返回了 adjustflag=3。不要直接用其 close 做跨期收益；
# close_tr 是按数据源 pctChg 连续化并对齐到最后实际收盘价的总收益复权价。
d[, `:=`(
  ret1  = ret1_from_pct,
  ma60  = frollmean(close_tr, 60, align = "right"),
  amp1  = (high - low) / preclose
), by = code]
d[, ret10 := close_tr / shift(close_tr, 10) - 1, by = code]

last_date <- max(d$date)
last <- d[date == last_date]
cat("last_date:", format(last_date), "| stocks_on_last_date:", nrow(last), "\n")
cat("missing_ma60:", sum(is.na(last$ma60)), "| missing_ret10:", sum(is.na(last$ret10)), "\n")
print(last[order(-close)][1:min(.N, 5), .(
  code, stock_name, close, turn, amp1, ret1, ret10, ma60
)])

out <- d[date == last_date, .(
  code, stock_code, stock_name, date, close, turn,
  amp1_pct = amp1 * 100, ret1_pct = ret1 * 100,
  ret10_pct = ret10 * 100, ma60, price_to_ma60 = close_tr / ma60 - 1
)]
fwrite(out, file.path(root, "raw", "R_last_day_factors_check.csv"), bom = TRUE)
