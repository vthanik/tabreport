"""Model estimates

Model results usually arrive as numbers, not text. `.precision()` turns them into text when
the table is made, so the data stays numeric. It takes a number format or a function.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["model", "estimate", "lower_ci", "upper_ci", "p_value"],
    data=[
        ("ANCOVA",                -2.31, -3.42, -1.2, 0.0042),
        ("MMRM",                  -2.45, None,  None, 0.0061),
        ("Cox PH",                0.81,  0.68,  0.97, 0.0087),
        ("Bootstrap (1000 reps)", -2.29, -3.5,  -1.1, 0.005),
    ],
)  # fmt: skip

report = (
    tr.Report(data, row_labels="model")
    .title("Table 14.2.3", "Treatment Difference by Model", "Full Analysis Set")
    .column_labels(
        {
            "estimate": "Estimate",
            "95% CI": {"lower_ci": "Lower", "upper_ci": "Upper"},
            "p_value": "p-value",
        },
        row_labels="Model",
    )
    .precision(".2f")
    .precision(lambda p: "<0.001" if p < 0.001 else f"{p:.3f}", columns="p_value")
    .cells(when="missing", text="NE")
    .add_footnote("CI = confidence interval. NE = not estimable.")
)

report.save(
    "estimates.pdf", "estimates.docx", "estimates.rtf", "estimates.xlsx", "estimates.md"
)
