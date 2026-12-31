"""Two studies side by side

The heading "Active" stands twice, once for each study. `.style(spanner=...)` reaches a
heading by its text, and `columns=` says which of the two gets the note.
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

report = (
    tr.Report(
        data,
        columns={
            "stat_label": "Statistic",
            "a1": "N=72",
            "p1": "N=86",
            "a2": "N=70",
            "p2": "N=84",
        },
    )
    .title("Table 14.1.10", "Age by Study")
    .style(columns=["a1", "p1", "a2", "p2"], align="decimal")
    .spanners(
        {
            "Study 1": {"Active": "a1", "Placebo": "p1"},
            "Study 2": {"Active": "a2", "Placebo": "p2"},
        }
    )
    .style(spanner="Study 1", color="navy")
    .style(spanner="Study 2", color="darkred")
    .style(spanner=["Active", "Placebo"], italic=True)
    .footnote("Dose reduced after week 4.", spanner="Active", columns="a2")
)

report.save(
    "spanning-headers-2.pdf",
    "spanning-headers-2.docx",
    "spanning-headers-2.rtf",
    "spanning-headers-2.xlsx",
    "spanning-headers-2.md",
)
