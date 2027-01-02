"""Listing of ECG results

The intervals stand under one label, and an abnormal finding is indented below the
interpretation. An empty line separates the subjects, and each treatment has pages of its own.
The subjects and all values are made up.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["arm", "subject", "person", "phase", "visit", "date", "day", "time", "hr", "pr", "qrs", "qt", "qtcf", "result", "finding"],
    data=[
        ("Placebo", "1001", "64/F/White", "Screening", "Baseline", "26FEB2025", -6, "08:45", 74, 157, 90, 396, 425, "Normal", ""),
        ("Placebo", "1001", "64/F/White", "Treatment", "Week 4", "01APR2025", 29, "08:43", 71, 158, 90, 395, 418, "Normal", ""),
        ("Placebo", "1001", "64/F/White", "Treatment", "Week 8", "28APR2025", 56, "11:43", 69, 159, 91, 409, 429, "Normal", ""),
        ("Placebo", "1001", "64/F/White", "Follow-up", "Week 12", "29MAY2025", 87, "11:18", 70, 165, 90, 407, 428, "Normal", ""),
        ("Placebo", "1004", "71/M/Asian", "Screening", "Baseline", "05MAR2025", -6, "11:04", 66, 142, 96, 402, 415, "Normal", ""),
        ("Placebo", "1004", "71/M/Asian", "Treatment", "Week 4", "08APR2025", 29, "10:07", 48, 149, 96, 459, 426, "Abnormal", "Sinus bradycardia"),
        ("Placebo", "1004", "71/M/Asian", "Treatment", "Week 8", "06MAY2025", 57, "10:37", 69, 146, 98, 401, 420, "Normal", ""),
        ("Placebo", "1004", "71/M/Asian", "Follow-up", "Week 12", "05JUN2025", 87, "10:56", 69, 141, 95, 407, 426, "Normal", ""),
        ("Xanomeline High Dose", "1002", "58/M/Black or African American", "Screening", "Baseline", "28FEB2025", -6, "09:37", 71, 204, 89, 407, 430, "Abnormal", "First degree AV block"),
        ("Xanomeline High Dose", "1002", "58/M/Black or African American", "Treatment", "Week 4", "02APR2025", 28, "11:49", 71, 201, 90, 415, 439, "Abnormal", "First degree AV block"),
        ("Xanomeline High Dose", "1002", "58/M/Black or African American", "Treatment", "Week 8", "02MAY2025", 58, "10:08", 79, 201, 89, 398, 436, "Abnormal", "First degree AV block"),
        ("Xanomeline High Dose", "1002", "58/M/Black or African American", "Follow-up", "Week 12", "29MAY2025", 85, "10:31", 73, 202, 92, 394, 421, "Normal", ""),
        ("Xanomeline High Dose", "1007", "77/F/White", "Screening", "Baseline", "26MAR2025", -6, "09:07", 77, 167, 89, 394, 428, "Normal", ""),
        ("Xanomeline High Dose", "1007", "77/F/White", "Treatment", "Week 4", "28APR2025", 28, "08:30", 70, 162, 84, 419, 441, "Normal", ""),
        ("Xanomeline High Dose", "1007", "77/F/White", "Treatment", "Week 8", "28MAY2025", 58, "09:02", 78, 169, 83, 461, 503, "Abnormal", "QT interval prolonged"),
        ("Xanomeline High Dose", "1007", "77/F/White", "Follow-up", "Week 12", "23JUN2025", 84, "11:45", 69, 163, 83, 407, 426, "Normal", ""),
    ],
)  # fmt: skip

abnormal = data["result"] == "Abnormal"
table = data.assign(
    subject=data["subject"] + "\n" + data["person"],
    result=data["result"].where(~abnormal, data["result"] + "\n  " + data["finding"]),
)

report = (
    tr.Report(
        table,
        row_groups="subject",
        pages="arm",
        columns=["phase", "visit", "date", "day", "time", "hr", "pr", "qrs", "qt", "qtcf", "result"],
        layout="tabular",
    )
    .title("Listing 16.2.9.1", "ECG Results", "Safety Population")
    .column_headers(
        {
            "arm": "Treatment",
            "subject": "Subject\nAge/Sex/Race",
            "phase": "Phase",
            "visit": "Visit",
            "date": "Date",
            "day": "Study\nday",
            "time": "Time",
            "hr": "HR\n(bpm)",
            "Interval (msec)": {"pr": "PR", "qrs": "QRS", "qt": "QT", "qtcf": "QTcF"},
            "result": "Interpretation\n  Abnormality",
        }
    )
    .add_footnote(
        "HR = heart rate. QTcF = QT interval corrected with the formula of Fridericia."
    )
    .page_breaks(keep_together=True)
    .page(width="100%")
)

report.save(
    "listing-ecg.pdf",
    "listing-ecg.docx",
    "listing-ecg.rtf",
    "listing-ecg.xlsx",
    "listing-ecg.md",
)
