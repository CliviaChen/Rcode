suppressPackageStartupMessages(library(data.table))
source(file.path(dirname(normalizePath(sub("^--file=", "", commandArgs(FALSE)[grep("^--file=", commandArgs(FALSE))]))), "_prototype.R"), echo=FALSE)
cat("\n\n================ SUSPENSION DETAILS ================\n")
h <- rbindlist(allhold, fill=TRUE)
bad <- h[e_ts==0 | x_ts==0 | is.na(e_ts) | is.na(x_ts)]
bad[, `:=`(entry_di=match(as.IDate(paste(signal_date)), cal), dummy=1L)]
for (i in seq_len(nrow(bad))) {
  z <- bad[i]
  tdi <- match(as.IDate(as.character(z$signal_date)), cal)
  ticker <- as.integer(z$stock_code)
  cat("\n--", as.character(z$signal_date), ticker, z$stock_name, "rank", z$rank, "weight", z$w, "--\n")
  print(dt[stock_code==ticker][di <= tdi+15L & di >= tdi+1L,
           .(di, date, tradestatus, isST, close, close_tr, volume, amount, turn, preclose, pctChg)])
  cat("next signal grid date:", as.character(cal[tdi+8L]), "next entry:", as.character(cal[tdi+10L]), "next exit:", as.character(cal[tdi+17L]), "\n")
}
cat("\nST in selected historical top (all periods):\n")
st <- merge(h[, .(signal_date, stock_code, w, rank, e_ts, x_ts)], dt[, .(date, stock_code, isST)], by.x=c("signal_date","stock_code"), by.y=c("date","stock_code"), all.x=TRUE)
print(st[, .(n=.N, n_isST=sum(isST==1, na.rm=TRUE), st_weight=sum(w[isST==1], na.rm=TRUE))])
cat("rows with isST selected:\n"); print(st[isST==1])
cat("\nMissing inflow date details:\n")
print(dt[, .(n=.N, miss=sum(is.na(main_net_inflow_yuan)), trade_n=sum(tradestatus==1L)), by=date][miss>=100])
cat("\nGrid around final:\n"); print(tail(unique(bt[, .(signal_date, entry_date, exit_date)]),10))
cat("\nFull valid period info:\n")
sw <- signal_all[vapply(signal_all, function(x) !is.null(get_w(x)), logical(1))]
print(data.table(signal_di=sw, signal_date=cal[sw])[, .(signal_di, signal_date, entry=cal[signal_di+2], exit=cal[signal_di+9])][1:8])
print(c(first=as.character(min(cal[sw])), last=as.character(max(cal[sw])), n=length(sw)))
