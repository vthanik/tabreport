# Jupyter, marimo and Quarto

You do not have to save a file to see a table. End a cell with the report, and the table is
shown below it. The tables on this site are made in this way.

## In Jupyter

```python
import tabular_report as tr

demo = tr.data.demographics()

(
    tr.Report(
        demo,
        columns={"stat_label": "Statistic", "placebo": "Placebo", "drug_50": "Drug 50"},
    )
    .title("Demographics")
    .big_n({"placebo": 86, "drug_50": 96})
    .groups("variable")
)
```

This is the view for a screen: one long table without pages. To see the pages, save a PDF.
A table that is wider than the screen can be moved sideways. It shows no scrollbar.

If you want the file and not the view, end the cell with `.save("demo.pdf");`. The
semicolon at the end hides the view.

## In marimo

End a cell with the report, as in Jupyter. The table stands on white paper, also when the
notebook is dark.

To put a table between words, `mo.as_html()` turns the report into something that `mo.md()`
can hold:

```{.python .skip}
import marimo as mo

mo.md(f"""
## Who took part

The groups are alike in age and sex.

{mo.as_html(report)}
""")
```

A button that makes the Word file, and keeps nothing on the disk:

```{.python .skip}
import io

buffer = io.BytesIO()
report.save(buffer, format="docx")
mo.download(buffer.getvalue(), filename="demographics.docx")
```

## In a Quarto document

Write the same code in a Python cell. What arrives depends on the kind of document:

| Quarto makes | What you get |
|---|---|
| a web page | the view above |
| Word | a real Word table that you can edit, with bold text, colours and indents |
| PDF, with `format: typst` | a table with bold text, colours and lines, but without indents |
| PDF, with `format: pdf` (LaTeX) | words, headings and lines only, and a warning |

A [figure](figures.md) arrives as a picture in all of them, with its titles and notes.

For a PDF with the full look of a table, save it with `.save("demo.pdf")` and send that file
beside the document.
