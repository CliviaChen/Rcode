suppressPackageStartupMessages(library(data.table))
options(datatable.print.nrows = 200)

args <- commandArgs(FALSE)
fp <- sub("^--file=", "", args[grep("^--file=", args)])
HERE <- dirname(normalizePath(fp))
TASK1 <- normalizePath(file.path(HERE, ".."))
PROJ <- normalizePath(file.path(TASK1, ".."))
raw <- file.path(PROJ, "data_source_validation", "use_raw_final",
                 "baostock_csi300_daily_with_shares_and_main_inflow.csv")

dt <- fread(raw, na.strings = c("", "NA"), encoding = "UTF-8")
setDT(dt)
dt[, date := as.IDate(date)]
setorder(dt, stock_code, date)
cal <- sort(unique(dt$date))
dt[, di := match(date, cal)]
stopifnot(dt[, .(ok = all(diff(di) == 1L)), by = stock_code]$ok |> all())

# ---------------------------------------------------------------------------
# Raw eight factors
# ---------------------------------------------------------------------------
dt[, `:=`(
  vwap = amount / volume,
  amp1_raw = (high - low) / preclose,
  high_tr = high * close_tr / close,
  low_tr  = low  * close_tr / close,
  turn_eff = fifelse(tradestatus == 0L, 0, turn)
)]

dt[, `:=`(
  f_ret1 = pctChg / 100,
  f_turn1 = turn,
  f_amp1 = amp1_raw
)]
dt[, f_ma60dist := close_tr / frollmean(close_tr, 60L, align = "right") - 1, by = stock_code]
dt[, f_ret10 := close_tr / shift(close_tr, 10L, type = "lag") - 1, by = stock_code]
dt[, `:=`(
  f_amp10 = frollmax(high_tr, 10L, align = "right") /
            frollmin(low_tr, 10L, align = "right") - 1,
  f_turn10 = frollsum(turn_eff, 10L, align = "right"),
  f_inflow10 = frollsum(main_net_inflow_yuan, 10L, align = "right")
), by = stock_code]

fc <- c("f_ret1", "f_turn1", "f_ma60dist", "f_amp1",
        "f_ret10", "f_amp10", "f_turn10", "f_inflow10")
dt[, complete8 := complete.cases(.SD), .SDcols = fc]
dt[, elig := tradestatus == 1L & complete8]

# ---------------------------------------------------------------------------
# Forward label: buy close at t+2, sell close at t+9
# ---------------------------------------------------------------------------
dt[, `:=`(
  label = shift(close_tr, 9L, type = "lead") /
          shift(close_tr, 2L, type = "lead") - 1,
  entry_ts = shift(tradestatus, 2L, type = "lead"),
  exit_ts  = shift(tradestatus, 9L, type = "lead")
), by = stock_code]
dt[, label_ok := is.finite(label) & entry_ts == 1L & exit_ts == 1L]
cat("eligibility by date:\n"); print(dt[, .(n=.N, elig=sum(elig), complete=sum(complete8), trading=sum(tradestatus==1L)), by=date][order(date)][c(1:5, 60:65, 1000:1021)])

# ---------------------------------------------------------------------------
# Daily rank IC on all eligible labelled observations
# ---------------------------------------------------------------------------
ic <- dt[elig == TRUE & label_ok == TRUE, {
  out <- vector("list", length(fc) + 2L)
  out[[1]] <- .N
  for (j in seq_along(fc)) {
    out[[j + 1L]] <- cor(get(fc[j]), label, method = "spearman")
  }
  names(out) <- c("n", fc, "extra")
  out[[length(out)]] <- NULL
  out
}, by = di]
setorder(ic, di)
cat("IC dates:", nrow(ic), "range", as.character(cal[min(ic$di)]), as.character(cal[max(ic$di)]), "\n")
print(summary(ic[, ..fc]))
print(ic[, .(di, date=cal[di], n, f_ret1, f_turn1, f_inflow10)][c(1:8, 990:1013)])
cat("IC dates count n<30:", sum(ic$n<30), " any NA:", sum(is.na(ic[,..fc])), "\n")

WINDOW <- 21L
get_w <- function(tdi) {
  a <- ic[di <= tdi - 9L]
  if (nrow(a) < WINDOW) return(NULL)
  a <- tail(a, WINDOW)
  w <- colMeans(as.matrix(a[, ..fc]))
  w
}

