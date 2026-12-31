"""Deaths

A death summary gives the total first, then the causes. The numbers come from the public CDISC pilot study.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["row", "level", "placebo", "drug_50", "drug_100", "Total"],
    data=[
        ("Subjects who died",     0, "2 (2.3)", "1 (1.0)", "0", "3 (1.2)"),
        ("During treatment",      0, "2 (2.3)", "1 (1.0)", "0", "3 (1.2)"),
        ("Completed suicide",     1, "1 (1.2)", "0",       "0", "1 (0.4)"),
        ("Myocardial infarction", 1, "1 (1.2)", "0",       "0", "1 (0.4)"),
        ("Sudden death",          1, "0",       "1 (1.0)", "0", "1 (0.4)"),
        ("After treatment",       0, "0",       "0",       "0", "0"),
    ],
)  # fmt: skip

report = (
    tr.Report(
        data,
        columns={
            "row": "Category\n  Cause of death",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        },
    )
    .title("Table 14.3.2.1", "Summary of Deaths", "Safety Population")
    .style(columns="row", indent_by="level")
    .show_n({"placebo": 86, "drug_50": 96, "drug_100": 72, "Total": 254})
    .style(columns=["placebo", "drug_50", "drug_100", "Total"], width=0.9)
)

report.save("deaths.pdf", "deaths.docx", "deaths.rtf", "deaths.xlsx", "deaths.md")
