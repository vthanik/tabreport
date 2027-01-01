"""The tables that tools/make_reference.R makes too."""

import pandas as pd

import tabreport as tr

ARMS = {
    "placebo": "Placebo",
    "drug_50": "Drug 50",
    "drug_100": "Drug 100",
    "Total": "Total",
}
SALES = {
    "product": ["Keyboard", "Mouse", "Monitor", "Total"],
    "units": [120, 310, 45, 475],
    "revenue": [5988.00, 6045.00, 10305.00, 22338.00],
}
STYLED = {
    "item": ["first", "second", "\u03b1 \u2265 65", "a & b <c>", ""],
    "left": ["  two spaces", "line one\nline two", "{curly} \\ slash", "", "x"],
    "mid": ["one", "two", "three", "four", "five"],
    "right": ["r1", "r2", "r3", "\U0001f600", "r5"],
    "low": [-1.5, 2.0, -30.25, None, 0.0],
    "high": [100000, 0.5, 1234567, 12, 3],
}


def _strict(frame, data):
    """Polars wants one kind of number in a column."""
    return frame({k: _floats(v) for k, v in data.items()})


def _floats(values):
    mixed = any(isinstance(v, float) for v in values)
    return [float(v) if mixed and v is not None else v for v in values]


def as_in_r(report, apart=None):
    """R writes the number of subjects without brackets.

    ``apart``: does R print an empty line between blocks? Usually only between those
    whose names stand in rows of their own.
    """
    given = report._given
    if apart is None:
        named = any("place" in words for _, _, words in report._steps)
        apart = bool(getattr(given, "sections", ())) and not named
    return with_n_text(report, "N={n}").blank_lines(visible=apart)


def with_n_text(report, text):
    """Only for a table with an N: else a warning says that it changes nothing."""
    has_n = any("n" in words for _, _, words in report._steps)
    return report.column_headings(n_text=text) if has_n else report


def sales(frame=pd.DataFrame):
    return (
        tr.Report(_strict(frame, SALES), row_labels="product")
        .title("Sales by product")
        .row_labels("Product")
        .column_headings({"units": "Units", "revenue": "Revenue"})
        .precision(",.2f", columns="revenue")
        .cells(rows="Total", bold=True)
    )


def demo():
    return as_in_r(
        tr.Report(tr.data.demographics(), row_labels="stat_label", sections="variable")
        .title("Table 14.1.1", "Demographics", "Safety Population")
        .row_labels("Statistic")
        .column_headings(ARMS, n=SAFETY)
        .add_footnote("Percentages are based on the number of subjects in each arm.")
    )


def styled(frame=pd.DataFrame):
    labels = {
        "item": "Item",
        "left": "Left",
        "mid": "Middle",
        "right": "Right",
        "low": "low",
        "high": "high",
    }
    return (
        tr.Report(_strict(frame, STYLED))
        .column_headings(labels)
        .title("Colours, signs & <brackets>")
        .add_footnote("First note: \u2265 65 {{years}}.", "Second note \\ backslash.")
        .cells(columns="mid", align="center")
        .cells(columns="right", align="right")
        .cells(columns="left", color="navy", italic=True)
        .cells(columns="low", when="<0", color="red", bold=True)
        .cells(rows={"item": "second"}, background="#D3D3D3")
        .cells(columns="right", underline=True)
        .theme(tr.Theme().font("Arial", fontsize=9))
        .page(orientation="portrait", size="a4")
    )


MARKED = [
    "**b** and *i*",
    "***both*** `code`",
    "x^2^ H~2~O",
    "one<br>two",
    "[a & b](https://example.org/?a=1&b=2)",
    "~~old~~ <u>new</u>",
]


def marked(frame=pd.DataFrame):
    md = tr.markdown
    data = frame({"text": MARKED, "plain": MARKED})
    return (
        tr.Report(data)
        .column_headings({"text": md("*Text*^1^"), "plain": "Plain"})
        .title(md("Table *1* [link](https://example.org)"))
        .add_footnote(md("Note^a^ with **bold** and [mail](mailto:a@example.org)"))
        .precision(md, columns="text")
    )


SAFETY = {"Placebo": 86, "Drug 50": 96, "Drug 100": 72, "Total": 254}


def ae():
    return as_in_r(
        tr.Report(tr.data.adverse_events(), row_labels="term", indent="indent_level")
        .title(
            "Table 14.3.2",
            "Adverse Events by SOC and Preferred Term",
            "Safety Population",
        )
        .row_labels("SOC / Preferred Term")
        .column_headings(ARMS, n=SAFETY)
        .cells(rows={"row_type": "soc"}, bold=True)
        .page_breaks(keep_together=True)
        .add_footnote("A subject is counted once in each row.")
    )


def spans():
    active = {"drug_50": "50 mg", "drug_100": "100 mg"}
    treatment = {"placebo": "Placebo", "Active drug": active}
    subjects = {"Placebo": 86, "50 mg": 96, "100 mg": 72, "Total": 254}
    return as_in_r(
        tr.Report(tr.data.demographics(), row_labels="stat_label", sections="variable")
        .title("Table 14.1.1", "Demographics", "Safety Population")
        .row_labels("Statistic")
        .column_headings({"Treatment": treatment, "Total": "Total"}, n=subjects)
    )


def wide():
    return as_in_r(
        tr.Report(tr.data.demographics(), row_labels="stat_label", sections="variable")
        .title("Table 14.1.1", "Demographics", "Safety Population")
        .row_labels("Statistic")
        .column_headings(ARMS)
        .page_breaks(column_groups=[["placebo", "drug_50"], ["drug_100", "Total"]])
        .add_footnote("Percentages are based on the number of subjects in each arm.")
    )


SEXES = {
    ("F", "Placebo"): 53,
    ("F", "Drug 50"): 55,
    ("F", "Drug 100"): 35,
    ("F", "Total"): 143,
    ("M", "Placebo"): 33,
    ("M", "Drug 50"): 41,
    ("M", "Drug 100"): 37,
    ("M", "Total"): 111,
}


def pressure():
    data = tr.data.blood_pressure_by_sex()
    keep = (data["paramcd"] == "SYSBP") & data["visit"].isin(["Baseline", "Week 8"])
    return data[keep].reset_index(drop=True)


def by_sex():
    return as_in_r(
        tr.Report(pressure(), row_labels="stat_label", sections="visit", pages="sex")
        .title("Table 14.3.7", "Systolic Blood Pressure by Sex", "Safety Population")
        .row_labels("Statistic")
        .column_headings({"sex": "Sex", **ARMS}, n=SEXES)
        .add_footnote("SD: standard deviation.")
    )


TABLES = {
    "sales": sales,
    "demo": demo,
    "styled": styled,
    "marked": marked,
    "ae": ae,
    "spans": spans,
    "wide": wide,
    "by_sex": by_sex,
}
