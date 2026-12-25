# ============================================================================
# 第1题：滚动 Rank-IC 加权八因子评分策略
# 运行：Rscript --vanilla final_task/task1/run_task1.R
# 依赖：data.table, ggplot2, scales
# ============================================================================
suppressPackageStartupMessages({
  library(data.table)
  library(ggplot2)
  library(scales)
})
options(stringsAsFactors = FALSE, datatable.print.nrows = 40, warn = 1)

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
