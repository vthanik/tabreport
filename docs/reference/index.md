# API reference

Every function and method of the package, in the order in which you write a report. Each page has
the full signature, the parameters, and examples to copy.

{{boxes}}

## Types of values

The parameter lists use the names that Python itself uses.

| Type | What you write | Example |
|---|---|---|
| `str` | Text, always in quotation marks | `"Placebo"` |
| `int`, `float` | A whole number, or a number with decimals | `9`, `0.5` |
| `bool` | Yes or no, without quotation marks | `True`, `False` |
| `list` | Several values in order | `["age", "sex"]` |
| `dict` | Pairs of a key and a value | `{"age": "Age (years)"}` |
| `None` | No value. As a default, it means that the current setting is kept | `None` |
| `DataFrame` | A table from pandas or Polars | `pd.read_csv("adsl.csv")` |
| `Path` | A file name as an object of `pathlib` | `Path("out") / "table.pdf"` |
| function | The name of a function, without parentheses, or a `lambda` | `lambda df: df["n"] > 10` |

`list[str]` is a list of strings. Where the signature says `Mapping` or `Sequence`, write a `dict` or a
`list`. In a signature, every parameter after `*` must be given by name: `.page(font_size=9)`.

## Methods return a new report

Each method of [`Report`](report.md) returns a new report and leaves the original unchanged. Chain
the calls, or assign the result:

```python
import tabular_report as tr

report = tr.Report(tr.data.demographics(), columns=["stat_label", "placebo"])
report = report.title("Demographics")
```
