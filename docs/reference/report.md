{{signature}}

## See also

- [`Report.save`](save.md) writes the report to files.
- [`figure`](figure.md) creates a report from a plot.
- [Your first report](../guide/start.md) in the guide.

## Examples

### Choose the columns

A list prints the columns in this order, under their own names:

```python
import polars as pl
import tabular_report as tr

scores = pl.DataFrame({"team": ["Red", "Blue"], "won": [7, 4], "lost": [2, 5]})

tr.Report(scores, columns=["team", "won"])
```

A dictionary also sets the labels:

```python
tr.Report(scores, columns={"team": "Team", "won": "Games won", "lost": "Games lost"})
```

Without `columns`, every column is printed:

```python
tr.Report(scores)
```

### Use the labels of a pandas data frame

Labels stored in `df.attrs["labels"]`, for example from a SAS file, are used if you give no others:

```python
import pandas as pd

ages = pd.DataFrame({"SEX": ["Female", "Male"], "AGE": [74.6, 75.9]})
ages.attrs["labels"] = {"SEX": "Sex", "AGE": "Mean age (years)"}

tr.Report(ages)
```

### Print a report in a terminal

`print()` gives the table as text. The last line lists the columns that are not printed:

```python
print(tr.Report(scores, columns={"team": "Team", "won": "Won"}))
```

### Use a `great_tables` table

The table keeps its own style:

```python
from great_tables import GT

tr.Report(GT(scores, rowname_col="team").tab_header("Two teams"))
```

### When a column does not exist

The message suggests the closest name:

```{.python .error}
tr.Report(scores, columns=["team", "wins"])
```

## For authors of other packages

This section is for authors of packages that produce tables or plots. A result of your package can be
passed to `tr.Report()` directly if its class defines the method `__tabular_report__()`. The method
returns a data frame, a `great_tables` table or a finished report. It can also return a tuple of the
table and a dictionary of settings:

```python
import pandas as pd


class SexTable:
    """A result as another package can define it."""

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

All settings are optional:

| Setting | Type | Same as |
|---|---|---|
| `titles` | `list[str]` | `.title("...")` |
| `footnotes` | `list[str]` | `.footnote("...")` |
| `last_footnotes` | `list[str]` | `.footnote("...", position="last")` |
| `keep_together` | `bool` | `.page(keep_together=True)` |
| `repeat_groups` | `bool` or `str` | `.page(repeat_groups="(cont.)")` |
| `columns` | `dict`, for a data frame | `tr.Report(columns=...)` |

The settings are applied first, so the user can still change them: `.title()` replaces your titles, and
`.footnote()` adds a footnote. If you return a finished report, the settings override those of the
report. In titles and footnotes, write [curly brackets](../guide/placeholders.md) twice.

`tr.figure(result)` calls the same method, which then returns a matplotlib figure or a list of them. Its
settings are `titles`, `footnotes` and `alt`. If the result has an attribute `frame` with the data behind
the plot, `.save(..., data=True)` writes it.

!!! note "Not final"

    The name of the method and its settings may change before version 1.0.
