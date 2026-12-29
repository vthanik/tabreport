# `tabular_report.data`

Example data frames for the pages of this documentation, from the public CDISC pilot study. Each function
returns a finished summary, ready to be printed. Percentages, means and quartiles are rounded half up, as
in SAS: 6 of 96 is `6 (6.3)`.

{{data}}

## See also

- [`Report`](report.md) prints a data frame.
- [Your first report](../guide/start.md) in the guide.

## Examples

```python
import tabular_report as tr

print(tr.data.demographics().head(3))
```

```python
print(tr.data.adverse_events()[["soc", "term", "indent_level", "placebo"]].head(3))
```
