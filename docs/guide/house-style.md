# One look for all tables

A theme is the look of a table: font, lines, paper and empty lines. There are three, and you can make your own.

| | `"clinical"`, the default | `"fda"` | `"journal"` |
|---|---|---|---|
| Use it for | Study reports | The layout of the FDA safety guide | Articles |
| Font | Courier New, 9 points | Arial, 9 points | Times New Roman, 10 points |
| Paper | Landscape | Landscape | Portrait |
| Lines | Above and below the column headers, below the table | The same, and one between two blocks of rows | The same as `"clinical"` |
| Empty line between blocks | Yes | No, the line stands there | No |
| `.title("Table 1", "Baseline characteristics")` | Two lines in the middle, bold | One line at the left, bold: **Table 1. Baseline characteristics**. Without a number: two lines | One line: **Table 1.** Baseline characteristics |
| Title of a figure | Above | Above | Below |
| Number of subjects in the column header | `N=86` | `N=86` | `(N=86)` |
| Numbers | The decimal points stand below each other | At the right of the column | The brackets stand below each other |
| Notes | At the bottom of the page | 8 points. Directly below a table of one page, at the bottom of every page of a longer one | Directly below the table |
| P-values of `tabsummary` | as it prints them, such as `0.0123` | The same as `"clinical"` | `0.35`, and three decimals below 0.10: `0.049`, `<0.001` |

## The layout of the FDA safety guide

`"fda"` follows the tables in [Standard Safety Tables and Figures: Integrated
Guide](https://www.fda.gov/media/187065/download), version 2.0, of the FDA. In this guide the name of the drug, the
dose, N and `n (%)` stand on lines of their own, and the column of the row labels has a header:

```python
import tabreport as tr

demo = tr.data.demographics()

safety = (
    tr.Report(
        demo,
        row_labels="stat_label",
        row_groups="variable",
        columns=["drug_50", "placebo"],
    )
    .title("Table 2", "Baseline demographics, safety population")
    .row_labels(header="Characteristic")
    .column_headers(
        {"drug_50": "Drug\n50 mg", "placebo": "Placebo"}, n={"drug_50": 96, "placebo": 86}
    )
    .add_footnote("Source: ADSL.")
)
safety.theme("fda")
```

The theme sets the look. You write the words: the title, the header "Characteristic", the dose and the source.

In a LaTeX file and with `.to_gt()`, the lines between the blocks are those of `great_tables`: every name of a row group has
one above and below it in LaTeX, and there is none in HTML.

!!! note "The FDA has not checked this theme"

    The guide is written for the reviewers at the FDA. It does not say that a company must use these layouts. Your
    statistical analysis plan decides.

## The look of a journal article

```python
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

- `tr.Theme("journal")` starts from the theme for a journal, and `tr.Theme("fda")` from that of the FDA guide.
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
