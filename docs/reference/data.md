# `tabular_report.data`

Four small tables from the public CDISC pilot study. Each function gives a pandas data
frame, or a Polars one if pandas is not installed. In the percentages, means and quartiles
a half goes up, as in SAS: 6 of 96 is `6 (6.3)`.

| Function | One row is |
|---|---|
| `tr.data.demographics()` | a statistic of age, sex or race |
| `tr.data.adverse_events()` | a system organ class or a preferred term |
| `tr.data.vital_signs()` | a statistic of one vital sign at one visit |
| `tr.data.blood_pressure_by_sex()` | a statistic of blood pressure for one sex at one visit |

```python
import tabular_report as tr

print(tr.data.demographics().head(3))
```
