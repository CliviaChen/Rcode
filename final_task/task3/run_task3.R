# ============================================================================
# 第3题：国电南瑞（600406）滚动 Weibull VaR 与违约 Logit 模型
# 运行：Rscript --vanilla final_task/task3/run_task3.R
# 依赖：data.table, ggplot2, scales；无额外统计包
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

STOCK_CODE <- 600406L
STOCK_NAME <- "国电南瑞"
TODAY <- as.IDate("2026-12-01")
TARGET_START <- as.IDate("2025-12-01")
TARGET_END <- TODAY
ROLL_WINDOW <- 252L
ALPHA <- 0.05

cat("== 1. 读取数据、对齐交易日并生成目标期日收益 ==\n")
raw <- fread(RAW, na.strings = c("", "NA"), encoding = "UTF-8")
raw[, date := as.IDate(date)]
stopifnot(nrow(raw[stock_code == STOCK_CODE]) == 1021L)
# 严格截止到 2026-12-01：其后的 14 个交易日不参与任何指标、拟合或评估
dt <- raw[stock_code == STOCK_CODE & date <= TODAY]
setorder(dt, date)
stopifnot(
  nrow(dt) == 1007L,
  uniqueN(dt$date) == nrow(dt),
  uniqueN(dt$stock_name) == 1L,
  all(dt$date == sort(dt$date)),
  !anyNA(dt$close), !anyNA(dt$close_tr), !anyNA(dt$volume),
  all(dt$volume > 0), all(dt$tradestatus == 1L)
)

dt[, `:=`(
  ret_simple = close_tr / shift(close_tr) - 1,
  ret_log = log(close_tr / shift(close_tr)),
  adj_ratio = close_tr / close
)]
dt[, `:=`(
  high_adj = high * adj_ratio,
  low_adj = low * adj_ratio,
  amplitude = (high * adj_ratio - low * adj_ratio) / shift(close_tr),
  ret1 = ret_simple,
  ret5 = close_tr / shift(close_tr, 5L) - 1,
  ret20 = close_tr / shift(close_tr, 20L) - 1,
  log_volume = log(volume),
  volume_ratio20 = volume / frollmean(volume, 20L, align = "right")
)]
dt[, vol20 := frollapply(ret1, 20L, sd, align = "right")]
stopifnot(!anyNA(dt$close[-(1L)]), all(is.finite(dt$ret_simple[-1L])))
cat(sprintf("  %s (%06d)：截取 %d 行，%s 至 %s；原始文件之后的行情已丢弃\n", STOCK_NAME, STOCK_CODE, nrow(dt),
            min(dt$date), max(dt$date)))

cat("== 2. 构造候选技术指标（全部只用当日及以前价格/成交量）==\n")
ema_vec <- function(x, n) {
  out <- numeric(length(x))
  out[1L] <- x[1L]
  a <- 2 / (n + 1)
  for (i in 2:length(x)) out[i] <- a * x[i] + (1 - a) * out[i - 1L]
  out
}
n <- nrow(dt)
dt[, `:=`(
  ema12 = ema_vec(close_tr, 12L),
  ema26 = ema_vec(close_tr, 26L)
)]
dt[, macd_dif := ema12 - ema26]
dt[, macd_dea := ema_vec(macd_dif, 9L)]
dt[, macd_hist := 2 * (macd_dif - macd_dea)]
dt[, `:=`(
  macd_dif_pct = 100 * macd_dif / close_tr,
  macd_hist_pct = 100 * macd_hist / close_tr
)]

dt[, `:=`(
  max9 = frollapply(high_adj, 9L, max, align = "right"),
  min9 = frollapply(low_adj, 9L, min, align = "right")
)]
rsv <- 100 * (dt$close_tr - dt$min9) / (dt$max9 - dt$min9)
rsv[!is.finite(rsv)] <- 50
kdj_k <- numeric(n); kdj_d <- numeric(n)
kdj_k[1L] <- 50; kdj_d[1L] <- 50
for (i in 2:n) {
  kdj_k[i] <- (2 / 3) * kdj_k[i - 1L] + (1 / 3) * rsv[i]
  kdj_d[i] <- (2 / 3) * kdj_d[i - 1L] + (1 / 3) * kdj_k[i]
}
dt[, `:=`(kdj_k = kdj_k, kdj_d = kdj_d, kdj_j = 3 * kdj_k - 2 * kdj_d)]

