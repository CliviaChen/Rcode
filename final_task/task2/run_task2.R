# ============================================================================
# 第2题：国电南瑞（600406）日收益率的基本统计分析
# 运行：Rscript --vanilla final_task/task2/run_task2.R
# 依赖：data.table, ggplot2, scales
# ============================================================================
suppressPackageStartupMessages({
  library(data.table)
  library(ggplot2)
  library(scales)
})
options(stringsAsFactors = FALSE, warn = 1)

args <- commandArgs(FALSE)
script_arg <- grep("^--file=", args, value = TRUE)
HERE <- if (length(script_arg)) {
  dirname(normalizePath(sub("^--file=", "", script_arg[1])))
} else {
  normalizePath(getwd())
}
PROJ <- normalizePath(file.path(HERE, ".."))
RAW <- file.path(PROJ, "data_source_validation", "use_raw_final",
                 "baostock_csi300_daily_with_shares_and_main_inflow.csv")
OUT <- file.path(HERE, "outputs")
FIG <- file.path(HERE, "figures")
dir.create(OUT, showWarnings = FALSE, recursive = TRUE)
dir.create(FIG, showWarnings = FALSE, recursive = TRUE)

STOCK_CODE <- "600406"
STOCK_NAME <- "国电南瑞"
PRICE_START <- as.IDate("2023-12-01")
PRICE_END <- as.IDate("2026-12-01")
TRADING_DAYS <- 252

cat("== 1. 读取数据并按题目窗口截取 ==\n")
raw <- fread(RAW, na.strings = c("", "NA"), encoding = "UTF-8")
raw[, date := as.IDate(date)]
one <- raw[stock_code == as.integer(STOCK_CODE) & date >= PRICE_START & date <= PRICE_END]
setorder(one, date)
stopifnot(
  nrow(one) > 0L,
  uniqueN(one$date) == nrow(one),
  uniqueN(one$stock_name) == 1L,
  all(one$tradestatus == 1L),
  !anyNA(one$close), !anyNA(one$close_tr),
  all(one$date == sort(one$date))
)

# 主口径：连续复权总收益价 close_tr。原始 close 仅用于稳健性对照,
# 不把未处理分红送转的报价当作可投资的完整收益序列。
one[, `:=`(
  ret_simple = close_tr / shift(close_tr) - 1,
  ret_log = log(close_tr / shift(close_tr)),
  ret_raw = close / shift(close) - 1,
  wealth = close_tr / first(close_tr)
)]
one[, running_peak := cummax(wealth)]
one[, drawdown := wealth / running_peak - 1]
r <- one$ret_simple[-1]
n <- length(r)
stopifnot(n > 100L, !anyNA(r), all(is.finite(r)))

cat(sprintf("  %s (%s): %d 个交易日价格，%d 个日收益率；%s 至 %s\n",
            STOCK_NAME, STOCK_CODE, nrow(one), n, min(one$date), max(one$date)))

cat("== 2. 描述性统计与分布检验 ==\n")
mu <- mean(r)
v <- var(r)
s <- sd(r)
m2 <- mean((r - mu)^2)
m3 <- mean((r - mu)^3)
m4 <- mean((r - mu)^4)
skew_pop <- m3 / m2^1.5
kurt_raw <- m4 / m2^2
excess_pop <- kurt_raw - 3
# 样本校正偏度/超额峰度（与常见统计软件 sample skewness 一致）
skew_sample <- n / ((n - 1) * (n - 2)) * sum(((r - mu) / s)^3)
excess_sample <- (n * (n + 1)) / ((n - 1) * (n - 2) * (n - 3)) *
  sum(((r - mu) / s)^4) - 3 * (n - 1)^2 / ((n - 2) * (n - 3))

jb_stat <- n / 6 * (skew_pop^2 + excess_pop^2 / 4)
jb_p <- pchisq(jb_stat, df = 2, lower.tail = FALSE)
sw <- shapiro.test(r)

