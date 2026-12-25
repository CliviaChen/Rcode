# ============================================================================
# R语言期末大作业：四题完整复现代码（单文件版）
# 内容：第1题 量化选股；第2题 日收益率统计分析；第3题 滚动Weibull VaR与违约Logit；
#       第4题 ROC/CAP、阈值决策、校准与时间外稳健性检验。
# 运行：在仓库根目录或 final_task 目录下执行
#       Rscript --vanilla final_task/all_tasks.R
# 依赖：data.table、ggplot2、scales；不依赖外部统计包。
# 说明：四个任务的原始代码直接内联在四个 local({ ... }) 块中，各自变量隔离；
#       路径根据本文件位置自动定位，依次运行即可重现四个 task*/outputs 与 figures。
# ============================================================================

args <- commandArgs(FALSE)
script_arg <- grep("^--file=", args, value = TRUE)
FINAL_ROOT <- if (length(script_arg)) {
  dirname(normalizePath(sub("^--file=", "", script_arg[1])))
} else {
  normalizePath(getwd())
}
if (!dir.exists(file.path(FINAL_ROOT, "task1"))) {
  stop("请在 final_task 中运行本脚本，或通过 Rscript 指定本文件路径。")
}
cat("\n========== 四题完整复现开始 ==========\n")

# ====================== 第 1 题 ======================
# ============================================================================
# 第1题：滚动 Rank-IC 加权八因子评分策略
# 原独立入口：Rscript --vanilla final_task/task1/run_task1.R（已内联，统一由 all_tasks.R 调用）
# 依赖：data.table, ggplot2, scales
# ============================================================================
suppressPackageStartupMessages({
  library(data.table)
  library(ggplot2)
  library(scales)
})
options(stringsAsFactors = FALSE, datatable.print.nrows = 40, warn = 1)

