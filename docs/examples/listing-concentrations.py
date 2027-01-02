"""Listing of drug concentrations

One line for each blood sample: the planned time after the dose, the time it was really
taken, and the concentration. An empty value was below the limit of the test. The
records are some of a public pilot study.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["subject", "planned", "taken", "actual", "value"],
    data=[
        ("01-701-1033",  0.0,   "17MAR2014 23:30",  -0.5,  None),
        ("01-701-1033",  0.08,  "18MAR2014 00:05",  0.08,  0.1005),
        ("01-701-1033",  0.5,   "18MAR2014 00:30",  0.5,   0.548),
        ("01-701-1033",  1.0,   "18MAR2014 01:00",  1.0,   0.9393),
        ("01-701-1033",  1.5,   "18MAR2014 01:30",  1.5,   1.2188),
        ("01-701-1033",  2.0,   "18MAR2014 02:00",  2.0,   1.4184),
        ("01-701-1033",  4.0,   "18MAR2014 04:00",  4.0,   1.7874),
        ("01-701-1033",  6.0,   "18MAR2014 06:00",  6.0,   1.8834),
        ("01-701-1033",  8.0,   "18MAR2014 08:00",  8.0,   1.9084),
        ("01-701-1033",  12.0,  "18MAR2014 12:00",  12.0,  0.5954),
        ("01-701-1033",  16.0,  "18MAR2014 16:00",  16.0,  0.1849),
        ("01-701-1033",  24.0,  "19MAR2014 00:00",  24.0,  0.0178),
        ("01-701-1033",  36.0,  "19MAR2014 12:00",  36.0,  None),
        ("01-701-1033",  48.0,  "20MAR2014 00:00",  48.0,  None),
        ("01-701-1097",  0.0,   "31DEC2013 23:30",  -0.5,  None),
        ("01-701-1097",  0.08,  "01JAN2014 00:05",  0.08,  0.0995),
        ("01-701-1097",  0.5,   "01JAN2014 00:30",  0.5,   0.5413),
        ("01-701-1097",  1.0,   "01JAN2014 01:00",  1.0,   0.9261),
        ("01-701-1097",  1.5,   "01JAN2014 01:30",  1.5,   1.1995),
        ("01-701-1097",  2.0,   "01JAN2014 02:00",  2.0,   1.3939),
        ("01-701-1097",  4.0,   "01JAN2014 04:00",  4.0,   1.7497),
        ("01-701-1097",  6.0,   "01JAN2014 06:00",  6.0,   1.8405),
        ("01-701-1097",  8.0,   "01JAN2014 08:00",  8.0,   1.8636),
        ("01-701-1097",  12.0,  "01JAN2014 12:00",  12.0,  0.5717),
        ("01-701-1097",  16.0,  "01JAN2014 16:00",  16.0,  0.1746),
        ("01-701-1097",  24.0,  "02JAN2014 00:00",  24.0,  0.0163),
        ("01-701-1097",  36.0,  "02JAN2014 12:00",  36.0,  None),
        ("01-701-1097",  48.0,  "03JAN2014 00:00",  48.0,  None),
    ],
)  # fmt: skip

report = (
    tr.Report(
        data,
        row_groups="subject",
        columns=["taken", "planned", "actual", "value"],
        layout="tabular",
    )
    .title("Listing 16.2.5.1", "Drug Concentrations in Plasma", "Xanomeline Low Dose")
    .column_headers(
        {
            "subject": "Subject",
            "taken": "Sample taken",
            "Hours after the dose": {"planned": "Planned", "actual": "Actual"},
            "value": "Concentration\n(ug/mL)",
        }
    )
    .precision("#.3g", columns="value")
    .cells(columns="value", when="missing", text="BLQ")
    .add_footnote("BLQ, below the limit of quantification (0.01 ug/mL).")
    .page_breaks(keep_together=True)
)

report.save(
    "listing-concentrations.pdf",
    "listing-concentrations.docx",
    "listing-concentrations.rtf",
    "listing-concentrations.xlsx",
    "listing-concentrations.md",
)
