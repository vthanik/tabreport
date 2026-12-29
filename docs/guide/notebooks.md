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

This is the view for a screen. To see the pages of the paper, save a PDF.
A table that is wider than the screen can be moved sideways. It shows no scrollbar.

!!! tip "The file and not the view"

    If you want the file and not the view, end the cell with `.save("demo.pdf");`. The
    semicolon at the end hides the view.

## A long table

A table of up to 100 rows is shown whole. If it has more, you see 50 rows at a time, with
buttons below them. The title, the column labels and the notes stay where they are:

```python
import pandas as pd

subjects = pd.DataFrame(
    {
        "subject": [f"001-{100 + i}" for i in range(1, 255)],
        "arm": [["Placebo", "Drug 50", "Drug 100"][i % 3] for i in range(254)],
        "age": [52 + i * 7 % 36 for i in range(254)],
    }
)
listing = tr.Report(
    subjects, columns={"subject": "Subject", "arm": "Treatment", "age": "Age"}
).title("Subjects")

listing.view(rows=10)
```

`.view()` changes how many rows you see. It is only for the screen: a file that you save always
has all rows.

| You write | You see |
|---|---|
| nothing | up to 100 rows: the whole table. More: 50 rows at a time |
| `.view(rows=10)` | 10 rows at a time |
| `.view(rows="all")` | the whole table, however long it is |

- **With the keyboard:** press <kbd>Tab</kbd> until a page number has a blue frame. The arrow
  keys then turn the pages.
- **Groups:** if a page starts inside a group, it starts with the heading of the group and
  "(continued)". [How to change this](pages.md#the-heading-of-a-group-on-the-next-page).
- **Sections** of `.split_by()` each start a new page.
- **On paper:** if you print the notebook, all rows are printed.
- **A notebook from someone else:** JupyterLab shows no buttons until you trust the notebook. You
  see the whole table then.

## In marimo

End a cell with the report, as in Jupyter. The table stands on white paper, also when the
notebook is dark. A long table has the same buttons.

While you edit a notebook, marimo puts a high result in a box of its own, which you can scroll.
The button "Expand output", to the right of the cell, opens the box. Or show fewer rows, so that
no box is needed: `.view(rows=20)`. An app and an exported web page have no such box.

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
| a web page | the view above, always with all rows |
| Word | a real Word table that you can edit, with bold text, colours and indents |
| PDF, with `format: typst` | a table with bold text, colours and lines, but without indents |
| PDF, with `format: pdf` (LaTeX) | words, headings and lines only, and a warning |

A [figure](figures.md) arrives as a picture in all of them, with its titles and notes.

A document always holds the whole table, also a long one. If you want buttons on a web page, write
`.view(rows=30)`. Word and PDF files then still have all rows.

!!! tip "A PDF from Quarto"

    For a PDF with the full look of a table, save it with `.save("demo.pdf")` and send that file
    beside the document.