obv <- numeric(n)
for (i in 2:n) obv[i] <- obv[i - 1L] + sign(dt$ret1[i]) * dt$volume[i]
dt[, obv := obv]
dt[, obv_ma20 := frollmean(obv, 20L, align = "right")]
dt[, obv_sd20 := frollapply(obv, 20L, sd, align = "right")]
dt[, `:=`(
  obv_z20 = (obv - obv_ma20) / obv_sd20,
  obv_slope20 = (obv - shift(obv, 20L)) / frollsum(volume, 20L, align = "right")
)]

dt[, tp := (high_adj + low_adj + close_tr) / 3]
dt[, tp_ma14 := frollmean(tp, 14L, align = "right")]
dt[, tp_md14 := frollapply(tp, 14L, function(z) mean(abs(z - mean(z))), align = "right")]
dt[, cci14 := (tp - tp_ma14) / (0.015 * tp_md14)]

feature_dict <- data.table(
  variable = c("log_volume", "volume_ratio20", "amplitude",
               "ret1", "ret5", "ret20", "vol20",
               "macd_dif_pct", "macd_hist_pct",
               "kdj_k", "kdj_d", "kdj_j",
               "obv_z20", "obv_slope20", "cci14"),
  family = c("交易量", "交易量", "价格振幅",
             "收益率", "收益率", "收益率", "收益率",
             "MACD", "MACD", "KDJ", "KDJ", "KDJ",
             "OBV", "OBV", "CCI"),
  label = c("对数成交量", "20日量比", "当日振幅（昨收基准）",
            "昨日收益率", "5日收益率", "20日收益率", "20日已实现波动率",
            "MACD DIF占价格比", "MACD柱占价格比",
            "KDJ-K", "KDJ-D", "KDJ-J",
            "OBV的20日标准分", "OBV的20日斜率", "CCI(14)")
)
feature_vars <- feature_dict$variable
stopifnot(length(feature_vars) == 15L)
features_out <- dt[, c("date", "close_tr", "volume", feature_vars), with = FALSE]
fwrite(features_out, file.path(OUT, "technical_features_daily.csv"))
fwrite(feature_dict, file.path(OUT, "feature_dictionary.csv"))

cat("== 3. 目标期样本与滚动 Weibull（负收益损失幅度）VaR ==\n")
target_rows <- which(dt$date >= TARGET_START & dt$date <= TARGET_END)
stopifnot(length(target_rows) == 243L, target_rows[1L] > ROLL_WINDOW)
stopifnot(!anyNA(dt[target_rows, ..feature_vars]))
stopifnot(!anyNA(dt[target_rows - 1L, ..feature_vars]))

fit_weibull <- function(loss) {
  # loss > 0；返回 (形状 k, 尺度 lambda, 负对数似然, 收敛码)
  nll <- function(par) {
    k <- exp(par[1L]); lambda <- exp(par[2L])
    z <- loss / lambda
    -(-log(lambda) * length(loss) + sum(log(k) + (k - 1) * log(z) - z^k))
  }
  starts <- list(c(log(1.2), log(0.01)), c(log(0.8), log(0.012)),
                 c(log(1.5), log(0.009)), c(log(1.0), log(0.011)))
  fits <- lapply(starts, function(st) {
    optim(st, nll, method = "Nelder-Mead",
          control = list(maxit = 4000, reltol = 1e-12))
  })
  best <- fits[[which.min(vapply(fits, `[[`, numeric(1), "value"))]]
  c(k = exp(best$par[1L]), lambda = exp(best$par[2L]),
    neg_loglik = best$value, convergence = best$convergence)
}

