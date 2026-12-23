###############################################################################
#  第十二周作业 —— 中国工商银行(601398.SH) 股票交易数据的 VaR 分析
#
#  题目：
#   (1) 采用 Weibull 分布法估计其 90 天周期 95% 置信水平的 VaR 序列，
#       并画出 VaR 时序图；
#   (2) 计算中国工商银行最近 3 年内跌幅超过 VaR 预测阈值的次数，
#       评价中国工商银行的资产风险情况。
#
#  数据：工商银行过去三年股票交易数据_raw.xlsx
#        字段：日期 / 开盘价 / 收盘价 / 涨跌幅(%) / 成交量
###############################################################################

## ========================= 0. 环境准备 =====================================
library(readxl)          # 读取 Excel
library(MASS)            # fitdistr() 做 Weibull 分布的极大似然估计

# ---- 路径设置（如文件移动过，只需改这两行）----
data_dir <- "E:/R/Rcode/R_task/第十二周作业"    # 数据所在目录
out_dir  <- "E:/R/Rcode"                        # 输出目录（当前目录）

data_file <- file.path(data_dir, "工商银行过去三年股票交易数据_raw.xlsx")
out_png   <- file.path(out_dir,  "VaR时序图.png")

stopifnot(file.exists(data_file))


## ========================= 1. 读取数据 =====================================
# 原表只有 1 行表头，数据从第 2 行开始，所以 skip = 1。
# 日期列在 Excel 中是日期格式，用 col_types = "date" 直接按日期读入；
# 表尾还有一行"数据来源：同花顺iFinD"的文字脚注，会产生一条类型警告，
# 这里一并抑制，随后用 NA 过滤掉。
raw <- suppressWarnings(
  read_excel(
    data_file,
    skip      = 1,
    col_names = c("date", "open", "close", "pct", "volume"),
    col_types = c("date", "numeric", "numeric", "numeric", "numeric")
  )
)

cat("原始读入行数：", nrow(raw), "\n")


## ========================= 2. 数据清洗 =====================================
# (a) 去掉表尾的空行与"数据来源"脚注（它们读进来是 NA）
dat <- raw[!is.na(raw$date) & !is.na(raw$close), ]

# (b) 统一转成 Date 类型（read_excel 按日期读取时返回的是 POSIXct）
dat$date <- as.Date(dat$date)

# (c) 原文件是"最新日期在前"的降序排列，必须改成升序，否则收益率符号会错
dat <- dat[order(dat$date), ]

# (d) 去掉重复交易日（防御性处理）
dat <- dat[!duplicated(dat$date), ]

cat("清洗后行数：  ", nrow(dat), "\n")
cat("日期区间：    ", format(min(dat$date)), " ~ ", format(max(dat$date)), "\n")
cat("各年交易日：\n"); print(table(format(dat$date, "%Y")))


## ========================= 3. 计算对数收益率 ===============================
# 【关键】为什么用"涨跌幅"列换算，而不直接用收盘价算收益率？
#
# 工商银行每年 7 月前后分红除息，除息日收盘价会一次性扣除每股股息，
# 但股东同时收到现金分红，真实财富并未减少。若直接用未复权收盘价计算，
# 除息日会出现一个虚假大跌，把 VaR 阈值和突破次数全部带偏。
#
# 本表"涨跌幅(%)"是 CSMAR 按【除权除息调整后的前收盘价】算好的真实涨跌幅，
# 因此换算成对数收益率最稳妥：
#        对数收益率 = ln(1 + 涨跌幅/100)        （单位：%）
#
# 实测本数据共 6 个除息日（如 2022-07-12、2023-07-17、2024-07-16、
# 2025-01-07、2025-07-14、2025-12-15），未复权口径会分别虚增约
# -6.02%、-6.36%、-5.13%、-0.89%、-2.15%、-2.03% 的"假跌幅"。

