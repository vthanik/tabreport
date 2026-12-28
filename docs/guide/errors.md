# Errors and what to do

Messages say what is wrong and what to write instead. These are the ones you will meet most.

## A column name is spelled wrong

```{.python .error}
import tabular_report as tr

demo = tr.data.demographics()

tr.Report(demo, columns={"stat_labl": "Statistic"})
```

The message suggests the nearest name. `print(tr.Report(demo))` lists all of them.

## A curly bracket in a title

Curly brackets have a meaning in titles and notes. Write them twice to print one.

```{.python .error}
tr.Report(demo).title("Set {a}")._repr_html_()
```

## A Polars condition on a pandas table

```{.python .error}
import polars as pl

tr.Report(demo).style(rows=pl.col("stat_label") == "n", bold=True)
```

## A condition that was worked out before

`rows=demo["stat_label"] == "n"` is a list of true and false. If the table were sorted
another way, it would mark the wrong rows. Give the condition itself.

```{.python .error}
tr.Report(demo).style(rows=demo["stat_label"] == "n", bold=True)
```

## The rows have names

A pandas table can hold values in its index, for example after `groupby()`.

```{.python .error}
tr.Report(demo.set_index("variable"))
```

## A step that a great_tables table cannot take

The table is already finished. Change it in `great_tables`, before you give it to the report.

```{.python .error}
from great_tables import GT

tr.Report(GT(demo)).style(bold=True)
```

## Warnings

A warning does not stop you, but read it: something on the page is not what you asked for.

`rows= matches no row`
:   Your condition found nothing. Often the text in the data is a little different, such as
    `Mean(SD)` and `Mean (SD)`.

`The table is wider than the page`
:   See [a table that is too wide](pages.md#a-table-that-is-too-wide).

To stop the program at a warning:

```{.python .skip}
import warnings

warnings.simplefilter("error", tr.TabularReportWarning)
```

To catch the errors of this package, use `tr.TabularReportError`.