var_list <- vector("list", length(target_rows))
for (j in seq_along(target_rows)) {
  i <- target_rows[j]
  w <- dt$ret_simple[(i - ROLL_WINDOW):(i - 1L)]
  stopifnot(!anyNA(w), length(w) == ROLL_WINDOW)
  loss_obs <- -w[w < 0]
  stopifnot(length(loss_obs) > 100L, all(loss_obs > 0))
  pi_hat <- mean(w < 0)
  fw <- fit_weibull(loss_obs)
  cond_tail <- ALPHA / pi_hat
  var_q <- if (pi_hat <= ALPHA || cond_tail >= 1) 0 else
    unname(fw["lambda"]) * (-log(cond_tail))^(1 / unname(fw["k"]))
  r_now <- dt$ret_simple[i]
  loss_now <- -r_now
  var_list[[j]] <- data.table(
    date = dt$date[i],
    ret = r_now,
    loss = loss_now,
    window_start = dt$date[i - ROLL_WINDOW],
    window_end = dt$date[i - 1L],
    n_window = ROLL_WINDOW,
    n_loss_obs = length(loss_obs),
    pi_neg = pi_hat,
    shape_k = unname(fw["k"]),
    scale_lambda = unname(fw["lambda"]),
    neg_loglik = unname(fw["neg_loglik"]),
    convergence = as.integer(fw["convergence"]),
    cond_tail_prob = cond_tail,
    VaR95 = var_q,
    default = as.integer(loss_now > var_q),
    excess_loss = pmax(loss_now - var_q, 0)
  )
}
var_dt <- rbindlist(var_list)
stopifnot(nrow(var_dt) == 243L, all(var_dt$convergence == 0L),
          all(is.finite(var_dt$VaR95)), all(var_dt$VaR95 > 0),
          all(var_dt$default %in% c(0L, 1L)))
fwrite(var_dt, file.path(OUT, "var_forecast.csv"))
cat(sprintf("  VaR 区间：[%.4f%%, %.4f%%]，均值 %.4f%%；违约 %d / %d\n",
            100 * min(var_dt$VaR95), 100 * max(var_dt$VaR95),
            100 * mean(var_dt$VaR95), sum(var_dt$default), nrow(var_dt)))

cat("== 4. VaR 回测诊断 ==\n")
n_test <- nrow(var_dt)
n_default <- sum(var_dt$default)
hits <- var_dt$default
expected <- n_test * ALPHA
p_hat <- n_default / n_test
safe_xlogy <- function(x, y) ifelse(x == 0, 0, x * log(y))
ll_null_bern <- safe_xlogy(n_default, ALPHA) + safe_xlogy(n_test - n_default, 1 - ALPHA)
ll_sat_bern <- safe_xlogy(n_default, p_hat) + safe_xlogy(n_test - n_default, 1 - p_hat)
lr_pof <- -2 * (ll_null_bern - ll_sat_bern)
p_pof <- pchisq(lr_pof, df = 1, lower.tail = FALSE)
binom_upper <- pbinom(n_default - 1L, n_test, ALPHA, lower.tail = FALSE)

n00 <- sum(hits[-n_test] == 0 & hits[-1L] == 0)
n01 <- sum(hits[-n_test] == 0 & hits[-1L] == 1)
n10 <- sum(hits[-n_test] == 1 & hits[-1L] == 0)
n11 <- sum(hits[-n_test] == 1 & hits[-1L] == 1)
pi01 <- n01 / (n00 + n01); pi11 <- n11 / (n10 + n11)
pi_bar <- (n01 + n11) / (n00 + n01 + n10 + n11)
ll_ind0 <- (n00 + n10) * log(1 - pi_bar) + (n01 + n11) * log(pi_bar)
ll_ind1 <- n00 * log(1 - pi01) + n01 * log(pi01) +
  n10 * log(1 - pi11) + n11 * log(pi11)
lr_ind <- -2 * (ll_ind0 - ll_ind1)
p_ind <- pchisq(lr_ind, df = 1, lower.tail = FALSE)
lr_cc <- lr_pof + lr_ind
p_cc <- pchisq(lr_cc, df = 2, lower.tail = FALSE)

