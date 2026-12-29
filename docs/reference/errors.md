# Errors and warnings

{{errors}}

## See also

- [Errors and what to do](../guide/errors.md) in the guide explains the most frequent messages.

## Examples

### Catch an error

```python
import tabular_report as tr

try:
    tr.Report(tr.data.demographics(), columns=["age"])
except tr.TabularReportError as error:
    print(error)
```

### Turn warnings into errors

A program that runs without supervision should stop at a warning:

```{.python .skip}
import warnings

warnings.simplefilter("error", tr.TabularReportWarning)
```
