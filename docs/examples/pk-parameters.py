"""Pharmacokinetic parameters

A PK table has one block for each parameter. `format=tr.markdown` prints the text
between two `~` as a subscript. The numbers are made up for this example.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["parameter", "stat", "drug_50", "drug_100"],
    data=[
        ("C~max~ (ng/mL)",      "n",                    "24",           "23"),
        ("C~max~ (ng/mL)",      "Geometric mean (CV%)", "41.2 (28.4)",  "83.9 (31.0)"),
        ("C~max~ (ng/mL)",      "Min, Max",             "22.1, 70.3",   "44.8, 151.2"),
        ("AUC~0-24~ (h·ng/mL)", "n",                    "24",           "22"),
        ("AUC~0-24~ (h·ng/mL)", "Geometric mean (CV%)", "512.6 (33.1)", "1048.3 (35.7)"),
        ("AUC~0-24~ (h·ng/mL)", "Min, Max",             "260.4, 905.0", "498.7, 1960.5"),
        ("t~max~ (h)",          "n",                    "24",           "23"),
        ("t~max~ (h)",          "Median",               "2.0",          "2.0"),
        ("t~max~ (h)",          "Min, Max",             "1.0, 6.0",     "1.0, 4.0"),
    ],
)  # fmt: skip

report = (
    tr.Report(
        data,
        columns={
            "stat": "Parameter (unit)\n  Statistic",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
        },
    )
    .title(
        "Table 14.4.1",
        "Summary of Pharmacokinetic Parameters",
        "Pharmacokinetic Population",
    )
    .footnote("CV% = geometric coefficient of variation.")
    .show_n({"drug_50": 24, "drug_100": 23})
    .groups("parameter")
    .style(columns="parameter", format=tr.markdown)
)

report.save(
    "pk-parameters.pdf",
    "pk-parameters.docx",
    "pk-parameters.rtf",
    "pk-parameters.xlsx",
    "pk-parameters.md",
)
