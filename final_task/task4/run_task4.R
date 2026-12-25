# ============================================================================
# 第4题：国电南瑞（600406）违约 Logit 的 ROC/CAP 评价与改进检验
# 运行：Rscript --vanilla final_task/task4/run_task4.R
# 依赖：data.table, ggplot2, scales；无额外统计包
# 输入：task3/outputs 下已经生成并核验的样本内预测、建模数据与技术指标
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
TASK3_OUT <- file.path(PROJ, "task3", "outputs")
OUT <- file.path(HERE, "outputs")
FIG <- file.path(HERE, "figures")
dir.create(OUT, showWarnings = FALSE, recursive = TRUE)
dir.create(FIG, showWarnings = FALSE, recursive = TRUE)

set.seed(406L)
cat("== 1. 读取 task3 预测，核对样本内评价口径 ==\n")
pred <- fread(file.path(TASK3_OUT, "logit_predictions_insample.csv"))
md <- fread(file.path(TASK3_OUT, "logit_model_data.csv"))
tech <- fread(file.path(TASK3_OUT, "technical_features_daily.csv"))
pred[, date := as.IDate(date)]
md[, date := as.IDate(date)]
tech[, date := as.IDate(date)]
stopifnot(
  nrow(pred) == 243L, nrow(md) == 243L, nrow(tech) == 1007L,
  identical(pred$date, md$date), identical(as.integer(pred$y), as.integer(md$y)),
  all(is.finite(pred$pred_prob)), all(pred$pred_prob > 0 & pred$pred_prob < 1),
  sum(pred$y) == 18L, uniqueN(pred$date) == 243L,
  !anyDuplicated(pred$pred_prob),
  all(diff(md$date) > 0)
)
md[, row_id := .I]
setorder(pred, date)
y <- as.integer(pred$y)
p <- pred$pred_prob
n <- length(y); n1 <- sum(y == 1L); n0 <- n - n1; prev <- n1 / n

# 排序型 AUC：Mann–Whitney 形式；出现并列分数时用平均秩。
auc_rank <- function(yy, score) {
  ok <- is.finite(score) & !is.na(yy)
  yy <- yy[ok]; score <- score[ok]
  nn1 <- sum(yy == 1L); nn0 <- sum(yy == 0L)
  stopifnot(nn1 > 0L, nn0 > 0L)
  r <- rank(score, ties.method = "average")
  (sum(r[yy == 1L]) - nn1 * (nn1 + 1) / 2) / (nn1 * nn0)
}
trap_area <- function(xx, yy) sum(diff(xx) * (utils::head(yy, -1L) + tail(yy, -1L)) / 2)

make_roc <- function(yy, score) {
  ord <- order(score, decreasing = TRUE)
  yy <- yy[ord]; ss <- score[ord]
  if (anyDuplicated(ss)) {
    # 并列分数必须同时跨过阈值；对曲线按唯一阈值汇总。
    ut <- sort(unique(ss), decreasing = TRUE)
    tp <- sapply(ut, function(z) sum(yy[ss >= z] == 1L))
    fp <- sapply(ut, function(z) sum(yy[ss >= z] == 0L))
  } else {
    ut <- ss
    tp <- cumsum(yy == 1L); fp <- cumsum(yy == 0L)
  }
  rbind(
    data.table(threshold = Inf, tp = 0L, fp = 0L, tpr = 0, fpr = 0),
    data.table(threshold = ut, tp = as.integer(tp), fp = as.integer(fp),
               tpr = as.numeric(tp) / sum(yy == 1L), fpr = as.numeric(fp) / sum(yy == 0L))
  )
}
make_cap <- function(yy, score) {
  ord <- order(score, decreasing = TRUE)
  yy <- yy[ord]
  tp <- c(0L, cumsum(yy == 1L))
  nn <- length(yy); nn1 <- sum(yy == 1L)
  data.table(k = 0:nn, share = (0:nn) / nn, events = tp,
             recall = tp / nn1,
             precision = fifelse((0:nn) == 0L, NA_real_, tp / (0:nn)),
             lift = fifelse((0:nn) == 0L, NA_real_, (tp / (0:nn)) / (nn1 / nn)))
}
conf_at <- function(yy, score, threshold) {
  alert <- score >= threshold
  tp <- sum(alert & yy == 1L); fp <- sum(alert & yy == 0L)
  fn <- sum(!alert & yy == 1L); tn <- sum(!alert & yy == 0L)
  c(alerts = tp + fp, tp = tp, fp = fp, fn = fn, tn = tn,
    recall = tp / (tp + fn), fpr = fp / (fp + tn),
    precision = if ((tp + fp) > 0) tp / (tp + fp) else NA_real_,
    f1 = if ((2 * tp + fp + fn) > 0) 2 * tp / (2 * tp + fp + fn) else NA_real_,
    youden = tp / (tp + fn) - fp / (fp + tn))
}