var_summary <- data.table(
  metric = c("n_forecast", "n_default", "default_rate", "expected_default",
             "alpha", "kupiec_lr", "kupiec_p", "binomial_upper_p",
             "christoffersen_lr_ind", "christoffersen_p_ind",
             "christoffersen_lr_cc", "christoffersen_p_cc",
             "n00", "n01", "n10", "n11"),
  value = c(n_test, n_default, p_hat, expected, ALPHA, lr_pof, p_pof,
            binom_upper, lr_ind, p_ind, lr_cc, p_cc, n00, n01, n10, n11)
)
fwrite(var_summary, file.path(OUT, "var_backtest_tests.csv"))

var_dt[, month := format(date, "%Y-%m")]
monthly_default <- var_dt[, .(
  n_days = .N, expected_default = ALPHA * .N,
  breaches = sum(default), breach_rate = mean(default)
), by = month]
setorder(monthly_default, month)
fwrite(monthly_default, file.path(OUT, "monthly_defaults.csv"))

param_cols <- c("pi_neg", "shape_k", "scale_lambda", "VaR95")
param_summary <- rbindlist(lapply(param_cols, function(v) {
  z <- var_dt[[v]]
  data.table(variable = v,
             min = min(z), q25 = unname(quantile(z, .25)), median = median(z),
             mean = mean(z), q75 = unname(quantile(z, .75)), max = max(z))
}))
fwrite(param_summary, file.path(OUT, "var_parameter_summary.csv"))

cat("== 5. 目标日 t 的预测特征 = t-1 日指标；Logit 建模 ==\n")
lag_names <- paste0("lag_", feature_vars)
md <- data.table(date = dt$date[target_rows], y = var_dt$default, ret = var_dt$ret)
for (v in feature_vars) md[, (paste0("lag_", v)) := dt[[v]][target_rows - 1L]]
stopifnot(nrow(md) == 243L, !anyNA(md[, ..lag_names]),
          sum(md$y) == n_default)
# 15 个滞后候选指标的相关矩阵，供共线性诊断
cor_mat <- cor(as.matrix(md[, ..lag_names]))
fwrite(data.table(variable = rownames(cor_mat), cor_mat),
       file.path(OUT, "feature_correlation_matrix.csv"))

# 标准化参数只来自这 243 个预测日；这是建模期的描述性标准化，不用于外推
scale_center <- vapply(lag_names, function(v) mean(md[[v]]), numeric(1))
scale_sd <- vapply(lag_names, function(v) sd(md[[v]]), numeric(1))
z_mat <- sweep(as.matrix(md[, ..lag_names]), 2L, scale_center, "-")
z_mat <- sweep(z_mat, 2L, scale_sd, "/")
z_names <- paste0("z_", feature_vars)
zdf <- as.data.table(z_mat); setnames(zdf, z_names); md <- cbind(md, zdf)
fwrite(md, file.path(OUT, "logit_model_data.csv"))

auc_rank <- function(y, score) {
  n1 <- sum(y == 1); n0 <- sum(y == 0)
  r <- rank(score, ties.method = "average")
  (sum(r[y == 1]) - n1 * (n1 + 1) / 2) / (n1 * n0)
}

uni_list <- vector("list", length(feature_vars))
for (j in seq_along(feature_vars)) {
  v <- feature_vars[j]; zv <- z_names[j]; x_orig <- md[[paste0("lag_", v)]]
  fit_j <- glm(as.formula(paste0("y ~ ", zv)), data = md, family = binomial())
  co <- summary(fit_j)$coefficients[2L, ]
  uni_list[[j]] <- data.table(
    variable = v, family = feature_dict$family[j], label = feature_dict$label[j],
    mean_default = mean(x_orig[md$y == 1]), mean_nodefault = mean(x_orig[md$y == 0]),
    beta_std = unname(co["Estimate"]), se_std = unname(co["Std. Error"]),
    z_wald = unname(co["z value"]), p_wald = unname(co["Pr(>|z|)"]),
    auc_apparent = auc_rank(md$y, fitted(fit_j))
  )
}
univariate <- rbindlist(uni_list)
setorder(univariate, p_wald)
fwrite(univariate, file.path(OUT, "univariate_logit_screening.csv"))

