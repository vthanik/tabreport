{{signature}}

## See also

- [Your first report](../guide/start.md), step by step.
- [`Report.save`](save.md) writes the report to files.
- [Tables from `great_tables`](../guide/great-tables.md).

## Examples

A list of names prints the columns as they are called in the data:

```python
import polars as pl
import tabular_report as tr

scores = pl.DataFrame({"team": ["Red", "Blue"], "won": [7, 4], "lost": [2, 5]})

tr.Report(scores, columns=["team", "won"])
```

In a terminal, or with `print()`, the report is text. The last line lists the columns that are not
shown, so a forgotten one is easy to see:

```python
print(tr.Report(scores, columns={"team": "Team", "won": "Won"}))
```

A `great_tables` table keeps its own look:

```python
from great_tables import GT

tr.Report(GT(scores, rowname_col="team").tab_header("Two teams"))
```

## For authors of other packages

This part is for people who write a package that makes tables or plots. Users do not need it.

Give your result a method with the name `__tabular_report__`. Then a user can write
`tr.Report(result)`, and nothing has to be taken out of the result by hand. The method returns
a data frame, a `great_tables` table, or a finished report that you made with `tr.Report()`. It
can also return a tuple: the table, and a dictionary with what your result knows about itself.

```python
import pandas as pd


class SexTable:
    """A result as another package can make it."""

    def __tabular_report__(self):
        counts = pd.DataFrame({"sex": ["Female", "Male"], "placebo": ["53", "33"]})
        settings = {
            "titles": ["Table 14.1.2", "Sex"],
            "footnotes": ["Safety population."],
            "columns": {"sex": "Sex", "placebo": "Placebo"},
        }
        return counts, settings


tr.Report(SexTable())
```

Every setting can be left out:

| Setting | What it holds | It is the same as |
|---|---|---|
| `titles` | a list of texts | `.title("...")` |
| `footnotes` | a list of texts | `.footnote("...")` |
| `keep_together` | `True` or `False` | `.page(keep_together=True)` |
| `repeat_groups` | `True`, `False` or a text such as `"(cont.)"` | `.page(repeat_groups=...)` |
| `columns` | a dictionary of names and labels, for a data frame | `tr.Report(columns=...)` |

If you return a finished report, the settings beside it win over what the report says, and
`tr.Report(result, columns=...)` wins over both. `tr.save([result, report], "all.pdf")` takes
your result too.

The settings come first, so the steps of the user change them as usual: `.title()` replaces
your titles, and `.footnote()` adds a note. In titles and notes, [curly
brackets](../guide/placeholders.md) are written twice.

`tr.figure(result)` calls the same method. There it returns a matplotlib figure, or a list of
them for one page each. Its settings are `titles`, `footnotes` and `alt`, the plot in words. If
your result has an attribute `frame` with the numbers behind the plot, `.save(..., data=True)`
writes them.

The name of the method and the settings can still change until version 1.0.