roc <- make_roc(y, p)
cap <- make_cap(y, p)
auc_in <- auc_rank(y, p)
cap_area <- trap_area(cap$share, cap$recall)
perfect_cap_area <- 1 - prev / 2
cap_ar <- (cap_area - 0.5) / (perfect_cap_area - 0.5)
ks_row <- roc[is.finite(threshold)][which.max(tpr - fpr)]
ks_thr <- ks_row$threshold

# 单观察阈值扫描：用于查全率/精确率与操作成本图。
thr_grid <- sort(unique(p))
threshold_curve <- rbindlist(lapply(thr_grid, function(th) {
  v <- conf_at(y, p, th)
  data.table(threshold = th, alerts = unname(v["alerts"]), tp = unname(v["tp"]),
             fp = unname(v["fp"]), fn = unname(v["fn"]), recall = unname(v["recall"]),
             fpr = unname(v["fpr"]), precision = unname(v["precision"]),
             f1 = unname(v["f1"]), youden = unname(v["youden"]))
}))
best_f1_row <- threshold_curve[which.max(f1)]

policy_defs <- data.table(
  policy = c("固定阈值 p≥0.50", "约登指数最优（KS）", "F1 最优", "风险预算 Top 10%",
             "风险预算 Top 20%", "代价比 FN:FP=10:1"),
  rule = c("p≥0.50", "max(TPR−FPR)", "max(F1)", "得分最高 25 日",
           "得分最高 49 日", "p≥1/11")
)
top10_thr <- sort(p, decreasing = TRUE)[ceiling(0.10 * n)]
top20_thr <- sort(p, decreasing = TRUE)[ceiling(0.20 * n)]
policy_thresholds <- c(0.5, ks_thr, best_f1_row$threshold, top10_thr, top20_thr, 1 / 11)
policy_rows <- lapply(seq_len(nrow(policy_defs)), function(j) {
  v <- conf_at(y, p, policy_thresholds[j])
  data.table(policy = policy_defs$policy[j], rule = policy_defs$rule[j],
             threshold = policy_thresholds[j],
             alerts = as.integer(v["alerts"]), tp = as.integer(v["tp"]),
             fp = as.integer(v["fp"]), fn = as.integer(v["fn"]), tn = as.integer(v["tn"]),
             recall = as.numeric(v["recall"]), fpr = as.numeric(v["fpr"]),
             precision = as.numeric(v["precision"]), lift = as.numeric(v["precision"]) / prev,
             f1 = as.numeric(v["f1"]), youden = as.numeric(v["youden"]))
})
policy_table <- rbindlist(policy_rows)

metrics <- data.table(
  metric = c("n", "events", "prevalence", "AUC_ROC", "Gini", "CAP_area",
             "CAP_perfect_area", "CAP_AR", "KS", "KS_threshold",
             "Brier", "Brier_skill", "log_loss"),
  value = c(n, n1, prev, auc_in, 2 * auc_in - 1, cap_area,
            perfect_cap_area, cap_ar, ks_row$tpr - ks_row$fpr, ks_thr,
            mean((y - p)^2),
            # 以训练样本的常概率预测为基准；它是有利样本内的参考，不是外部基准。
            1 - mean((y - p)^2) / mean((y - mean(y))^2),
            -mean(y * log(p) + (1 - y) * log1p(-p)))
)
setorder(cap, k)
fwrite(roc, file.path(OUT, "roc_curve_baseline.csv"))
fwrite(cap, file.path(OUT, "cap_curve_baseline.csv"))
fwrite(threshold_curve, file.path(OUT, "threshold_curve.csv"))
fwrite(policy_table, file.path(OUT, "decision_policies.csv"))
fwrite(metrics, file.path(OUT, "evaluation_metrics.csv"))

cat(sprintf("  n=%d, events=%d (%.3f%%), AUC=%.6f, Gini=%.6f\n", n, n1, 100 * prev, auc_in, 2 * auc_in - 1))
cat(sprintf("  CAP area=%.6f, perfect=%.6f, AR=%.6f; KS=%.4f at p=%.6f\n",
            cap_area, perfect_cap_area, cap_ar, ks_row$tpr - ks_row$fpr, ks_thr))
