"""Analysis populations

A populations table shows how many subjects are in each analysis set, and why the others
are not. The numbers are made up for this example.

`rows={"level": 0}` prints the population rows in bold. A column that is not printed can
still be used to choose rows.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["row", "level", "placebo", "drug_50", "drug_100", "Total"],
    data=[
        ("Randomised",               0, "90",        "98",        "92",        "280"),
        ("Safety population",        0, "88 (97.8)", "96 (98.0)", "91 (98.9)", "275 (98.2)"),
        ("Not treated",              1, "2 (2.2)",   "2 (2.0)",   "1 (1.1)",   "5 (1.8)"),
        ("Full analysis set",        0, "86 (95.6)", "93 (94.9)", "89 (96.7)", "268 (95.7)"),
        ("No result after baseline", 1, "4 (4.4)",   "5 (5.1)",   "3 (3.3)",   "12 (4.3)"),
        ("Per-protocol set",         0, "79 (87.8)", "84 (85.7)", "80 (87.0)", "243 (86.8)"),
        ("Major protocol deviation", 1, "11 (12.2)", "14 (14.3)", "12 (13.0)", "37 (13.2)"),
    ],
)  # fmt: skip

report = (
    tr.Report(
        data,
        columns={
            "row": "Population\n  Reason for exclusion",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        },
    )
    .title("Table 14.1.4", "Analysis Populations", "All Randomised Subjects")
    .footnote("Percentages are based on the number of randomised subjects.")
    .style(columns="row", indent_by="level")
    .style(columns=["placebo", "drug_50", "drug_100", "Total"], align="decimal")
    .style(rows={"level": 0}, bold=True)
)

report.save(
    "populations.pdf",
    "populations.docx",
    "populations.rtf",
    "populations.xlsx",
    "populations.md",
)
