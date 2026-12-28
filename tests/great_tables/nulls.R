suppressMessages({pkgload::load_all("/Volumes/Projects/code/r/tabular",quiet=TRUE); pkgload::load_all("/Volumes/Projects/code/r/tblsave",quiet=TRUE)})
ns <- asNamespace("tblsave"); R <- jsonlite::read_json("nulls.json")
rd <- function(h) { h <- juicyjuice::css_inline(h); t <- xml2::xml_find_first(ns$.parse_html(h),"//table")
 has <- \(c) \(r) grepl(paste0("(^| )",c,"( |$)"),xml2::xml_attr(r,"class"))
 L <- NULL; a <- withCallingHandlers(ns$.read_html_table(t,has("gt_heading"),has("gt_group_heading_row")),warning=\(w){L<<-c(L,conditionMessage(w));invokeRestart("muffleWarning")}); a$css <- xml2::xml_attr(t,"style"); a }
rs <- function(h) tryCatch(ns$.collect(rd(h)),error=\(e) paste("ERR",conditionMessage(e)))
a <- rs(R$x)$value; bg <- a$styles$background[a$body$style]; m <- matrix(bg,nrow(a$body$style)); dimnames(m)[[2]] <- c("country","2022","2023","2024"); print(m)