print(policy_table[, .(policy, threshold, alerts, tp, fp, fn, recall, precision, f1, youden)])

cat("== 2. AUC 的配对分层 bootstrap 置信区间 ==\n")
boot_auc <- function(yy, score, B = 2000L) {
  i1 <- which(yy == 1L); i0 <- which(yy == 0L)
  replicate(B, {
    b1 <- sample(i1, length(i1), replace = TRUE)
    b0 <- sample(i0, length(i0), replace = TRUE)
    auc_rank(c(rep(1L, length(b1)), rep(0L, length(b0))), c(score[b1], score[b0]))
  })
}
boot_in <- boot_auc(y, p)
ci_in <- quantile(boot_in, c(0.025, 0.975), names = FALSE)
cat(sprintf("  baseline AUC bootstrap 95%% CI: [%.4f, %.4f], B=%d\n", ci_in[1], ci_in[2], length(boot_in)))

cat("== 3. 扩张窗口时间外验证：基线、候选扩展与相对成交量 ==\n")
# 相对成交量特征：仅用技术指标表中的历史窗口；目标日 t 取 t−1 日记录。
tech[, lv := log_volume]
tech[, `:=`(
  vol_mean60 = frollmean(lv, 60L, align = "right"),
  vol_sd60 = frollapply(lv, 60L, sd, align = "right"),
  vol_med60 = frollapply(lv, 60L, median, align = "right"),
  vol_mad60 = frollapply(lv, 60L, mad, align = "right"),
  vol_pct60 = frollapply(lv, 60L, function(z) mean(z <= z[length(z)]), align = "right"),
  amp_mean60 = frollmean(amplitude, 60L, align = "right"),
  ret_sd60 = frollapply(ret1, 60L, sd, align = "right")
)]
tech[, `:=`(
  vol_gap60 = lv - vol_mean60,
  vol_z60 = (lv - vol_mean60) / vol_sd60,
  vol_rz60 = (lv - vol_med60) / vol_mad60,
  amplitude_rel60 = amplitude / amp_mean60,
  ret_z60 = ret1 / ret_sd60
)]
idx <- match(md$date, tech$date) - 1L
stopifnot(!anyNA(idx), all(idx >= 1L))
for (v in c("vol_gap60", "vol_z60", "vol_rz60", "vol_pct60", "amplitude_rel60", "ret_z60")) {
  md[, (v) := tech[[v]][idx]]
}

models <- list(
  list(id = "M1", label = "M1 绝对成交量（基线）", formula = y ~ lag_log_volume),
  list(id = "M2", label = "M2 + 当日振幅", formula = y ~ z_log_volume + z_amplitude),
  list(id = "M4", label = "M4 量价四因子", formula = y ~ z_log_volume + z_amplitude + z_vol20 + z_volume_ratio20),
  list(id = "M5", label = "M5 六因子扩展", formula = y ~ z_log_volume + z_amplitude + z_vol20 + z_ret20 + z_macd_dif_pct + z_obv_slope20),
  list(id = "M_gap", label = "Gap 绝对量 + 相对量差", formula = y ~ z_log_volume + vol_gap60),
  list(id = "M_quad", label = "二次项 对数成交量 + 平方", formula = y ~ z_log_volume + I(z_log_volume^2))
)
INIT <- 60L
ok_oos <- (INIT + 1L):nrow(md)
expand_pred <- function(formula) {
  pp <- rep(NA_real_, nrow(md)); cc <- rep(NA_integer_, nrow(md))
  for (i in (INIT + 1L):nrow(md)) {
    fit <- suppressWarnings(glm(formula, data = md[1:(i - 1L)], family = binomial()))
    pp[i] <- predict(fit, newdata = md[i], type = "response")
    cc[i] <- as.integer(!isTRUE(fit$converged))
  }
  stopifnot(all(cc[ok_oos] == 0L), all(is.finite(pp[ok_oos])))
  list(pred = pp, conv = cc)
}
oos_store <- list()
val_rows <- list()
for (m in models) {
  fit_in <- suppressWarnings(glm(m$formula, data = md, family = binomial()))
  pp_in <- fitted(fit_in)
  ex <- expand_pred(m$formula)
  oos_store[[m$id]] <- ex$pred
  val_rows[[m$id]] <- data.table(
    model_id = m$id, model_label = m$label, k = attr(logLik(fit_in), "df"),
    in_logLik = as.numeric(logLik(fit_in)), in_AIC = AIC(fit_in), in_BIC = BIC(fit_in),
    in_AUC = auc_rank(md$y, pp_in), in_Brier = mean((md$y - pp_in)^2),
    oos_n = length(ok_oos), oos_events = sum(md$y[ok_oos]),
    oos_AUC = auc_rank(md$y[ok_oos], ex$pred[ok_oos]),
    oos_Brier = mean((md$y[ok_oos] - ex$pred[ok_oos])^2),
    oos_converged = sum(ex$conv[ok_oos] == 0L)
  )
}
temporal_models <- rbindlist(val_rows)
fwrite(temporal_models, file.path(OUT, "temporal_model_comparison.csv"))
print(temporal_models[, .(model_id, k, in_AIC, in_AUC, in_Brier, oos_AUC, oos_Brier)])

