{{signature}}

## See also

- [`one_page`](one_page.md) prints several tables and figures on the same page.
- [`Report.save`](save.md) writes the report to files.
- [Get started](../guide/start.md) and [Groups of rows](../guide/groups.md) in the guide.

## Examples

### Say what the columns are for

```python
import tabreport as tr

vitals = tr.data.vital_signs().query("visit in ['Baseline', 'Week 8']").head(8)

tr.Report(
    vitals,
    row_labels="stat_label",
    row_groups=["param", "visit"],
    columns=["placebo", "drug_50"],
).column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})
```

`indent=` names a column with the level of each row, 0, 1 or 2:

```python
events = tr.data.adverse_events().head(7)

tr.Report(
    events, row_labels="term", indent="indent_level", columns=["placebo", "drug_50"]
).column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})
```

### Start a new page for each value

```python
pressure = tr.data.blood_pressure_by_sex().query("paramcd == 'SYSBP'")

tr.Report(
    pressure,
    row_labels="stat_label",
    row_groups="visit",
    pages="sex",
    columns=["placebo", "drug_50"],
).column_headers({"sex": "Sex", "placebo": "Placebo", "drug_50": "Drug 50"})
```

### Print a data frame as it is

Without names, every column is printed under its own name:

```python
import polars as pl

tr.Report(pl.DataFrame({"team": ["Red", "Blue"], "won": [7, 4], "lost": [2, 5]}))
```

### Print a plot

`width=`, `height=`, `align=` and `alt=` are for pictures. `alt=` describes the plot for people who cannot see it:

```python
import matplotlib.pyplot as plt

plot, axes = plt.subplots(figsize=(8, 3.5), layout="constrained")
axes.bar(["Placebo", "Drug 50", "Drug 100"], [75.2, 76.0, 73.8], color="steelblue")
axes.set_ylabel("Mean age (years)")

tr.Report(plot, width=5, alt="Bars: the mean age is 74 to 76 years.").title("Figure 1")
```

`width=` and `height=` are in inches, or text such as `"89mm"`. With one of them, the other follows the shape of the plot.
`align=` moves a picture that is narrower than the page:

```python
tr.Report(plot, height="50mm", align="left").title("Figure 1")
```

### Put several tables and figures in one file

Each starts on a new page. A step of the list is for all of them:

```{.python .same}
ages = tr.Report(plot).title("Figure 1", "Mean age")
table = tr.Report(events, row_labels="term").title("Table 1", "Adverse events")

tr.Report([ages, table]).page_header(right="Page {page} of {pages}").save("all.pdf")
```

