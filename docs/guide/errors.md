# Errors and what to do

Messages say what is wrong and what to write instead. These are the ones you will meet most.

## A name is spelled wrong

```{.python .error}
import tabreport as tr

demo = tr.data.demographics()

tr.Report(demo, row_labels="stat_labl")
```

The message suggests the nearest name. The same happens with rows, headings and steps. To see the names of all columns,
write `print(tr.Report(demo))`.

## A step that has another name here

```{.python .error}
tr.Report(demo).footnote("Source: the public CDISC pilot study.")
```

## A curly bracket in a title

Curly brackets have a meaning in titles and footnotes. Write them twice to print one.

```{.python .error}
tr.Report(demo).title("Set {a}")._repr_html_()
```

## A condition that was worked out before

A comparison with your data frame, for example `demo["stat_label"] == "n"`, is a list of true and
false. Name the row, or give the condition itself: `rows="n"` or `rows={"stat_label": "n"}`.

```{.python .error}
tr.Report(demo).cells(rows=demo["stat_label"] == "n", bold=True)
```

## A cell with several numbers

`17 (17.7)` holds a count and a percentage. [Cells by their own value](styling.md#cells-by-their-own-value) shows what
to write.

```{.python .error}
tr.Report(demo, row_labels="stat_label").cells(when=">=20", bold=True)._repr_html_()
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

tr.Report(GT(demo)).cells(bold=True)._repr_html_()
```

## Warnings

A warning does not stop you, but read it: something on the page is not what you asked for. To stop the program at a
warning:

```{.python .skip}
import warnings

warnings.simplefilter("error", tr.ReportWarning)
```

To catch the errors of this package, use `tr.ReportError`.
