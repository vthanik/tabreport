# Writes how R lines numbers up, for tests/test_align.py.
#   Rscript tools/make_decimals.R <path of the R package> <output file>
args <- commandArgs(TRUE)
suppressMessages(devtools::load_all(args[[1]], quiet = TRUE))

columns <- list(
  c("1.5", "10.25", "100", "-3.125"),
  c("12 (3.4)", "1 (10.0)", "0 (0.0)", "123 (100)"),
  c("1.2, 3.45", "10.2, 3.4", "5", "1.23, 100"),
  c("<0.001", "0.05", ">0.99", "0.1234"),
  c("NR", "12.3 (1.2, NE)", "4.5 (3.1, 6.7)", "NE"),
  c("+1.5", "-10.25", "0", "\u22123.1"),
  c("1,5", "10,25", "100", "3,125"),
  c("1,234.5", "12", "1,234,567", "0.25"),
  c("21.", "3", "4.5", ".5"),
  c("1e-05", "0.1", "10", "2.5"),
  c("text", "1.5", "", "10"),
  c("(1.5)", "(10)", "[2.25]", "3"),
  c("5 mg", "10.5 mg", "100 mg", "x"),
  c("1.5 (2)\n3.4", "10 (20.5)\n1", "2\n3.25", "4"),
  c("12%", "3.5%", "100%", "-"),
  c("1 / 10", "10 / 100", "2.5 / 3", "7"),
  c("1.2 to 3.4", "10 to 20", "0.5 to 0.75", "NA"),
  c("1-2", "10-20", "100-200", "3"),
  c("1.5a", "10.25b", "3", "4.125*"),
  c("  7", "7  ", "7.0", "( 7)"),
  c("12, 3", "1.5, 3.25", "100, 200", "4;5"),
  c("95% CI (1.2, 3.4)", "90% CI (10.2, 13.4)", "1", "2.5"),
  c("a", "b", "", "c"),
  c("8 ( 9.3)", "6 (6.2)", "10 (12.5)]", "23 (9.1")
)
fonts <- c("Courier New", "Arial", "Times New Roman")
res <- list()
for (font in fonts) {
  for (grouped in c(FALSE, TRUE)) {
    for (x in columns) {
      data <- data.frame(g = c("a", "a", "b", "b"), l = letters[1:4], x = x)
      spec <- tabular(data) |>
        define_cols(x, align = "decimal") |>
        preset(font_family = font)
      if (grouped) {
        spec <- row_groups(spec, "g")
      }
      page <- as_grid(spec)@pages[[1]]
      out <- unname(page$cells_text[, "x"])
      if (grouped) {
        out <- out[!page$is_header_row & !page$is_blank_row]
      }
      stopifnot(length(out) == 4)
      res[[length(res) + 1]] <- list(
        font = font, grouped = grouped, cells = x, aligned = out
      )
    }
  }
}
writeLines(jsonlite::toJSON(res, auto_unbox = TRUE), args[[2]])