local({
  # 第 1 题工作路径（由单文件入口定位）
  HERE <- file.path(FINAL_ROOT, "task1")
  PROJ <- FINAL_ROOT
  RAW <- file.path(PROJ, "data_source_validation", "use_raw_final",
                 "baostock_csi300_daily_with_shares_and_main_inflow.csv")
  OUT <- file.path(HERE, "outputs")
  FIG <- file.path(HERE, "figures")
  dir.create(OUT, showWarnings = FALSE, recursive = TRUE)
  dir.create(FIG, showWarnings = FALSE, recursive = TRUE)

END_DATE <- as.IDate("2026-12-11")       # 最后卖出日；之后行情一律不进入分析
FINAL_SIGNAL <- as.IDate("2026-11-30")
BACKTEST_START <- as.IDate("2024-01-01") # 回测信号日下界（仍在2024-01-01之后取格点）
COST <- 0.001
IC_WINDOW <- 21L
GRID_STEP <- 8L

cat("== 1. 读取与检查数据 ==\n")
raw0 <- fread(RAW, na.strings = c("", "NA"), encoding = "UTF-8")
raw0[, date := as.IDate(date)]
raw0[, raw_code := code]
raw0[, code := NULL]

# 仅保留最终卖出日及之前的数据；12-11之后的行情对本报告完全不可见
dt <- copy(raw0[date <= END_DATE])
setorder(dt, stock_code, date)
dt[, `:=`(
  di = match(date, sort(unique(date))),
  stock_id = sprintf("%06d", stock_code),
  display_name = gsub("[[:space:]]+", "", stock_name)
)]
cal <- sort(unique(dt$date))
N_DAY <- length(cal)
final_di <- match(FINAL_SIGNAL, cal)
stopifnot(!is.na(final_di), cal[final_di + 9L] == END_DATE,
          !anyDuplicated(dt[, .(stock_code, date)]),
          dt[, all(diff(di) == 1L), by = stock_code]$V1 |> all())

cat("  原始行数:", nrow(raw0), "；使用行数:", nrow(dt),
    "；股票数:", uniqueN(dt$stock_code), "；交易日:", N_DAY,
    "；区间:", as.character(min(cal)), "至", as.character(max(cal)), "\n")

# ---- 八个因子（全部由原始行日/换手/股本和资金流字段构造） ----
dt[, `:=`(
  vwap = amount / volume,
  high_tr = high * close_tr / close,
  low_tr = low * close_tr / close,
  turn_eff = fifelse(tradestatus == 0L, 0, turn),
  f_ret1 = pctChg / 100,
  f_turn1 = turn,
  f_amp1 = (high - low) / preclose
)]
dt[, `:=`(
  f_ma60dist = close_tr / frollmean(close_tr, 60L, align = "right") - 1,
  f_ret10 = close_tr / shift(close_tr, 10L, type = "lag") - 1
), by = stock_code]
dt[, `:=`(
  f_amp10 = frollmax(high_tr, 10L, align = "right") /
    frollmin(low_tr, 10L, align = "right") - 1,
  f_turn10 = frollsum(turn_eff, 10L, align = "right"),
  f_inflow10 = frollsum(main_net_inflow_yuan, 10L, align = "right")
), by = stock_code]

fc <- c("f_ret1", "f_turn1", "f_ma60dist", "f_amp1",
        "f_ret10", "f_amp10", "f_turn10", "f_inflow10")
short <- c("ret1", "turn1", "ma60dist", "amp1",
           "ret10", "amp10", "turn10", "inflow10")
zcols <- paste0("z_", short)
factor_labels <- c(
  f_ret1 = "昨日收益率", f_turn1 = "昨日换手率",
  f_ma60dist = "股价与60日均线距离", f_amp1 = "昨日振幅",
  f_ret10 = "最近10日收益率", f_amp10 = "最近10日振幅",
  f_turn10 = "最近10日累计换手率", f_inflow10 = "最近10日资金净流入"
)
factor_formula <- c(
  f_ret1 = "pctChg / 100",
  f_turn1 = "turn",
  f_ma60dist = "close_tr / MA60(close_tr) - 1",
  f_amp1 = "(high - low) / preclose",
  f_ret10 = "close_tr[t] / close_tr[t-10] - 1",
  f_amp10 = "max(high_tr,10) / min(low_tr,10) - 1",
  f_turn10 = "sum(turn_eff,10); 停牌日 turn_eff=0",
  f_inflow10 = "sum(main_net_inflow_yuan,10); 不填补缺失"
)
dt[, complete8 := complete.cases(.SD), .SDcols = fc]
dt[, finite8 := rowSums(as.data.frame(lapply(.SD, is.finite))) == length(fc), .SDcols = fc]
dt[, elig := tradestatus == 1L & complete8 & finite8]
dt[, cap := vwap * as.numeric(total_share)]

# ---- 未来 8 个交易日持有收益标签：t+2 收盘买入，t+9 收盘卖出 ----
dt[, `:=`(
  label = shift(close_tr, 9L, type = "lead") / shift(close_tr, 2L, type = "lead") - 1,
  entry_ts = shift(tradestatus, 2L, type = "lead"),
  exit_ts = shift(tradestatus, 9L, type = "lead")
), by = stock_code]
dt[, label_ok := is.finite(label) & entry_ts == 1L & exit_ts == 1L]

cat("== 2. 日度 Rank-IC ==\n")
ic <- dt[elig == TRUE & label_ok == TRUE, {
  out <- c(list(n = .N),
           lapply(fc, function(v) cor(get(v), label, method = "spearman")))
  setNames(out, c("n", fc))
}, by = di]
setorder(ic, di)
ic <- ic[n >= 30L]
ic[, date := cal[di]]
stopifnot(!anyNA(ic[, ..fc]))
cat("  IC 交易日:", nrow(ic), "；", as.character(min(ic$date)), "至",
    as.character(max(ic$date)), "；含未来标签的日期只用于事后评价\n")

get_w <- function(tdi) {
  a <- ic[di <= tdi - 9L]
  if (nrow(a) < IC_WINDOW) return(NULL)
  colMeans(as.matrix(tail(a, IC_WINDOW)[, ..fc]))
}

signal_grid <- seq(final_di, 1L, by = -GRID_STEP)
has_w <- vapply(signal_grid, function(x) !is.null(get_w(x)), logical(1))
first_valid_di <- min(signal_grid[has_w])
cat("  首个可用于打分的信号日:", as.character(cal[first_valid_di]),
    "；全部权重可用信号数:", sum(has_w), "\n")

# 主回测：2024-01-01之后的完整八交易日格点（包含因数据缺失而空仓的槽位）
sched_signals <- sort(signal_grid[cal[signal_grid] >= BACKTEST_START])
schedules <- data.table(
  slot_id = seq_along(sched_signals),
  signal_di = sched_signals,
  signal_date = cal[sched_signals],
  entry_di = sched_signals + 2L,
  exit_di_sched = sched_signals + 9L
)
schedules[, `:=`(entry_date = cal[entry_di], exit_date_sched = cal[exit_di_sched])]
stopifnot(nrow(schedules) == 88L, all(schedules[, .N, by = entry_di]$N == 1L))
cat("  主回测槽位:", nrow(schedules), "；首信号", as.character(min(schedules$signal_date)),
    "；末信号", as.character(max(schedules$signal_date)), "\n")

# ---- 打分函数：只在信号日可交易的股票池内做当天横截面标准正态分数 ----
score_one <- function(tdi, w) {
  x <- copy(dt[di == tdi & elig == TRUE])
  if (nrow(x) < 30L) return(NULL)
  Z <- matrix(NA_real_, nrow(x), length(fc), dimnames = list(NULL, zcols))
  for (j in seq_along(fc)) {
    r <- rank(x[[fc[j]]], ties.method = "average")
    Z[, j] <- qnorm((r - 0.5) / nrow(x))
    set(x, j = paste0("z_", short[j]), value = Z[, j])
  }
  x[, `:=`(
    score = as.vector(Z %*% w),
    pred_rank = frank(-as.vector(Z %*% w), ties.method = "first"),
    n_eligible = .N
  )]
  x[, is_top := pred_rank <= floor(0.2 * .N)]
  list(scores = x[], Z = Z)
}

w_list <- vector("list", nrow(schedules))
scores_list <- vector("list", nrow(schedules))
targets_top <- vector("list", nrow(schedules))
for (i in seq_len(nrow(schedules))) {
  tdi <- schedules$signal_di[i]
  w <- get_w(tdi)
  w_list[i] <- list(w)
  res <- if (!is.null(w)) score_one(tdi, w) else NULL
  if (is.null(res)) {
    cat("    槽位", i, as.character(schedules$signal_date[i]),
        "：无可用因子截面，空仓\n")
    next
  }
  sc <- res$scores
  scores_list[[i]] <- sc
  tt <- sc[is_top == TRUE][order(pred_rank)]
  targets_top[[i]] <- tt[, c("stock_code", "stock_id", "stock_name", "display_name",
                              "score", "pred_rank", zcols), with = FALSE]
  if (i %% 20L == 0L) cat("    已打分", i, "/", nrow(schedules), "\n")
}

weight_cols <- paste0("w_", short)
w_hist <- rbindlist(lapply(seq_len(nrow(schedules)), function(i) {
  tmp <- data.table(signal_date = schedules$signal_date[i])
  w <- w_list[[i]]
  for (j in seq_along(short)) {
    set(tmp, j = paste0("w_", short[j]), value = if (is.null(w)) NA_real_ else unname(w[j]))
  }
  tmp
}))
fwrite(w_hist, file.path(OUT, "factor_weights_history.csv"))

wfinal <- w_list[[nrow(schedules)]]
stopifnot(!is.null(wfinal), schedules$signal_date[nrow(schedules)] == FINAL_SIGNAL)

score_panel <- rbindlist(scores_list, use.names = TRUE, fill = TRUE)
score_panel[, signal_date := cal[di]]
fwrite(score_panel[, c("signal_date", "stock_code", "stock_id", "stock_name",
                       "display_name", fc, zcols, "score", "pred_rank",
                       "is_top", "n_eligible"), with = FALSE],
       file.path(OUT, "all_signal_scores.csv"))

final_scores <- score_panel[signal_date == FINAL_SIGNAL]
stopifnot(nrow(final_scores) == 300L, sum(final_scores$is_top) == 60L)
final_scores[, `:=`(signal_rank = pred_rank)]
cat("  最终信号日:", as.character(FINAL_SIGNAL), "；可投资股票",
    nrow(final_scores), "；入选", sum(final_scores$is_top), "\n")

# ---- 生成通用“候选组合”：t 日选股，t+2 把当日不能买入者剔除并归一化权重 ----
make_lots <- function(targets, mode = c("cap", "equal"), label = "") {
  mode <- match.arg(mode)
  lots <- vector("list", nrow(schedules))
  for (i in seq_len(nrow(schedules))) {
    tt <- targets[[i]]
    if (is.null(tt) || !nrow(tt)) next
    edi <- schedules$entry_di[i]
    xdi <- schedules$exit_di_sched[i]
    ent <- dt[di == edi, .(
      stock_code, entry_price = close_tr, entry_vwap = vwap, entry_close = close,
      entry_ts = tradestatus, entry_ST = isST, entry_amount = amount, entry_cap = cap
    )]
    m <- merge(copy(tt), ent, by = "stock_code", all.x = TRUE, sort = FALSE)
    m <- m[entry_ts == 1L & is.finite(entry_price) & entry_price > 0 &
             is.finite(entry_cap) & entry_cap > 0]
    if (!nrow(m)) next
    if (mode == "cap") m[, w := entry_cap / sum(entry_cap)] else m[, w := 1 / .N]
    m[, exit_di_actual := vapply(stock_code, function(sid) {
      z <- dt[stock_code == sid & di >= xdi & tradestatus == 1L]
      if (!nrow(z)) NA_integer_ else min(z$di)
    }, integer(1))]
    if (anyNA(m$exit_di_actual)) stop(label, ": 持仓到数据末尾仍未复盘，无法估值")
    m[, `:=`(
      slot_id = i, lot_id = i,
      signal_di = schedules$signal_di[i],
      signal_date = schedules$signal_date[i],
      entry_di = edi, exit_di_sched = xdi
    )]
    lots[[i]] <- m[]
  }
  ans <- rbindlist(lots, use.names = TRUE, fill = TRUE)
  setattr(ans, "label", label)
  ans
}

# 共同使用的信号日全集；无效槽位留空（目标为 NULL）
targets_eqtop <- targets_top
targets_univ_eq <- vector("list", nrow(schedules))
targets_univ_cap <- vector("list", nrow(schedules))
for (i in seq_len(nrow(schedules))) {
  sc <- scores_list[[i]]
  if (is.null(sc)) next
  targets_eqtop[[i]] <- targets_top[[i]][, .(stock_code, stock_id, stock_name, display_name)]
  targets_univ_eq[[i]] <- sc[, .(stock_code, stock_id, stock_name, display_name)]
  targets_univ_cap[[i]] <- sc[, .(stock_code, stock_id, stock_name, display_name)]
}
lots_strategy <- make_lots(targets_top, "cap", "strategy")
lots_top_eq <- make_lots(targets_eqtop, "equal", "top_equal")
lots_univ_eq <- make_lots(targets_univ_eq, "equal", "universe_equal")
lots_univ_cap <- make_lots(targets_univ_cap, "cap", "universe_cap")
cat("  已打分槽位:", sum(!vapply(scores_list, is.null, logical(1))),
    "；有可买入选股的槽位:", uniqueN(lots_strategy$lot_id), "\n")
lost_slots <- setdiff(which(!vapply(scores_list, is.null, logical(1))), unique(lots_strategy$lot_id))
if (length(lost_slots)) {
  cat("  以下槽位打分后全部候选在入场日不可买：\n")
  print(schedules[lost_slots])
}
stopifnot(uniqueN(lots_strategy$lot_id) == sum(!vapply(scores_list, is.null, logical(1))),
          uniqueN(lots_strategy$lot_id) <= nrow(schedules),
          uniqueN(lots_strategy$lot_id) > 0L)
cat("  实际可投资槽位:", uniqueN(lots_strategy$lot_id),
    "；空仓槽位:", nrow(schedules) - uniqueN(lots_strategy$lot_id), "\n")

# ---- 记录可交易性/停牌处理 ----
sel_diag <- rbindlist(lapply(seq_len(nrow(schedules)), function(i) {
  tt <- targets_top[[i]]
  if (is.null(tt) || !nrow(tt)) return(NULL)
  edi <- schedules$entry_di[i]
  xdi <- schedules$exit_di_sched[i]
  ee <- dt[di == edi & stock_code %in% tt$stock_code,
           .(stock_code, entry_ts = tradestatus, entry_cap = cap)]
  xx <- dt[di == xdi & stock_code %in% tt$stock_code,
           .(stock_code, exit_ts = tradestatus)]
  z <- merge(copy(tt), ee, by = "stock_code", all.x = TRUE, sort = FALSE)
  z <- merge(z, xx, by = "stock_code", all.x = TRUE, sort = FALSE)
  z[, `:=`(slot_id = i, signal_date = schedules$signal_date[i],
           entry_date = cal[edi], exit_date_sched = cal[xdi])]
  z[]
}))
susp_events <- sel_diag[(!is.na(entry_ts) & entry_ts == 0L) |
                          (!is.na(exit_ts) & exit_ts == 0L)]
if (nrow(susp_events)) {
  susp_events[, actual_exit_date := vapply(seq_len(.N), function(k) {
    as.character(cal[min(dt[stock_code == susp_events$stock_code[k] &
                              di >= schedules$exit_di_sched[susp_events$slot_id[k]] &
                              tradestatus == 1L]$di)])
  }, character(1))]
}
fwrite(susp_events, file.path(OUT, "tradability_events.csv"))
cat("  入选后在买入日停牌/卖出日停牌的记录数:", nrow(susp_events), "\n")

# ============================================================================
# 3. 每日实值组合引擎（含实际停牌持有限制与现金再投资）
# ============================================================================
run_engine <- function(lots, end_di, name) {
  px <- setNames(dt$close_tr, paste(dt$stock_code, dt$di, sep = "_"))
  start_di <- min(schedules$entry_di) - 1L
  stopifnot(start_di >= 1L, end_di <= N_DAY)
  n <- end_di - start_di + 1L
  nav <- rep(NA_real_, n)
  cash_vec <- rep(NA_real_, n)
  hold_vec <- rep(NA_real_, n)
  nav[1] <- 1
  cash_vec[1] <- 1
  hold_vec[1] <- 0
  cash <- 1
  holdings <- data.table(
    lot_id = integer(), stock_code = integer(), shares = numeric(),
    exit_di_actual = integer(), entry_di = integer(),
    entry_price = numeric(), buy_notional = numeric()
  )
  entry_trades <- list()
  exit_trades <- list()
  lot_book <- unique(lots[, .(
    lot_id, slot_id, signal_di, signal_date, entry_di,
    entry_date = cal[entry_di], sched_exit_date = schedules$exit_date_sched[slot_id],
    cash_alloc = NA_real_, buy_notional = NA_real_, buy_fee = NA_real_
  )])

  for (d in (start_di + 1L):end_di) {
    # 3.1 卖出：到期可卖者今日收盘成交；停牌者仍在 holdings，延迟到复盘首日
    ex <- holdings[exit_di_actual == d]
    if (nrow(ex)) {
      px_ex <- px[paste(ex$stock_code, d, sep = "_")]
      if (anyNA(px_ex)) stop(name, ": 有持仓退出日缺少收盘价")
      gross <- ex$shares * px_ex
      fee <- gross * COST
      net <- gross - fee
      cash <- cash + sum(net)
      exit_trades[[length(exit_trades) + 1L]] <- data.table(
        lot_id = ex$lot_id, stock_code = ex$stock_code,
        exit_di = d, exit_date = cal[d], shares = ex$shares,
        gross_proceeds = gross, exit_fee = fee, net_proceeds = net
      )
      holdings <- holdings[exit_di_actual != d]
    }

    # 3.2 买入：当日所有可用现金只投入当日新组合，已冻结旧仓不卖
    ent_ids <- unique(lots$lot_id[lots$entry_di == d])
    if (length(ent_ids)) {
      if (length(ent_ids) != 1L) stop("同一天出现多个新组合，需人工检查")
      lid <- ent_ids[1]
      z <- copy(lots[lot_id == lid])
      if (cash <= 0) stop(name, ": 买入日无现金")
      C0 <- cash
      notional <- C0 * (1 - COST)
      z[, buy_notional := notional * w]
      z[, shares := buy_notional / entry_price]
      if (any(!is.finite(z$shares))) stop(name, ": 买入股数非有限")
      holdings <- rbind(holdings, z[, .(
        lot_id, stock_code, shares, exit_di_actual, entry_di,
        entry_price, buy_notional
      )])
      lot_book[lot_id == lid, `:=`(
        cash_alloc = C0, buy_notional = notional, buy_fee = C0 * COST
      )]
      entry_trades[[length(entry_trades) + 1L]] <- z[, .(
        lot_id, stock_code, entry_di = d, entry_date = cal[d],
        entry_price, w, buy_notional, shares, exit_di_actual,
        exit_date_actual = cal[exit_di_actual]
      )]
      cash <- 0
    }

    # 3.3 收盘估值：停牌股沿用数据中的最近收盘价，不制造成交
    hv <- if (nrow(holdings)) {
      sum(holdings$shares * px[paste(holdings$stock_code, d, sep = "_")])
    } else 0
    if (!is.finite(hv)) stop(name, ": 估值日缺少持仓价格，日期 ", as.character(cal[d]))
    nav[d - start_di + 1L] <- cash + hv
    cash_vec[d - start_di + 1L] <- cash
    hold_vec[d - start_di + 1L] <- hv
  }
  if (nrow(holdings)) stop(name, ": 引擎结束时仍有持仓")
  exits <- rbindlist(exit_trades)
  entries <- rbindlist(entry_trades)
  agg <- exits[, .(
    gross_proceeds = sum(gross_proceeds), exit_fee = sum(exit_fee),
    net_proceeds = sum(net_proceeds), n_positions = uniqueN(stock_code),
    last_exit_date = max(exit_date)
  ), by = lot_id]
  lot_book <- merge(lot_book, agg, by = "lot_id", all.x = TRUE, sort = FALSE)
  lot_book[, net_return := net_proceeds / cash_alloc - 1]
  daily <- data.table(
    date = cal[start_di:end_di], nav = nav, cash = cash_vec,
    holdings_value = hold_vec
  )
  daily[, drawdown := nav / cummax(nav) - 1]
  list(daily = daily, lot_book = lot_book, entries = entries, exits = exits,
       name = name, start_di = start_di, end_di = end_di)
}

global_end_di <- max(lots_strategy$exit_di_actual, lots_top_eq$exit_di_actual,
                     lots_univ_eq$exit_di_actual, lots_univ_cap$exit_di_actual)
cat("== 3. 日度回测引擎：终点", as.character(cal[global_end_di]), "==\n")
engines <- list(
  strategy = run_engine(lots_strategy, global_end_di, "策略：前20%市值加权"),
  top_equal = run_engine(lots_top_eq, global_end_di, "前20%等权"),
  universe_equal = run_engine(lots_univ_eq, global_end_di, "全员等权"),
  universe_cap = run_engine(lots_univ_cap, global_end_di, "全员市值加权")
)

nav_wide <- Reduce(function(a, b) merge(a, b, by = "date", all = TRUE, sort = TRUE),
                   lapply(names(engines), function(nm) {
                     d <- engines[[nm]]$daily[, .(date, nav, drawdown)]
                     setnames(copy(d), c("nav", "drawdown"),
                              c(paste0(nm, "_nav"), paste0(nm, "_dd")))
                   }))
nav_wide[, strategy_ret := strategy_nav / shift(strategy_nav) - 1]
nav_wide[, top_equal_ret := top_equal_nav / shift(top_equal_nav) - 1]
nav_wide[, universe_equal_ret := universe_equal_nav / shift(universe_equal_nav) - 1]
nav_wide[, universe_cap_ret := universe_cap_nav / shift(universe_cap_nav) - 1]
fwrite(nav_wide, file.path(OUT, "daily_nav.csv"))

# ---- 核心指标 ----
calc_metrics <- function(engine) {
  daily <- engine$daily
  nav <- daily$nav
  r <- diff(nav) / head(nav, -1)
  N <- length(r)
  total <- tail(nav, 1) / head(nav, 1) - 1
  ann <- (1 + total)^(252 / N) - 1
  trough_i <- which.min(daily$drawdown)
  peak_i <- max(which(nav[seq_len(trough_i)] == max(nav[seq_len(trough_i)])))
  data.table(
    portfolio = engine$name,
    start_date = as.character(daily$date[1]), end_date = as.character(tail(daily$date, 1)),
    n_daily_returns = N,
    total_return = total, annualized_return = ann,
    annualized_vol = sd(r) * sqrt(252),
    sharpe = mean(r) / sd(r) * sqrt(252),
    max_drawdown = min(daily$drawdown), calmar = ann / abs(min(daily$drawdown)),
    peak_date = as.character(daily$date[peak_i]),
    trough_date = as.character(daily$date[trough_i]),
    daily_mean = mean(r), daily_sd = sd(r),
    positive_day_share = mean(r > 0),
    final_nav = tail(nav, 1)
  )
}
metrics <- rbindlist(lapply(engines, calc_metrics))
metrics[, portfolio_key := names(engines)]
fwrite(metrics, file.path(OUT, "performance_summary.csv"))
cat("  核心指标已写入 performance_summary.csv\n")
print(metrics[, .(portfolio, total_return, annualized_return, annualized_vol,
                   sharpe, max_drawdown, calmar)])

# ---- 分年度收益 ----
year_returns <- rbindlist(lapply(names(engines), function(nm) {
  d <- copy(engines[[nm]]$daily)
  d[, ret := nav / shift(nav) - 1]
  d[-1, .(portfolio = engines[[nm]]$name, return = prod(1 + ret) - 1),
    by = .(calendar_year = year(date))]
}))
fwrite(year_returns, file.path(OUT, "calendar_year_returns.csv"))

# ---- 超额收益回归（日收益，年化alpha未年化rf=0） ----
reg_data <- nav_wide[-1]
regn <- list()
for (b in c("universe_equal", "universe_cap")) {
  y <- reg_data[[paste0("strategy_ret")]]
  x <- reg_data[[paste0(b, "_ret")]]
  ok <- is.finite(y) & is.finite(x)
  fit <- lm(y[ok] ~ x[ok])
  s <- summary(fit)
  regn[[b]] <- data.table(
    benchmark = b, alpha_daily = coef(fit)[1], beta = coef(fit)[2],
    alpha_annualized = coef(fit)[1] * 252,
    alpha_t = coef(s)[1, 3], alpha_p = coef(s)[1, 4],
    beta_t = coef(s)[2, 3], r_squared = s$r.squared,
    corr = cor(y[ok], x[ok]), n = sum(ok)
  )
}
alpha_beta <- rbindlist(regn)
fwrite(alpha_beta, file.path(OUT, "alpha_beta.csv"))

# ---- 各组合的分年度收益透视，便于报告 ----------
yr_wide <- dcast(year_returns, calendar_year ~ portfolio, value.var = "return")
fwrite(yr_wide, file.path(OUT, "calendar_year_returns_wide.csv"))

# ---- 全部槽位与每期净值收益、成交流水 ----
slot_status <- copy(schedules)
slot_status[, valid := vapply(seq_len(.N), function(i) {
  !is.null(scores_list[[i]])
}, logical(1))]
slot_status[, invested := slot_id %in% lots_strategy$lot_id]
slot_status[, status := fifelse(invested, "已建仓",
                                fifelse(valid, "无目标（空仓）", "因子缺失（空仓）"))]
slot_status[, n_eligible := vapply(signal_di, function(x) sum(dt$di == x & dt$elig), integer(1))]
slot_status <- merge(slot_status,
                     engines$strategy$lot_book[, .(slot_id, cash_alloc, net_return,
                                                   buy_fee, exit_fee, net_proceeds,
                                                   last_exit_date)],
                     by = "slot_id", all.x = TRUE, sort = FALSE)
fwrite(slot_status, file.path(OUT, "backtest_periods.csv"))

entry_audit <- engines$strategy$entries
exit_audit <- engines$strategy$exits
fwrite(entry_audit, file.path(OUT, "trades_entry.csv"))
fwrite(exit_audit, file.path(OUT, "trades_exit.csv"))

# ---- 停牌与缺失披露 ----
miss_days <- dt[, .(n_stock = .N, n_missing_inflow = sum(is.na(main_net_inflow_yuan)),
                    n_trading = sum(tradestatus == 1L)), by = date]
miss_events <- miss_days[n_missing_inflow >= 100L]
fwrite(miss_events, file.path(OUT, "inflow_missing_days.csv"))
data_audit <- data.table(
  item = c("原始数据行数", "原始股票数", "原始交易日数", "分析使用行数",
           "分析使用交易日数", "分析区间", "最终信号日", "最终买入日", "最终卖出日",
           "单边交易成本", "IC窗口(可计算交易日)", "主回测槽位", "实际建仓槽位"),
  value = c(nrow(raw0), uniqueN(raw0$stock_code), uniqueN(raw0$date), nrow(dt),
            N_DAY, paste(as.character(range(cal)), collapse = " 至 "),
            as.character(FINAL_SIGNAL), as.character(cal[final_di + 2L]), as.character(END_DATE),
            as.character(COST), as.character(IC_WINDOW), as.character(nrow(schedules)),
            as.character(uniqueN(lots_strategy$lot_id)))
)
fwrite(data_audit, file.path(OUT, "data_audit.csv"))

cat("== 4. 最终信号组合 ==\n")
final_lot <- lots_strategy[signal_di == final_di]
cat("  最终持仓行数:", nrow(final_lot), "；列：", paste(names(final_lot), collapse = ", "), "\n")
final_lot[, exit_price := dt$close_tr[match(paste(stock_code, final_di + 9L),
                                           paste(dt$stock_code, dt$di))]]
final_lot[, gross_return := exit_price / entry_price - 1]
final_lot[, contribution := w * gross_return]
setorder(final_lot, pred_rank)
final_lot[, cap_yi := entry_cap / 1e8]
final_portfolio <- final_lot[, .(
  signal_date, stock_code, stock_id, stock_name, display_name, signal_rank = pred_rank,
  score, z_ret1, z_turn1, z_ma60dist, z_amp1, z_ret10, z_amp10, z_turn10, z_inflow10,
  w, cap_yi, entry_vwap, entry_price, exit_price, gross_return, contribution
)]
fwrite(final_portfolio, file.path(OUT, "final_portfolio_top20pct.csv"))

final_gross <- sum(final_lot$contribution)
final_net <- (1 - COST)^2 * (1 + final_gross) - 1
final_stock_ret <- final_lot[, .(
  stock_code, stock_id, display_name, signal_rank = pred_rank, score, w, gross_return,
  contribution, cap_yi
)]
setorder(final_stock_ret, -contribution)
fwrite(final_stock_ret, file.path(OUT, "final_period_contribution.csv"))

final_profile <- data.table(
  metric = c("n_stocks", "top10_weight", "top20_weight", "max_weight", "hhi", "effective_n",
             "final_gross_return", "final_net_return", "mean_score"),
  value = c(nrow(final_lot), sum(head(final_lot$w[order(final_lot$pred_rank)], 10)),
            sum(head(final_lot$w[order(final_lot$pred_rank)], 20)), max(final_lot$w),
            sum(final_lot$w^2), 1 / sum(final_lot$w^2),
            final_gross, final_net, mean(final_lot$score))
)
fwrite(final_profile, file.path(OUT, "final_portfolio_profile.csv"))
cat("  最终组合毛收益:", sprintf("%.4f%%", 100 * final_gross),
    "；扣双边费后:", sprintf("%.4f%%", 100 * final_net),
    "；最大权重:", sprintf("%.2f%%", 100 * max(final_lot$w)), "\n")

# 校验：最终一期单独计算的净收益 == 日度净值在该窗口的涨幅
dstr <- engines$strategy$daily
nv_pre_entry <- dstr[date == cal[final_di + 1L]]$nav
nv_exit <- dstr[date == END_DATE]$nav
stopifnot(length(nv_pre_entry) == 1L,
          abs((nv_exit / nv_pre_entry - 1) - final_net) < 1e-9,
          abs(sum(final_lot$w) - 1) < 1e-10,
          nrow(final_lot) == 60L)

# ---- 因子权重与因子评价 ----
final_weights <- data.table(
  factor = fc, short = short, label = unname(factor_labels[fc]),
  formula = unname(factor_formula[fc]),
  final_weight = as.numeric(wfinal),
  mean_weight = colMeans(w_hist[, ..weight_cols], na.rm = TRUE),
  pct_negative_weight = colMeans(w_hist[, ..weight_cols] < 0, na.rm = TRUE)
)
fwrite(final_weights, file.path(OUT, "factor_weights_summary.csv"))

ic_eval <- ic[date >= as.Date("2024-01-01") & date <= FINAL_SIGNAL]
ic_summary <- rbindlist(lapply(seq_along(fc), function(j) {
  v <- ic_eval[[fc[j]]]
  data.table(
    factor = fc[j], short = short[j], label = unname(factor_labels[fc[j]]),
    mean_rank_ic = mean(v), sd_rank_ic = sd(v),
    positive_ic_share = mean(v > 0),
    ic_t = mean(v) / (sd(v) / sqrt(length(v))), n_ic_days = length(v),
    mean_abs_ic = mean(abs(v)),
    long_short_spread = NA_real_
  )
}))

# 全样本日度IC描述（含预热期），只作描述
ic_full <- rbindlist(lapply(seq_along(fc), function(j) {
  v <- ic[[fc[j]]]
  data.table(factor = fc[j], short = short[j], mean_rank_ic_full = mean(v),
             positive_share_full = mean(v > 0), n_days_full = length(v))
}))
ic_summary <- merge(ic_summary, ic_full, by = c("factor", "short"), all.x = TRUE)
fwrite(ic_summary, file.path(OUT, "ic_summary.csv"))

# 复合评分与已实现持有收益的横截面相关性（只用于评价，不进入权重）
label_panel <- dt[, .(signal_date = date, stock_code, label, label_ok, cap)]
score_only_cols <- setdiff(names(score_panel), c("label", "label_ok", "cap"))
eval_panel <- merge(score_panel[, ..score_only_cols], label_panel,
                    by = c("signal_date", "stock_code"), all.x = TRUE)
eval_ok <- eval_panel[label_ok == TRUE]
score_ic <- eval_ok[, .(score_ic = cor(score, label, method = "spearman"), n = .N),
                    by = signal_date]
fwrite(score_ic, file.path(OUT, "score_rank_ic_by_period.csv"))

# 五分位组合：按每日综合得分等分，得到毛持有期收益；仅作信号单调性检验
eval_ok[, quintile := as.integer(ceiling(5L * frank(score, ties.method = "first") / .N)),
        by = signal_date]
quintile_raw <- eval_ok[, .(mean_return = mean(label), n = .N),
                        by = .(signal_date, quintile)]
quintile_summary <- quintile_raw[, .(
  n_periods = .N, mean_return = mean(mean_return),
  sd_period_return = sd(mean_return),
  positive_period_share = mean(mean_return > 0)
), by = quintile]
quintile_summary[, quintile := factor(quintile, levels = 1:5,
                                      labels = c("Q1 最低分", "Q2", "Q3", "Q4", "Q5 最高分"))]
fwrite(quintile_summary, file.path(OUT, "quintile_returns.csv"))

# 组合因子暴露：当天 z 分数在入选组中的均值（全样本平均、最终信号）
tilt_by_date <- eval_panel[is_top == TRUE, lapply(.SD, mean), by = signal_date, .SDcols = zcols]
tilt_summary <- rbindlist(lapply(seq_along(zcols), function(j) {
  data.table(
    factor = fc[j], short = short[j], label = unname(factor_labels[fc[j]]),
    mean_top_z_final = mean(final_scores[is_top == TRUE][[zcols[j]]]),
    mean_top_z_all = mean(tilt_by_date[[zcols[j]]], na.rm = TRUE),
    mean_all_z_final = mean(final_scores[[zcols[j]]])
  )
}))
fwrite(tilt_summary, file.path(OUT, "factor_tilts.csv"))

fwrite(score_ic, file.path(OUT, "score_rank_ic_by_period.csv"))

# ---- 最终IC窗口明细（可审计） ----
ic_window <- tail(ic[di <= final_di - 9L], IC_WINDOW)
fwrite(ic_window, file.path(OUT, "final_ic_window.csv"))

# ============================================================================
# 5. 图：累积净值、回撤、最终权重、IC、五分位
# ============================================================================
cat("== 5. 绘图 ==\n")
theme_set(theme_minimal(base_size = 12, base_family = "Microsoft YaHei"))
theme_update(panel.grid.minor = element_blank(),
             plot.title = element_text(face = "bold", size = 16),
             plot.subtitle = element_text(colour = "grey30"),
             legend.position = "top")
pal <- c(strategy = "#A63D40", universe_equal = "#2F6690",
         universe_cap = "#3A7D44", top_equal = "#D48C2F")

nav_plot <- melt(nav_wide[, .(date, strategy_nav, top_equal_nav, universe_equal_nav,
                              universe_cap_nav)],
                 id.vars = "date", variable.name = "series", value.name = "nav")
nav_plot[, series := factor(series, levels = c("strategy_nav", "top_equal_nav",
                                                "universe_cap_nav", "universe_equal_nav"),
                            labels = c("策略（前20%·市值加权）", "前20%·等权",
                                       "全员·市值加权", "全员·等权"))]
p1 <- ggplot(nav_plot, aes(date, nav, colour = series)) +
  geom_line(linewidth = 0.8) +
  scale_colour_manual(values = c(pal[["strategy"]], pal[["top_equal"]],
                                 pal[["universe_cap"]], pal[["universe_equal"]]),
                      name = NULL) +
  scale_x_date(date_breaks = "4 months", date_labels = "%Y-%m", expand = expansion(mult = c(.01, .03))) +
  labs(title = "策略与对比组合的累积净值（含双边各0.1%成本）",
       subtitle = "起点2024-01-12=1.00；终点2026-12-11；策略与对比组合采用相同成交日程",
       x = NULL, y = "净值（元/初始1元）") +
  theme(axis.text.x = element_text(angle = 0))
ggsave(file.path(FIG, "fig1_cumulative_wealth.png"), p1, width = 10.5, height = 6.3,
       dpi = 180, device = "png", type = "cairo", bg = "white")

dd_plot <- melt(nav_wide[, .(date, strategy_dd, top_equal_dd,
                              universe_equal_dd, universe_cap_dd)],
                id.vars = "date", variable.name = "series", value.name = "dd")
dd_plot[, series := factor(series,
                           levels = c("strategy_dd", "top_equal_dd",
                                      "universe_equal_dd", "universe_cap_dd"),
                           labels = c("策略（前20%·市值加权）", "前20%·等权",
                                      "全员·市值加权", "全员·等权"))]
p2 <- ggplot(dd_plot, aes(date, dd, colour = series)) +
  geom_line(linewidth = 0.65, alpha = 0.85) +
  scale_colour_manual(values = c(pal[["strategy"]], pal[["top_equal"]],
                                 pal[["universe_equal"]], pal[["universe_cap"]]), name = NULL) +
  scale_y_continuous(labels = percent_format(accuracy = 1)) +
  scale_x_date(date_breaks = "4 months", date_labels = "%Y-%m") +
  labs(title = "净值回撤（日度收盘口径）",
       subtitle = "回撤 = 当日收盘净值 / 历史最高收盘净值 - 1；红线下方面积仅为视觉辅助",
       x = NULL, y = "回撤") +
  geom_area(data = dd_plot[series == "策略（前20%·市值加权）"],
            aes(date, dd), fill = pal[["strategy"]], alpha = 0.10, inherit.aes = FALSE) +
  theme(axis.text.x = element_text(angle = 0))
ggsave(file.path(FIG, "fig2_drawdown.png"), p2, width = 10.5, height = 6.0,
       dpi = 180, device = "png", type = "cairo", bg = "white")

top20plot <- final_portfolio[order(signal_rank)][1:20]
top20plot[, label := factor(display_name, levels = rev(display_name))]
top20plot[, tier := fifelse(signal_rank <= 10, "前10名", "第11–20名")]
p3 <- ggplot(top20plot, aes(w, label, fill = tier)) +
  geom_col(width = 0.72) +
  geom_text(aes(label = percent(w, accuracy = .01)), hjust = -0.08, size = 3.1, family = "Microsoft YaHei") +
  scale_x_continuous(labels = percent_format(accuracy = 1),
                     expand = expansion(mult = c(0, .23))) +
  scale_fill_manual(values = c("前10名" = "#A63D40", "第11–20名" = "#D9A15B"), name = NULL) +
  labs(title = "最终组合权重最大的20只股票（2026-12-02收盘建仓）",
       subtitle = "按12-02总市值（成交均价×总股本）加权；全组合60只，权重合计100%",
       x = "组合权重", y = NULL) +
  theme(panel.grid.major.y = element_blank(),
        plot.title = element_text(size = 15))
ggsave(file.path(FIG, "fig3_final_weights.png"), p3, width = 9.2, height = 7.2,
       dpi = 180, device = "png", type = "cairo", bg = "white")

ic_plot <- copy(ic_summary)
ic_plot[, label := factor(label, levels = rev(label))]
p4 <- ggplot(ic_plot, aes(mean_rank_ic, label, fill = mean_rank_ic > 0)) +
  geom_col(width = 0.65) +
  geom_vline(xintercept = 0, colour = "grey30", linewidth = 0.35) +
  geom_text(aes(label = sprintf("%.3f", mean_rank_ic),
                hjust = ifelse(mean_rank_ic > 0, -0.15, 1.15)),
            size = 3.4, family = "Microsoft YaHei") +
  scale_fill_manual(values = c("TRUE" = "#3A7D44", "FALSE" = "#A63D40"), guide = "none") +
  scale_x_continuous(expand = expansion(mult = c(.20, .25))) +
  labs(title = "八个因子的日度 Rank-IC 均值（2024-01-05 至 2026-11-30）",
       subtitle = "Rank-IC 为因子值与未来 t+2→t+9 持有期收益的Spearman相关；描述性证据",
       x = "平均 Rank-IC", y = NULL)
ggsave(file.path(FIG, "fig4_factor_ic.png"), p4, width = 9.2, height = 5.8,
       dpi = 180, device = "png", type = "cairo", bg = "white")

qplotdata <- copy(quintile_summary)
p5 <- ggplot(qplotdata, aes(quintile, mean_return, fill = quintile)) +
  geom_col(width = 0.66) +
  geom_hline(yintercept = 0, colour = "grey30", linewidth = 0.35) +
  geom_text(aes(label = percent(mean_return, accuracy = .01)), vjust = -0.35,
            size = 3.4, family = "Microsoft YaHei") +
  scale_y_continuous(labels = percent_format(accuracy = 0.1),
                     expand = expansion(mult = c(.02, .20))) +
  scale_fill_manual(values = c("#9EB8BF", "#79A3AC", "#E3B26F", "#D78D54", "#A63D40"), guide = "none") +
  labs(title = "综合得分五分位组合的平均毛持有期收益",
       subtitle = "每个信号日按综合得分等分，等权计算t+2→t+9收益后跨期平均；未扣交易成本，仅作单调性检验",
       x = NULL, y = "平均毛持有期收益") +
  theme(axis.text.x = element_text(size = 10))
ggsave(file.path(FIG, "fig5_quintile_returns.png"), p5, width = 9.2, height = 5.4,
       dpi = 180, device = "png", type = "cairo", bg = "white")

# ---- 最终控制台摘要 ----
cat("\n=== 关键结果摘要 ===\n")
print(metrics[, .(portfolio, annualized_return, annualized_vol, sharpe,
                   max_drawdown, peak_date, trough_date)])
cat("\n最终权重:\n"); print(round(wfinal, 6))
cat("\n最终组合前20只:\n")
print(final_portfolio[order(signal_rank)][1:20, .(
  signal_rank, stock_id, display_name, score = round(score, 4),
  w = percent(w, accuracy = .01)
)])
cat("\n最终一期毛/净收益:", final_gross, final_net, "\n")
cat("\n因子IC:\n"); print(ic_summary[, .(short, mean_rank_ic, positive_ic_share, ic_t)])
cat("\n五分位:\n"); print(quintile_summary)
cat("\nalpha/beta:\n"); print(alpha_beta)
cat("\n完成。输出目录:", OUT, "；图目录:", FIG, "\n")
})

