"""Demographics

A demographics table has one block for each characteristic and one column for each arm.
The numbers under the arm names are the subjects in the population.

`.groups("variable")` turns the column `variable` into headings and indents the rows
below them.
"""

import tabreport as tr

data = tr.data.demographics()

report = (
    tr.Report(
        data,
        columns={
            "stat_label": "Parameter\n  Statistic",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        },
    )
    .title(
        "Table 14.1.5", "Demographic and Baseline Characteristics", "Safety Population"
    )
    .footnote("Percentages are based on the number of subjects in each arm.")
    .show_n({"placebo": 86, "drug_50": 96, "drug_100": 72, "Total": 254})
    .groups("variable")
)

report.save(
    "demographics.pdf",
    "demographics.docx",
    "demographics.rtf",
    "demographics.xlsx",
    "demographics.md",
)