mean_ci <- t.test(r, mu = 0, conf.level = 0.95)$conf.int
total_return <- one$close_tr[nrow(one)] / one$close_tr[1] - 1
geom_ann <- (1 + total_return)^(TRADING_DAYS / n) - 1
peak_i <- which.max(one$wealth)
# 全样本最大回撤（在价格窗口首个收盘价作为初始峰值）
dd_min <- min(one$drawdown)
trough_i <- which.min(one$drawdown)
if (trough_i >= peak_i) {
  pre_trough_peak <- which.max(one$wealth[1:trough_i])
} else {
  pre_trough_peak <- NA_integer_
}
mdd_peak_i <- if (is.na(pre_trough_peak)) which.max(one$wealth) else pre_trough_peak
mdd_peak <- one$wealth[mdd_peak_i]

desc <- data.table(
  metric = c("N", "start_price", "end_price", "mean_daily", "variance_daily",
             "sd_daily", "median_daily", "min_daily", "max_daily", "range_daily",
             "q05", "q25", "q75", "q95", "skew_pop", "excess_kurt_pop",
             "skew_sample", "excess_kurt_sample", "jb_stat", "jb_p",
             "shapiro_stat", "shapiro_p", "mean_ci_low", "mean_ci_high",
             "positive_days", "negative_days", "zero_days", "positive_rate",
             "total_return", "annualized_mean_arith", "annualized_vol",
             "annualized_geometric", "max_drawdown", "max_drawdown_peak_date",
             "max_drawdown_trough_date", "rolling_vol_last"),
  value = c(n, one$close_tr[1], one$close_tr[nrow(one)], mu, v, s, median(r),
            min(r), max(r), max(r) - min(r), unname(quantile(r, .05)),
            unname(quantile(r, .25)), unname(quantile(r, .75)),
            unname(quantile(r, .95)), skew_pop, excess_pop, skew_sample,
            excess_sample, jb_stat, jb_p, unname(sw$statistic), sw$p.value,
            mean_ci[1], mean_ci[2], sum(r > 0), sum(r < 0), sum(r == 0),
            mean(r > 0), total_return, mu * TRADING_DAYS, s * sqrt(TRADING_DAYS),
            geom_ann, dd_min,
            as.character(one$date[mdd_peak_i]), as.character(one$date[trough_i]),
            tail(sqrt(252) * frollapply(r, 21L, sd, fill = NA_real_), 1))
)
fwrite(desc, file.path(OUT, "descriptive_statistics.csv"))

norm_tests <- data.table(
  test = c("Jarque-Bera", "Shapiro-Wilk"),
  null = c("正态分布（偏度0且超额峰度0）", "日收益率来自正态分布"),
  statistic = c(jb_stat, unname(sw$statistic)),
  df = c(2, NA_real_),
  p_value = c(jb_p, sw$p.value),
  reject_5pct = c(jb_p < 0.05, sw$p.value < 0.05)
)
fwrite(norm_tests, file.path(OUT, "normality_tests.csv"))

prob <- c(.001, .005, .01, .025, .05, .25, .5, .75, .95, .975, .99, .995, .999)
q_obs <- unname(quantile(r, prob, type = 7))
q_norm <- mu + s * qnorm(prob)
quant <- data.table(prob = prob, empirical = q_obs, normal_expected = q_norm,
                    gap_emp_minus_normal = q_obs - q_norm)
fwrite(quant, file.path(OUT, "quantile_comparison.csv"))

tail_dt <- rbindlist(lapply(1:3, function(k) {
  lo <- mu - k * s
  hi <- mu + k * s
  data.table(k = k, lower = lo, upper = hi,
             n_below = sum(r < lo), n_above = sum(r > hi),
             n_beyond = sum(r < lo | r > hi),
             share_beyond = mean(r < lo | r > hi),
             normal_two_sided_prob = 2 * pnorm(-k))
}))
fwrite(tail_dt, file.path(OUT, "tail_exceedances.csv"))

