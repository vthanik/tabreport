"""Laboratory results by worst grade

One block for each test, one row for each grade. A subject is counted once, at the
worst grade after baseline. The numbers come from the public CDISC pilot study.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["test", "grade", "placebo", "drug_50", "drug_100"],
    data=[
        ("Alanine aminotransferase",   "Grade 0",       "77 (89.5)", "84 (87.5)", "61 (84.7)"),
        ("Alanine aminotransferase",   "Grade 1",       "7 (8.1)",   "12 (12.5)", "10 (13.9)"),
        ("Alanine aminotransferase",   "Grade 2",       "2 (2.3)",   "0",         "1 (1.4)"),
        ("Alanine aminotransferase",   "Any grade ≥ 1", "9 (10.5)",  "12 (12.5)", "11 (15.3)"),
        ("Aspartate aminotransferase", "Grade 0",       "74 (86.0)", "82 (85.4)", "65 (90.3)"),
        ("Aspartate aminotransferase", "Grade 1",       "10 (11.6)", "13 (13.5)", "6 (8.3)"),
        ("Aspartate aminotransferase", "Grade 2",       "2 (2.3)",   "1 (1.0)",   "1 (1.4)"),
        ("Aspartate aminotransferase", "Any grade ≥ 1", "12 (14.0)", "14 (14.6)", "7 (9.7)"),
        ("Bilirubin",                  "Grade 0",       "80 (93.0)", "94 (97.9)", "66 (91.7)"),
        ("Bilirubin",                  "Grade 1",       "5 (5.8)",   "1 (1.0)",   "3 (4.2)"),
        ("Bilirubin",                  "Grade 2",       "0",         "1 (1.0)",   "3 (4.2)"),
        ("Bilirubin",                  "Grade 3",       "1 (1.2)",   "0",         "0"),
        ("Bilirubin",                  "Any grade ≥ 1", "6 (7.0)",   "2 (2.1)",   "6 (8.3)"),
    ],
)  # fmt: skip

report = (
    tr.Report(
        data,
        columns={
            "grade": "Lab Test\n  Worst Grade",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
        },
    )
    .title("Table 14.3.4.3", "Laboratory Results by Worst Grade", "Safety Population")
    .show_n({"placebo": 86, "drug_50": 96, "drug_100": 72})
    .groups("test")
    .style(rows={"grade": "Any grade ≥ 1"}, bold=True)
)

report.save(
    "lab-grade.pdf", "lab-grade.docx", "lab-grade.rtf", "lab-grade.xlsx", "lab-grade.md"
)
