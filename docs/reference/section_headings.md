{{signature}}

## See also

- [`Report`](report.md) names the sections with `sections=`.
- [`Report.blank_lines`](blank_lines.md) sets the empty lines between them.
- [Groups of rows](../guide/groups.md) in the guide.

## Examples

### Print the names in columns

```python
import tabreport as tr

vitals = tr.data.vital_signs().query("visit in ['Baseline', 'Week 8']").head(8)
report = tr.Report(
    vitals, row_labels="stat_label", sections=["param", "visit"]
).column_headings({"placebo": "Placebo", "drug_50": "Drug 50"})

report.section_headings("column")
```

### One in a row, one in a column

```python
report.section_headings({"param": "row", "visit": "column"})
```

### Change the look

`sections=` names a column of the sections, or one name by its text. Without it the look is for all names:

```python
report.section_headings(sections="param", color="navy").section_headings(
    sections="Week 8", italic=True
)
```

The names are bold by default, so `bold=False` makes them plain:

```python
report.section_headings(bold=False, underline=True, fontsize=9)
```

```python
report.section_headings(sections="param", align="center", background="#e8eef6")
```

### Print no names

The rows stay in their groups, with the empty lines between them:

```python
report.section_headings(visible=False)
```

### When there is no such section

```{.python .error}
report.section_headings(sections="Week 9", italic=True)._repr_html_()
```