With a dictionary, each table also has a name for [a file of its own](../guide/files.md#many-tables):

```{.python .same}
tr.Report({"f_1": ages, "t_1": table}).save("{name}.pdf", "all.pdf")
```

### When a column does not exist

```{.python .error}
tr.Report(events, row_labels="terms")
```

## For authors of other packages

This part is for authors of packages that produce tables or plots. A result of your package can be
passed to `tr.Report()` directly if its class defines the method `__tabreport__()`. It needs no import of
tabreport. The method returns a dictionary with the table under `"data"`, and everything else under the names of the
arguments and the steps:

```python
import pandas as pd


class SexTable:
    """A result as another package can define it."""

    def __tabreport__(self):
        return {
            "data": pd.DataFrame({"sex": ["Female", "Male"], "placebo": ["53", "33"]}),
            "row_labels": "sex",
            "column_headers": {"placebo": "Placebo"},
            "title": ["Table 14.1.2", "Sex"],
            "add_footnote": ["Safety population."],
            "numbers": [
                {"placebo": {"n": 53, "percent": 61.6}},
                {"placebo": {"n": 33, "percent": 38.4}},
            ],
        }


tr.Report(SexTable()).cells(when={"percent": ">=50"}, bold=True)
```

- `"data"` can also be a plot, a table of `great_tables` or a finished report.
- A list or a text is what stands in the brackets of the step, and a dictionary its arguments by name. For
  `"column_headers"` it is the dictionary of the headers.
- `"numbers"` is not needed. It holds the numbers behind the cells: for each row a dictionary with the columns, and in it
  the statistics. Then `when={"percent": ...}` and `.precision(percent=".0f")` work.
- `"lines"` is not needed. It goes with `"numbers"` and says which rows line up with each other. The list has one text for
  each row, such as its variable: `["age", "age", "weight", "weight"]`. Cells with the same statistics line up if this text
  is the same too, so a mean age does not line up with a mean weight.
- `"decimal_mark"` is not needed. It is for an object that can print its numbers with a comma too. Give the mark that they
  have at the moment: `"."`. Then `.formats(decimal_mark=",")` calls `__tabreport__(decimal_mark=",")`.
- `"own_decimals"` is not needed. It goes with `"numbers"` and names the statistics whose decimals the user gave to the
  object itself: for each row a dictionary such as `{"placebo": ["mean"]}`. A theme leaves these decimals as they are.
- `"theme_decimals"` is not needed. It is for an object that can print its numbers again with the decimals of a theme. Give
  an empty list, `[]`. A theme with `.precision(".3f")` then calls `__tabreport__(theme_decimals=[{"format": ".3f"}])`,
  with one dictionary for each `.precision()` of the theme. Give back the list that you have followed.
- `"stat_labels"` is not needed. It is for an object that knows which of its texts are names of statistics. Say how they
  print at the moment: `{"names": {}, "visible": True}`. Then a step
  [`.stat_labels()`](stat_labels.md) calls `__tabreport__(stat_labels=...)` with the new words.
- `"section_cells"` is not needed. It holds texts for the row with the name of a row group, or its number of subjects:
  `{"visit": {"placebo": [53, 53]}}`. A number prints as "(N=53)", or in the text that the user gives with `n_text=`. A
  text prints as it is. The first name is the column of the row groups, the second one the column
  in which the text stands. If it is the column of the row groups too, the text stands directly behind the name. The list
  has one text for each row of the data, and all rows of a row group have the same one. If the names stand in a column
  of its own, the text stands there beside its name. This works if all columns have the same text; else tabreport stops
  and asks for names in rows.
- `"empty_lines"` is not needed. It says above which rows an empty line stands: `{4: True, 7: False}`. The numbers of the
  rows begin with 0. For all other rows tabreport decides. `.blank_lines()` and the theme win over it.
- `"joined"` is not needed. It prints several columns of the data as one, with a line for each:
  `{"event": ["soc", "term"]}`. The new name can stand in `"row_groups"`, and the headers are those of the columns. A step
  can still name one of them, such as `.cells(columns="term", text="-", when="missing")`.
- `"row_n"` is not needed. It holds the numbers of subjects that stand in rows of the data, by column:
  `{"placebo": [None, 53, None]}`. Each list has one whole number or `None` for each row. The number prints behind the
  text of its cell, in the same way as in `"section_cells"`. For "Hour 0 (N=5)", name the column of the row labels.
- `"labels"` is not needed. It holds the printed text of a column, also for `pages=` and `row_groups=`: `{"sex": "Sex"}` prints "Sex: F"
  above a page, and with an empty text only "F".
- `"own_steps"` is not needed. It holds the steps that your object needs by itself, before every other step, each as
  `("column_headers", (), {"n_text": "(N={n})\nn (%)"})`. A line below N in this text, here "n (%)", stays if the user
  writes another `n_text=` or `n=False`. In a list of reports the steps of the list win over your steps.
- `"find_rows"` is not needed. It holds a function that gives the numbers of the rows with a name, for names that no row
  prints: `.cells(rows="Any event")`. The first row has the number 0.
- `"empty_rows"` is not needed. It holds the numbers of the rows that only keep the place of a page or a row group without
  data: `[7]`. The first row has the number 0. Such a row prints the words of [`.no_data()`](no_data.md). A page that has
  no other row is a page without data.
- `"row_values"` is not needed. It names the columns that say what a row stands for, each with its text for a missing
  value: `{"race": "Missing"}`. An empty text in such a column means that the row is about something else, so
  `.cells(rows={"race": None})` finds the row "Missing" and not the row about the age.
- What the user writes comes after your steps: `.title()` replaces your title, and `.add_footnote()` adds one.

!!! note "Not final"

    The names may change before version 1.0.
