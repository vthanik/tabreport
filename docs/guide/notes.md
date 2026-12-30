# Titles, numbers of subjects and notes

## Titles

Each text is one line. The titles are printed again on every page.

```python
import tabreport as tr

demo = tr.data.demographics().head(5)
columns = {"stat_label": "Statistic", "placebo": "Placebo", "Total": "Total"}

report = tr.Report(demo, columns=columns).title(
    "Table 14.1.1", "Demographics", "Safety Population"
)
report
```

They stand in the middle. `.style(part="title", align="left")` moves them. `rows=` picks single
lines, counted from 1:

```python
report.style(part="title", rows=[2, 3], bold=False)
```

### A subtitle

The second line of `.title()` is the subtitle. In the journal layout the first line is bold and the lines
below it are not:

```python
tr.Report(demo, columns=columns).title(
    "Table 1. Who is in the study", "Characteristics of 254 patients, by treatment"
).pipe(tr.journal)
```

## The number of subjects

`.show_n()` prints the number below the column label. `text=` changes how it is written, and
`{n}` stands for [the number](placeholders.md).

```python
report = report.show_n({"placebo": 86, "Total": 254}, text="(N={n})")
report
```

## Notes

Text alone is a plain line below the table. With a place, the note gets a
mark. The same small raised mark stands at the place and in front of the note.

```python
report = (
    report.footnote("Source: the public CDISC pilot study.")
    .footnote("All arms together.", columns="Total")
    .footnote("Standard deviation.", rows={"stat_label": "Mean (SD)"})
)
report
```

| To mark | Write |
|---|---|
| a column header | `columns="Total"` |
| the first cell of a row | `rows={"stat_label": "Mean (SD)"}` |
| one cell | both of them |
| a heading over columns | `spanner="Active drug"` |
| the title | `part="title"` |

The marks are letters. `.page(footnote_marks="numbers")` or `"symbols"` changes them:

```python
report.page(footnote_marks="symbols")
```

## A long note whose second line starts under its text

With `hanging=True`, a mark such as `a`, `[1]` or `Note:` stands alone at the left. All other lines of the
note start under its second word:

```python
tr.Report(demo, columns=columns).footnote(
    "[1] Subjects who were screened twice are counted once, with the values of the second "
    "screening. Subjects who withdrew before the first dose are not in this table.",
).style(part="footnote", hanging=True)
```

`rows=` picks single notes, counted from 1. Notes that stand in the middle or at the right, and notes of
one word, stay as they are. So do notes that start with a long word, such as a web address: a first word that
is longer than a quarter of the line is no mark.

## Notes directly below a short table

In PDF, Word and RTF files the notes stand at the bottom of the page. Below a short table that
leaves a large gap. With `footnote_place="table"`, they stand directly below the last row:

```{.python .pages}
report.page(footnote_place="table")
```

- The notes are as wide as the table, so a long note below a narrow table needs several lines.
  `.page(full_width=True)` makes the table as wide as the page.
- A table that goes on over several pages has the notes once, below its last row. With
  `rows_per_page=`, every page has them.
- A figure moves up to its title, and the notes stand directly below it.

On a screen, in HTML and in Markdown, the notes always stand directly below the table.

## Long notes on a page of their own

Notes are printed on every page, so ten long lines leave little room for the table. With
`own_page=True`, they are printed once, on a page after the table:

```{.python .pages}
report.footnote(
    "Age is the age at the first dose.",
    "Race is as the subjects gave it.",
    own_page=True,
)
```

## Bold, italic, raised and lowered text

Text is printed as you type it, so `p*` stays `p*`. Use `tr.markdown()` where you want a
different look:

```python
report.title(tr.markdown("**AUC~0-24~** in *mg/m^2^*"))
```