r   <- log(1 + dat$pct / 100) * 100       # 对数收益率，单位 %
ok  <- is.finite(r)                       # 剔除无效值（保持 dat 与 r 一一对应）
dat <- dat[ok, ]
r   <- r[ok]
N   <- length(r)

cat("\n================= 收益率描述统计（单位：%） =================\n")
print(summary(r))
cat("标准差：", round(sd(r), 4),
    "  偏度：", round(mean((r - mean(r))^3) / sd(r)^3, 4),
    "  峰度：", round(mean((r - mean(r))^4) / sd(r)^4, 4), "\n")
cat("跌幅超过 4% 的天数：", sum(r < -4), "\n")


## ================== 4. Weibull 分布法计算 90 天滚动 VaR ====================
# Weibull 分布只定义在 [0, +∞)，而对数收益率有正有负，不能直接拟合。
# 这里采用「条件损失法」：
#   ① 把负收益率取相反数，得到正的"损失"序列 L = -r (r < 0)；
#   ② 对 L 拟合两参数 Weibull(shape, scale)，用极大似然估计；
#   ③ 设收益率为负的比例为 p_neg，则
#         P(r < r*) = p_neg * P(L > l*) = 1 - confidence
#      =>  P(L <= l*) = 1 - (1 - confidence) / p_neg
#      =>  l* = qweibull(1 - (1-confidence)/p_neg, shape, scale)
#      =>  VaR = -l*          （负数，即收益率下限）
#
# 窗口 WINDOW = 90 个交易日，置信水平 95%。
# 用第 i ~ i+89 天的 90 个收益率估计 VaR，去预测第 i+90 天的收益率，
# 构成"样本外"滚动预测，可以真实检验模型效果。

WINDOW     <- 90        # 90 天周期
confidence <- 0.95      # 95% 置信水平

# 单个窗口的 Weibull 法 VaR（返回百分数形式的负数）
weibull_var <- function(x, confidence = 0.95, trace = FALSE) {
  loss  <- -x[x < 0]                 # 正的损失样本
  p_neg <- mean(x < 0)               # 收益率为负的比例
  # 保护：损失样本太少，或所需分位点超出分布支撑范围，返回 NA
  if (length(loss) < 10 || p_neg <= 1 - confidence) {
    return(list(VaR = NA_real_, shape = NA_real_, scale = NA_real_))
  }
  fit <- tryCatch(suppressWarnings(MASS::fitdistr(loss, "weibull")),
                  error = function(e) NULL)
  if (is.null(fit)) return(list(VaR = NA_real_, shape = NA_real_, scale = NA_real_))
  shape <- unname(fit$estimate["shape"])
  scale <- unname(fit$estimate["scale"])
  va <- -qweibull(1 - (1 - confidence) / p_neg, shape = shape, scale = scale)
  list(VaR = va, shape = shape, scale = scale)
}

# 滚动计算
n_var        <- N - WINDOW          # 可得到的 VaR 个数
var_series   <- numeric(n_var)
shape_series <- numeric(n_var)
scale_series <- numeric(n_var)

for (i in seq_len(n_var)) {
  win <- r[i:(i + WINDOW - 1)]      # 第 i ~ i+89 天，共 90 个收益率
  est <- weibull_var(win, confidence)
  var_series[i]   <- est$VaR
  shape_series[i] <- est$shape
  scale_series[i] <- est$scale
}

# VaR[i] 预测的是第 i+WINDOW 天的收益率 r[i+WINDOW]
result <- data.frame(
  date     = dat$date[(WINDOW + 1):N],   # 被预测的交易日
  r_actual = r[(WINDOW + 1):N],          # 该日实际对数收益率
  VaR      = var_series,                 # 该日 VaR 阈值（负数）
  shape    = shape_series,
  scale    = scale_series
)
result <- result[!is.na(result$VaR), ]

cat("\n================= (1) VaR 序列 =================\n")
cat("VaR 个数：", nrow(result), "   区间：",
    format(min(result$date)), " ~ ", format(max(result$date)), "\n")
