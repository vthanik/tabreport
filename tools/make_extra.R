# Tables for looks that no example article of the R package shows. tests/extra.py
# builds the same tables in Python.
#   Rscript tools/make_extra.R <path of tabular> <output folder>
args <- commandArgs(TRUE)
suppressMessages(devtools::load_all(args[[1]], quiet = TRUE))
out <- normalizePath(args[[2]], mustWork = FALSE)
unlink(out, recursive = TRUE)
dir.create(out, recursive = TRUE)
b <- cdisc_saf_demo
keep <- c("variable", "stat_label", "placebo", "drug_50", "drug_100", "Total")
jsonlite::write_json(as.list(b[keep]), file.path(out, "demo.json"))
base <- tabular(
  b[keep],
  titles = c("Table 1", "Demographics"),
  footnotes = c("Note one.", "Note two.")
) |>
  define_cols(
    placebo:Total,
    align = "decimal",
    label = c(
      placebo = "Placebo",
      drug_50 = "Drug 50",
      drug_100 = "Drug 100",
      Total = "Total"
    )
  ) |>
  define_cols(stat_label, label = "Statistic")
tables <- list(
  grid = base |>
    spanners("Active" = c("drug_50", "drug_100")) |>
    row_groups("variable") |>
    preset(rules = "grid"),
  stripe = base |> row_groups("variable") |> preset(stripe = "#EEEEEE"),
  parts = base |>
    spanners("Active" = c("drug_50", "drug_100")) |>
    row_groups("variable") |>
    preset(
      pagehead = list(left = "L", right = "Page {page}"),
      pagefoot = list(center = "C")
    ) |>
    style(
      part = "title",
      color = "navy",
      italic = TRUE,
      background = "#DDDDDD",
      border_bottom = brdr(1, "solid", "red")
    ) |>
    style(
      part = "footnote",
      background = "#DDDDDD",
      color = "navy",
      italic = TRUE,
      font_size = 8
    ) |>
    style(
      part = "group",
      color = "navy",
      background = "#EEEEEE",
      bold = FALSE
    ) |>
    style(part = "header", italic = TRUE, font_size = 9) |>
    style(
      part = "pagehead",
      background = "#DDDDDD",
      color = "gray",
      border_bottom = brdr(0.5)
    ) |>
    style(part = "pagefoot", bold = TRUE, border_top = brdr(0.5)) |>
    style(part = "table", border = brdr(1, "solid", "navy")),
  foot = base |>
    preset(
      rules = list(footnoterule = brdr(), bottomrule = "none"),
      spacing = list(title = c(above = 0, below = 2), footnote = c(above = 1))
    ),
  marks = base |>
    row_groups("variable") |>
    footnote("On a group.", rows = variable == "Sex, n (%)", part = "group") |>
    footnote("On a title.", part = "title") |>
    footnote("On a cell.", rows = stat_label == "Median", cols = placebo) |>
    footnote("Twice.", rows = stat_label == "Median", cols = placebo) |>
    preset(footnote_markers = "numbers"),
  section = tabular(
    cbind(cdisc_saf_demo[keep], s = rep(c("A", "B"), length.out = nrow(b))),
    titles = "T"
  ) |>
    define_cols(variable, label = "Variable") |>
    subgroup("s", label = "S: {s}") |>
    style(
      part = "subgroup",
      background = "#DDDDDD",
      color = "navy",
      italic = TRUE,
      border_bottom = brdr(1)
    ),
  padding = base |>
    spanners("Active" = c("drug_50", "drug_100")) |>
    row_groups("variable") |>
    style(padding = 8) |>
    style(rows = stat_label == "Median", cols = placebo, padding = c(left = 20)) |>
    style(part = "header", padding = c(top = 6, bottom = 1)) |>
    style(part = "header", cols = Total, padding = c(right = 30)) |>
    style(part = "group", padding = c(top = 5)),
  narrow = base |>
    row_groups("variable") |>
    style(padding = c(left = 2, right = 1))
)
for (name in names(tables)) {
  to <- file.path(out, name)
  dir.create(to)
  emit(tables[[name]], file.path(to, "table.rtf"))
  emit(tables[[name]], file.path(to, "table.md"))
  docx <- tempfile(fileext = ".docx")
  emit(tables[[name]], docx)
  parts <- utils::unzip(docx, list = TRUE)$Name
  parts <- grep(
    "^word/(document|header.*|footer.*)[.]xml$",
    parts,
    value = TRUE
  )
  utils::unzip(docx, parts, exdir = to, junkpaths = TRUE)
}