extreme <- one[-1][order(ret_simple)]
extreme <- rbindlist(list(
  extreme[1:5][, side := "最大五个单日跌幅"],
  extreme[(.N - 4):.N][, side := "最大五个单日涨幅"]
))
extreme <- extreme[, .(side, date, close_tr, ret_simple, ret_log)]
setorder(extreme, side, ret_simple)
fwrite(extreme, file.path(OUT, "extreme_days.csv"))

# 自相关与平方收益自相关（线性相关/波动聚集的诊断，不是正态性检验的替代）
lb <- function(x, lag, label) {
  bt <- Box.test(x, lag = lag, type = "Ljung-Box")
  data.table(series = label, lag = lag, statistic = unname(bt$statistic),
             df = unname(bt$parameter), p_value = bt$p.value)
}
ac_tests <- rbindlist(list(
  lb(r, 5, "日收益率"), lb(r, 10, "日收益率"), lb(r, 20, "日收益率"),
  lb((r - mu)^2, 5, "中心化日收益率平方"), lb((r - mu)^2, 10, "中心化日收益率平方"),
  lb((r - mu)^2, 20, "中心化日收益率平方")
))
fwrite(ac_tests, file.path(OUT, "autocorrelation_tests.csv"))

# Student-t 的简单 MLE 作为重尾替代分布的诊断。df 用 log(df-2) 参数化，
# 不把 t 分布当作正态性检验；仅用于观察峰厚尾程度。
negll_t <- function(par) {
  df <- 2 + exp(par[1])
  loc <- par[1 + 1]
  sc <- exp(par[3])
  -sum(dt((r - loc) / sc, df = df, log = TRUE) - log(sc))
}
t_start <- c(log(4), mu, log(s))
t_opt <- optim(t_start, negll_t, method = "BFGS", hessian = TRUE,
               control = list(maxit = 3000, reltol = 1e-10))
if (t_opt$convergence != 0L || any(!is.finite(t_opt$par))) {
  warning("Student-t MLE did not converge; using profiling fallback")
  profile_nll <- function(logdf) {
    df <- 2 + exp(logdf)
    obj <- function(locsc) {
      -sum(dt((r - locsc[1]) / exp(locsc[2]), df = df, log = TRUE) - locsc[2])
    }
    optim(c(mu, log(s)), obj, method = "BFGS")$value
  }
  df_grid <- seq(log(2.1), log(60), length.out = 25)
  vals <- vapply(df_grid, profile_nll, numeric(1))
  df_hat <- 2 + exp(df_grid[which.min(vals)])
  locsc <- optim(c(mu, log(s)), function(locsc) {
    -sum(dt((r - locsc[1]) / exp(locsc[2]), df = df_hat, log = TRUE) - locsc[2])
  }, method = "BFGS")$par
  t_par <- c(log(df_hat - 2), locsc[1], locsc[2])
} else {
  t_par <- t_opt$par
}
t_df <- 2 + exp(t_par[1])
t_loc <- t_par[2]
t_scale <- exp(t_par[3])
t_ll <- -negll_t(t_par)
norm_ll <- sum(dnorm(r, mean = mu, sd = s, log = TRUE))
t_aic <- -2 * t_ll + 2 * 3
norm_aic <- -2 * norm_ll + 2 * 2
fits <- data.table(
  model = c("Normal (moment estimates)", "Student-t (MLE)"),
  logLik = c(norm_ll, t_ll), k = c(2, 3), AIC = c(norm_aic, t_aic),
  df = c(NA_real_, t_df), location = c(mu, t_loc), scale = c(s, t_scale)
)
fwrite(fits, file.path(OUT, "distribution_fit.csv"))