base_oos <- oos_store[["M1"]]
p_base_oos <- base_oos[ok_oos]; y_base_oos <- md$y[ok_oos]
stopifnot(all(is.finite(p_base_oos)), sum(y_base_oos) == 14L)
boot_oos <- boot_auc(y_base_oos, p_base_oos)
ci_oos <- quantile(boot_oos, c(0.025, 0.975), names = FALSE)
cat(sprintf("  OOS (initial %d): n=%d, events=%d, AUC=%.4f CI[%.4f, %.4f], Brier=%.5f\n",
            INIT, length(ok_oos), sum(y_base_oos), auc_rank(y_base_oos, p_base_oos),
            ci_oos[1], ci_oos[2], mean((y_base_oos - p_base_oos)^2)))

auc_uncertainty <- data.table(
  period = c("in_sample", "temporal_oos_initial60"),
  n = c(n, length(ok_oos)), events = c(n1, sum(y_base_oos)),
  auc = c(auc_in, auc_rank(y_base_oos, p_base_oos)),
  bootstrap_se = c(sd(boot_in), sd(boot_oos)),
  ci_low = c(ci_in[1], ci_oos[1]), ci_high = c(ci_in[2], ci_oos[2]),
  B = 2000L, seed = 406L
)
fwrite(auc_uncertainty, file.path(OUT, "auc_bootstrap_ci.csv"))

temporal_predictions <- data.table(
  date = md$date, y = md$y, ret = md$ret,
  pred_insample = pred$pred_prob,
  pred_oos_baseline = oos_store[["M1"]],
  pred_oos_gap = oos_store[["M_gap"]]
)
fwrite(temporal_predictions, file.path(OUT, "temporal_predictions.csv"))

# 初窗敏感性：只改训练起点，不改模型与任何超参数。
init_grid <- c(40L, 50L, 60L, 80L, 100L)
window_rows <- list()
for (ini in init_grid) {
  ok <- (ini + 1L):nrow(md)
  fit_loop <- function(formula) {
    pp <- rep(NA_real_, nrow(md)); cc <- integer(nrow(md))
    for (i in ok) {
      f <- suppressWarnings(glm(formula, data = md[1:(i - 1L)], family = binomial()))
      pp[i] <- predict(f, newdata = md[i], type = "response"); cc[i] <- as.integer(!isTRUE(f$converged))
    }
    stopifnot(all(cc[ok] == 0L), all(is.finite(pp[ok])))
    pp
  }
  pp_base <- fit_loop(y ~ lag_log_volume)
  pp_gap <- fit_loop(y ~ z_log_volume + vol_gap60)
  window_rows[[as.character(ini)]] <- data.table(
    initial_window = ini, oos_n = length(ok), oos_events = sum(md$y[ok]),
    auc_baseline = auc_rank(md$y[ok], pp_base[ok]),
    brier_baseline = mean((md$y[ok] - pp_base[ok])^2),
    auc_gap = auc_rank(md$y[ok], pp_gap[ok]),
    brier_gap = mean((md$y[ok] - pp_gap[ok])^2)
  )
}
window_sensitivity <- rbindlist(window_rows)
fwrite(window_sensitivity, file.path(OUT, "temporal_window_sensitivity.csv"))
print(window_sensitivity)

# 分段稳定性：说明总体AUC掩盖了事件簇和时期差异。
temporal_windows <- data.table(
  from = c(1L, 61L, 121L, 181L), to = c(60L, 120L, 180L, 243L)
)
temporal_windows[, `:=`(
  events = sapply(seq_len(.N), function(i) sum(md$y[from[i]:to[i]])),
  auc_baseline_insample = sapply(seq_len(.N), function(i) {
    yy <- md$y[from[i]:to[i]]; ss <- pred$pred_prob[from[i]:to[i]]
    if (sum(yy) == 0L) NA_real_ else auc_rank(yy, ss)
  })
)]
fwrite(temporal_windows, file.path(OUT, "temporal_subperiod_auc.csv"))

