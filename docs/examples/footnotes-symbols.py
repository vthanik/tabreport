"""Footnotes, superscripts and symbols

`.add_footnote()` with a place adds a note and puts its mark there. `tr.markdown()` prints
`^2^` as a superscript and `~2~` as a subscript. Other symbols, such as ≥ and ±, are
typed as they are.
"""

import tabreport as tr

data = tr.data.demographics()

report = (
    tr.Report(data, row_labels="stat_label", sections="variable")
    .title(
        "Table 14.1.11",
        "Demographic and Baseline Characteristics",
        tr.markdown("*Safety Population*"),
    )
    .column_labels(
        {
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        },
        row_labels="Parameter\n  Statistic",
    )
    .add_footnote(
        tr.markdown("Body mass index is given in kg/m^2^. Age is ≥ 50 years.")
    )
    .add_footnote("All arms together.", columns="Total")
    .add_footnote("SD = standard deviation.", rows="Mean (SD)")
)

report.save(
    "footnotes-symbols.pdf",
    "footnotes-symbols.docx",
    "footnotes-symbols.rtf",
    "footnotes-symbols.xlsx",
    "footnotes-symbols.md",
)
