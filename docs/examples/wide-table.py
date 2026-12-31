"""A wide table over several pages

When the columns do not fit on one page, `panels=2` puts half of them on the next page
and repeats the row labels.
"""

import tabreport as tr

data = tr.data.demographics()

report = (
    tr.Report(
        data,
        columns={
            "stat_label": "Parameter\n  Statistic",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        },
    )
    .title("Table 14.1.13", "Demographics", "Safety Population")
    .style(columns=["placebo", "drug_50", "drug_100", "Total"], align="decimal")
    .groups("variable")
    .page(panels=2, continuation="(continued)")
)

report.save(
    "wide-table.pdf",
    "wide-table.docx",
    "wide-table.rtf",
    "wide-table.xlsx",
    "wide-table.md",
)