# ====================== 第 2 题 ======================
# ============================================================================
# 第2题：国电南瑞（600406）日收益率的基本统计分析
# 原独立入口：Rscript --vanilla final_task/task2/run_task2.R（已内联，统一由 all_tasks.R 调用）
# 依赖：data.table, ggplot2, scales
# ============================================================================
suppressPackageStartupMessages({
  library(data.table)
  library(ggplot2)
  library(scales)
})
options(stringsAsFactors = FALSE, warn = 1)

local({
  # 第 2 题工作路径（由单文件入口定位）
  HERE <- file.path(FINAL_ROOT, "task2")
  PROJ <- FINAL_ROOT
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
})

# ====================== 第 3 题 ======================
# ============================================================================
# 第3题：国电南瑞（600406）滚动 Weibull VaR 与违约 Logit 模型
# 原独立入口：Rscript --vanilla final_task/task3/run_task3.R（已内联，统一由 all_tasks.R 调用）
# 依赖：data.table, ggplot2, scales；无额外统计包
# ============================================================================
suppressPackageStartupMessages({
  library(data.table)
  library(ggplot2)
  library(scales)
})
options(stringsAsFactors = FALSE, warn = 1)

local({
  # 第 3 题工作路径（由单文件入口定位）
  HERE <- file.path(FINAL_ROOT, "task3")
  PROJ <- FINAL_ROOT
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
})

# ====================== 第 4 题 ======================
# ============================================================================
# 第4题：国电南瑞（600406）违约 Logit 的 ROC/CAP 评价与改进检验
# 原独立入口：Rscript --vanilla final_task/task4/run_task4.R（已内联，统一由 all_tasks.R 调用）
# 依赖：data.table, ggplot2, scales；无额外统计包
# 输入：task3/outputs 下已经生成并核验的样本内预测、建模数据与技术指标
# ============================================================================
suppressPackageStartupMessages({
  library(data.table)
  library(ggplot2)
  library(scales)
})
options(stringsAsFactors = FALSE, warn = 1)

local({
  # 第 4 题工作路径（由单文件入口定位）
  HERE <- file.path(FINAL_ROOT, "task4")
  PROJ <- FINAL_ROOT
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
})

cat("\n========== 四题完整复现结束 ==========\n")
