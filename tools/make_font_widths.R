# Writes the letter widths of R `tabular` (1/1000 of the font size) as JSON.
#   Rscript tools/make_font_widths.R <path of the R package> <file.json>
args <- commandArgs(TRUE)
suppressMessages(devtools::load_all(args[[1]], quiet = TRUE))
points <- c(9:10, 32:126, as.integer(names(.agl_latin1)), as.integer(names(.agl_symbol)), as.integer(names(.space_widths)), 8199L)
points <- sort(unique(points))
fonts <- grep("^(Courier|Helvetica|Times)", names(afm_metrics), value = TRUE)
out <- lapply(fonts, \(f) {
  w <- .text_width_em(vapply(points, intToUtf8, ""), f)
  as.list(stats::setNames(w, points))
})
jsonlite::write_json(stats::setNames(out, fonts), args[[2]], auto_unbox = TRUE)
