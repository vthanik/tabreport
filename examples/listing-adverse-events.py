"""Listing of adverse events, several values in one cell

A line break in a cell puts values below each other, so twelve values fit into seven columns.
Each treatment has pages of its own. The records are some of a public pilot study.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["arm", "subject", "person", "soc", "term", "start", "day", "end", "end_day", "severity", "serious", "related", "outcome"],
    data=[
        ("Placebo",               "01-709-1259",  "82/M/White",  "Reproductive system and breast disorders",        "Benign prostatic hyperplasia",                    "17MAR2013",  51,   "30MAR2013",  64,   "Severe",    "No",   "None",      "Recovered"),
        ("Placebo",               "01-710-1083",  "89/F/White",  "Cardiac disorders",                               "Myocardial infarction",                           "02AUG2013",  12,   "02AUG2013",  12,   "Severe",    "No",   "Possible",  "Fatal"),
        ("Placebo",               "01-710-1271",  "86/F/White",  "Cardiac disorders",                               "Myocardial infarction",                           "21NOV2012",  56,   "21NOV2012",  56,   "Severe",    "No",   "Possible",  "Recovered"),
        ("Xanomeline Low Dose",   "01-708-1019",  "68/M/White",  "Nervous system disorders",                        "Headache",                                        "31DEC2013",  12,   "31DEC2013",  12,   "Severe",    "No",   "Possible",  "Recovered"),
        ("Xanomeline Low Dose",   "01-708-1019",  "68/M/White",  "Nervous system disorders",                        "Stupor",                                          "01JAN2014",  13,   "01JAN2014",  13,   "Severe",    "No",   "Possible",  "Recovered"),
        ("Xanomeline Low Dose",   "01-708-1019",  "68/M/White",  "Nervous system disorders",                        "Transient ischaemic attack",                      "01JAN2014",  13,   "01JAN2014",  13,   "Severe",    "No",   "Possible",  "Recovered"),
        ("Xanomeline Low Dose",   "01-709-1424",  "77/M/White",  "Nervous system disorders",                        "Syncope",                                         "07MAR2013",  5,    "07MAR2013",  5,    "Moderate",  "Yes",  "Possible",  "Recovered"),
        ("Xanomeline High Dose",  "01-708-1178",  "77/F/Black or African American",  "Cardiac disorders",                               "Atrial fibrillation",                             "24MAR2014",  86,   "26MAR2014",  88,   "Severe",    "No",   "Possible",  "Recovered"),
        ("Xanomeline High Dose",  "01-708-1178",  "77/F/Black or African American",  "Nervous system disorders",                        "Dizziness",                                       "24MAR2014",  86,   "26MAR2014",  88,   "Severe",    "No",   "Possible",  "Recovered"),
        ("Xanomeline High Dose",  "01-710-1070",  "85/F/White",  "Injury, poisoning and procedural complications",  "Hip fracture",                                    "22JAN2013",  137,  "25JAN2013",  140,  "Severe",    "No",   "None",      "Recovered"),
        ("Xanomeline High Dose",  "01-710-1070",  "85/F/White",  "Gastrointestinal disorders",                      "Gastrointestinal haemorrhage",                    "05FEB2013",  151,  "10FEB2013",  156,  "Severe",    "No",   "None",      "Recovered"),
        ("Xanomeline High Dose",  "01-718-1371",  "69/F/White",  "Nervous system disorders",                        "Partial seizures with secondary generalisation",  "02JUN2013",  38,   "05JUN2013",  41,   "Severe",    "Yes",  "None",      "Recovered"),
        ("Xanomeline High Dose",  "01-718-1427",  "74/F/Black or African American",  "Gastrointestinal disorders",                      "Nausea",                                          "21JAN2013",  36,   "24JAN2013",  39,   "Severe",    "No",   "Probable",  "Recovered"),
    ],
)  # fmt: skip

table = pd.DataFrame(
    {
        "arm": data["arm"],
        "subject": data["subject"] + "\n" + data["person"],
        "event": data["soc"] + "\n  " + data["term"],
        "start": data["start"] + "\nDay " + data["day"].astype(str),
        "end": data["end"] + "\nDay " + data["end_day"].astype(str),
        "severity": data["severity"] + "\n" + data["serious"],
        "related": data["related"],
        "outcome": data["outcome"],
    }
)

report = (
    tr.Report(table, row_groups="subject", pages="arm", layout="tabular")
    .title("Listing 16.2.7.3", "Serious and Severe Adverse Events", "Safety Population")
    .column_headers(
        {
            "arm": "Treatment",
            "subject": "Subject\nAge/Sex/Race",
            "event": "System organ class\n  Preferred term",
            "start": "Start",
            "end": "End",
            "severity": "Severity\nSerious",
            "related": "Related",
            "outcome": "Outcome",
        }
    )
    .page_breaks(keep_together=True)
    .page(width="100%")
)

report.save(
    "listing-adverse-events.pdf",
    "listing-adverse-events.docx",
    "listing-adverse-events.rtf",
    "listing-adverse-events.xlsx",
    "listing-adverse-events.md",
)
