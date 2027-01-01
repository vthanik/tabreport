"""Two studies side by side

The heading "Active" stands twice, once for each study. In `n=`, the name of the study
stands first. `columns=` takes the name of a column or the text of a heading.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["stat_label", "a1", "p1", "a2", "p2"],
    data=[
        ("Mean (SD)", "73.8 (7.94)", "75.2 (8.59)", "74.1 (8.02)", "75.0 (8.40)"),
        ("Median",    "75.5",        "76.0",        "75.0",        "76.5"),
    ],
)  # fmt: skip

subjects = {
    ("Study 1", "Active"): 72,
    ("Study 1", "Placebo"): 86,
    ("Study 2", "Active"): 70,
    ("Study 2", "Placebo"): 84,
}

report = (
    tr.Report(data, row_labels="stat_label")
    .title("Table 14.1.10", "Age by Study")
    .row_labels("Statistic")
    .column_headings(
        {
            "Study 1": {"a1": "Active", "p1": "Placebo"},
            "Study 2": {"a2": "Active", "p2": "Placebo"},
        },
        n=subjects,
    )
    .column_headings(columns=["a1", "p1", "a2", "p2"], italic=True)
    .column_headings(columns="Study 1", color="navy")
    .column_headings(columns="Study 2", color="darkred")
    .add_footnote("Dose reduced after week 4.", columns="a2")
)

report.save(
    "spanning-headers-2.pdf",
    "spanning-headers-2.docx",
    "spanning-headers-2.rtf",
    "spanning-headers-2.xlsx",
    "spanning-headers-2.md",
)
