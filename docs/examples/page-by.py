"""One page for each group

`pages="sex"` starts a new page for each value of a column and prints that value above
the column headers. A number in `n=` says first which page it is for.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["sex", "sex_n", "paramcd", "param", "visit", "stat_label", "placebo", "drug_50", "drug_100", "Total"],
    data=[
        ("F", 143, "SYSBP", "Systolic BP (mmHg)", "Baseline", "n",         "52",           "55",           "35",           "142"),
        ("F", 143, "SYSBP", "Systolic BP (mmHg)", "Baseline", "Mean (SD)", "142.9 (15.6)", "140.9 (16.9)", "142.1 (18.2)", "141.9 (16.7)"),
        ("F", 143, "SYSBP", "Systolic BP (mmHg)", "Baseline", "Median",    "142.0",        "140.0",        "142.0",        "142.0"),
        ("F", 143, "SYSBP", "Systolic BP (mmHg)", "Baseline", "Min, Max",  "108, 180",     "100, 184",     "100, 180",     "100, 184"),
        ("F", 143, "SYSBP", "Systolic BP (mmHg)", "Week 8",   "n",         "41",           "33",           "23",           "97"),
        ("F", 143, "SYSBP", "Systolic BP (mmHg)", "Week 8",   "Mean (SD)", "139.4 (16.9)", "139.4 (14.9)", "139.0 (20.7)", "139.3 (17.1)"),
        ("F", 143, "SYSBP", "Systolic BP (mmHg)", "Week 8",   "Median",    "139.0",        "138.0",        "140.0",        "140.0"),
        ("F", 143, "SYSBP", "Systolic BP (mmHg)", "Week 8",   "Min, Max",  "106, 180",     "100, 170",     "106, 188",     "100, 188"),
        ("M", 111, "SYSBP", "Systolic BP (mmHg)", "Baseline", "n",         "33",           "41",           "37",           "111"),
        ("M", 111, "SYSBP", "Systolic BP (mmHg)", "Baseline", "Mean (SD)", "131.9 (16.5)", "138.4 (18.6)", "136.0 (14.8)", "135.7 (16.8)"),
        ("M", 111, "SYSBP", "Systolic BP (mmHg)", "Baseline", "Median",    "132.0",        "136.0",        "138.0",        "137.0"),
        ("M", 111, "SYSBP", "Systolic BP (mmHg)", "Baseline", "Min, Max",  "90, 162",      "110, 188",     "107, 170",     "90, 188"),
        ("M", 111, "SYSBP", "Systolic BP (mmHg)", "Week 8",   "n",         "30",           "21",           "28",           "79"),
        ("M", 111, "SYSBP", "Systolic BP (mmHg)", "Week 8",   "Mean (SD)", "136.0 (18.7)", "131.0 (15.3)", "132.0 (10.8)", "133.3 (15.3)"),
        ("M", 111, "SYSBP", "Systolic BP (mmHg)", "Week 8",   "Median",    "138.0",        "131.0",        "131.0",        "132.0"),
        ("M", 111, "SYSBP", "Systolic BP (mmHg)", "Week 8",   "Min, Max",  "90, 189",      "102, 162",     "110, 158",     "90, 189"),
    ],
)  # fmt: skip

subjects = {
    ("F", "Placebo"): 53,
    ("F", "Drug 50"): 55,
    ("F", "Drug 100"): 35,
    ("F", "Total"): 143,
    ("M", "Placebo"): 33,
    ("M", "Drug 50"): 41,
    ("M", "Drug 100"): 37,
    ("M", "Total"): 111,
}

report = (
    tr.Report(data, row_labels="stat_label", row_groups="visit", pages="sex", columns=["placebo", "drug_50", "drug_100", "Total"])
    .title("Table 14.3.5.3", "Systolic Blood Pressure by Sex", "Safety Population")
    .column_headers({
            "sex": "Sex",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        }, n=subjects)
    .row_labels(header="Visit\n  Statistic")
)

report.save("page-by.pdf", "page-by.docx", "page-by.rtf", "page-by.xlsx", "page-by.md")
