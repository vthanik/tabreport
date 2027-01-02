# Figures

A plot can stand on a page like a table, with the same titles, footnotes and page lines. Give
it to `tr.Report()`.

```python
import matplotlib.pyplot as plt
import tabreport as tr

plot, axes = plt.subplots(figsize=(8, 4))
axes.plot(["Baseline", "Week 8", "Week 16"], [75.7, 73.4, 72.4], marker="o")
axes.set_ylabel("Mean blood pressure (mmHg)")

figure = (
    tr.Report(plot)
    .title("Figure 1", "Mean Diastolic Blood Pressure")
    .add_footnote("Placebo group.")
)
figure
```

Save it like a table: `figure.save("figure.pdf", "figure.docx", "figure.rtf", "figure.xlsx")`.

## What you can give it

| You have | Write |
|---|---|
| a figure of `tabsummary` | `tr.Report(figure)` |
| a matplotlib figure or its axes | `tr.Report(plot)` or `tr.Report(axes)` |
| a plot made with pandas or seaborn | `tr.Report(df.plot())` |
| a plotnine plot, or several side by side | `tr.Report(plot)` |
| a PNG or JPEG file | `tr.Report("plot.png")` |
| a plot from another package | its PNG file, or the bytes of that file |

## Size

The plot is made as large as fits between the titles and the footnotes, and it keeps its
shape. The shape is that of `figsize` in matplotlib and `figure_size` in plotnine, so for a
wide plot, make it wide there. It is drawn again at the size that it has on the page, so
its letters keep their size.

In a PDF, a plot is drawn as lines and letters: it stays sharp when you enlarge the page, and you can
search its texts. In Word and RTF files it is a picture with 300 dots per inch. `.save("figure.docx", dpi=600)` makes
it finer.

To choose the size yourself, say the width, the height or both, in inches or as text such as `"89mm"`:

```{.python .pages}
(
    tr.Report(plot, width=5, align="left")
    .title("Figure 1", "Mean Diastolic Blood Pressure")
    .add_footnote("Placebo group.")
    .page_header(right="Page {page} of {pages}")
)
```

!!! note "A plot that is too large"

    A plot that is larger than the page is an error, and the error says how much room there is.

## Several figures in one file

Give a list, and each part starts on a new page. A list can hold tables and figures:

```{.python .skip}
figures = [tr.Report(plot).title("Figure 3", name) for name, plot in plots.items()]
tr.Report([table, *figures]).save("all.pdf", "all.docx")
```

A step after the list is for all its parts: `tr.Report([plot_1, plot_2]).title("Figure 2")` prints the same title above
both. A part that has a title of its own keeps it. To replace the title of one figure, write the step for that figure:
`tr.Report(plot_1).title("Figure 2")`.

## A figure and a table on one page

Some figures need a table with their numbers. `tr.one_page()` prints both on the same page, with one
title and one set of footnotes. Give it a list, and the parts stand below each other:

```python
import pandas as pd

numbers = pd.DataFrame(
    {"visit": ["Baseline", "Week 8", "Week 16"], "mean": [75.7, 73.4, 72.4]}
)
table = (
    tr.Report(numbers, row_labels="visit")
    .column_headers({"mean": "Mean (mmHg)"})
    .row_labels(header="Visit")
)

page = tr.one_page([plot, table]).title("Figure 2", "Mean Diastolic Blood Pressure")
page
```

To print them beside each other, put a second list inside the first:

```{.python .pages}
tr.one_page([[plot, table]]).title("Figure 2", "Mean Diastolic Blood Pressure")
```

What happens to the parts:

- The figure gets smaller until the table fits, but its letters never get smaller than 6.5 points.
  Write `tr.Report(plot, width=4, height=2.5)` to choose the size yourself.
- The footnotes of all parts stand together at the bottom of the page, each of them once, and all abbreviations in one
  line, from A to Z.
- The marks of the footnotes go on from part to part, so an `a` means the same on the whole page.
- HTML has no pages, so all parts are printed there, however high they are.
- A title of a part stands directly above that part. `.title()` after `tr.one_page()` is the
  title of the page.
- `.page()`, `.page_header()` and `.theme()` after `tr.one_page()` are for the whole page. A step for the look of a
  table, such as `.borders()`, is for all its tables, and a table that says something else wins.
- A theme of the report changes the titles, the notes and the tables. The letters inside a picture stay as they are. Give
  a figure of tabsummary its theme with `plot.theme("journal")`.

!!! note "When the parts do not fit"

    You get an error that says how much room is missing and what you can do. For a tall page, try
    `.page(orientation="portrait")` or `.page(fontsize=8)`. A long table needs pages of its own:
    save both with `tr.Report([figure, table]).save("all.pdf")`.

In a Markdown file and in a Quarto document for Word, the parts always stand below each other. In a
Quarto document, Word breaks the pages.

## In words

Some readers cannot see the plot. Say in `alt=` what it shows, and a screen reader reads it
to them in Word and on the web:

```{.python .skip}
tr.Report(plot, alt="Blood pressure falls from 75.7 to 72.4 mmHg in 16 weeks.")
```

Without it, they hear the titles.