cat("== 6. 模型比较、信息准则与逐步筛选 ==\n")
make_formula <- function(zs) as.formula(paste("y ~", paste(zs, collapse = " + ")))
specs <- list(
  "零模型（仅截距）" = character(0),
  "M1：交易量" = c("z_log_volume"),
  "M2：交易量+振幅" = c("z_log_volume", "z_amplitude"),
  "M3：量、振幅、OBV" = c("z_log_volume", "z_amplitude", "z_obv_slope20"),
  "M4：量价四因子" = c("z_log_volume", "z_amplitude", "z_vol20", "z_volume_ratio20"),
  "M5：六因子扩展" = c("z_log_volume", "z_amplitude", "z_vol20", "z_ret20",
                       "z_macd_dif_pct", "z_obv_slope20"),
  "M6：全15候选指标" = z_names
)
model_rows <- list()
for (nm in names(specs)) {
  zs <- specs[[nm]]
  fit_m <- if (length(zs) == 0) glm(y ~ 1, data = md, family = binomial()) else
    glm(make_formula(zs), data = md, family = binomial())
  ll_m <- as.numeric(logLik(fit_m))
  model_rows[[nm]] <- data.table(
    model = nm, n_predictors = length(zs),
    predictors = if (length(zs)) paste(zs, collapse = ", ") else "(intercept only)",
    loglik = ll_m, aic = AIC(fit_m), bic = BIC(fit_m),
    residual_deviance = deviance(fit_m), df_residual = df.residual(fit_m),
    auc_apparent = if (length(zs)) auc_rank(md$y, fitted(fit_m)) else 0.5,
    mcfadden = 1 - ll_m / as.numeric(logLik(glm(y ~ 1, data = md, family = binomial())))
  )
}
model_comparison <- rbindlist(model_rows)
fwrite(model_comparison, file.path(OUT, "logit_model_comparison.csv"))

full_fit <- glm(make_formula(z_names), data = md, family = binomial())
step_aic <- suppressWarnings(step(full_fit, scope = list(lower = ~1, upper = formula(full_fit)),
                                 direction = "both", trace = 0))
step_bic <- suppressWarnings(step(full_fit, scope = list(lower = ~1, upper = formula(full_fit)),
                                 direction = "both", k = log(nrow(md)), trace = 0))
step_aic_terms <- attr(terms(step_aic), "term.labels")
step_bic_terms <- attr(terms(step_bic), "term.labels")
step_info <- data.table(
  criterion = c("AIC", "BIC"),
  selected = c(paste(step_aic_terms, collapse = ", "), paste(step_bic_terms, collapse = ", "))
)
fwrite(step_info, file.path(OUT, "logit_stepwise_selection.csv"))
cat("  stepwise AIC:", paste(step_aic_terms, collapse = ", "), "\n")
cat("  stepwise BIC:", paste(step_bic_terms, collapse = ", "), "\n")

cat("== 7. 主模型：昨日对数成交量的一元 Logit ==\n")
final_raw <- glm(y ~ lag_log_volume, data = md, family = binomial())
final_std <- glm(y ~ z_log_volume, data = md, family = binomial())
stopifnot(all(is.finite(coef(final_raw))), final_raw$converged, final_std$converged)

coef_raw <- summary(final_raw)$coefficients
or_raw <- exp(coef(final_raw))
ci_or_raw <- exp(as.numeric(coef(final_raw)[2L]) +
                   c(-1, 1) * qnorm(.975) * summary(final_raw)$coefficients[2L, 2L])
std_coef <- summary(final_std)$coefficients[2L, ]
or_std <- exp(unname(std_coef["Estimate"]))
ci_or_std <- exp(unname(std_coef["Estimate"]) + c(-1, 1) * qnorm(.975) * unname(std_coef["Std. Error"]))

logit_coef <- data.table(
  parameter = c("Intercept (raw)", "lag_log_volume", "z_log_volume"),
  estimate = c(coef(final_raw)[1L], coef(final_raw)[2L], unname(std_coef["Estimate"])),
  std_error = c(coef_raw[1L, 2L], coef_raw[2L, 2L], unname(std_coef["Std. Error"])),
  z_value = c(coef_raw[1L, 3L], coef_raw[2L, 3L], unname(std_coef["z value"])),
  p_value = c(coef_raw[1L, 4L], coef_raw[2L, 4L], unname(std_coef["Pr(>|z|)"])),
  odds_ratio = c(NA_real_, or_raw[2L], or_std),
  or_ci_low = c(NA_real_, ci_or_raw[1L], ci_or_std[1L]),
  or_ci_high = c(NA_real_, ci_or_raw[2L], ci_or_std[2L])
)
fwrite(logit_coef, file.path(OUT, "logit_final_coefficients.csv"))

