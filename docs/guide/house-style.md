# One look for all tables

A theme is the look of a table: font, lines, paper and empty lines. There are two, and you can make your own.

| | `"clinical"`, the default | `"journal"` |
|---|---|---|
| Font | Courier New, 9 points | Times New Roman, 10 points |
| Paper | Landscape | Portrait |
| Lines | Three | Three |
| Empty line between blocks | Yes | No |
| `.title("Table 1", "Baseline characteristics")` | Two lines in the middle, bold | One line: **Table 1.** Baseline characteristics |
| Title of a figure | Above | Below |
| Numbers | The decimal points stand below each other | The brackets stand below each other |
| Notes | At the bottom of the page | Directly below the table |
| P-values of `tabsummary` | as it prints them, such as `0.0123` | `0.35`, and three decimals below 0.10: `0.049`, `<0.001` |

## The look of a journal article

```python
import tabreport as tr

demo = tr.data.demographics()

report = (
    tr.Report(
        demo,
        row_labels="stat_label",
        row_groups="variable",
        columns=["placebo", "drug_50"],
    )
    .title("Table 1", "Baseline characteristics")
    .column_headers(
        {"placebo": "Placebo", "drug_50": "Drug 50"}, n={"Placebo": 86, "Drug 50": 96}
    )
    .add_footnote({"SD": "standard deviation"})
)
report.theme("journal")
```

!!! note "Read the rules of your journal"

    Journals differ in small things, and their rules change. There is no theme with the name of a journal, because the
    name would promise that the journal accepts it.

What journals often ask for, and how you write it:

| They ask for | You write |
|---|---|
| A real table, not a picture | `.save("table-1.docx")` |
| One file for each table | one `.save()` for each table |
| Abbreviations below the table | `.add_footnote({"SD": "standard deviation"})` |
| The width of one or two columns | `.page(width="89mm")` |
| *n* and *P* in italics | `tr.markdown("Race, *n* (%)")` in a label, a title or a footnote |
| A table for LaTeX | `.save("table-1.tex")`, see [LaTeX for an article](great-tables.md#latex-for-an-article) |
| No number of subjects in the column headers | `.column_headers(n=False)` |
| "N = 86" in place of "(N=86)" | `.column_headers(n_text="N = {n}")` |
| Figures with 600 dots per inch | `.save("figure.docx", dpi=600)` |

## Your own theme

`tr.Theme()` has the steps of a report that say how something looks. Write it once, in a file that all your
programs import:

```python
ours = (
    tr.Theme()
    .font("Arial", fontsize=9)
    .page(size="a4")
    .borders("above column headers", "below table", linewidth=1.5, color="seagreen")
    .column_headers(background="honeydew")
    .page_header(right="Page {page} of {pages}")
)

report.theme(ours)
```

- `tr.Theme("journal")` starts from the theme for a journal.
- A theme lies below all other steps, wherever you write it: a step of the report that says something else wins.
- What belongs to one table, such as the words of a title or the names of rows, cannot stand in a theme.
- A footnote in a theme stands below every table, as the last line:
  [A footnote for every table](../reference/own_theme.md#a-footnote-for-every-table).
- `tr.Theme().cells(when="missing", text="-")` prints a dash in every empty cell of every table.
- A theme can hold the abbreviations of the whole study, and each table explains only those that stand in it:
  [One list of abbreviations](../reference/own_theme.md#one-list-of-abbreviations).
- For a study with `tabsummary`, give the theme to the subjects, `safety.theme(ours)`. Then every table, listing and
  figure has it.
- Decimals that a table of `tabsummary` says itself win over those of a theme.
- What a table does not have is left out: `tr.Theme().precision(mean=".2f")` changes the tables with a mean, and the
  others stay as they are. The same step on a single table stops if there is no mean.
- A typing mistake stops in every table: `tr.Theme().precision(percnt=".0f")` asks `Did you mean 'percent'?`.
- `.theme()` after `tr.Report([...])` or `tr.one_page([...])` sets the look of all tables in it that have no theme of
  their own.

## A function of your own

[`.pipe()`](../reference/pipe.md) calls a function with the report, as a step like the others. Use it for words that
change from one delivery to the next:

```python
def draft(report, version):
    return report.page_footer(left=f"Draft {version}").page_header(
        right="Page {page} of {pages}"
    )


report.pipe(draft, version=3)
```
