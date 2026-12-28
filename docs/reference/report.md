# `tr.Report()`

{{signature}}

## Examples

A list of names prints the columns as they are called in the data:

```python
import polars as pl
import tabular_report as tr

scores = pl.DataFrame({"team": ["Red", "Blue"], "won": [7, 4], "lost": [2, 5]})

tr.Report(scores, columns=["team", "won"])
```

Print the report to see what is in it. The columns that are not shown are listed, so a
forgotten one is easy to see:

```python
print(tr.Report(scores, columns={"team": "Team", "won": "Won"}))
```

A `great_tables` table keeps its own look:

```python
from great_tables import GT

tr.Report(GT(scores, rowname_col="team").tab_header("Two teams"))
```
