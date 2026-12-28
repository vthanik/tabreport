# Tables made with great_tables

All 24 tables of the `great_tables` gallery, saved as PDF, Word, RTF and Markdown.

`great_tables` is a Python package that makes tables for web pages. Give a finished table
to `tr.Report()`, and save it with `.save("table.pdf", "table.docx")`:

```python
import tabular_report as tr
from great_tables import GT, exibble, loc, style

table = (
    GT(exibble[["num", "char", "fctr", "currency", "group"]], groupname_col="group")
    .tab_header("The example table", "Eight rows in two groups")
    .fmt_currency("currency")
    .sub_missing(missing_text="")
    .tab_style(style.fill("lightyellow"), loc.body("currency", rows=[0, 1]))
)

tr.Report(table)
```

## What is kept, and what is not

- **Kept:** fonts, sizes, colours, lines, stripes, spacing, groups, summary rows, notes,
  pictures and small charts.
- Change labels, formats and cell styles in `great_tables`. On the report you can still
  use `.title()`, `.footnote("text")`, `.page()`, `.pipe()` and `.save()`.
- Sorting and searching in a web page cannot be printed. An interactive table is saved
  with all its rows.
- Arabic, Hebrew and Hindi are not right in the PDF yet. You get a message. Use the
  Word or RTF file for these.
- Markdown holds only the words, with bold and italic text and links.

{{gallery}}

The tables in this gallery were made by the authors of `great_tables` and are used under
its [MIT licence](LICENSE.txt). The titles and descriptions are theirs too.
