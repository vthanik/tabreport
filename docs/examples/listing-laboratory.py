"""Listing of laboratory values with the normal range

Each test has pages of its own. A label stands over the two limits of the normal range,
and a flag says if a value is outside of it. The values are text, so that 4.0 keeps
its zero. The records are some of a public pilot study.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["test", "subject", "arm", "visit", "date", "day", "value", "low", "high"],
    data=[
        ("Alanine Aminotransferase (U/L)",  "01-701-1015",  "Placebo",               "Baseline",  "26DEC2013",  -7,   "27",   "6",    "34"),
        ("Alanine Aminotransferase (U/L)",  "01-701-1015",  "Placebo",               "Week 2",    "16JAN2014",  15,   "41",   "6",    "34"),
        ("Alanine Aminotransferase (U/L)",  "01-701-1015",  "Placebo",               "Week 4",    "30JAN2014",  29,   "18",   "6",    "34"),
        ("Alanine Aminotransferase (U/L)",  "01-701-1015",  "Placebo",               "Week 8",    "05MAR2014",  63,   "22",   "6",    "34"),
        ("Alanine Aminotransferase (U/L)",  "01-701-1015",  "Placebo",               "Week 12",   "26MAR2014",  84,   "27",   "6",    "34"),
        ("Alanine Aminotransferase (U/L)",  "01-701-1028",  "Xanomeline High Dose",  "Baseline",  "11JUL2013",  -8,   "26",   "6",    "35"),
        ("Alanine Aminotransferase (U/L)",  "01-701-1028",  "Xanomeline High Dose",  "Week 2",    "01AUG2013",  14,   "30",   "6",    "35"),
        ("Alanine Aminotransferase (U/L)",  "01-701-1028",  "Xanomeline High Dose",  "Week 4",    "14AUG2013",  27,   "29",   "6",    "35"),
        ("Alanine Aminotransferase (U/L)",  "01-701-1028",  "Xanomeline High Dose",  "Week 8",    "10SEP2013",  54,   "33",   "6",    "35"),
        ("Alanine Aminotransferase (U/L)",  "01-701-1028",  "Xanomeline High Dose",  "Week 12",   "09OCT2013",  83,   "29",   "6",    "35"),
        ("Alanine Aminotransferase (U/L)",  "01-705-1310",  "Xanomeline High Dose",  "Baseline",  "26OCT2013",  -7,   "10",   "6",    "32"),
        ("Alanine Aminotransferase (U/L)",  "01-705-1310",  "Xanomeline High Dose",  "Week 2",    "22NOV2013",  21,   "13",   "6",    "32"),
        ("Alanine Aminotransferase (U/L)",  "01-705-1310",  "Xanomeline High Dose",  "Week 4",    "30NOV2013",  29,   "15",   "6",    "32"),
        ("Alanine Aminotransferase (U/L)",  "01-705-1310",  "Xanomeline High Dose",  "Week 8",    "26DEC2013",  55,   "129",  "6",    "32"),
        ("Alanine Aminotransferase (U/L)",  "01-705-1310",  "Xanomeline High Dose",  "Week 12",   "23JAN2014",  83,   "10",   "6",    "32"),
        ("Alanine Aminotransferase (U/L)",  "01-706-1384",  "Xanomeline Low Dose",   "Baseline",  "25AUG2012",  -21,  "16",   "6",    "32"),
        ("Alanine Aminotransferase (U/L)",  "01-706-1384",  "Xanomeline Low Dose",   "Week 2",    "29SEP2012",  15,   "18",   "6",    "32"),
        ("Potassium (mmol/L)",              "01-701-1015",  "Placebo",               "Baseline",  "26DEC2013",  -7,   "4.5",  "3.4",  "5.4"),
        ("Potassium (mmol/L)",              "01-701-1015",  "Placebo",               "Week 2",    "16JAN2014",  15,   "4.4",  "3.4",  "5.4"),
        ("Potassium (mmol/L)",              "01-701-1015",  "Placebo",               "Week 4",    "30JAN2014",  29,   "4.5",  "3.4",  "5.4"),
        ("Potassium (mmol/L)",              "01-701-1015",  "Placebo",               "Week 8",    "05MAR2014",  63,   "4.1",  "3.4",  "5.4"),
        ("Potassium (mmol/L)",              "01-701-1015",  "Placebo",               "Week 12",   "26MAR2014",  84,   "3.6",  "3.4",  "5.4"),
        ("Potassium (mmol/L)",              "01-701-1028",  "Xanomeline High Dose",  "Baseline",  "11JUL2013",  -8,   "4.4",  "3.4",  "5.4"),
        ("Potassium (mmol/L)",              "01-701-1028",  "Xanomeline High Dose",  "Week 2",    "01AUG2013",  14,   "4.6",  "3.4",  "5.4"),
        ("Potassium (mmol/L)",              "01-701-1028",  "Xanomeline High Dose",  "Week 4",    "14AUG2013",  27,   "4.6",  "3.4",  "5.4"),
        ("Potassium (mmol/L)",              "01-701-1028",  "Xanomeline High Dose",  "Week 8",    "10SEP2013",  54,   "4.0",  "3.4",  "5.4"),
        ("Potassium (mmol/L)",              "01-701-1028",  "Xanomeline High Dose",  "Week 12",   "09OCT2013",  83,   "4.4",  "3.4",  "5.4"),
        ("Potassium (mmol/L)",              "01-705-1310",  "Xanomeline High Dose",  "Baseline",  "26OCT2013",  -7,   "4.6",  "3.4",  "5.4"),
        ("Potassium (mmol/L)",              "01-705-1310",  "Xanomeline High Dose",  "Week 2",    "22NOV2013",  21,   "5.6",  "3.4",  "5.4"),
        ("Potassium (mmol/L)",              "01-705-1310",  "Xanomeline High Dose",  "Week 4",    "30NOV2013",  29,   "4.0",  "3.4",  "5.4"),
        ("Potassium (mmol/L)",              "01-705-1310",  "Xanomeline High Dose",  "Week 8",    "26DEC2013",  55,   "4.4",  "3.4",  "5.4"),
        ("Potassium (mmol/L)",              "01-705-1310",  "Xanomeline High Dose",  "Week 12",   "23JAN2014",  83,   "4.9",  "3.4",  "5.4"),
        ("Potassium (mmol/L)",              "01-706-1384",  "Xanomeline Low Dose",   "Baseline",  "25AUG2012",  -21,  "4.3",  "3.4",  "5.4"),
        ("Potassium (mmol/L)",              "01-706-1384",  "Xanomeline Low Dose",   "Week 2",    "29SEP2012",  15,   "3.3",  "3.4",  "5.4"),
    ],
)  # fmt: skip

numbers = data[["value", "low", "high"]].astype(float)
data["flag"] = ""
data.loc[numbers["value"] < numbers["low"], "flag"] = "Low"
data.loc[numbers["value"] > numbers["high"], "flag"] = "High"

report = (
    tr.Report(
        data,
        row_groups=["subject", "arm"],
        pages="test",
        columns=["visit", "date", "day", "value", "flag", "low", "high"],
        layout="tabular",
    )
    .title("Listing 16.2.8.1", "Laboratory Values", "Safety Population")
    .column_headers(
        {
            "test": "",
            "subject": "Subject",
            "arm": "Treatment",
            "visit": "Visit",
            "date": "Date",
            "day": "Study\nday",
            "value": "Result",
            "flag": "Flag",
            "Normal range": {"low": "Low", "high": "High"},
        }
    )
    .add_footnote("Flag: below (Low) or above (High) the normal range.")
    .cells(columns="flag", bold=True)
    .page_breaks(keep_together=True)
    .page(width="100%")
)

report.save(
    "listing-laboratory.pdf",
    "listing-laboratory.docx",
    "listing-laboratory.rtf",
    "listing-laboratory.xlsx",
    "listing-laboratory.md",
)
