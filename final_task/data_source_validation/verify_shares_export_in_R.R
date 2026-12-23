# 用 R 实际读入“追加历史股本”的部分导出，检查能在 R 中直接使用。
# 运行：
#   & 'C:\Program Files\R\R-4.6.1\bin\Rscript.exe' --vanilla 本文件

suppressPackageStartupMessages(library(data.table))

root <- "E:/R/Rcode/final_task/data_source_validation"
path <- file.path(root, "raw", "baostock_csi300_daily_with_shares_partial.csv.gz")
con <- gzfile(path, open = "rt", encoding = "UTF-8")
lines <- readLines(con, warn = FALSE)
close(con)
d <- fread(text = lines, encoding = "UTF-8")
rm(lines)
d[, date := as.Date(date)]

stopifnot(
  nrow(d) == 303806L,
  ncol(d) == 21L,
  uniqueN(d$code) == 300L,
  uniqueN(d$date) == 1021L,
  !anyDuplicated(d, by = c("code", "date")),
  all(as.numeric(d$total_share) > 0),
  all(as.numeric(d$float_share) > 0),
  all(is.na(d$main_net_inflow_yuan))
)

cat("R:", R.version.string, "| data.table:", as.character(packageVersion("data.table")), "\n")
cat("rows:", nrow(d), "| cols:", ncol(d), "| stocks:", uniqueN(d$code),
    "| dates:", uniqueN(d$date), "| range:", format(min(d$date)), "to", format(max(d$date)), "\n")
cat("total_share: non-missing", sum(!is.na(d$total_share)),
    "| float_share: non-missing", sum(!is.na(d$float_share)),
    "| main_net_inflow blank sentinel:", sum(is.na(d$main_net_inflow_yuan)), "\n")

last <- d[date == max(date)][order(-amount)]
print(last[1:5, .(code, stock_name, date, close, turn, total_share, float_share, main_net_inflow_yuan)])
cat("R import and assertions: OK\n")
