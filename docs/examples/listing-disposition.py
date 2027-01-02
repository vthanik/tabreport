"""Listing of disposition

One line for each subject: the dates of the treatment and the end of the study, each below
a label of its own. The records are some of a public pilot study.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["subject", "arm", "randomized", "first", "last", "days", "ended", "status", "reason"],
    data=[
        ("01-701-1015",  "Placebo",               "02JAN2014",  "02JAN2014",  "02JUL2014",  182,  "02JUL2014",  "Completed",     None),
        ("01-701-1023",  "Placebo",               "05AUG2012",  "05AUG2012",  "01SEP2012",  28,   "02SEP2012",  "Discontinued",  "Adverse event"),
        ("01-701-1028",  "Xanomeline High Dose",  "19JUL2013",  "19JUL2013",  "14JAN2014",  180,  "14JAN2014",  "Completed",     None),
        ("01-701-1033",  "Xanomeline Low Dose",   "18MAR2014",  "18MAR2014",  "31MAR2014",  14,   "14APR2014",  "Discontinued",  "Study terminated by sponsor"),
        ("01-701-1034",  "Xanomeline High Dose",  "01JUL2014",  "01JUL2014",  "30DEC2014",  183,  "30DEC2014",  "Completed",     None),
        ("01-701-1047",  "Placebo",               "12FEB2013",  "12FEB2013",  "09MAR2013",  26,   "29MAR2013",  "Discontinued",  "Adverse event"),
        ("01-701-1097",  "Xanomeline Low Dose",   "01JAN2014",  "01JAN2014",  "09JUL2014",  190,  "09JUL2014",  "Completed",     None),
        ("01-701-1111",  "Xanomeline Low Dose",   "07SEP2012",  "07SEP2012",  "16SEP2012",  10,   "17SEP2012",  "Discontinued",  "Adverse event"),
        ("01-701-1115",  "Xanomeline Low Dose",   "30NOV2012",  "30NOV2012",  "23JAN2013",  55,   "23JAN2013",  "Discontinued",  "Adverse event"),
        ("01-701-1118",  "Placebo",               "12MAR2014",  "12MAR2014",  "09SEP2014",  182,  "09SEP2014",  "Completed",     None),
        ("01-701-1146",  "Xanomeline High Dose",  "20MAY2013",  "20MAY2013",  "26JUN2013",  38,   "30JUN2013",  "Discontinued",  "Adverse event"),
        ("01-701-1211",  "Xanomeline Low Dose",   "15NOV2012",  "15NOV2012",  "12JAN2013",  59,   "14JAN2013",  "Discontinued",  "Death"),
        ("01-701-1275",  "Xanomeline High Dose",  "07FEB2014",  "07FEB2014",  "31MAY2014",  114,  "14JUN2014",  "Discontinued",  "Withdrawal by subject"),
    ],
)  # fmt: skip

report = (
    tr.Report(data)
    .title("Listing 16.2.1.1", "Disposition of Subjects", "Randomised Population")
    .column_headers(
        {
            "subject": "Subject",
            "arm": "Treatment",
            "randomized": "Randomised",
            "Dosing": {"first": "First\ndose", "last": "Last\ndose", "days": "Days"},
            "End of study": {"ended": "Date", "status": "Status", "reason": "Reason"},
        }
    )
    .page(width="100%")
    .theme(tr.Theme().font(fontsize=8))
)

report.save(
    "listing-disposition.pdf",
    "listing-disposition.docx",
    "listing-disposition.rtf",
    "listing-disposition.xlsx",
    "listing-disposition.md",
)
