# Tables from great_tables

`great_tables` is a Python package that makes tables for web pages. Give a finished table
to `tr.Report()`, and save it with `.save("table.pdf", "table.docx")`:

```python
import tabreport as tr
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

A larger one, with sideways text and a coloured title: [a train
timetable](../examples/timetable.md).

!!! tip "Keep each group on one page"

    In a long table, `.page_breaks(keep_together=True)` keeps each group on one page. Without it, a page
    can end inside a group. The next page then starts with the label of the group and
    `(continued)`.

## What is kept, and what is not

- Fonts, sizes, colours, lines, stripes, spacing, groups, summary rows, notes, pictures and
  small charts are kept.
- Change labels, formats and cell styles in `great_tables`. On the report you can still use the steps for the page and
  the words around the table: `.title()`, `.add_footnote("text")`, `.page_header()`, `.page_footer()`, `.page()`,
  `.page_breaks()`, `.theme()` and `.save()`.
- Sorting and searching in a web page cannot be printed. An interactive table is saved
  with all its rows.
- Arabic, Hebrew and Hindi are not right in the PDF yet. You get a message. Use the
  Word or RTF file for these.
- Markdown holds only the words, with bold and italic text and links.

## A table of another package

If a package gives you a table as HTML text, [`tr.html()`](../reference/html.md) reads it. The look is kept as far as the
page can show it.

## The other way

`.to_gt()` gives you a report as a table of `great_tables`, for example for a web page that is made with it.
A page header, page breaks, the paper, lines and a title that names the page have no place there, and a warning says which
of them were lost.

```python
demo = tr.data.demographics().head(5)
report = tr.Report(demo, row_labels="stat_label", columns=["placebo"]).column_headers(
    {"placebo": "Placebo"}
)

print(type(report.to_gt()).__name__)
```

## LaTeX for an article

A name that ends in `.tex` gives the table as LaTeX:

```python
report.save("table1.tex")
```

Put the file where the table belongs in your article:

```latex
\usepackage{booktabs, caption}   % once, at the top of the article
\input{table1.tex}
```

Or copy the text of the file into the article. The titles, labels, indents and notes are kept. Signs such as ≤ and μ are
written so that every LaTeX program can print them. If `pages=` gives each page another title, note or number of
subjects, each page is a table of its own in the file. Bold text stays bold. Colours of cells are lost, and a warning
says so. Most medical journals want a Word file: `.save("table1.docx")`.

If a row group has a number of subjects for each treatment, its name is a row with these numbers below the labels of the
treatments:

```latex
\textbf{Women} & \textbf{(N=53)} & \textbf{(N=35)} \\
\hspace*{1em}Any event & 40 (75.5) & 33 (94.3) \\
```

The table uses the font of your article and is as wide as its words. If it runs over the margin, make the labels
shorter, or write `\small` behind `\centering` in the file. LaTeX stops at some signs, such as ✓. A warning names them when you
save.

A `.tex` file holds tables, not figures. Save a figure as `.pdf` and write `\includegraphics{figure1.pdf}` in the article.
