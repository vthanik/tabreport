# Titles and footnotes

## Titles

Each text is one line. The titles are printed again on every page.

```python
import tabreport as tr

demo = tr.data.demographics().head(5)

report = (
    tr.Report(demo, row_labels="stat_label", columns=["placebo", "Total"])
    .title("Table 14.1.1", "Demographics", "Safety Population")
    .column_headers({"placebo": "Placebo", "Total": "Total"})
)
report
```

They stand in the middle. A call without a text changes only the look:

```python
report.title(align="left", bold=False)
```

## Footnotes

Text alone is a plain line below the table. With `rows=` or `columns=`, the footnote gets a
mark. The same small raised mark stands at the place and in front of the footnote.

```python
report = (
    report.add_footnote("Source: the public CDISC pilot study.")
    .add_footnote("All arms together.", columns="Total")
    .add_footnote("Standard deviation.", rows="Mean (SD)")
)
report
```

| To mark | Write |
|---|---|
| a column header, or a header over columns | `columns="Total"` |
| a row label | `rows="Mean (SD)"`, or a condition such as `rows={"PARAM": "Creatinine"}` |
| the name of a row group | `rows="Week 8"`, the text of the name |
| one cell | both of them |

The marks are letters: a, b, c, in the order in which people read the table. Footnotes without a mark come first.

## Abbreviations

A dictionary explains short forms. All of them stand in one line below the other footnotes, from A to Z, also if you add
them in several steps:

```python
report.add_footnote({"SD": "standard deviation"}).add_footnote({"Q1": "first quartile"})
```

For a whole study, write [one list in a theme](../reference/own_theme.md#one-list-of-abbreviations). Each table then
explains only the short forms that stand in it. The words in a plotnine plot or in a picture file cannot be read, so give
such a figure its own `.add_footnote({"SD": "standard deviation"})`.

## Where the footnotes stand

In PDF, Word and RTF files the footnotes stand at the bottom of the page, on every page of the table. In Excel, in a
picture, on a screen and in Markdown they stand directly below the table.

## Bold, italic, raised and lowered text

Text is printed as you type it, so `p*` stays `p*`. Use `tr.markdown()` where you want a
different look:

```python
report.title(tr.markdown("**AUC~0-24~** in *mg/m^2^*"))
```
