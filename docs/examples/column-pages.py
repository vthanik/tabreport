"""Choose the columns of each page

A listing with many columns reads better when the columns that belong together are on one
page. `column_groups=` takes the columns of each page, and `repeat_columns=` those that are
printed on all of them. The records are made up for this example.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["subject", "arm", "age", "sex", "race", "weight", "first", "last", "days", "why"],
    data=[
        ("001-101", "Placebo",  71, "F", "White", 58.4, "03JAN2026", "04JUL2026", 183, "Completed"),
        ("001-104", "Drug 100", 66, "M", "White", 81.0, "05JAN2026", "22JAN2026",  18, "Adverse event"),
        ("001-109", "Drug 50",  79, "F", "Black", 63.7, "08JAN2026", "09JUL2026", 183, "Completed"),
        ("002-203", "Drug 50",  83, "F", "White", 49.9, "11JAN2026", "02MAR2026",  51, "Own wish"),
        ("002-207", "Placebo",  58, "M", "Asian", 72.3, "12JAN2026", "13JUL2026", 183, "Completed"),
        ("002-211", "Drug 100", 74, "M", "White", 90.6, "15JAN2026", "16JUL2026", 183, "Completed"),
    ],
)  # fmt: skip

report = (
    tr.Report(data)
    .title("Listing 16.2.4.1", "Subjects and Treatment", "Safety Population")
    .column_headings(
        {
            "subject": "Subject",
            "arm": "Arm",
            "age": "Age\n(years)",
            "sex": "Sex",
            "race": "Race",
            "weight": "Weight\n(kg)",
            "first": "First dose",
            "last": "Last dose",
            "days": "Days on\ntreatment",
            "why": "Reason for\nend of treatment",
        }
    )
    .precision(".1f", columns="weight")
    .page_breaks(
        repeat_columns=["subject", "arm"],
        column_groups=[
            ["age", "sex", "race", "weight"],
            ["first", "last", "days", "why"],
        ],
    )
    .page_header(right="Page {page} of {pages}")
    .page(width="100%")
)

report.save(
    "column-pages.pdf",
    "column-pages.docx",
    "column-pages.rtf",
    "column-pages.xlsx",
    "column-pages.md",
)
