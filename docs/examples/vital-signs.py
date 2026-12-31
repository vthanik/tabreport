"""Vital signs by visit

Vital signs repeat the same statistics for each parameter and visit. Two group columns
give two levels of headings.
"""

import tabreport as tr

data = tr.data.vital_signs()

report = (
    tr.Report(
        data,
        columns={
            "stat_label": "Vital Test\n  Visit\n    Statistic",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
        },
    )
    .title("Table 14.3.5.1", "Vital Signs by Visit", "Safety Population")
    .show_n({"placebo": 86, "drug_50": 96, "drug_100": 72})
    .groups("param", "visit")
    .page(keep_together="visit")
)

report.save(
    "vital-signs.pdf",
    "vital-signs.docx",
    "vital-signs.rtf",
    "vital-signs.xlsx",
    "vital-signs.md",
)