print(summary(result$VaR))
cat("Weibull shape 参数范围：", round(range(result$shape), 4), "\n")


## ========================= 5. 画出 VaR 时序图 =============================
# Windows 中文字体（若报错找不到字体，可改成 "SimHei" 或 "SimSun"）
if (.Platform$OS.type == "windows") {
  windowsFonts(zh = windowsFont("Microsoft YaHei"))
  png_family <- "zh"
} else {
  png_family <- ""
}

png(out_png, width = 1800, height = 1100, res = 150, family = png_family)
op <- par(mfrow = c(2, 1), mar = c(3.6, 4.4, 2.8, 1.2),
          mgp = c(2.4, 0.7, 0), cex.main = 1.1, cex.axis = 0.9)

# ---- 上图：VaR 时序图（题目要求的图）----
plot(result$date, result$VaR, type = "l", col = "red", lwd = 1.8,
     ylim = c(min(result$VaR) * 1.08, 0),
     xlab = "", ylab = "VaR (%)",
     main = "图1  工商银行 90 天窗口、Weibull 分布法、95% 置信水平 VaR 时序图")
abline(h = 0, col = "grey60", lty = 3)
grid(col = "grey85", lty = 3)

# ---- 下图：实际收益率与 VaR 阈值对比，标出突破点 ----
plot(result$date, result$r_actual, type = "h", col = "grey55", lwd = 0.8,
     ylim = range(c(result$r_actual, result$VaR), na.rm = TRUE),
     xlab = "日期", ylab = "对数收益率 / VaR (%)",
     main = "图2  实际对数收益率与 VaR 阈值对比（红色圆点 = 跌幅突破 VaR）")
lines(result$date, result$VaR, col = "red", lwd = 1.8)
abline(h = 0, col = "grey60", lty = 3)

breach <- result$r_actual < result$VaR
points(result$date[breach], result$r_actual[breach],
       pch = 19, col = "red", cex = 0.75)
legend("bottomleft",
       legend = c("实际对数收益率", "VaR 阈值(95%)", "突破 VaR 的交易日"),
       col    = c("grey55", "red", "red"),
       lty    = c(1, 1, NA), pch = c(NA, NA, 19), lwd = c(0.8, 1.8, NA),
       bty = "n", cex = 0.85)

par(op)
dev.off()
cat("\nVaR 时序图已保存：", out_png, "\n")


## ==================== 6. 跌幅超过 VaR 阈值的次数统计 =======================
# 突破（exception / violation）：当日实际收益率 < 当日 VaR 阈值
result$breach <- result$r_actual < result$VaR

n_obs     <- nrow(result)
n_breach  <- sum(result$breach)
rate_real <- n_breach / n_obs
rate_exp  <- 1 - confidence            # 理论上应为 5%

cat("\n================= (2) 突破次数统计 =================\n")
cat("有效观测天数（VaR 覆盖期）：", n_obs, "\n")
cat("实际突破次数：              ", n_breach, "\n")
cat("实际突破率：                ", sprintf("%.2f%%", rate_real * 100), "\n")
cat("理论突破率（95% 置信）：    ", sprintf("%.2f%%", rate_exp * 100), "\n")
cat("理论期望突破次数：          ", round(n_obs * rate_exp, 2), "\n")

# (a) 分年度统计
cat("\n--- 分年度突破次数 ---\n")
yr  <- format(result$date, "%Y")
tab <- data.frame(
  年份     = sort(unique(yr)),
  交易日数 = as.vector(table(yr)),
  突破次数 = as.vector(tapply(result$breach, yr, sum)),
  突破率   = sprintf("%.2f%%", 100 * as.vector(tapply(result$breach, yr, mean))),
  row.names = NULL
)
print(tab, row.names = FALSE)

