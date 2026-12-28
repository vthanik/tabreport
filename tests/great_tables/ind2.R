suppressMessages({pkgload::load_all("/Volumes/Projects/code/r/tabular",quiet=TRUE); pkgload::load_all("/Volumes/Projects/code/r/tblsave",quiet=TRUE)})
ns <- asNamespace("tblsave"); R <- jsonlite::read_json("ind2.json")
rd <- function(h) { t <- xml2::xml_find_first(ns$.parse_html(h),"//table")
 has <- \(c) \(r) grepl(paste0("(^| )",c,"( |$)"),xml2::xml_attr(r,"class"))
 L <- NULL; a <- withCallingHandlers(ns$.read_html_table(t,has("gt_heading"),has("gt_group_heading_row")),warning=\(w){L<<-c(L,conditionMessage(w));invokeRestart("muffleWarning")}); a$css <- xml2::xml_attr(t,"style"); a }
rs <- function(h) tryCatch(ns$.collect(rd(h)),error=\(e) paste("ERR",conditionMessage(e)))
str(a <- rs(R$x)$value, max.level=1); s <- a$styles; print(s[a$body$style[,1], grepl("indent|padding",names(s)), drop=FALSE])
