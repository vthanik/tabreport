{{signature}}

## See also

- [`Report.title`](title.md) sets the text above the table.
- [`Report.page`](page.md) sets the kind of marks with `footnote_marks`, and prints the notes directly below
  the table with `footnote_place`.
- [Titles and notes](../guide/notes.md) in the guide.

## Examples

### Add a plain line

```python
import tabular_report as tr

demo = tr.data.demographics().head(7)
report = tr.Report(
    demo, columns={"stat_label": "Statistic", "placebo": "Placebo", "Total": "Total"}
)

report.footnote("Source: the public CDISC pilot study.")
```

### Mark a column or a row

The marks are assigned in the order in which they appear in the table. The mark is raised in the
table and in front of the footnote:

```python
report.footnote("All treatment groups together.", columns="Total").footnote(
    "SD, standard deviation.", rows={"stat_label": "Mean (SD)"}
)
```

With both `rows` and `columns`, the mark is printed in the cell where they meet:

```python
report.footnote(
    "Subjects with a recorded age.", rows={"stat_label": "n"}, columns="placebo"
)
```

### Mark a heading

`spanner` marks a [spanning heading](spanners.md), and `part` marks other parts of the table:

```python
(
    report.groups("variable")
    .spanners({"Treatment": ["placebo", "Total"]})
    .footnote("Subjects as treated.", spanner="Treatment")
    .footnote("At the first visit.", part="group")
)
```

### Choose the order

By default, plain footnotes come first, in the order of the calls, and then those with a mark. `position`
moves a line above or below all others. Many reports start with the source and end with the
abbreviations:

```python
(
    report.footnote("Abbreviations: SD, standard deviation.", position="last")
    .footnote("Percentages are based on all subjects of the group.")
    .footnote("All treatment groups together.", columns="Total")
    .footnote("Source: the public CDISC pilot study.", position="first")
)
```

### Print long footnotes on their own page

```{.python .pages}
report.footnote("A long explanation of the methods.", own_page=True)
```

### When the target does not exist

```{.python .error}
report.footnote("All groups together.", columns="total")
```
