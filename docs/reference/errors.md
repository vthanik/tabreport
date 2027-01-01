# Errors and warnings

{{errors}}

## See also

- [Errors and what to do](../guide/errors.md) in the guide explains the most frequent messages.

## Examples

### Catch an error

```python
import tabreport as tr

try:
    tr.Report(tr.data.demographics(), row_labels="age")
except tr.ReportError as error:
    print(error)
```

### See which tables of a study are wrong

```python
from tabreport.data import demographics

study = {
    "t_1": tr.Report(demographics(), row_labels="stat_label"),
    "t_2": tr.Report(demographics(), row_labels="stat_label").cells(rows="Mode", bold=True),
}
try:
    tr.Report(study).save("{name}.pdf")
except tr.TablesError as error:
    print(list(error.failed))
```

### Turn warnings into errors

A program that runs without supervision should stop at a warning:

```{.python .skip}
import warnings

warnings.simplefilter("error", tr.ReportWarning)
```