signal_grid <- seq(nrow(ic)+9L, 1L, by = -8L)
# Use actual final signal index from calendar
final_di <- match(as.IDate("2026-11-30"), cal)
signal_all <- seq(final_di, 1L, by = -8L)
valid_w <- vapply(signal_all, function(x) !is.null(get_w(x)), logical(1))
cat("final di", final_di, "calendar N", length(cal), "signal count", length(signal_all), "with weights", sum(valid_w), "\n")
cat("earliest valid:", as.character(cal[min(signal_all[valid_w])]), " index ", min(signal_all[valid_w]), "\n")
for (cutoff in c("2023-01-01","2024-01-01","2024-01-04","2024-01-02")) {
  ok <- signal_all[valid_w & cal[signal_all] >= as.IDate(cutoff)]
  cat("cutoff", cutoff, "first", as.character(cal[min(ok)]), "last", as.character(cal[max(ok)]), "n", length(ok), "on grid?", any(cal[signal_all]==as.IDate(cutoff)), "\n")
}

score_signal <- function(tdi, w) {
  x <- dt[di == tdi & elig == TRUE]
  if (nrow(x) < 30L) stop(sprintf("too few eligible: tdi=%d date=%s nrow=%d dtN=%d elig=%d", tdi, as.character(cal[tdi]), nrow(x), nrow(dt[di==tdi]), sum(dt[di==tdi]$elig)))
  Z <- matrix(NA_real_, nrow(x), length(fc), dimnames = list(NULL, fc))
  for (j in seq_along(fc)) {
    r <- rank(x[[fc[j]]], ties.method = "average")
    Z[, j] <- qnorm((r - 0.5) / nrow(x))
  }
  x[, `:=`(score = as.vector(Z %*% w), n_eligible = .N)]
  x[, rank := frank(-score, ties.method = "first")]
  x[, top := rank <= floor(0.2 * .N)]
  x[, z_ret1 := Z[,1]] # not needed
  attr(x, "Z") <- Z
  x
}

wfinal <- get_w(final_di)
cat("\nFINAL IC WEIGHTS:\n"); print(round(wfinal, 6)); print(round(wfinal/sum(abs(wfinal)),4))
fs <- score_signal(final_di, wfinal)
topf <- fs[top == TRUE][order(rank)]
cat("final eligible:", nrow(fs), "topK:", nrow(topf), "weight sum:", length(wfinal), "\n")
print(topf[, .(rank, stock_code, stock_name, score, f_ret1, f_turn1, f_ma60dist, f_amp1, f_ret10, f_amp10, f_turn10, f_inflow10)][1:15])
# membership z profile
for (j in seq_along(fc)) {
  z <- qnorm((rank(fs[[fc[j]]], ties.method="average")-.5)/nrow(fs))
  cat(sprintf("%-12s top mean z % .2f  all mean %.2f\n", fc[j], mean(z[fs$top]), mean(z)))
}

# ---------------------------------------------------------------------------
# Weekly non-overlapping backtest, entry-date cap weights
# ---------------------------------------------------------------------------
signal_dates <- signal_all[valid_w & cal[signal_all] >= as.IDate("2024-01-01")]
C <- 0.001
rows <- vector("list", length(signal_dates))
hold <- list()
allhold <- vector("list", length(signal_dates))
for (ii in seq_along(signal_dates)) {
  tdi <- signal_dates[ii]; w <- get_w(tdi)
  n_elig <- sum(dt$elig & dt$di == tdi)
  if (n_elig < 30L) {
    cat(sprintf("ii=%d tdi=%d date=%s SKIP elig=%d\n", ii, tdi, as.character(cal[tdi]), n_elig))
    rows[[ii]] <- data.table(signal_di=tdi, signal_date=cal[tdi], entry_date=cal[tdi+2L], exit_date=cal[tdi+9L],
                             n_top=0L, n_ent=0L, n_ex=0L, gross=0, net=0, n_missing_entry=0L, n_missing_exit=0L,
                             top_equal=0, valid=FALSE)
    next
  }
  sc <- score_signal(tdi, w); top <- sc[top==TRUE]
  edi <- tdi + 2L; xdi <- tdi + 9L
  ent <- dt[di == edi & stock_code %in% top$stock_code,
            .(stock_code, e_ts=tradestatus, cap=vwap*as.numeric(total_share), e_close=close_tr)]
  ex <- dt[di == xdi & stock_code %in% top$stock_code,
           .(stock_code, x_ts=tradestatus, x_close=close_tr)]
  m <- merge(top[,.(stock_code, stock_name, rank, score)], ent, by="stock_code", all.x=TRUE, sort=FALSE)
  m <- merge(m, ex, by="stock_code", all.x=TRUE, sort=FALSE)
  m[, w := cap/sum(cap, na.rm=TRUE)]
  m[, ret := x_close/e_close - 1]
  m[, contrib := w*ret]
  g <- sum(m$contrib, na.rm=TRUE)
  rows[[ii]] <- data.table(signal_di=tdi, signal_date=cal[tdi], entry_date=cal[edi], exit_date=cal[xdi],
                           n_top=nrow(top), n_ent=sum(m$e_ts==1L,na.rm=TRUE), n_ex=sum(m$x_ts==1L,na.rm=TRUE),
                           gross=g, net=(1-C)^2*(1+g)-1,
                           n_missing_entry=sum(is.na(m$e_close)), n_missing_exit=sum(is.na(m$x_close)),
                           top_equal=mean(m$ret,na.rm=TRUE), valid=TRUE)
  if (ii %in% c(1,length(signal_dates), which(cal[signal_dates]==as.IDate("2026-11-17")))) hold[[as.character(cal[tdi])]] <- m
  allhold[[ii]] <- m[, .(signal_date=cal[tdi], stock_code, stock_name, rank, score, w, ret, contrib, e_ts, x_ts)]
  if (ii %% 30 == 0) cat("done",ii,"/",length(signal_dates),"\n")
}
bt <- rbindlist(rows)
bt[, next_signal_date := shift(signal_date, -1L)]
print(bt)
cat("bad tradability counts:", sum(bt$n_top != bt$n_ent), sum(bt$n_top != bt$n_ex), "\n")
cat("n periods", nrow(bt), "range", as.character(min(bt$signal_date)), as.character(max(bt$signal_date)), "\n")

