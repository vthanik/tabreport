# Figures

A plot can stand on a page like a table, with the same titles, notes and page lines. Give
it to `tr.figure()`.

```python
import matplotlib.pyplot as plt
import tabreport as tr

plot, axes = plt.subplots(figsize=(8, 4))
axes.plot(["Baseline", "Week 8", "Week 16"], [75.7, 73.4, 72.4], marker="o")
axes.set_ylabel("Mean blood pressure (mmHg)")

figure = (
    tr.figure(plot)
    .title("Figure 1", "Mean Diastolic Blood Pressure")
    .footnote("Placebo group.")
)
figure
```

Save it like a table: `figure.save("figure.pdf", "figure.docx", "figure.rtf", "figure.xlsx")`.

## What you can give it

| You have | Write |
|---|---|
| a matplotlib figure or its axes | `tr.figure(plot)` or `tr.figure(axes)` |
| a plot made with pandas or seaborn | `tr.figure(df.plot())` |
| a plotnine plot, or several side by side | `tr.figure(plot)` |
| a PNG or JPEG file | `tr.figure("plot.png")` |
| a plot from another package | its PNG file, or the bytes of that file |

## Size

The plot is made as large as fits between the titles and the notes, and it keeps its
shape. The shape is that of `figsize` in matplotlib and `figure_size` in plotnine, so for a
wide plot, make it wide there. It is drawn again at the size that it has on the page, so
its letters keep their size.

In a PDF, a plot is drawn as lines and letters: it stays sharp when you enlarge the page, and you can
search its texts. In Word and RTF files it is a picture with 300 dots per inch.

To choose the size yourself, say the width, the height or both, in inches:

```{.python .pages}
(
    tr.figure(plot, width=5, align="left", valign="top")
    .title("Figure 1", "Mean Diastolic Blood Pressure")
    .footnote("Placebo group.")
    .page(page_header={"right": "Page {page} of {npages}"})
)
```

!!! note "A plot that is too large"

    A plot that is larger than the page is an error, and the error says how much room there is.

## One page for each plot

Give a list, and each plot gets a page with the same titles:

```{.python .skip}
tr.figure([plot_1, plot_2, plot_3]).title("Figure 2").save("figure_2.pdf")
```

If each plot needs a title of its own, make one figure for each, and save them together.
[`tr.save()`](../reference/save_all.md) takes tables and figures in one list:

```{.python .skip}
figures = [tr.figure(plot).title("Figure 3", name) for name, plot in plots.items()]
tr.save([table, *figures], "all.pdf", "all.docx")
```

## A figure and a table on one page

Some figures need a table with their numbers. `tr.one_page()` prints both on the same page, with one
title and one set of notes. Give it a list, and the parts stand below each other:

```python
import pandas as pd

numbers = pd.DataFrame(
    {"visit": ["Baseline", "Week 8", "Week 16"], "mean": [75.7, 73.4, 72.4]}
)
table = tr.Report(numbers, columns={"visit": "Visit", "mean": "Mean (mmHg)"})

page = tr.one_page([tr.figure(plot), table]).title(
    "Figure 2", "Mean Diastolic Blood Pressure"
)
page
```

To print them beside each other, put a second list inside the first:

```{.python .pages}
tr.one_page([[tr.figure(plot), table]]).title("Figure 2", "Mean Diastolic Blood Pressure")
```

What happens to the parts:

- The figure gets smaller until the table fits, but its letters never get smaller than 6.5 points.
  Say `tr.figure(plot, width=4, height=2.5)` to choose the size yourself.
- The notes of all parts stand together below the page, each of them once. If several parts have
  a line that starts with `Abbreviations:` or `Abbreviation:`, you get one line with all of them from A to Z, below
  the other notes.
- The marks of the notes go on from part to part, so an `a` means the same on the whole page.
- A title of a part stays directly above that part. `.title()` after `tr.one_page()` is the
  title of the page.
- The paper and the page header are those of the first part that has them. `.page()` after
  `tr.one_page()` changes the whole page, also the font and the lines of the tables.

!!! note "When the parts do not fit"

    You get an error that says how much room is missing and what you can do. For a tall page, try
    `.page(orientation="portrait")` or `.page(font_size=8)`. A long table needs pages of its own:
    save both with [`tr.save([figure, table], "all.pdf")`](../reference/save_all.md).

In a Markdown file and in a Quarto document for Word, the parts always stand below each other. In a
Quarto document, Word breaks the pages.

## Which steps work

`.title()`, `.footnote("text")`, `.page()`, `.pipe()` and `.save()` work as for a table.
`.style()` works with `part="title"`, `"footnote"`, `"page_header"` and `"page_footer"`.
You can use the [house style](house-style.md) of your tables too: what it says about rows
and lines does nothing here.

The same steps work after `tr.one_page()`. There, what `.page()` says about rows and lines goes to
the tables. Steps for one table, such as `.groups()`, belong to that table before you give it to
`tr.one_page()`.

## In words

Some readers cannot see the plot. Say in `alt=` what it shows, and a screen reader reads it
to them in Word and on the web:

```{.python .skip}
tr.figure(plot, alt="Blood pressure falls from 75.7 to 72.4 mmHg in 16 weeks.")
```

Without it, they hear the titles.
