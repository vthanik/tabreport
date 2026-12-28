# Writes the files that the Python package is compared with.
#   Rscript tools/make_reference.R <path of the R package> <output folder>
# versions.txt records R and the R package. The files hold no time. A table that
# prints one ({datetime}) needs R's clock pinned here first.
args <- commandArgs(TRUE)
suppressMessages(devtools::load_all(args[[1]], quiet = TRUE))
out <- args[[2]]
dir.create(out, showWarnings = FALSE, recursive = TRUE)

n <- stats::setNames(cdisc_saf_n$n, cdisc_saf_n$arm_short)
arms <- c(placebo = "Placebo", drug_50 = "Drug 50", drug_100 = "Drug 100", Total = "Total")
sales <- data.frame(
  product = c("Keyboard", "Mouse", "Monitor", "Total"),
  units = c(120, 310, 45, 475),
  revenue = c(5988, 6045, 10305, 22338)
)

styled <- data.frame(
  item = c("first", "second", "\u03b1 \u2265 65", "a & b <c>", ""),
  left = c("  two spaces", "line one\nline two", "{curly} \\ slash", "", "x"),
  mid = c("one", "two", "three", "four", "five"),
  right = c("r1", "r2", "r3", "\U0001F600", "r5"),
  low = c(-1.5, 2, -30.25, NA, 0),
  high = c(100000, 0.5, 1234567, 12, 3)
)

marked <- c(
  "**b** and *i*", "***both*** `code`", "x^2^ H~2~O", "one<br>two",
  "[a & b](https://example.org/?a=1&b=2)", "~~old~~ <u>new</u>"
)

tables <- list(
  sales = tabular(sales, titles = "Sales by product") |>
    define_cols(label = c(product = "Product", units = "Units", revenue = "Revenue")) |>
    define_cols(c(units, revenue), align = "decimal") |>
    define_cols(revenue, format = \(x) formatC(x, format = "f", digits = 2, big.mark = ",")) |>
    style(rows = product == "Total", bold = TRUE),
  demo = tabular(
    cdisc_saf_demo,
    titles = c("Table 14.1.1", "Demographics", "Safety Population"),
    footnotes = "Percentages are based on the number of subjects in each arm."
  ) |>
    row_groups("variable") |>
    define_cols(label = c(stat_label = "Statistic", arms)) |>
    define_cols(placebo:Total, big_n = n, align = "decimal"),
  styled = tabular(
    styled,
    titles = "Colours, signs & <brackets>",
    footnotes = c("First note: \u2265 65 {{years}}.", "Second note \\ backslash.")
  ) |>
    define_cols(label = c(
      item = "Item", left = "Left", mid = "Middle", right = "Right"
    )) |>
    define_cols(mid, align = "center") |>
    define_cols(right, align = "right") |>
    define_cols(c(low, high), align = "decimal") |>
    style(cols = left, color = "navy", italic = TRUE) |>
    style(rows = low < 0, cols = low, color = "red", bold = TRUE) |>
    style(rows = item == "second", background = "#D3D3D3") |>
    style(cols = right, underline = TRUE) |>
    preset(font_family = "Arial", font_size = 9, orientation = "portrait", paper_size = "a4"),
  marked = tabular(
    data.frame(text = vapply(marked, text_md, "", USE.NAMES = FALSE), plain = marked),
    titles = text_md("Table *1* [link](https://example.org)"),
    footnotes = text_md("Note^a^ with **bold** and [mail](mailto:a@example.org)")
  ) |>
    define_cols(label = list(text = text_md("*Text*^1^"), plain = "Plain")),
  ae = tabular(
    cdisc_saf_aesocpt,
    titles = c(
      "Table 14.3.2", "Adverse Events by SOC and Preferred Term", "Safety Population"
    ),
    footnotes = "A subject is counted once in each row."
  ) |>
    define_cols(label = c(term = "SOC / Preferred Term", arms)) |>
    define_cols(term, indent = "indent_level") |>
    define_cols(placebo:Total, align = "decimal", big_n = n) |>
    define_cols(c(soc, row_type, n_total, soc_n), visible = FALSE) |>
    sort_rows(by = c("soc_n", "n_total"), descending = TRUE) |>
    style(rows = row_type == "soc", bold = TRUE) |>
    paginate(keep_together = "soc", continuation = "(continued)"),
  spans = tabular(
    cdisc_saf_demo,
    titles = c("Table 14.1.1", "Demographics", "Safety Population")
  ) |>
    define_cols(label = c(
      stat_label = "Statistic", placebo = "Placebo", drug_50 = "50 mg",
      drug_100 = "100 mg", Total = "Total"
    )) |>
    define_cols(placebo:Total, align = "decimal", big_n = n) |>
    spanners("Treatment" = list("placebo", "Active drug" = c("drug_50", "drug_100"))) |>
    row_groups("variable"),
  wide = tabular(
    cdisc_saf_demo,
    titles = c("Table 14.1.1", "Demographics", "Safety Population"),
    footnotes = "Percentages are based on the number of subjects in each arm."
  ) |>
    define_cols(label = c(stat_label = "Statistic", arms)) |>
    define_cols(placebo:Total, align = "decimal") |>
    row_groups("variable") |>
    paginate(
      panels = 2, repeat_cols = c("variable", "stat_label"),
      continuation = "(continued)"
    ),
  by_sex = tabular(
    subset(cdisc_saf_subgroup, paramcd == "SYSBP" & visit %in% c("Baseline", "Week 8")),
    titles = c("Table 14.3.7", "Systolic Blood Pressure by Sex", "Safety Population"),
    footnotes = "SD: standard deviation."
  ) |>
    define_cols(label = c(stat_label = "Statistic", arms)) |>
    define_cols(c(sex_n, paramcd, param), visible = FALSE) |>
    define_cols(placebo:Total, align = "decimal") |>
    row_groups("visit") |>
    subgroup(by = "sex", label = "Sex: {sex}", big_n = data.frame(
      sex = c("F", "M"), placebo = c(53, 33), drug_50 = c(55, 41),
      drug_100 = c(35, 37), Total = c(143, 111)
    ), big_n_fmt = "\nN={n}")
)

for (nm in names(tables)) {
  for (ext in c("rtf", "md")) {
    emit(tables[[nm]], file.path(out, paste0(nm, ".", ext)))
  }
  docx <- tempfile(fileext = ".docx")
  emit(tables[[nm]], docx)
  utils::unzip(docx, exdir = file.path(out, paste0(nm, "_docx")))
}
head <- tryCatch(
  system2("git", c("-C", args[[1]], "rev-parse", "HEAD"), stdout = TRUE),
  error = \(e) "unknown"
)
writeLines(
  c(R.version.string, R.version$platform, paste("tabular", utils::packageVersion("tabular"), head)),
  file.path(out, "versions.txt")
)
