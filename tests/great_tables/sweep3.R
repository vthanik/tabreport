suppressMessages({pkgload::load_all("/Volumes/Projects/code/r/tabular",quiet=TRUE); pkgload::load_all("/Volumes/Projects/code/r/tblsave",quiet=TRUE)})
ns <- asNamespace("tblsave"); R <- jsonlite::read_json("sweep3.json")
rd <- function(h) { t <- xml2::xml_find_first(ns$.parse_html(h),"//table")
 has <- \(c) \(r) grepl(paste0("(^| )",c,"( |$)"),xml2::xml_attr(r,"class"))
 L <- NULL; a <- withCallingHandlers(ns$.read_html_table(t,has("gt_heading"),has("gt_group_heading_row")),warning=\(w){L<<-c(L,conditionMessage(w));invokeRestart("muffleWarning")}); a$css <- xml2::xml_attr(t,"style"); a }
rs <- function(h) tryCatch(ns$.collect(rd(h)),error=\(e) paste("ERR",conditionMessage(e)))
h <- vapply(R,\(p) !identical(rs(p[[1]]),rs(p[[2]])),NA); n <- sub("^side:","",names(R)); a <- tapply(h,n,any); cat("now reach",sum(a),"of",length(a),"\nstill missing:",names(a)[!a],"\n")
