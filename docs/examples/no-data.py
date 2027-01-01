"""A table without data

When no subject meets the condition, the output still has to exist. A data frame with
no rows prints the titles, the column labels and the words of `.no_data()`.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["stat_label", "placebo", "drug_50", "drug_100", "Total"],
)  # fmt: skip

report = (
    tr.Report(data, row_labels="stat_label")
    .title("Table 14.3.1.9", "Adverse Events Leading to Death", "Safety Population")
    .row_labels(width=1.4)
    .column_labels(
        {
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        },
        row_labels="Subjects with",
    )
    .cells(columns=["placebo", "drug_50", "drug_100"], width=0.9)
    .no_data("No subject had an event.")
)

report.save("no-data.pdf", "no-data.docx", "no-data.rtf", "no-data.xlsx", "no-data.md")
