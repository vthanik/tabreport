# Writes how R reads some Markdown texts, for tests/test_text.py.
#   Rscript tools/make_markdown.R <path of the R package> <output file>
# Every text becomes a list of [words, look, link], one for each change of look.
args <- commandArgs(TRUE)
suppressMessages(devtools::load_all(args[[1]], quiet = TRUE))

texts <- c(
  "plain", "**bold**", "__bold__", "*it*", "_it_", "***both***", "**a *b* c**",
  "a **b** c", "`code`", "`a **b**`", "x^2^", "H~2~O", "10^-3^ mol", "~~gone~~",
  "[site](https://example.org)", "[**b**](https://example.org)",
  "[mail](mailto:a@example.org)", "[bad](javascript:alert)", "line<br>two",
  "a<br/>b", "one\ntwo", "one  \ntwo", "one\n\ntwo", "2 * 3 * 4", "a_b_c",
  "\\*not\\*", "a & b", "&lt;5", "<b>x</b>", "<i>x</i>", "<u>x</u>",
  "<sup>1</sup>", "<sub>1</sub>", "x^a b^", "~", "5 < 6", "p*", "**open",
  "<span>x</span>", "**a** ^b^ *c*", "", " lead", "https://example.org",
  "see https://example.org/a_b.", "(https://example.org)", "<https://example.org>",
  "www.example.org x", "a@example.org x", "one<br>\ntwo", "one\\\ntwo",
  "x\\^2^", "H\\~2~O", "\\~\\~x\\~\\~", "x^a\\^b^", "a\\\\^2^"
)

flat <- function(runs, look = character(), link = NULL) {
  out <- list()
  for (run in runs) {
    type <- run$type
    if (type %in% c("plain", "newline")) {
      words <- if (type == "newline") "\n" else run$text
      out[[length(out) + 1]] <- list(words, as.list(sort(unique(look))), link)
      next
    }
    own <- look
    if (type == "span") {
      node <- run$node
      own <- c(
        own,
        if (isTRUE(node@bold)) "bold", if (isTRUE(node@italic)) "italic",
        if (isTRUE(node@underline)) "underline", if (isTRUE(node@strike)) "strike"
      )
    } else if (type != "link") {
      own <- c(own, type)
    }
    out <- c(out, flat(run$children, own, if (type == "link") run$href else link))
  }
  out
}
join <- function(parts) {
  out <- list()
  for (p in parts) {
    n <- length(out)
    if (n > 0 && identical(out[[n]][-1], p[-1])) {
      out[[n]][[1]] <- paste0(out[[n]][[1]], p[[1]])
    } else if (nzchar(p[[1]])) {
      out[[n + 1]] <- p
    }
  }
  out
}
read <- function(text) join(flat(suppressWarnings(.parse_inline(text_md(text)))@runs))
res <- lapply(texts, \(x) list(text = x, runs = read(x)))
writeLines(jsonlite::toJSON(res, auto_unbox = TRUE, null = "null", pretty = TRUE), args[[2]])