ann_per_year <- 252/8
summ <- bt[, {
  q <- (1-C)^2*(1+gross)-1
  as.list(c(n=.N, total=prod(1+q)-1, ann=(prod(1+q)^(ann_per_year/.N))-1,
    mean=mean(q), sd=sd(q), sharpe=mean(q)/sd(q)*sqrt(ann_per_year),
    mdd_period=min(cumprod(1+q)/cummax(cumprod(1+q))-1),
    win=mean(q>0), gross_total=prod(1+gross)-1,
    annualized_gross_arith=mean(gross)*ann_per_year))
}, by = .(period=ifelse(signal_date<as.IDate("2026-01-01"),"2024-2025","2026"))]
print(summ)
cat("\nALL period net summary:\n")
qall <- bt$net
print(c(n=nrow(bt),total=prod(1+qall)-1,ann=(prod(1+qall)^(ann_per_year/nrow(bt))-1), mean=mean(qall), sd=sd(qall),
        sharpe=mean(qall)/sd(qall)*sqrt(ann_per_year), mdd_period=min(cumprod(1+qall)/cummax(cumprod(1+qall))-1),
        win=mean(qall>0),gross_total=prod(1+bt$gross)-1, avg_holding_return=mean(bt$gross)))
cat("\nBad tradability rows:\n")
print(bt[n_top != n_ent | n_top != n_ex, .(signal_date,n_top,n_ent,n_ex,gross,net)])
h <- rbindlist(allhold, fill=TRUE)
cat("\nBad tradability holdings:\n")
print(h[e_ts==0 | x_ts==0 | is.na(e_ts) | is.na(x_ts)])
cat("\nHoldings return positive contribution top15 final:\n")
print(hold[["2026-11-30"]][order(-contrib), .(rank,stock_code,stock_name,score,w,ret,contrib,cap)][1:15])
cat("\nFinal portfolio summary weight concentration:\n")
hf <- hold[["2026-11-30"]]
print(c(n=nrow(hf), top10_weight=sum(head(hf[order(rank)]$w,10)), top20_weight=sum(head(hf[order(rank)]$w,20)), maxw=max(hf$w), HHI=sum(hf$w^2), effN=1/sum(hf$w^2)))
cat("\nAll-period equal weight comparison:\n")
eq <- bt[, .(net=(1-C)^2*(1+top_equal)-1)]
print(c(n=nrow(eq), ann=(prod(1+eq$net)^(ann_per_year/nrow(eq))-1), sharpe=mean(eq$net)/sd(eq$net)*sqrt(ann_per_year), mdd=min(cumprod(1+eq$net)/cummax(cumprod(1+eq$net))-1)))
cat("\nLast periods:\n"); print(tail(bt, 6))
cat("\nFinal weights check:\n")
print(topf[, .(rank, stock_code, stock_name, score)][1:60])
