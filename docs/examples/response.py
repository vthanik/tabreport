"""Response rates

An efficacy table often stacks several blocks: the best overall response, then the
rates that are worked out from it.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["stat_label", "row_type", "placebo", "drug_50", "drug_100", "groupid", "group_label"],
    data=[
        ("CR",                                 "category", "1 (1.2)",    "1 (1.2)",    "1 (1.2)",    1, "Best Overall Response"),
        ("PR",                                 "category", "1 (1.2)",    "0",          "0",          1, "Best Overall Response"),
        ("SD",                                 "category", "1 (1.2)",    "0",          "0",          1, "Best Overall Response"),
        ("NON-CR/NON-PD",                      "category", "0",          "0",          "1 (1.2)",    1, "Best Overall Response"),
        ("PD",                                 "category", "0",          "0",          "1 (1.2)",    1, "Best Overall Response"),
        ("NE",                                 "category", "0",          "1 (1.2)",    "0",          1, "Best Overall Response"),
        ("MISSING",                            "category", "83 (96.5)",  "82 (97.6)",  "81 (96.4)",  1, "Best Overall Response"),
        ("ORR (CR + PR)",                      "derived",  "2 (2.3)",    "1 (1.2)",    "1 (1.2)",    2, "Objective Response Rate"),
        ("95% CI (Clopper-Pearson)",           "ci",       "(0.3, 8.1)", "(0.0, 6.5)", "(0.0, 6.5)", 2, "Objective Response Rate"),
        ("CBR (CR + PR + SD)",                 "derived",  "3 (3.5)",    "1 (1.2)",    "1 (1.2)",    3, "Clinical Benefit Rate"),
        ("95% CI (Clopper-Pearson)",           "ci",       "(0.7, 9.9)", "(0.0, 6.5)", "(0.0, 6.5)", 3, "Clinical Benefit Rate"),
        ("DCR (CR + PR + SD + NON-CR/NON-PD)", "derived",  "3 (3.5)",    "1 (1.2)",    "2 (2.4)",    4, "Disease Control Rate"),
        ("95% CI (Clopper-Pearson)",           "ci",       "(0.7, 9.9)", "(0.0, 6.5)", "(0.3, 8.3)", 4, "Disease Control Rate"),
    ],
)  # fmt: skip

report = (
    tr.Report(
        data,
        columns={
            "stat_label": "Response",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
        },
    )
    .title(
        "Table 14.2.1",
        "Best Overall Response and Response Rates",
        "Efficacy Evaluable Population",
    )
    .show_n({"placebo": 86, "drug_50": 84, "drug_100": 84})
    .groups("group_label")
)

report.save(
    "response.pdf", "response.docx", "response.rtf", "response.xlsx", "response.md"
)
