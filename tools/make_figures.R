# Figures of the R package, made from the picture files in the folder. The Python
# tests make the same ones and compare sizes, places and text.
#   Rscript tools/make_figures.R <path of tabular> tests/figures
args <- commandArgs(TRUE)
suppressMessages(devtools::load_all(args[[1]], quiet = TRUE))
out <- normalizePath(args[[2]])
png <- file.path(out, "wide.png")
jpg <- file.path(out, "high.jpg")
note <- paste(rep("A long note that needs more than one line.", 6), collapse = " ")
figures <- list(
  fit = figure(png, titles = c("Figure 1", "Means"), footnotes = "One note.") |>
    preset(pagehead = list(right = "Page {page} of {npages}")),
  small = figure(
    png,
    titles = "Figure 2",
    footnotes = c("First.", note),
    width = 4,
    align = "left",
    valign = "bottom"
  ) |>
    preset(
      orientation = "portrait",
      paper_size = "a4",
      font_size = 9,
      pagefoot = list(left = "End")
    ),
  high = figure(jpg, height = 2, align = "right", valign = "top"),
  lines = figure(png, titles = "Figure 5") |>
    preset(pagehead = list(left = as.character(1:7)), pagefoot = list(left = "End")),
  several = figure(list(png, jpg), titles = "Figure 4", footnotes = "Both.")
)
for (name in names(figures)) {
  emit(figures[[name]], file.path(out, paste0(name, ".rtf")))
  docx <- tempfile(fileext = ".docx")
  emit(figures[[name]], docx)
  utils::unzip(docx, "word/document.xml", exdir = out, junkpaths = TRUE)
  file.rename(file.path(out, "document.xml"), file.path(out, paste0(name, ".xml")))
}