# 主口径/对数/原始收盘价对照 + 不同波动窗口
robust <- data.table(
  series = c("简单收益率（close_tr，主口径）", "对数收益率（close_tr）",
             "简单收益率（原始收盘价）"),
  metric = "mean, sd, skew, excess_kurt",
  N = c(n, sum(is.finite(one$ret_log)), sum(is.finite(one$ret_raw)))
)
robust[, `:=`(
  mean = c(mean(r), mean(one$ret_log, na.rm = TRUE),
           mean(one$ret_raw, na.rm = TRUE)),
  sd = c(sd(r), sd(one$ret_log, na.rm = TRUE), sd(one$ret_raw, na.rm = TRUE)),
  skew = c(skew_sample,
           {
             xx <- one$ret_log[-1]; mxx <- mean(xx); nn <- length(xx)
             nn / ((nn - 1) * (nn - 2)) * sum(((xx - mxx) / sd(xx))^3)
           },
           {
             xx <- one$ret_raw[-1]; mxx <- mean(xx); nn <- length(xx)
             nn / ((nn - 1) * (nn - 2)) * sum(((xx - mxx) / sd(xx))^3)
           }),
  excess_kurt = c(excess_sample,
                  {
                    xx <- one$ret_log[-1]; mxx <- mean(xx); sx <- sd(xx); nn <- length(xx)
                    nn * (nn + 1) / ((nn - 1) * (nn - 2) * (nn - 3)) *
                      sum(((xx - mxx) / sx)^4) - 3 * (nn - 1)^2 / ((nn - 2) * (nn - 3))
                  },
                  {
                    xx <- one$ret_raw[-1]; mxx <- mean(xx); sx <- sd(xx); nn <- length(xx)
                    nn * (nn + 1) / ((nn - 1) * (nn - 2) * (nn - 3)) *
                      sum(((xx - mxx) / sx)^4) - 3 * (nn - 1)^2 / ((nn - 2) * (nn - 3))
                  })
)]
fwrite(robust, file.path(OUT, "robustness_comparison.csv"))
one_out <- copy(one)
setcolorder(one_out, c("date", "stock_code", "stock_name", "close", "close_tr",
                       "pctChg", "ret_simple", "ret_log", "ret_raw", "wealth",
                       "running_peak", "drawdown", "volume", "amount", "turn"))
fwrite(one_out, file.path(OUT, "price_returns_daily.csv"))

# 滚动年化波动率单独输出
roll <- one[-1, .(date, ret_simple)]
roll[, roll21_vol_ann := sqrt(252) * frollapply(ret_simple, 21L, sd, fill = NA_real_)]
fwrite(roll, file.path(OUT, "rolling_volatility_21d.csv"))

cat("== 3. 绘图 ==\n")
theme_set(theme_minimal(base_size = 12, base_family = "Microsoft YaHei"))
theme_update(
  panel.grid.minor = element_blank(),
  panel.grid.major.x = element_line(colour = "#E7ECF0", linewidth = 0.35),
  panel.grid.major.y = element_line(colour = "#E7ECF0", linewidth = 0.35),
  plot.title = element_text(face = "bold", size = 16, colour = "#14213D"),
  plot.subtitle = element_text(colour = "#4B5563", size = 10.5),
  plot.caption = element_text(colour = "#6B7280", size = 9, hjust = 0),
  legend.position = "top",
  axis.title = element_text(colour = "#374151", face = "bold")
)
COL_NAVY <- "#14213D"; COL_TEAL <- "#0F6E6E"; COL_BLUE <- "#2F6690"
COL_RED <- "#A63D40"; COL_GOLD <- "#D9A15B"

# 图1：价格时序
p1 <- ggplot(one, aes(date, close_tr)) +
  geom_line(colour = COL_BLUE, linewidth = 0.82) +
  geom_area(fill = COL_BLUE, alpha = 0.07) +
  scale_x_date(date_breaks = "4 months", date_labels = "%Y-%m",
               expand = expansion(mult = c(0.01, 0.03))) +
  scale_y_continuous(labels = number_format(accuracy = 0.01)) +
  labs(title = "国电南瑞（600406）收盘价走势",
       subtitle = sprintf("2023-12-01 至 2026-12-01 共 %d 个交易日；主口径采用连续复权总收益价 close_tr", nrow(one)),
       x = NULL, y = "收盘价（元，连续复权）",
       caption = "数据来源：课程提供的 Baostock 沪深300日线、股本及资金流面板。") +
  theme(axis.text.x = element_text(angle = 0))