null_fit <- glm(y ~ 1, data = md, family = binomial())
ll_final <- as.numeric(logLik(final_raw)); ll_null <- as.numeric(logLik(null_fit))
pred_prob <- fitted(final_raw)
brier <- mean((md$y - pred_prob)^2)
brier_skill <- 1 - brier / mean((md$y - mean(md$y))^2)
auc_app <- auc_rank(md$y, pred_prob)
logit_metrics <- data.table(
  metric = c("n", "events", "non_events", "events_per_variable",
             "loglik_null", "loglik_model", "null_deviance", "residual_deviance",
             "df_null", "df_residual", "AIC", "BIC", "mcfadden_r2",
             "AUC_apparent", "Brier", "Brier_skill_vs_base"),
  value = c(nrow(md), sum(md$y), sum(md$y == 0), sum(md$y) / 1,
            ll_null, ll_final, deviance(null_fit), deviance(final_raw),
            df.residual(null_fit), df.residual(final_raw), AIC(final_raw),
            BIC(final_raw), 1 - ll_final / ll_null, auc_app, brier, brier_skill)
)
fwrite(logit_metrics, file.path(OUT, "logit_final_metrics.csv"))

md[, pred_prob := pred_prob]
fwrite(md[, .(date, y, ret, lag_log_volume, z_log_volume, pred_prob)],
       file.path(OUT, "logit_predictions_insample.csv"))
md[, risk_decile := as.integer(cut(pred_prob,
                                   breaks = quantile(pred_prob, probs = seq(0, 1, 0.1)),
                                   include.lowest = TRUE, labels = FALSE))]
calibration <- md[, .(n = .N, mean_pred = mean(pred_prob),
                      observed_rate = mean(y), events = sum(y)),
                  by = risk_decile][order(risk_decile)]
fwrite(calibration, file.path(OUT, "logit_calibration_deciles.csv"))

grid_logvol <- seq(min(md$lag_log_volume), max(md$lag_log_volume), length.out = 250)
curve_dt <- data.table(lag_log_volume = grid_logvol,
                       pred_prob = predict(final_raw,
                                           newdata = data.frame(lag_log_volume = grid_logvol),
                                           type = "response"))
fwrite(curve_dt, file.path(OUT, "logit_curve_data.csv"))

cat("== 8. 绘图 ==\n")
theme_set(theme_minimal(base_size = 12, base_family = "Microsoft YaHei"))
theme_update(
  panel.grid.minor = element_blank(),
  panel.grid.major.x = element_line(colour = "#E7ECF0", linewidth = 0.35),
  panel.grid.major.y = element_line(colour = "#E7ECF0", linewidth = 0.35),
  plot.title = element_text(face = "bold", size = 16, colour = "#14213D"),
  plot.subtitle = element_text(colour = "#4B5563", size = 10.3),
  plot.caption = element_text(colour = "#6B7280", size = 9, hjust = 0),
  legend.position = "top",
  axis.title = element_text(colour = "#374151", face = "bold")
)
COL_NAVY <- "#14213D"; COL_TEAL <- "#0F6E6E"; COL_BLUE <- "#2F6690"
COL_RED <- "#A63D40"; COL_GOLD <- "#D9A15B"