cat("== 4. 探索性改进：相对成交量单变量、系数与岭回归 ==\n")
rel_features <- data.table(
  feature = c("vol_gap60", "vol_z60", "vol_rz60", "vol_pct60", "amplitude_rel60", "ret_z60")
)
rel_features[, `:=`(
  univariate_AUC = sapply(feature, function(v) auc_rank(md$y, md[[v]])),
  cor_with_log_volume = sapply(feature, function(v) cor(md[[v]], md$lag_log_volume)),
  range_min = sapply(feature, function(v) min(md[[v]])),
  range_max = sapply(feature, function(v) max(md[[v]]))
)]
fwrite(rel_features, file.path(OUT, "relative_volume_candidates.csv"))

fit_gap <- suppressWarnings(glm(y ~ z_log_volume + vol_gap60, data = md, family = binomial()))
gap_coef <- as.data.table(summary(fit_gap)$coefficients, keep.rownames = "term")
setnames(gap_coef, c("term", "estimate", "std_error", "z_value", "p_value"))
fwrite(gap_coef, file.path(OUT, "candidate_gap_coefficients.csv"))
cat("  abs+vol_gap60: AIC=", AIC(fit_gap), "BIC=", BIC(fit_gap),
    "AUC=", auc_rank(md$y, fitted(fit_gap)), "\n", sep = "")
print(gap_coef)

# Ridge logistic：目标函数为负对数似然 + 0.5*lambda*||beta_slope||^2；截距不惩罚。
zcols <- c("z_log_volume", "z_volume_ratio20", "z_amplitude", "z_ret1", "z_ret5", "z_ret20",
           "z_vol20", "z_macd_dif_pct", "z_macd_hist_pct", "z_kdj_k", "z_kdj_d", "z_kdj_j",
           "z_obv_z20", "z_obv_slope20", "z_cci14")
rawcols <- sub("^z_", "lag_", zcols)
ridge_fit <- function(X, yy, lambda) {
  pp <- ncol(X); Xa <- cbind(1, X)
  init <- c(qlogis(mean(yy)), rep(0, pp))
  fn <- function(theta) {
    eta <- as.vector(Xa %*% theta)
    sum(log1p(exp(-abs(eta))) + pmax(eta, 0) - yy * eta) + 0.5 * lambda * sum(theta[-1]^2)
  }
  gr <- function(theta) {
    pr <- plogis(as.vector(Xa %*% theta))
    g <- as.vector(crossprod(Xa, pr - yy)); g[-1] <- g[-1] + lambda * theta[-1]
    g
  }
  opt <- optim(init, fn, gr, method = "BFGS", control = list(maxit = 500, reltol = 1e-10))
  list(beta = opt$par, convergence = opt$convergence)
}
lambda_grid <- c(0.01, 0.1, 0.5, 1, 2, 5, 10, 20, 50, 100)
ridge_rows <- list()
for (lam in lambda_grid) {
  fit <- ridge_fit(as.matrix(md[, ..zcols]), md$y, lam)
  if (fit$convergence != 0L) stop("Ridge in-sample did not converge at lambda=", lam)
  pr <- plogis(as.vector(cbind(1, as.matrix(md[, ..zcols])) %*% fit$beta))
  oos <- if (lam >= 0.5) {
    pp <- rep(NA_real_, nrow(md)); cc <- integer(nrow(md))
    for (i in ok_oos) {
      tr <- 1:(i - 1L)
      Xraw <- as.matrix(md[tr, ..rawcols]); mu <- colMeans(Xraw); sdv <- apply(Xraw, 2, sd)
      Xtr <- scale(Xraw, center = mu, scale = sdv)
      Xte <- sweep(sweep(as.matrix(md[i, ..rawcols]), 2, mu), 2, sdv, "/")
      ff <- ridge_fit(Xtr, md$y[tr], lam)
      pp[i] <- plogis(sum(c(1, Xte) * ff$beta)); cc[i] <- ff$convergence
    }
    if (any(cc[ok_oos] != 0L)) stop("Ridge OOS did not converge at lambda=", lam)
    list(auc = auc_rank(md$y[ok_oos], pp[ok_oos]),
         brier = mean((md$y[ok_oos] - pp[ok_oos])^2), conv = sum(cc[ok_oos] == 0L))
  } else list(auc = NA_real_, brier = NA_real_, conv = NA_integer_)
  ridge_rows[[as.character(lam)]] <- data.table(
    lambda = lam, in_AUC = auc_rank(md$y, pr), in_Brier = mean((md$y - pr)^2),
    in_converged = sum(fit$convergence == 0L),
    oos_n = length(ok_oos), oos_events = sum(md$y[ok_oos]),
    oos_AUC = oos$auc, oos_Brier = oos$brier, oos_converged = oos$conv
  )
}
ridge_validation <- rbindlist(ridge_rows)
fwrite(ridge_validation, file.path(OUT, "ridge_validation.csv"))
print(ridge_validation)

