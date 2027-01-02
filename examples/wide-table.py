"""A wide table over several pages

When the columns do not fit on one page, the rest of them stand on the next page, with the row
labels again. `column_groups=` says yourself which columns stand on which page.
"""

import tabreport as tr

data = tr.data.demographics()

report = (
    tr.Report(data, row_labels="stat_label", sections="variable")
    .title("Table 14.1.13", "Demographics", "Safety Population")
    .column_labels(
        {
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        },
        row_labels="Parameter\n  Statistic",
    )
    .page_breaks(column_groups=[["placebo", "drug_50"], ["drug_100", "Total"]])
)

report.save(
    "wide-table.pdf",
    "wide-table.docx",
    "wide-table.rtf",
    "wide-table.xlsx",
    "wide-table.md",
)
