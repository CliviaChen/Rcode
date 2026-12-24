# 用 R 复核由 merge_bs_imbalance_to_csi300.py 生成的两个 CSV。
# 运行：
#   & 'C:\Program Files\R\R-4.6.1\bin\Rscript.exe' --vanilla 本文件
# 只读输入输出，不修改任何文件。

suppressPackageStartupMessages(library(data.table))

args <- commandArgs(trailingOnly = FALSE)
file_arg <- grep("^--file=", args, value = TRUE)
root <- if (length(file_arg)) dirname(normalizePath(sub("^--file=", "", file_arg[1]))) else getwd()

fpath <- file.path(root, "个股买卖不平衡", "沪深300_个股买卖不平衡_含日资金净流入.csv")
wpath <- file.path(root, "raw", "baostock_csi300_daily_with_shares_and_main_inflow.csv")

cat("R:", R.version.string, "| data.table:", as.character(packageVersion("data.table")), "\n")
cat("root:", root, "\n")

fl <- fread(fpath, encoding = "UTF-8",
            colClasses = list(character = c("Stkcd", "Trddt")))
d <- fread(wpath, encoding = "UTF-8",
           select = c("date", "stock_code", "stock_name", "tradestatus", "amount",
                      "turn", "main_net_inflow_yuan"),
           colClasses = list(character = c("date", "stock_code")))

cat("筛选表:", nrow(fl), "行 |", uniqueN(fl$Stkcd), "只 |", uniqueN(fl$Trddt),
    "个交易日 |", min(fl$Trddt), "~", max(fl$Trddt), "\n")
cat("宽表:", nrow(d), "行 |", uniqueN(d$stock_code), "只 |", uniqueN(d$date), "个交易日\n")
print(head(fl, 3))
cat("000001 2022-12-22 手算核对:",
    fl[Stkcd == "000001" & Trddt == "2022-12-22", B_Amount - S_Amount], "vs",
    fl[Stkcd == "000001" & Trddt == "2022-12-22", main_net_inflow_yuan], "\n")

stopifnot(nrow(fl) == 287224L, uniqueN(fl$Stkcd) == 300L, uniqueN(fl$Trddt) == 966L)
stopifnot(!anyDuplicated(fl[, .(Stkcd, Trddt)]))
stopifnot(all(fl$Stkcd %chin% unique(d$stock_code)))
stopifnot(all(fl$Trddt %chin% unique(d$date)))
stopifnot(all.equal(fl$main_net_inflow_yuan, fl$B_Amount - fl$S_Amount, tolerance = 1e-10) == TRUE)

dc <- max(abs(fl$main_net_inflow_yuan - (fl$B_Amount - fl$S_Amount)))
cat("max |main_net_inflow_yuan - (B_Amount - S_Amount)| =", format(dc, scientific = TRUE), "\n")
stopifnot(dc < 0.001)

cat("宽表 main_net_inflow_yuan 非空:", sum(!is.na(d$main_net_inflow_yuan)),
    "| 空:", sum(is.na(d$main_net_inflow_yuan)), "\n")
stopifnot(nrow(d) == 303806L, uniqueN(d$stock_code) == 300L, uniqueN(d$date) == 1021L)
stopifnot(sum(!is.na(d$main_net_inflow_yuan)) == 287224L, sum(is.na(d$main_net_inflow_yuan)) == 16582L)

# 宽表净流入与筛选表逐键比对（按千分之一元取整后比较，避免大金额浮点误差）。
f2 <- fl[, .(date = Trddt, stock_code = Stkcd, net = main_net_inflow_yuan)]
d2 <- merge(d, f2, by = c("date", "stock_code"), all.x = TRUE, sort = FALSE)
stopifnot(nrow(d2) == nrow(d))
stopifnot(identical(is.na(d2$main_net_inflow_yuan), is.na(d2$net)))
ok <- !is.na(d2$net)
stopifnot(all(round(d2$main_net_inflow_yuan[ok] * 1000) == round(d2$net[ok] * 1000)))
cat("宽表与筛选表逐键一致:", sum(ok), "行\n")

# 查看对齐结果样例（302132 的改码衔接、最后一天）。
print(d[stock_code == "302132" & date %in% c("2025-02-14", "2025-02-17"),
         .(date, stock_code, stock_name, main_net_inflow_yuan)])
cat("最后交易日非空:", d[date == max(date) & !is.na(main_net_inflow_yuan), .N], "\n")
cat("全部检查通过。\n")