cat("== 5. 图示：ROC、CAP、阈值预算、时间外ROC与改进比较 ==\n")
COL_NAVY <- "#14213D"; COL_TEAL <- "#0F6E6E"; COL_BLUE <- "#2F6690"
COL_RED <- "#A63D40"; COL_GOLD <- "#D9A15B"; COL_GREY <- "#687280"
theme_set(theme_minimal(base_size = 12, base_family = "Microsoft YaHei"))
theme_update(
  panel.grid.minor = element_blank(),
  panel.grid.major = element_line(colour = "#E7ECF0", linewidth = 0.35),
  plot.title = element_text(face = "bold", size = 16, colour = COL_NAVY),
  plot.subtitle = element_text(colour = COL_GREY, size = 10, lineheight = 1.2),
  plot.caption = element_text(colour = COL_GREY, size = 8.5, hjust = 0),
  axis.title = element_text(colour = COL_NAVY, face = "bold"),
  legend.position = "top"
)

# 图1：ROC
roc_plot <- copy(roc[is.finite(threshold)])
ks_point <- roc_plot[threshold == ks_thr][1]
thr50 <- conf_at(y, p, 0.5)
p1 <- ggplot(roc_plot, aes(fpr, tpr)) +
  geom_abline(slope = 1, intercept = 0, linetype = "dashed", colour = COL_GREY, linewidth = 0.5) +
  geom_path(colour = COL_TEAL, linewidth = 1.05) +
  geom_point(data = ks_point, aes(fpr, tpr), inherit.aes = TRUE, shape = 21, fill = COL_GOLD, colour = "white", size = 3.2) +
  annotate("text", x = ks_point$fpr + 0.05, y = ks_point$tpr - 0.08,
           label = sprintf("约登最优点\np≥%.3f；TPR %.1f%%，FPR %.1f%%", ks_thr, 100 * ks_row$tpr, 100 * ks_row$fpr),
           hjust = 0, size = 3.1, colour = COL_NAVY, lineheight = 1.15) +
  annotate("text", x = 0.57, y = 0.30, label = sprintf("AUC = %.3f\nGini = %.3f", auc_in, 2 * auc_in - 1),
           hjust = 0, size = 4.4, fontface = "bold", colour = COL_TEAL) +
  coord_equal(xlim = c(0, 1), ylim = c(0, 1), expand = FALSE) +
  scale_x_continuous(labels = label_percent(accuracy = 1), breaks = seq(0, 1, .2)) +
  scale_y_continuous(labels = label_percent(accuracy = 1), breaks = seq(0, 1, .2)) +
  labs(title = "基线 Logit 的 ROC 曲线", subtitle = "n=243，违约18日；对角线为随机排序，台阶越靠左上排序越强",
       x = "假阳性率 FPR = FP / (FP + TN)", y = "真阳性率 TPR = TP / (TP + FN)",
       caption = "数据来源：task3/outputs/logit_predictions_insample.csv；曲线由全部观测阈值生成。AUC 是排序指标，不是准确率。")
ggsave(file.path(FIG, "fig1_roc_baseline.png"), p1, width = 9.2, height = 7.6, dpi = 180, device = "png", type = "cairo", bg = "white")