ggsave(file.path(FIG, "fig1_close_price.png"), p1, width = 10.5, height = 5.7,
       dpi = 180, device = "png", type = "cairo", bg = "white")

# 图2：日收益率时序
ret_plot <- one[-1]
band <- data.table(level = c("+2σ", "−2σ"), y = c(mu + 2 * s, mu - 2 * s))
p2 <- ggplot(ret_plot, aes(date, ret_simple)) +
  geom_hline(yintercept = 0, colour = "#6B7280", linewidth = 0.38) +
  geom_hline(data = band, aes(yintercept = y, linetype = level),
             colour = COL_RED, linewidth = 0.42) +
  geom_line(colour = COL_BLUE, linewidth = 0.34, alpha = 0.9) +
  geom_point(data = ret_plot[abs(ret_simple - mu) > 2 * s],
             aes(date, ret_simple), colour = COL_RED, size = 1.25, alpha = 0.9) +
  scale_linetype_manual(values = c("+2σ" = "dashed", "−2σ" = "dashed"), name = NULL) +
  scale_x_date(date_breaks = "4 months", date_labels = "%Y-%m",
               expand = expansion(mult = c(0.01, 0.03))) +
  scale_y_continuous(labels = label_percent(accuracy = 0.1)) +
  labs(title = sprintf("国电南瑞日度简单收益率：均值 %.4f%%，标准差 %.4f%%", 100 * mu, 100 * s),
       subtitle = "红线为均值 ± 2 倍样本标准差；红点为超出该区间的交易日。收益率较厚尾，极端值不可忽略。",
       x = NULL, y = "日收益率") +
  theme(legend.position = "top")
ggsave(file.path(FIG, "fig2_daily_returns.png"), p2, width = 10.5, height = 5.8,
       dpi = 180, device = "png", type = "cairo", bg = "white")

# 图3：直方图 + 核密度 + 正态 + t
hist_info <- hist(r, breaks = "FD", plot = FALSE)
hist_breaks <- hist_info$breaks
hist_bins <- data.table(
  bin_left = head(hist_breaks, -1),
  bin_right = tail(hist_breaks, -1),
  count = hist_info$counts,
  frequency = hist_info$counts / length(r)
)
hist_bins[, cumulative_frequency := cumsum(frequency)]
fwrite(hist_bins, file.path(OUT, "return_histogram_bins.csv"))
bw <- bw.SJ(r)
kde <- density(r, kernel = "gaussian", bw = bw, n = 512, from = min(r), to = max(r))
dens_dt <- rbindlist(list(
  data.table(x = kde$x, density = kde$y, series = "核密度估计（带宽由 Sheather–Jones 选择）"),
  data.table(x = seq(min(r), max(r), length.out = 512),
             density = dnorm(seq(min(r), max(r), length.out = 512), mean = mu, sd = s),
             series = "正态密度（样本均值、标准差）"),
  data.table(x = seq(min(r), max(r), length.out = 512),
             density = dt((seq(min(r), max(r), length.out = 512) - t_loc) / t_scale,
                          df = t_df) / t_scale,
             series = sprintf("Student-t MLE（自由度 %.2f，仅作诊断）", t_df))
))
dens_dt[, series := factor(series, levels = c(
  "核密度估计（带宽由 Sheather–Jones 选择）",
  "正态密度（样本均值、标准差）",
  sprintf("Student-t MLE（自由度 %.2f，仅作诊断）", t_df)))]
