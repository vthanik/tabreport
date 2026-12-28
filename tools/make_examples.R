# Runs the example articles of the R package and stores, for each table, its data
# and the RTF and Word files that R makes. The Python tests build the same tables.
#   Rscript tools/make_examples.R <path of tabular> <output folder>
args <- commandArgs(TRUE)
Sys.setenv(SOURCE_DATE_EPOCH = "1767268800", TZ = "UTC")
suppressMessages(devtools::load_all(args[[1]], quiet = TRUE))
out <- normalizePath(args[[2]], mustWork = FALSE)
unlink(out, recursive = TRUE)
dir.create(out, recursive = TRUE)

# Figures come later.
skip <- c("figure", "several-outputs")
files <- list.files(
  file.path(args[[1]], "vignettes/articles"),
  "^example-.*qmd$",
  full.names = TRUE
)
for (file in files) {
  name <- sub("^example-(.*)[.]qmd$", "\\1", basename(file))
  if (name %in% skip) {
    next
  }
  text <- readLines(file)
  starts <- grep("^```\\{r", text)
  ends <- grep("^```\\s*$", text)
  runs <- !grepl("eval = FALSE|include = FALSE", text[starts]) |
    grepl("reset", text[starts + 1L])
  code <- unlist(lapply(starts[runs], \(s) {
    text[seq(s + 1L, min(ends[ends > s]) - 1L)]
  }))
  count <- 0L
  env <- new.env(parent = globalenv())
  # Every article prints its tables with this function.
  env$show_pages <- function(x, ...) {
    count <<- count + 1L
    to <- file.path(out, if (count == 1L) name else paste0(name, "-", count))
    dir.create(to)
    emit(x, file.path(to, "table.rtf"))
    emit(x, file.path(to, "table.md"))
    docx <- tempfile(fileext = ".docx")
    emit(x, docx)
    parts <- utils::unzip(docx, list = TRUE)$Name
    parts <- grep(
      "^word/(document|header.*|footer.*)[.]xml$",
      parts,
      value = TRUE
    )
    utils::unzip(docx, parts, exdir = to, junkpaths = TRUE)
    jsonlite::write_json(
      lapply(x@data, \(v) {
        if (is.character(v)) sub(.tabular_md_marker, "", v, fixed = TRUE) else v
      }),
      file.path(to, "data.json"),
      na = "null",
      digits = NA,
      auto_unbox = FALSE
    )
    invisible()
  }
  code <- code[!grepl("^library\\(tabular\\)", code)]
  for (one in as.list(parse(text = code))) {
    eval(one, env)
  }
  set_preset(.reset = TRUE)
  cat(name, count, "\n")
}
