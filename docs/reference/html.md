{{signature}}

## See also

- [`Report`](report.md) prints a table of `great_tables` directly.
- [Tables from `great_tables`](../guide/great-tables.md) in the guide.

## Examples

```python
import tabreport as tr

text = """
<table>
  <tr><th>Visit</th><th>Subjects</th></tr>
  <tr><td>Baseline</td><td style="font-weight:bold">86</td></tr>
  <tr><td>Week 8</td><td>74</td></tr>
</table>
"""

tr.html(text).title("Subjects at each visit")
```
