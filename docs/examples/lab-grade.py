"""Laboratory results by worst grade

One block for each test, one row for each grade. A subject is counted once, at the
worst grade after baseline. The numbers come from the public CDISC pilot study.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["test", "grade", "placebo", "drug_50", "drug_100"],
    data=[
        ("Alanine aminotransferase",   "Grade 0",       "75 (87.2)", "80 (83.3)", "61 (84.7)"),
        ("Alanine aminotransferase",   "Grade 1",       "7 (8.1)",   "11 (11.5)", "10 (13.9)"),
        ("Alanine aminotransferase",   "Grade 2",       "2 (2.3)",   "0",         "1 (1.4)"),
        ("Alanine aminotransferase",   "Any grade ≥ 1", "9 (10.5)",  "11 (11.5)", "11 (15.3)"),
        ("Aspartate aminotransferase", "Grade 0",       "72 (83.7)", "78 (81.3)", "65 (90.3)"),
        ("Aspartate aminotransferase", "Grade 1",       "10 (11.6)", "12 (12.5)", "6 (8.3)"),
        ("Aspartate aminotransferase", "Grade 2",       "2 (2.3)",   "1 (1.0)",   "1 (1.4)"),
        ("Aspartate aminotransferase", "Any grade ≥ 1", "12 (14.0)", "13 (13.5)", "7 (9.7)"),
        ("Bilirubin",                  "Grade 0",       "78 (90.7)", "88 (91.7)", "67 (93.1)"),
        ("Bilirubin",                  "Grade 1",       "5 (5.8)",   "1 (1.0)",   "2 (2.8)"),
        ("Bilirubin",                  "Grade 2",       "0",         "1 (1.0)",   "3 (4.2)"),
        ("Bilirubin",                  "Grade 3",       "1 (1.2)",   "0",         "0"),
        ("Bilirubin",                  "Any grade ≥ 1", "6 (7.0)",   "2 (2.1)",   "5 (6.9)"),
    ],
)  # fmt: skip

report = (
    tr.Report(data, row_labels="grade", row_groups="test")
    .title("Table 14.3.4.3", "Laboratory Results by Worst Grade", "Safety Population")
    .column_headers({"placebo": "Placebo", "drug_50": "Drug 50", "drug_100": "Drug 100"}, n={"Placebo": 86, "Drug 50": 96, "Drug 100": 72})
    .row_labels(header="Lab Test\n  Worst Grade")
    .cells(rows="Any grade ≥ 1", bold=True)
    .add_footnote(
        "Tests after the first day of treatment. Subjects without one are not shown."
    )
)

report.save(
    "lab-grade.pdf", "lab-grade.docx", "lab-grade.rtf", "lab-grade.xlsx", "lab-grade.md"
)
