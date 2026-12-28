suppressMessages({pkgload::load_all("/Volumes/Projects/code/r/tabular",quiet=TRUE); pkgload::load_all("/Volumes/Projects/code/r/tblsave",quiet=TRUE)})
ns <- asNamespace("tblsave"); R <- jsonlite::read_json("sweep2.json")
rd <- function(h) { t <- xml2::xml_find_first(ns$.parse_html(h),"//table")
 has <- \(c) \(r) grepl(paste0("(^| )",c,"( |$)"),xml2::xml_attr(r,"class"))
 L <- NULL; a <- withCallingHandlers(ns$.read_html_table(t,has("gt_heading"),has("gt_group_heading_row")),warning=\(w){L<<-c(L,conditionMessage(w));invokeRestart("muffleWarning")}); a$css <- xml2::xml_attr(t,"style"); a }
rs <- function(h) tryCatch(ns$.collect(rd(h)),error=\(e) paste("ERR",conditionMessage(e)))
b <- rs(R[["_base"]]); s <- rs(R[["_side"]]); str(b,max.level=3,list.len=12,give.attr=FALSE)
strip <- \(x) { x$css <- NULL; x }
nm <- setdiff(names(R),c("_base","_side")); nm <- nm[!startsWith(nm,"side:")]
hit <- vapply(nm,\(n) !identical(rs(R[[n]]),b)||!identical(rs(R[[paste0("side:",n)]]),s),NA)
er <- vapply(nm,\(n) is.character(rs(R[[n]])),NA); cat("settings",length(nm),"reach",sum(hit),"errors",sum(er),"\n"); cat(nm[!hit],sep=" "); jsonlite::write_json(nm[!hit],"miss.json")