# 图1：实际收益、−VaR 阈值与违约点
pdat <- copy(var_dt)
pdat[, threshold := -VaR95]
breaches <- pdat[default == 1L]
p1 <- ggplot(pdat, aes(date, ret)) +
  geom_hline(yintercept = 0, colour = "#6B7280", linewidth = 0.35) +
  geom_line(colour = COL_BLUE, linewidth = 0.38, alpha = 0.92) +
  geom_line(aes(y = threshold), colour = COL_RED, linewidth = 0.76) +
  geom_point(data = breaches, aes(date, ret), colour = COL_RED, size = 1.65) +
  scale_x_date(date_breaks = "2 months", date_labels = "%Y-%m",
               expand = expansion(mult = c(0.01, 0.02))) +
  scale_y_continuous(labels = label_percent(accuracy = 0.1)) +
  labs(title = sprintf("国电南瑞滚动 Weibull 95%% VaR：%d 次违约，略高于 5%% 阈值", n_default),
       subtitle = "蓝线为实际日收益；红线为预测 −VaR（左尾阈值）；红点为实际损失超过当日 VaR 的违约日。",
       x = NULL, y = "日收益率 / −VaR 阈值",
       caption = "窗口：过去 252 个交易日负收益的损失幅度；预测期：2025-12-01 至 2026-12-01。")
ggsave(file.path(FIG, "fig1_var_forecast.png"), p1, width = 10.6, height = 5.7,
       dpi = 180, device = "png", type = "cairo", bg = "white")

# 图2：滚动参数
p_shape <- ggplot(var_dt, aes(date, shape_k)) +
  geom_line(colour = COL_TEAL, linewidth = 0.72) +
  scale_x_date(date_breaks = "2 months", date_labels = "%Y-%m") +
  labs(title = "Weibull 形状参数 k：全年在约 1.07—1.36 间变化", x = NULL, y = "形状 k") +
  theme(plot.title = element_text(size = 12))
p_scale <- ggplot(var_dt, aes(date, 100 * scale_lambda)) +
  geom_line(colour = COL_GOLD, linewidth = 0.72) +
  scale_x_date(date_breaks = "2 months", date_labels = "%Y-%m") +
  labs(title = "Weibull 尺度参数 λ：0.89%—1.39%", x = NULL, y = "尺度 λ（%）") +
  theme(plot.title = element_text(size = 12))
png(file.path(FIG, "fig2_rolling_parameters.png"), width = 10.6, height = 6.4,
    units = "in", res = 180, type = "cairo", bg = "white")
grid::grid.newpage()
lay <- grid::grid.layout(2, 1, heights = grid::unit(c(1, 1), "null"))
grid::pushViewport(grid::viewport(layout = lay))
print(p_shape, vp = grid::viewport(layout.pos.row = 1, layout.pos.col = 1))
print(p_scale, vp = grid::viewport(layout.pos.row = 2, layout.pos.col = 1))
grid::popViewport()
dev.off()

# 图3：月度违约 vs 期望
mplot <- copy(monthly_default)
mplot[, month_date := as.IDate(paste0(month, "-01"))]
mplot[, breaches := as.numeric(breaches)]
mlong <- melt(mplot, id.vars = c("month", "month_date"),
              measure.vars = c("expected_default", "breaches"),
              variable.name = "series", value.name = "count")
mlong[, series := factor(series, levels = c("expected_default", "breaches"),
                         labels = c("按 5% 的期望违约数", "实际违约数"))]
p3 <- ggplot(mlong, aes(month_date, count, fill = series)) +
  geom_col(position = position_dodge(width = 21), width = 17) +
  geom_text(aes(label = ifelse(count > 0, count, "")), position = position_dodge(width = 21),
            vjust = -0.35, size = 3.1, colour = "#374151") +
  scale_fill_manual(values = c("按 5% 的期望违约数" = COL_GOLD, "实际违约数" = COL_RED), name = NULL) +
  scale_x_date(date_breaks = "1 month", date_labels = "%m月", expand = expansion(add = c(5, 8))) +
  scale_y_continuous(expand = expansion(mult = c(0, 0.16)), breaks = 0:5) +
  labs(title = "违约的月份分布：主要出现在 2026 年 1—7 月",
       subtitle = "2026 年 8—12 月未再出现损失超过 VaR 的交易日；每月期望违约数 = 当月交易日数 × 5%。",
       x = "2026 年（最左为 2025-12）", y = "交易日数",
       caption = "实际违约数与按无条件 95% VaR 计算的期望数对比；仅作描述，不改变事先设定的 5% 阈值。")
ggsave(file.path(FIG, "fig3_monthly_defaults.png"), p3, width = 10.6, height = 5.35,
       dpi = 180, device = "png", type = "cairo", bg = "white")

