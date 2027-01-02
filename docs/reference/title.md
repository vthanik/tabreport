{{signature}}

## See also

- [`Report.add_footnote`](add_footnote.md) adds text below the table.
- [`markdown`](markdown.md) formats words as bold, italic or raised.
- [Titles and footnotes](../guide/notes.md) in the guide.

## Examples

### Set several lines

```python
import tabreport as tr

demo = tr.data.demographics().head(5)
report = tr.Report(
    demo, row_labels="stat_label", columns=["placebo", "drug_50"]
).column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})

report = report.title("Table 14.1.1", "Demographics", "Safety Population")
report
```

In a Word or RTF file, Word can make
[a list of tables](../guide/files.md#a-list-of-tables-in-word) from these titles.

### Change only the look

A call without lines keeps the lines. This title stands on the left, in 11 points:

```python
report.title(align="left", fontsize=11)
```

The title is bold by default, so `bold=False` makes it plain. `italic=` and `underline=` take `True` or
`False` too:

```python
report.title(bold=False, italic=True, underline=True)
```

`color=` is for the letters, `background=` for the area behind them:

```python
report.title(color="navy", background="#e8eef6")
```

### Print no title

`visible=False` hides the title, for example when it stands in the text of your article already:

```python
report.title(visible=False)
```

### Print the value of the page

```python
pressure = (
    tr.data.blood_pressure_by_sex().query("paramcd == 'SYSBP'").groupby("sex").head(4)
)

(
    tr.Report(
        pressure, row_labels="stat_label", pages="sex", columns=["placebo", "drug_50"]
    )
    .title("Systolic blood pressure, {sex}")
    .column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})
    .replace_text({"F": "women", "M": "men"})
)
```

### Print a curly bracket

```python
report.title("Set {{A, B}}")
```
