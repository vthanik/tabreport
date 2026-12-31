"""A table without data

When no subject meets the condition, the output still has to exist. A data frame with
no rows prints the titles, the header and a message.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["stat_label", "placebo", "drug_50", "drug_100", "Total"],
)  # fmt: skip

report = (
    tr.Report(
        data,
        columns={
            "stat_label": "Subjects with",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        },
    )
    .title("Table 14.3.1.9", "Adverse Events Leading to Death", "Safety Population")
    .style(columns=["placebo", "drug_50", "drug_100"], width=0.9)
    .style(columns="stat_label", width=1.4)
    .page(empty_text="No subject had an event.")
)

report.save("no-data.pdf", "no-data.docx", "no-data.rtf", "no-data.xlsx", "no-data.md")