# 图2：CAP
perfect_cap <- data.table(share = c(0, 0, 1), recall = c(0, 1, 1))
cap_points <- cap[k %in% c(ceiling(.10 * n), ceiling(.20 * n))]
p2 <- ggplot(cap, aes(share, recall)) +
  geom_abline(slope = 1, intercept = 0, linetype = "dashed", colour = COL_GREY, linewidth = 0.5) +
  geom_path(data = perfect_cap, aes(share, recall), inherit.aes = FALSE,
            colour = COL_GOLD, linetype = "dotted", linewidth = 0.8) +
  geom_path(colour = COL_TEAL, linewidth = 1.05) +
  geom_point(data = cap_points, aes(share, recall), inherit.aes = TRUE,
             shape = 21, fill = COL_BLUE, colour = "white", size = 3.0) +
  annotate("text", x = cap_points$share[1] + .015, y = cap_points$recall[1] - .11,
           label = sprintf("Top 10%%：25日\n捕获7/18=38.9%%"), hjust = 0, size = 3.1, colour = COL_NAVY) +
  annotate("text", x = cap_points$share[2] + .01, y = cap_points$recall[2] - .13,
           label = sprintf("Top 20%%：49日\n捕获10/18=55.6%%"), hjust = 0, size = 3.1, colour = COL_NAVY) +
  annotate("text", x = 0.56, y = 0.31,
           label = sprintf("CAP面积 = %.3f\n随机基准 = 0.500\n归一化 AR = %.3f", cap_area, cap_ar),
           hjust = 0, size = 4.0, fontface = "bold", colour = COL_TEAL) +
  coord_equal(xlim = c(0, 1), ylim = c(0, 1), expand = FALSE) +
  scale_x_continuous(labels = label_percent(accuracy = 1), breaks = seq(0, 1, .2)) +
  scale_y_continuous(labels = label_percent(accuracy = 1), breaks = seq(0, 1, .2)) +
  labs(title = "基线 Logit 的 CAP 曲线：风险名单能捕获多少违约", subtitle = "按预测概率降序；虚线随机、点线完美、实线为基线",
       x = "高风险名单占全样本比例（按得分降序）", y = "捕获的违约占全部违约比例",
       caption = paste0("数据来源：task3/outputs/logit_predictions_insample.csv。随机CAP面积0.5；完美CAP面积1−π/2。\n",
                        "AR=(AUC_CAP−0.5)/(AUC_perfect−0.5)=0.603。"))
ggsave(file.path(FIG, "fig2_cap_baseline.png"), p2, width = 9.2, height = 7.6, dpi = 180, device = "png", type = "cairo", bg = "white")

# 图3：风险名单预算下的查全率与精确率
curve_budget <- threshold_curve[order(threshold, decreasing = TRUE)]
curve_budget[, `:=`(alert_share = alerts / n, recall = recall, precision = precision)]
long_budget <- melt(curve_budget[, .(alert_share, recall, precision)], id.vars = "alert_share",
                    variable.name = "metric", value.name = "value")
long_budget[, metric_label := factor(metric,
  levels = c("recall", "precision"),
  labels = c("捕获率 / 召回率（TPR）", "名单命中率 / 精确率"))]
abline_prev <- prev
p3 <- ggplot(long_budget, aes(alert_share, value, colour = metric_label)) +
  geom_hline(yintercept = abline_prev, linetype = "dashed", colour = COL_GOLD, linewidth = .55) +
  geom_line(linewidth = .9) +
  geom_vline(xintercept = c(.10, .20), linetype = "dotted", colour = COL_GREY, linewidth = .45) +
  annotate("text", x = .55, y = abline_prev + .022, label = sprintf("基础违约率 %.1f%%", 100 * abline_prev),
           hjust = 0, size = 3.0, colour = COL_TEAL) +
  annotate("text", x = .10, y = .04, label = "Top 10%", size = 3.0, colour = COL_GREY, angle = 90) +
  annotate("text", x = .20, y = .04, label = "Top 20%", size = 3.0, colour = COL_GREY, angle = 90) +
  scale_colour_manual(values = c("捕获率 / 召回率（TPR）" = COL_TEAL, "名单命中率 / 精确率" = COL_RED), name = NULL) +
  scale_x_continuous(labels = label_percent(accuracy = 5), breaks = seq(0, 1, .2)) +
  scale_y_continuous(labels = label_percent(accuracy = 20), breaks = seq(0, 1, .2), limits = c(0, 1.02)) +
  labs(title = "名单扩大时：捕获率上升，精确率迅速回落", subtitle = "将预测概率从高到低纳入名单；点线为 Top 10% / Top 20% 的预算位置",
       x = "名单占243个预测日的比例", y = "比例",
       caption = "精确率 = 捕获的违约日 / 被预警日数；其随机基准为违约率7.41%。风险预算阈值来自同一样本，属于回顾性决策分析。")
ggsave(file.path(FIG, "fig3_precision_recall_budget.png"), p3, width = 10.2, height = 6.2, dpi = 180, device = "png", type = "cairo", bg = "white")

