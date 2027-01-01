"""Cells coloured by value

A reviewer should see the high values and the missed visits at once. `when=` says which
cells get the colour, by the number in each cell: `">=160"`, or `"missing"` for the empty
ones.

To mark a cell by the value of another column, use `rows=` with `columns=`. The numbers
are twelve subjects of one site in the public CDISC pilot study.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["arm", "subject", "base", "wk2", "wk4", "wk8", "wk16", "wk24"],
    data=[
        ("Placebo",  "716-1024", 170, 162, 130,  164,  174,  144),
        ("Placebo",  "716-1044", 160, 172, 150,  160,  130,  174),
        ("Placebo",  "716-1177", 110, 130, 120,  128,  120,  122),
        ("Placebo",  "716-1308", 160, 130, 140,  None, None, None),
        ("Drug 50",  "716-1030", 150, 142, None, None, None, None),
        ("Drug 50",  "716-1063", 170, 158, 140,  162,  128,  None),
        ("Drug 50",  "716-1103", 138, 130, 130,  130,  138,  130),
        ("Drug 50",  "716-1157", 134, 140, 112,  142,  142,  128),
        ("Drug 100", "716-1189", 138, 120, 120,  128,  126,  None),
        ("Drug 100", "716-1229", 142, 142, 154,  None, None, None),
        ("Drug 100", "716-1364", 156, 140, 168,  113,  138,  160),
        ("Drug 100", "716-1418", 134, 150, 150,  154,  140,  160),
    ],
)  # fmt: skip

visits = ["base", "wk2", "wk4", "wk8", "wk16", "wk24"]

report = (
    tr.Report(data, row_labels="subject", sections="arm")
    .title(
        "Listing 16.2.9.1",
        "Systolic Blood Pressure (mmHg) by Subject and Visit",
        "Safety Population",
    )
    .column_labels(
        {
            "base": "Baseline",
            "wk2": "Week 2",
            "wk4": "Week 4",
            "wk8": "Week 8",
            "wk16": "Week 16",
            "wk24": "Week 24",
        },
        row_labels="Subject",
    )
    .add_footnote(
        "Red: 160 mmHg or higher. Grey: no measurement at the visit.",
        "Measured after lying down for 5 minutes.",
    )
    .cells(columns=visits, align="center", width=0.95)
    .cells(columns=visits, when=">=160", color="firebrick", bold=True)
    .cells(columns=visits, when="missing", background="#E3E3E3")
)

report.save(
    "coloured-cells.pdf",
    "coloured-cells.docx",
    "coloured-cells.rtf",
    "coloured-cells.xlsx",
    "coloured-cells.md",
)
