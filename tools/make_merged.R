# Writes one finished table with merged cells and borders, as the R package
# tblsave reads it from a styled table, and the files that R makes from it.
#   Rscript tools/make_merged.R <path of tabular> <path of tblsave> <output folder>
args <- commandArgs(TRUE)
suppressMessages({
  devtools::load_all(args[[1]], quiet = TRUE)
  devtools::load_all(args[[2]], quiet = TRUE)
})
out <- args[[3]]

stock <- tibble::tribble(
  ~area,   ~product,   ~q1, ~q2,  ~note,
  "North", "Keyboard", 120, 95,   "in stock",
  "North", "Mouse",    310, 288,  "in stock",
  "South", "Monitor",  45,  61,   "back on 3 May",
  "South", "Cable",    800, 1020, "in stock",
  "South", "Stand",    12,  9,    "last pieces"
)
table <- gt::gt(stock, groupname_col = "area", rowname_col = "product") |>
  gt::tab_options(row_group.as_column = TRUE, table.font.size = "12px") |>
  gt::tab_header("Units sold", "First half of the year") |>
  gt::tab_spanner("Quarter", c(q1, q2)) |>
  gt::tab_style(
    list(gt::cell_fill("#FFF2CC"), gt::cell_text(weight = "bold")),
    gt::cells_body(q2, q2 > 500)
  ) |>
  gt::tab_style(
    gt::cell_borders(sides = "left", color = "#1F4E79", weight = gt::px(2)),
    gt::cells_body(note)
  ) |>
  gt::tab_source_note("Online sales only.")

# What tblsave hands over to tabular.
given <- NULL
trace(
  "new_tabular",
  quote(assign("given", mget(c(
    "body", "header", "titles", "footnotes", "styles", "font_family", "font_size"
  )), globalenv())),
  where = asNamespace("tabular"),
  print = FALSE
)
spec <- as_tabular(table)

rtf <- file.path(out, "merged.rtf")
emit(spec, rtf)
docx <- tempfile(fileext = ".docx")
emit(spec, docx)
utils::unzip(docx, exdir = file.path(out, "merged_docx"))

lines <- readLines(rtf)
last <- max(which(startsWith(lines, "\\trowd")))
edges <- regmatches(lines[-seq_len(last)], regexpr("(?<=cellx)\\d+", lines[-seq_len(last)], perl = TRUE))

# Matrices row by row.
grid <- function(part) {
  lapply(part[c("text", "style", "merge")], \(x) {
    x <- matrix(unlist(x), nrow(x), ncol(x))
    lapply(seq_len(nrow(x)), \(i) x[i, ])
  })
}
jsonlite::write_json(
  list(
    font = given$font_family,
    font_size = given$font_size,
    edges = as.integer(edges),
    styles = given$styles,
    header = grid(given$header),
    body = grid(given$body),
    titles = list(text = unlist(given$titles$text), style = given$titles$style),
    notes = list(text = unlist(given$footnotes$text), style = given$footnotes$style)
  ),
  file.path(out, "merged.json"),
  auto_unbox = TRUE, na = "null", digits = NA, pretty = TRUE
)