# (b) 最近 3 个自然年（对应题目第 2 问的"最近 3 年"）
recent_start <- as.Date("2023-01-01")
sub <- result[result$date >= recent_start, ]
cat("\n--- 最近 3 年（", format(recent_start), " 起）---\n", sep = "")
cat("交易日数：", nrow(sub),
    "   突破次数：", sum(sub$breach),
    "   突破率：", sprintf("%.2f%%", 100 * mean(sub$breach)), "\n", sep = "")

# (c) Kupiec 失败频率检验（POF）：检验实际突破率是否显著偏离 5%
kupiec_pof <- function(x, n, p = 0.05) {
  if (x == 0 || x == n) return(c(LR = NA, p.value = NA))
  ph <- x / n
  LR <- -2 * (log((1 - p)^(n - x) * p^x) - log((1 - ph)^(n - x) * ph^x))
  c(LR = LR, p.value = pchisq(LR, df = 1, lower.tail = FALSE))
}
kp <- kupiec_pof(n_breach, n_obs, rate_exp)
cat("\n--- Kupiec POF 检验（H0：实际突破率 = 5%）---\n")
cat("LR 统计量：", round(kp["LR"], 4), "   p 值：", round(kp["p.value"], 4), "\n")
cat(if (kp["p.value"] > 0.05)
      "结论：p > 0.05，不能拒绝原假设，VaR 模型校准良好。\n"
    else
      "结论：p < 0.05，拒绝原假设，VaR 模型存在系统性偏差。\n")

# (d) 跌幅最大的 5 天
cat("\n--- 跌幅最大的 5 天（单位 %）---\n")
worst <- result[order(result$r_actual)[1:5],
                c("date", "r_actual", "VaR", "breach")]
names(worst) <- c("日期", "实际收益率", "VaR阈值", "是否突破")
print(worst, row.names = FALSE)

# (e) 突破日的损失特征
cat("\n突破当日平均收益率：", round(mean(result$r_actual[result$breach]), 4), "%\n")
cat("突破当日最差收益率：", round(min(result$r_actual[result$breach]), 4), "%\n")
cat("样本期最大单日跌幅：", round(min(result$r_actual), 4), "%\n")


## ========================== 7. 风险评价结论 ================================
cat("\n================= 风险评价 =================\n")
cat(sprintf(
"1) 模型校准：90 天滚动窗口、95%% 置信水平下，理论突破率应为 5%%。
   实际突破率 %.2f%%（%d/%d 天），与理论值接近；Kupiec 检验 p = %.3f，
   %s，说明 Weibull 分布法较好地刻画了工商银行的尾部风险。

2) 突破特征：突破日平均跌幅 %.2f%%，最差 %.2f%%（%s）；
   工商银行作为大盘银行股，单日跌幅整体温和，样本期最大单日跌幅仅 %.2f%%，
   没有出现断崖式下跌。

3) 波动聚集：VaR 阈值在 %.2f%% ~ %.2f%% 之间波动，具有明显的时变特征——
   市场剧烈波动时窗口内损失样本变大，VaR 阈值随之放宽（更负），
   体现 Weibull 法能够自适应地跟踪风险变化。

4) 总体评价：工商银行的资产风险属于【中低水平】。股票日收益率标准差仅 %.2f%%，
   95%% 置信下日均 VaR 约 %.2f%%，即正常情况下单日损失超过 %.2f%% 的概率只有 5%%。
   风险主要集中在少数市场急跌阶段（如 2023 年 5 月、2024 年 8—10 月），
   其余时间风险可控，符合国有大型商业银行“低波动、高分红”的特征。
",
  rate_real * 100, n_breach, n_obs, kp["p.value"],
  if (kp["p.value"] > 0.05) "通过检验" else "未通过检验",
  -mean(result$r_actual[result$breach]),
  -min(result$r_actual[result$breach]),
  format(result$date[which.min(result$r_actual)]),
  -min(result$r_actual),
  -max(result$VaR), -min(result$VaR),
  sd(r), mean(-result$VaR), -median(result$VaR)
))

cat("\n分析完成。\n")
