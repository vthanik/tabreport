"""Footnotes, superscripts and symbols

`.footnote()` with a place adds a note and puts its mark there. `tr.markdown()` prints
`^2^` as a superscript and `~2~` as a subscript. Other symbols, such as ≥ and ±, are
typed as they are.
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
    .title(
        "Table 14.1.11",
        "Demographic and Baseline Characteristics",
        tr.markdown("*Safety Population*"),
    )
    .footnote(tr.markdown("Body mass index is given in kg/m^2^. Age is ≥ 50 years."))
    .style(columns=["placebo", "drug_50", "drug_100", "Total"], align="decimal")
    .groups("variable")
    .footnote("All arms together.", columns="Total")
    .footnote(
        "SD = standard deviation.",
        rows={"stat_label": "Mean (SD)"},
        columns="stat_label",
    )
)

report.save(
    "footnotes-symbols.pdf",
    "footnotes-symbols.docx",
    "footnotes-symbols.rtf",
    "footnotes-symbols.xlsx",
    "footnotes-symbols.md",
)