# 图4：样本内 ROC vs 时间外滚动 ROC
roc_oos <- make_roc(y_base_oos, p_base_oos)
p4 <- ggplot() +
  geom_abline(slope = 1, intercept = 0, linetype = "dashed", colour = COL_GREY, linewidth = .5) +
  geom_path(data = roc[is.finite(threshold)], aes(fpr, tpr, colour = "样本内（同243日拟合）"), linewidth = .95) +
  geom_path(data = roc_oos[is.finite(threshold)], aes(fpr, tpr, colour = "扩张窗口时间外（183日）"), linewidth = .95) +
  scale_colour_manual(values = c("样本内（同243日拟合）" = COL_NAVY, "扩张窗口时间外（183日）" = COL_GOLD), name = NULL) +
  annotate("text", x = .54, y = .32, label = sprintf("样本内 AUC = %.3f", auc_in), colour = COL_NAVY, hjust = 0, size = 3.8, fontface = "bold") +
  annotate("text", x = .54, y = .22, label = sprintf("时间外 AUC = %.3f", auc_rank(y_base_oos, p_base_oos)), colour = COL_TEAL, hjust = 0, size = 3.8, fontface = "bold") +
  coord_equal(xlim = c(0, 1), ylim = c(0, 1), expand = FALSE) +
  scale_x_continuous(labels = label_percent(accuracy = 1), breaks = seq(0, 1, .2)) +
  scale_y_continuous(labels = label_percent(accuracy = 1), breaks = seq(0, 1, .2)) +
  labs(title = "时间外验证：排序力下降，但仍高于随机", subtitle = "基线只用前一交易日对数成交量；前60日训练，此后逐日扩张窗口一步预测",
       x = "假阳性率 FPR", y = "真阳性率 TPR",
       caption = "时间外183日含14次违约；样本内AUC含特征筛选后的乐观偏差，时间外仍有同一段历史内选择特征的偏差，不是独立外部验证。")
ggsave(file.path(FIG, "fig4_temporal_roc.png"), p4, width = 9.2, height = 7.6, dpi = 180, device = "png", type = "cairo", bg = "white")

# 图5：候选模型的样本内 vs 时间外 AUC
cand_plot <- melt(temporal_models[, .(model_label, in_AUC, oos_AUC)], id.vars = "model_label",
                  variable.name = "sample", value.name = "AUC")
cand_plot[, sample_label := factor(sample, levels = c("in_AUC", "oos_AUC"),
                                   labels = c("样本内 AUC", "时间外 AUC"))]
cand_plot[, model_label := factor(model_label, levels = rev(models |> sapply(`[[`, "label")))]
p5 <- ggplot(cand_plot, aes(AUC, model_label, colour = sample_label, shape = sample_label)) +
  geom_vline(xintercept = .5, linetype = "dashed", colour = COL_GREY, linewidth = .45) +
  geom_line(aes(group = model_label), colour = "#D2DCE3", linewidth = .55, show.legend = FALSE) +
  geom_point(size = 2.8, stroke = 1) +
  scale_colour_manual(values = c("样本内 AUC" = COL_NAVY, "时间外 AUC" = COL_GOLD), name = NULL) +
  scale_shape_manual(values = c(16, 17), name = NULL) +
  scale_x_continuous(limits = c(.50, .88), breaks = seq(.5, .85, .05)) +
  labs(title = "模型复杂度与 AUC：样本内变好，时间外未必", subtitle = "六种相同数据、相同训练起点规格；仅改变解释变量或函数形式",
       x = "AUC（0.5为随机排序）", y = NULL,
       caption = "样本内AIC/系数与时间外AUC均来自同一公司、同一预测年；时间外为初窗60的扩张窗口，不能替代真正的未来验证。")
ggsave(file.path(FIG, "fig5_model_comparison_auc.png"), p5, width = 10.4, height = 6.2, dpi = 180, device = "png", type = "cairo", bg = "white")

cat("== 6. 关键结果摘要 ==\n")
cat(sprintf("AUC in=%.6f, OOS=%.6f; Brier in=%.5f, OOS=%.5f\n",
            auc_in, auc_rank(y_base_oos, p_base_oos), mean((y - p)^2), mean((y_base_oos - p_base_oos)^2)))
cat(sprintf("CAP area=%.6f; AR=%.6f; KS=%.4f at %.6f\n", cap_area, cap_ar, ks_row$tpr - ks_row$fpr, ks_thr))
cat(sprintf("Best F1 threshold=%.6f, F1=%.4f; top10 alerts=%d capture=%d; top20 alerts=%d capture=%d\n",
            best_f1_row$threshold, best_f1_row$f1, ceiling(.10 * n),
            cap[k == ceiling(.10 * n)]$events, ceiling(.20 * n), cap[k == ceiling(.20 * n)]$events))
cat("输出目录：", OUT, "\n图形目录：", FIG, "\n")