p3 <- ggplot() +
  geom_histogram(data = ret_plot, aes(x = ret_simple, y = after_stat(density)),
                 breaks = hist_breaks, fill = "#9ECAE1", colour = "white",
                 linewidth = 0.22) +
  geom_line(data = dens_dt, aes(x = x, y = density, colour = series, linetype = series),
            linewidth = 0.85) +
  scale_colour_manual(values = setNames(c(COL_TEAL, COL_RED, COL_GOLD),
                                         levels(dens_dt$series)), name = NULL) +
  scale_linetype_manual(values = setNames(c("solid", "solid", "solid"),
                                           levels(dens_dt$series)), name = NULL) +
  scale_x_continuous(labels = label_percent(accuracy = 0.1)) +
  labs(title = "日收益率分布：尖峰、厚尾且右偏",
       subtitle = sprintf("N=%d；直方图为密度刻度；正态曲线低估了中部的尖峰和右尾厚度，t 分布更贴近中间与尾部。", n),
       x = "日简单收益率", y = "密度（按观测值尺度）") +
  guides(colour = guide_legend(nrow = 2), linetype = "none") +
  theme(legend.position = "top", legend.text = element_text(size = 9))
ggsave(file.path(FIG, "fig3_hist_density.png"), p3, width = 10.5, height = 6.2,
       dpi = 180, device = "png", type = "cairo", bg = "white")

# 图4：Q-Q 图
probs_q <- (seq_len(n) - 0.5) / n
qq <- data.table(theoretical = qnorm(probs_q), ordered_return = sort(r))
qq[, theoretical_pct := theoretical]
qq[, ordered_return_pct := ordered_return * 100]
p4 <- ggplot(qq, aes(theoretical_pct, ordered_return_pct)) +
  geom_abline(intercept = 100 * mu, slope = 100 * s,
              colour = COL_RED, linetype = "dashed", linewidth = 0.55) +
  geom_point(colour = COL_BLUE, size = 1.5, alpha = 0.78, stroke = 0) +
  scale_x_continuous(breaks = -3:3) +
  labs(title = "正态 Q-Q 图：右端明显向上偏离参考线",
       subtitle = sprintf("虚线为以样本均值、标准差标定的正态参考线；样本偏度 %.2f、超额峰度 %.2f。\n右端向上弯曲，说明右尾更厚、极端上涨更集中；左端也不完全贴合。", skew_sample, excess_sample),
       x = "标准正态理论分位数", y = "收益率样本分位数（%）") +
  theme(plot.subtitle = element_text(lineheight = 1.25))
ggsave(file.path(FIG, "fig4_qq_normal.png"), p4, width = 8.6, height = 6.6,
       dpi = 180, device = "png", type = "cairo", bg = "white")

# 图5：21日滚动年化波动率（补充时间依赖）
p5 <- ggplot(roll[!is.na(roll21_vol_ann)], aes(date, roll21_vol_ann)) +
  geom_line(colour = COL_GOLD, linewidth = 0.78) +
  geom_area(fill = COL_GOLD, alpha = 0.12) +
  geom_hline(yintercept = s * sqrt(252), colour = COL_NAVY, linetype = "dashed",
             linewidth = 0.45) +
  scale_x_date(date_breaks = "4 months", date_labels = "%Y-%m",
               expand = expansion(mult = c(0.01, 0.03))) +
  scale_y_continuous(labels = label_percent(accuracy = 1)) +
  labs(title = "21 个交易日滚动年化波动率",
       subtitle = sprintf("黑色虚线为全样本年化标准差 %.1f%%；波动率在时间上并不恒定。", 100 * s * sqrt(252)),
       x = NULL, y = "滚动年化波动率") +
  theme(axis.text.x = element_text(angle = 0))
ggsave(file.path(FIG, "fig5_rolling_volatility.png"), p5, width = 10.5, height = 5.3,
       dpi = 180, device = "png", type = "cairo", bg = "white")

cat("== 4. 主要结果 ==\n")
print(desc[metric %in% c("N", "mean_daily", "sd_daily", "skew_sample",
                         "excess_kurt_sample", "jb_stat", "jb_p",
                         "shapiro_p", "total_return", "annualized_vol",
                         "max_drawdown")])
print(norm_tests)
print(fits)
print(tail_dt)
print(ac_tests)
cat("\n完成。输出目录：", OUT, "\n")
