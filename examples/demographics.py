"""Demographics

A demographics table has one block for each characteristic and one column for each arm.
The numbers under the arm names are the subjects in the population.

`sections="variable"` turns the column `variable` into headings and indents the rows
below them.
"""

import tabreport as tr

data = tr.data.demographics()

report = (
    tr.Report(data, row_labels="stat_label", sections="variable")
    .title(
        "Table 14.1.5", "Demographic and Baseline Characteristics", "Safety Population"
    )
    .row_labels("Parameter\n  Statistic")
    .column_headings(
        {
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        },
        n={"Placebo": 86, "Drug 50": 96, "Drug 100": 72, "Total": 254},
    )
    .add_footnote("Percentages are based on the number of subjects in each arm.")
)

report.save(
    "demographics.pdf",
    "demographics.docx",
    "demographics.rtf",
    "demographics.xlsx",
    "demographics.md",
)