# 图4：最终 Logit 的拟合概率曲线
set.seed(600406)
jd <- copy(md)[, y_jitter := y + runif(.N, -0.055, 0.055)]
p4 <- ggplot() +
  geom_point(data = jd, aes(lag_log_volume, y_jitter, colour = factor(y)),
             alpha = 0.44, size = 1.55) +
  geom_line(data = curve_dt, aes(lag_log_volume, pred_prob), colour = COL_NAVY, linewidth = 0.95) +
  geom_rug(data = md[y == 1], aes(x = lag_log_volume), inherit.aes = FALSE,
           colour = COL_RED, alpha = 0.55, length = grid::unit(0.025, "npc")) +
  scale_colour_manual(values = c("0" = COL_BLUE, "1" = COL_RED), labels = c("未违约", "违约"), name = NULL) +
  scale_y_continuous(labels = label_percent(accuracy = 1), breaks = seq(0, 1, .1)) +
  coord_cartesian(ylim = c(-.08, 1.02)) +
  labs(title = "主 Logit：昨日成交量越高，下一交易日违约概率越高",
       subtitle = sprintf("一元 Logit：P(default)=exp(−38.370+1.969×ln Volume)/[1+exp(·)]；标准化 β=%.3f，样本内 AUC=%.3f", std_coef["Estimate"], auc_app),
       x = "目标日前一交易日的 ln(成交量)", y = "预测违约概率 / 实际违约（抖动显示）",
       caption = "n=243，违约 18 日。点为实际标签（纵向轻微抖动），曲线为极大似然拟合。AUC 只是样本内描述，留待第4题评估。")
ggsave(file.path(FIG, "fig4_logit_probability_curve.png"), p4, width = 10.2, height = 5.9,
       dpi = 180, device = "png", type = "cairo", bg = "white")

# 图5：候选单变量 AUC 排序
uni_plot <- copy(univariate)
uni_plot[, label2 := factor(label, levels = rev(label[order(auc_apparent)]))]
p5 <- ggplot(uni_plot, aes(auc_apparent, label2)) +
  geom_point(aes(colour = auc_apparent >= .7), size = 3.0) +
  geom_segment(aes(x = .5, xend = auc_apparent, yend = label2), colour = "#CBD5E1", linewidth = 0.55) +
  geom_vline(xintercept = .5, linetype = "dashed", colour = "#6B7280", linewidth = 0.4) +
  geom_text(aes(label = sprintf("%.3f", auc_apparent)), hjust = -0.23, size = 3.0, colour = "#374151") +
  scale_x_continuous(limits = c(.48, .86), breaks = seq(.5, .85, .05)) +
  scale_colour_manual(values = c("TRUE" = COL_RED, "FALSE" = COL_TEAL), guide = "none") +
  labs(title = "15 个候选指标的样本内单变量判别力",
       subtitle = "点为仅用该指标的 Logit 拟合概率的 AUC；虚线 0.5 为无区分力。筛选结果仅供建模参考。",
       x = "样本内 AUC", y = NULL,
       caption = "所有候选指标均取目标日前一交易日；该排序使用全目标年，属于模型构建/诊断，不是独立样本外评价。")
ggsave(file.path(FIG, "fig5_univariate_auc.png"), p5, width = 10.2, height = 5.9,
       dpi = 180, device = "png", type = "cairo", bg = "white")

cat("== 9. 结果摘要 ==\n")
cat(sprintf("  VaR hits %.4f%%, Kupiec p=%.4f, independence p=%.4f, CC p=%.4f\n",
            100 * p_hat, p_pof, p_ind, p_cc))
cat(sprintf("  final logit raw coef: intercept %.6f, log_volume %.6f; OR %.4f; AIC %.4f; BIC %.4f\n",
            coef(final_raw)[1L], coef(final_raw)[2L], or_raw[2L], AIC(final_raw), BIC(final_raw)))
cat(sprintf("  AUC apparent %.4f; McFadden %.4f; Brier %.5f; Brier skill %.4f\n",
            auc_app, 1 - ll_final / ll_null, brier, brier_skill))
cat("  输出目录：", OUT, "\n")
