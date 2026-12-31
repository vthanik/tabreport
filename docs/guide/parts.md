# The parts of a table

Every part of a printed table has a name, and one step makes it. Most tables need only a few
of them.

{{parts.svg}}

| Part | What it is | Step |
|---|---|---|
| Page header | Lines at the top edge of the paper, on every page | [`.page()`](pages.md) |
| Title | One or more lines above the table | [`.title()`](notes.md) |
| Section | The value this page is about. Each value starts a new page | [`.split_by()`](groups.md), or [`.section()`](../reference/section.md) for one table |
| Spanner | A heading over several columns | [`.spanners()`](headings.md) |
| Column label | The name of a column, as the reader sees it | [`columns=`](columns.md) |
| Number of subjects | How many people are in this column | [`.show_n()`](notes.md) |
| Group heading | A line above the rows that belong together | [`.groups()`](groups.md) |
| Cells | Your data. Bold, colours, borders and alignment | [`.style()`](styling.md) |
| Note | A line under the table | [`.footnote()`](notes.md) |
| Page footer | Lines at the bottom edge of the paper | [`.page()`](pages.md) |

## The code for this table

Each line below makes one part of the picture. The page header and footer are only on paper:
save the table to see them. This table has two sections, so the numbers of subjects are given
for each of them in `.split_by()`. Without sections, use `.show_n()`.

```python
import tabreport as tr

pressure = tr.data.blood_pressure_by_sex()
pressure = pressure[pressure["paramcd"] == "SYSBP"]
pressure = pressure[pressure["visit"].isin(["Baseline", "Week 8"])]

(
    tr.Report(
        pressure,
        columns={
            "stat_label": "Statistic",
            "placebo": "Placebo",
            "drug_50": "50 mg",
            "drug_100": "100 mg",
        },
    )
    .page(
        page_header={"left": "Study ABC-123", "right": "Page {page} of {npages}"},
        page_footer={"left": "Draft"},
    )
    .title("Table 14.3.7", "Systolic Blood Pressure (mmHg)")
    .split_by(
        "sex",
        label="Sex: {sex}",
        show_n={
            "F": {"placebo": 53, "drug_50": 55, "drug_100": 35},
            "M": {"placebo": 33, "drug_50": 41, "drug_100": 37},
        },
    )
    .spanners({"Active drug": ["drug_50", "drug_100"]})
    .groups("visit")
    .style(rows={"stat_label": "Mean (SD)"}, bold=True)
    .footnote("SD = standard deviation.")
)
```
