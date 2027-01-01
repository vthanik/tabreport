{{signature}}

## See also

- [`Report.section_headings`](section_headings.md) says where the names of the sections stand.
- [Empty lines](../guide/groups.md#empty-lines) in the guide.

## Examples

### After each value of a column

```python
import tabreport as tr

vitals = tr.data.vital_signs().query("visit in ['Baseline', 'Week 8']")
vitals = vitals[vitals["stat_label"].isin(["n", "Mean (SD)"])].head(8)
report = (
    tr.Report(vitals, row_labels="stat_label", sections=["param", "visit"])
    .section_headings("column")
    .column_headings({"placebo": "Placebo", "drug_50": "Drug 50"})
)

report.blank_lines(after="param")
```

### Below one row

An empty line below the row with this printed text. The other empty lines stay:

```python
events = tr.data.adverse_events().query("row_type != 'soc'").head(5)

(
    tr.Report(events, row_labels="term")
    .column_headings({"placebo": "Placebo", "drug_50": "Drug 50"})
    .blank_lines(below="Total subjects with an event")
)
```

- Rows that are indented below the named row stay with it: the empty line stands after them.
- A text that stands in each section has an empty line in each section.
- The name of a section works too. The line then stands after the section.
- Capitals do not count.
- Several rows are a list: `below=["Total subjects with an event", "Rash"]`.

### Print no empty lines

```python
report.blank_lines(visible=False)
```

With `below=` in the same step, only the line below this row is left:
`.blank_lines(visible=False, below="Total subjects with an event")`.
